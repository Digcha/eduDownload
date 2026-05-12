"""Course analysis and Moodle resource resolution."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Iterable
from urllib.parse import urlparse

from bs4 import BeautifulSoup, Tag

from .Course import Course
from .Session import EduSession
from .exceptions import ResourceResolveError
from .utils import (
    BASE_URL,
    canonical_url,
    clean_text,
    extension_from_url,
    filename_from_url,
    first_non_empty,
    is_html_content_type,
    looks_like_direct_file_url,
    normalize_url,
    quote_url_path,
    redact_sensitive,
)

LOGGER = logging.getLogger("eduDownload.resource")

ACTIVITY_PATTERNS = {
    "resource": "/mod/resource/view.php?id=",
    "page": "/mod/page/view.php?id=",
    "folder": "/mod/folder/view.php?id=",
    "assign": "/mod/assign/view.php?id=",
}

SECTION_UNKNOWN = "Unknown_Section"


@dataclass(frozen=True)
class CourseSection:
    """A Moodle course section."""

    section_id: str | None
    title: str
    url: str | None = None


@dataclass(frozen=True)
class Resource:
    """A Moodle activity or direct file candidate discovered on a course page."""

    title: str
    url: str
    kind: str
    section_name: str = SECTION_UNKNOWN
    source_url: str | None = None


@dataclass(frozen=True)
class ResolvedResource:
    """A downloadable file URL or generated text note resolved from an activity."""

    title: str
    file_url: str
    section_name: str
    source_url: str
    content_type: str | None = None
    suggested_filename: str | None = None
    text_content: str | None = None


class ResourceResolver:
    """Analyze courses and resolve Moodle activities to real file links."""

    def __init__(self, session: EduSession) -> None:
        self.session = session
        self.errors: list[str] = []
        self.skipped: list[str] = []

    async def analyze_course(self, course: Course) -> list[Resource]:
        """Open a course page, optional section pages, and collect activities/files."""

        LOGGER.info("Analyzing course: %s", course.title)
        response = await self.session.get(course.url)
        response.raise_for_status()

        main_html = response.text
        resources = parse_resources(main_html, page_url=str(response.url), base_url=self.session.base_url)
        sections = parse_sections(main_html, page_url=str(response.url), base_url=self.session.base_url)

        section_urls = [section.url for section in sections if section.url]
        seen_section_urls: set[str] = set()
        for section_url in section_urls:
            canonical_section_url = canonical_url(section_url, self.session.base_url)
            if canonical_section_url in seen_section_urls:
                continue
            seen_section_urls.add(canonical_section_url)

            try:
                section_response = await self.session.get(section_url)
                section_response.raise_for_status()
            except Exception as exc:  # noqa: BLE001 - log and continue with remaining sections.
                message = f"Section could not be opened: {redact_sensitive(str(exc))}"
                LOGGER.warning(message)
                self.errors.append(message)
                continue

            resources.extend(
                parse_resources(
                    section_response.text,
                    page_url=str(section_response.url),
                    base_url=self.session.base_url,
                    default_section=_section_title_for_url(sections, canonical_section_url),
                )
            )

        deduped = _dedupe_resources(resources)
        LOGGER.info("Found %s resource candidates in %s", len(deduped), course.title)
        return deduped

    async def resolve_all(self, resources: Iterable[Resource]) -> list[ResolvedResource]:
        """Resolve activity pages to direct downloadable file URLs."""

        resolved: list[ResolvedResource] = []
        seen: set[tuple[str, str]] = set()

        for resource in resources:
            try:
                items = await self.resolve_resource(resource)
            except ResourceResolveError as exc:
                message = f"{resource.title}: {redact_sensitive(str(exc))}"
                if _is_expected_non_downloadable(exc):
                    LOGGER.debug("Resource skipped: %s", message)
                    self.skipped.append(message)
                    continue

                LOGGER.warning("Resource resolve failed: %s", message)
                self.errors.append(message)
                continue

            for item in items:
                if item.text_content is not None:
                    key = (
                        canonical_url(item.source_url, self.session.base_url),
                        item.section_name,
                        item.suggested_filename or item.title,
                    )
                else:
                    key = (canonical_url(item.file_url, self.session.base_url), item.section_name)
                if key not in seen:
                    seen.add(key)
                    resolved.append(item)

        LOGGER.info("Resolved %s downloadable file URLs", len(resolved))
        return resolved

    async def resolve_resource(self, resource: Resource) -> list[ResolvedResource]:
        """Resolve one Moodle resource/activity to zero or more file URLs."""

        if looks_like_direct_file_url(resource.url):
            return [
                ResolvedResource(
                    title=resource.title,
                    file_url=quote_url_path(resource.url),
                    section_name=resource.section_name or SECTION_UNKNOWN,
                    source_url=resource.source_url or resource.url,
                    suggested_filename=filename_from_url(resource.url),
                )
            ]

        async with self.session.client.stream("GET", resource.url) as response:
            content_type = response.headers.get("content-type")
            final_url = str(response.url)

            if response.status_code >= 400:
                raise ResourceResolveError(f"HTTP {response.status_code} while opening activity page.")

            if (content_type and not is_html_content_type(content_type)) or (
                not content_type and looks_like_direct_file_url(final_url)
            ):
                return [
                    ResolvedResource(
                        title=resource.title,
                        file_url=quote_url_path(final_url),
                        section_name=resource.section_name or SECTION_UNKNOWN,
                        source_url=resource.url,
                        content_type=content_type,
                        suggested_filename=filename_from_url(final_url),
                    )
                ]

            await response.aread()
            html = response.text

        activity_text = ""
        if resource.kind in {"assign", "page", "folder"}:
            activity_text = extract_activity_text(
                html,
                page_url=final_url,
                title=resource.title,
                kind=resource.kind,
            )
        file_links = extract_download_links(
            html,
            page_url=final_url,
            base_url=self.session.base_url,
            fallback_title=resource.title,
        )

        if not file_links and not activity_text:
            raise ResourceResolveError("No downloadable /pluginfile.php/ or known file link found.")

        resolved: list[ResolvedResource] = []
        if activity_text:
            resolved.append(
                ResolvedResource(
                    title=f"{resource.title} Angaben",
                    file_url="",
                    section_name=resource.section_name or SECTION_UNKNOWN,
                    source_url=resource.url,
                    content_type="text/plain; charset=utf-8",
                    suggested_filename=f"{resource.title}_Angaben.txt",
                    text_content=activity_text,
                )
            )

        for title, file_url in file_links:
            resolved.append(
                ResolvedResource(
                    title=title or resource.title,
                    file_url=quote_url_path(file_url),
                    section_name=resource.section_name or SECTION_UNKNOWN,
                    source_url=resource.url,
                    suggested_filename=filename_from_url(file_url),
                )
            )
        return resolved


def parse_sections(
    html: str,
    *,
    page_url: str,
    base_url: str = BASE_URL,
) -> list[CourseSection]:
    """Parse Moodle section links and names from a course page."""

    soup = BeautifulSoup(html, "lxml")
    sections: list[CourseSection] = []
    seen: set[str] = set()

    for link in soup.select('a[href*="/course/section.php?id="]'):
        if not isinstance(link, Tag):
            continue
        href = link.get("href")
        if not href:
            continue

        url = canonical_url(str(href), base_url)
        if url in seen:
            continue
        seen.add(url)

        section_id = _query_id(url)
        title = _section_title_from_link(link) or f"Section {len(sections) + 1}"
        sections.append(CourseSection(section_id=section_id, title=title, url=url))

    for container in soup.select(".courseindex-section, li.section, .course-section, [data-for='section']"):
        if not isinstance(container, Tag):
            continue
        title = _section_title_from_container(container)
        if not title:
            continue

        link = container.select_one('a[href*="/course/section.php?id="]')
        url = canonical_url(str(link.get("href")), base_url) if isinstance(link, Tag) and link.get("href") else None
        key = url or f"{page_url}#{title}"
        if key in seen:
            continue
        seen.add(key)
        sections.append(CourseSection(section_id=_query_id(url) if url else None, title=title, url=url))

    return sections


def parse_resources(
    html: str,
    *,
    page_url: str,
    base_url: str = BASE_URL,
    default_section: str | None = None,
) -> list[Resource]:
    """Parse activity and direct file candidates from a Moodle course/section page."""

    soup = BeautifulSoup(html, "lxml")
    resources: list[Resource] = []
    seen: set[str] = set()

    for link in soup.select("a[href]"):
        if not isinstance(link, Tag):
            continue

        href = link.get("href")
        if not href:
            continue

        absolute_url = canonical_url(str(href), base_url)
        kind = _resource_kind(absolute_url)
        if kind is None:
            continue

        if absolute_url in seen:
            continue
        seen.add(absolute_url)

        section_name = _find_section_name(link) or default_section or SECTION_UNKNOWN
        title = _resource_title(link, absolute_url, kind)
        resources.append(
            Resource(
                title=title,
                url=absolute_url,
                kind=kind,
                section_name=section_name,
                source_url=page_url,
            )
        )

    for tag_name, attribute in (("object", "data"), ("embed", "src"), ("iframe", "src"), ("source", "src")):
        for tag in soup.select(f"{tag_name}[{attribute}]"):
            if not isinstance(tag, Tag):
                continue
            href = tag.get(attribute)
            if not href:
                continue

            absolute_url = canonical_url(str(href), base_url)
            if not looks_like_direct_file_url(absolute_url) or absolute_url in seen:
                continue
            seen.add(absolute_url)

            resources.append(
                Resource(
                    title=_resource_title(tag, absolute_url, "file"),
                    url=absolute_url,
                    kind="file",
                    section_name=_find_section_name(tag) or default_section or SECTION_UNKNOWN,
                    source_url=page_url,
                )
            )

    return resources


def extract_download_links(
    html: str,
    *,
    page_url: str,
    base_url: str = BASE_URL,
    fallback_title: str = "download",
) -> list[tuple[str, str]]:
    """Extract real downloadable URLs from a Moodle activity HTML page."""

    soup = BeautifulSoup(html, "lxml")
    pluginfile_links: list[tuple[str, str]] = []
    fallback_links: list[tuple[str, str]] = []
    seen: set[str] = set()

    tag_attributes = (
        ("a", "href"),
        ("object", "data"),
        ("embed", "src"),
        ("iframe", "src"),
        ("source", "src"),
    )

    for tag_name, attribute in tag_attributes:
        for tag in soup.select(f"{tag_name}[{attribute}]"):
            if not isinstance(tag, Tag):
                continue
            raw_url = tag.get(attribute)
            if not raw_url:
                continue

            absolute_url = canonical_url(str(raw_url), base_url)
            if absolute_url == canonical_url(page_url, base_url):
                continue
            if not looks_like_direct_file_url(absolute_url):
                continue
            if absolute_url in seen:
                continue

            seen.add(absolute_url)
            title = _resource_title(tag, absolute_url, "file") or fallback_title
            if "/pluginfile.php/" in urlparse(absolute_url).path.lower():
                pluginfile_links.append((title, absolute_url))
            else:
                fallback_links.append((title, absolute_url))

    return pluginfile_links or fallback_links


ACTIVITY_TEXT_SELECTORS = (
    "#intro",
    ".activity-description",
    ".activity-information",
    ".assignintro",
    ".mod_introbox",
    ".submissionstatustable",
    ".submissionsummarytable",
    ".feedbacktable",
    ".gradingtable",
    ".generaltable",
    ".feedback",
    ".comment-area",
    ".commentscontainer",
    ".generalbox",
    ".box.generalbox",
    ".no-overflow",
)

NOISE_LINES = {
    "als erledigt kennzeichnen",
    "zum hauptinhalt",
    "alles einklappen",
    "alles aufklappen",
    "einklappen",
    "ausklappen",
}


def extract_activity_text(
    html: str,
    *,
    page_url: str,
    title: str,
    kind: str,
) -> str:
    """Extract visible assignment/page descriptions and teacher text as plain text."""

    soup = BeautifulSoup(html, "lxml")
    for node in soup.select("script, style, noscript, nav, header, footer, .sr-only"):
        node.decompose()

    blocks: list[str] = []
    seen: set[str] = set()

    for selector in ACTIVITY_TEXT_SELECTORS:
        for node in soup.select(selector):
            if not isinstance(node, Tag):
                continue
            text = _node_to_plain_text(node)
            normalized = _normalize_block(text)
            if normalized and normalized not in seen:
                seen.add(normalized)
                blocks.append(text)

    if not blocks and kind in {"assign", "page"}:
        main = soup.select_one("#region-main, [role='main'], main")
        if isinstance(main, Tag):
            text = _node_to_plain_text(main)
            normalized = _normalize_block(text)
            if normalized:
                blocks.append(text)

    if not blocks:
        return ""

    header = [
        clean_text(title) or "Aktivität",
        f"Typ: {kind}",
        f"Quelle: {page_url}",
        "",
    ]
    return "\n".join(header + blocks).strip() + "\n"


def _resource_kind(url: str) -> str | None:
    lower_url = url.lower()
    if "/pluginfile.php/" in lower_url:
        return "file"
    for kind, pattern in ACTIVITY_PATTERNS.items():
        if pattern in lower_url:
            return kind
    if extension_from_url(lower_url):
        return "file"
    return None


def _node_to_plain_text(node: Tag) -> str:
    """Convert a Moodle content node into readable plain text with links."""

    local_soup = BeautifulSoup(str(node), "lxml")
    working_node = local_soup.body or local_soup
    lines: list[str] = []

    for table in working_node.select("table"):
        for row in table.select("tr"):
            cells = [clean_text(cell.get_text(" ", strip=True)) for cell in row.select("th, td")]
            cells = [cell for cell in cells if cell]
            if cells:
                lines.append(" | ".join(cells))
        table.decompose()

    raw_lines = working_node.get_text("\n", strip=True).splitlines()
    for raw_line in raw_lines:
        line = clean_text(raw_line)
        if not line:
            continue
        if line.lower() in NOISE_LINES:
            continue
        lines.append(line)

    links: list[str] = []
    seen_links: set[str] = set()
    for link in working_node.select("a[href]"):
        href = link.get("href")
        if not href:
            continue
        href_text = clean_text(link.get_text(" ", strip=True)) or str(href)
        rendered = f"{href_text}: {href}"
        if rendered not in seen_links:
            seen_links.add(rendered)
            links.append(rendered)

    if links:
        lines.extend(["", "Links:"])
        lines.extend(links)

    return "\n".join(lines).strip()


def _normalize_block(text: str) -> str:
    normalized = clean_text(text).lower()
    if not normalized:
        return ""
    if normalized in NOISE_LINES:
        return ""
    if len(normalized) < 12:
        return ""
    return normalized


def _resource_title(tag: Tag, url: str, kind: str) -> str:
    candidates = (
        tag.get("title") if isinstance(tag.get("title"), str) else None,
        tag.get("aria-label") if isinstance(tag.get("aria-label"), str) else None,
        _nearby_text(tag),
        clean_text(tag.get_text(" ", strip=True)),
        filename_from_url(url),
        f"{kind.title()} {_query_id(url) or ''}",
    )
    return first_non_empty(candidates, fallback=kind.title())


def _nearby_text(tag: Tag) -> str:
    selectors = (
        ".activityname",
        ".instancename",
        ".aalink",
        ".courseindex-link",
        ".activity-title",
        ".media-body",
        ".activity-item",
    )

    for parent in _parents(tag):
        if not isinstance(parent, Tag):
            continue
        for selector in selectors:
            node = parent.select_one(selector)
            if isinstance(node, Tag):
                text = clean_text(node.get_text(" ", strip=True))
                if text:
                    return text
    return ""


def _find_section_name(tag: Tag) -> str:
    for parent in _parents(tag):
        if not isinstance(parent, Tag):
            continue
        title = _section_title_from_container(parent)
        if title:
            return title
    return ""


def _section_title_from_link(link: Tag) -> str:
    title = first_non_empty(
        (
            link.get("title") if isinstance(link.get("title"), str) else None,
            link.get("aria-label") if isinstance(link.get("aria-label"), str) else None,
            clean_text(link.get_text(" ", strip=True)),
        )
    )
    title = re.sub(r"^(section|abschnitt)\s*\d*\s*", "", title, flags=re.IGNORECASE)
    return clean_text(title)


def _section_title_from_container(container: Tag) -> str:
    if not _looks_like_section_container(container):
        return ""

    selectors = (
        ".sectionname a",
        ".sectionname",
        ".section-title",
        ".courseindex-section-title",
        "h3.sectionname",
        ".course-section-header",
        "h3",
        "h4",
        '[data-for="section_title"]',
        ".courseindex-link",
    )
    for selector in selectors:
        node = container.select_one(selector)
        if isinstance(node, Tag):
            text = clean_text(node.get_text(" ", strip=True))
            if text and not _is_noise_section_text(text):
                return text

    label = container.get("aria-label")
    if isinstance(label, str) and clean_text(label):
        return clean_text(label)

    return ""


def _looks_like_section_container(container: Tag) -> bool:
    classes = {str(class_name) for class_name in container.get("class", [])}
    class_text = " ".join(classes).lower()
    if "section" in class_text or "courseindex-section" in class_text:
        return True
    data_for = container.get("data-for")
    if isinstance(data_for, str) and data_for.lower() == "section":
        return True
    return container.has_attr("data-sectionid") or container.has_attr("data-section-id")


def _is_noise_section_text(text: str) -> bool:
    cleaned = clean_text(text).lower()
    return cleaned in {"", "general", "allgemeines"} and len(cleaned) < 3


def _parents(tag: Tag) -> Iterable[Tag]:
    current = tag
    while isinstance(current, Tag):
        yield current
        parent = current.parent
        if not isinstance(parent, Tag):
            break
        current = parent


def _query_id(url: str | None) -> str | None:
    if not url:
        return None
    match = re.search(r"[?&]id=(\d+)", urlparse(url).query and f"?{urlparse(url).query}" or url)
    return match.group(1) if match else None


def _section_title_for_url(sections: Iterable[CourseSection], section_url: str) -> str | None:
    for section in sections:
        if section.url and canonical_url(section.url) == section_url:
            return section.title
    return None


def _dedupe_resources(resources: Iterable[Resource]) -> list[Resource]:
    deduped: list[Resource] = []
    seen: set[str] = set()

    for resource in resources:
        key = canonical_url(resource.url)
        if key in seen:
            LOGGER.debug("Skipping duplicate resource: %s", redact_sensitive(key))
            continue
        seen.add(key)
        deduped.append(resource)

    return deduped


def _is_expected_non_downloadable(exc: ResourceResolveError) -> bool:
    """Return True when a Moodle activity simply has no file attachment."""

    return "No downloadable /pluginfile.php/ or known file link found." in str(exc)
