"""Course model and dashboard parsing."""

from __future__ import annotations

import re
from html import unescape
from dataclasses import dataclass
from typing import Iterable
from urllib.parse import parse_qs, urlparse

from bs4 import BeautifulSoup, Tag

from .exceptions import CourseNotFoundError
from .Session import DASHBOARD_URL, EduSession
from .utils import BASE_URL, canonical_url, clean_text, first_non_empty, normalize_url

MYOVERVIEW_METHOD = "core_course_get_enrolled_courses_by_timeline_classification"


@dataclass(frozen=True)
class Course:
    """A Moodle course visible on the logged-in dashboard."""

    course_id: str
    title: str
    url: str


async def load_courses(session: EduSession) -> list[Course]:
    """Fetch /my/ and parse visible course cards."""

    html = session.last_dashboard_html
    if html is None:
        response = await session.get(DASHBOARD_URL)
        response.raise_for_status()
        html = response.text
        session.last_dashboard_html = html

    courses = parse_courses(html, base_url=session.base_url)
    if not courses:
        courses = await load_courses_from_myoverview_ajax(session, html=html)
    if not courses:
        raise CourseNotFoundError("No Eduvidual courses were found on the dashboard.")
    return courses


async def load_courses_from_myoverview_ajax(session: EduSession, *, html: str) -> list[Course]:
    """Load Moodle dashboard courses rendered by the block_myoverview JavaScript."""

    courses_view = _myoverview_settings(html)
    limit = int(courses_view.get("limit", 12))
    offset = 0
    courses: list[Course] = []
    seen: set[str] = set()

    while True:
        data = await session.ajax_call(
            MYOVERVIEW_METHOD,
            {
                "offset": offset,
                "limit": limit,
                "classification": courses_view.get("grouping", "all"),
                "sort": courses_view.get("sort", "shortname"),
                "customfieldname": courses_view.get("customfieldname", ""),
                "customfieldvalue": courses_view.get("customfieldvalue", ""),
            },
            html=html,
        )
        batch = parse_courses_from_ajax_payload(data, base_url=session.base_url)
        for course in batch:
            if course.url not in seen:
                seen.add(course.url)
                courses.append(course)

        next_offset = data.get("nextoffset") if isinstance(data, dict) else None
        if not batch or next_offset is None or int(next_offset) <= offset:
            break
        offset = int(next_offset)

    return courses


def parse_courses(html: str, *, base_url: str = BASE_URL) -> list[Course]:
    """Parse Moodle dashboard course cards with flexible fallbacks."""

    soup = BeautifulSoup(html, "lxml")
    courses: list[Course] = []
    seen: set[str] = set()

    cards = list(soup.select("div.card.course-card[data-course-id]"))
    cards.extend(
        card
        for card in soup.select('[data-region="course-content"][data-course-id]')
        if card not in cards
    )

    for card in cards:
        course = _course_from_card(card, base_url=base_url)
        if course and course.url not in seen:
            courses.append(course)
            seen.add(course.url)

    if courses:
        return courses

    for link in soup.select('a[href*="/course/view.php?id="]'):
        course = _course_from_link(link, base_url=base_url)
        if course and course.url not in seen:
            courses.append(course)
            seen.add(course.url)

    return courses


def parse_courses_from_ajax_payload(data: object, *, base_url: str = BASE_URL) -> list[Course]:
    """Parse courses returned by Moodle's block_myoverview AJAX endpoint."""

    if not isinstance(data, dict):
        return []

    raw_courses = data.get("courses", [])
    if not isinstance(raw_courses, list):
        return []

    courses: list[Course] = []
    seen: set[str] = set()
    for item in raw_courses:
        if not isinstance(item, dict):
            continue

        course_id = str(item.get("id") or item.get("courseid") or "")
        if not course_id:
            continue

        raw_title = first_non_empty(
            (
                _strip_html(str(item.get("fullname") or "")),
                _strip_html(str(item.get("displayname") or "")),
                _strip_html(str(item.get("fullnamecourse") or "")),
                _strip_html(str(item.get("shortname") or "")),
            ),
            fallback=f"Course {course_id}",
        )
        url = str(item.get("viewurl") or item.get("url") or f"/course/view.php?id={course_id}")
        course_url = canonical_url(unescape(url).strip(), base_url)

        if course_url in seen:
            continue
        seen.add(course_url)
        courses.append(Course(course_id=course_id, title=raw_title, url=course_url))

    return courses


def _course_from_card(card: Tag, *, base_url: str) -> Course | None:
    link = card.select_one('a[href*="/course/view.php?id="]')
    if not isinstance(link, Tag):
        return None

    href = link.get("href")
    if not href:
        return None

    url = canonical_url(str(href), base_url)
    course_id = str(card.get("data-course-id") or _course_id_from_url(url) or "")
    title = _course_title_from_card(card, link)

    if not course_id:
        course_id = _course_id_from_url(url) or url
    if not title:
        title = f"Course {course_id}"

    return Course(course_id=course_id, title=title, url=url)


def _course_from_link(link: Tag, *, base_url: str) -> Course | None:
    href = link.get("href")
    if not href:
        return None

    url = canonical_url(str(href), base_url)
    course_id = _course_id_from_url(url)
    if not course_id:
        return None

    title = first_non_empty(
        (
            _text_from_selector(link, ".coursename"),
            clean_text(link.get_text(" ", strip=True)),
            link.get("title") if isinstance(link.get("title"), str) else None,
        ),
        fallback=f"Course {course_id}",
    )

    return Course(course_id=course_id, title=title, url=url)


def _course_title_from_card(card: Tag, link: Tag) -> str:
    selectors = (
        "a.coursename",
        ".coursename",
        ".course-card-title",
        ".multiline",
        "h3",
        "h4",
        "span.sr-only",
    )
    candidates: list[str] = []
    for selector in selectors:
        text = _text_from_selector(card, selector)
        if text:
            candidates.append(text)

    candidates.append(clean_text(link.get_text(" ", strip=True)))
    candidates.append(str(link.get("title") or ""))

    for candidate in candidates:
        cleaned = _remove_generic_course_words(candidate)
        if cleaned:
            return cleaned
    return ""


def _text_from_selector(node: Tag, selector: str) -> str:
    found = node.select_one(selector)
    if not isinstance(found, Tag):
        return ""
    return clean_text(found.get_text(" ", strip=True))


def _remove_generic_course_words(value: str) -> str:
    cleaned = clean_text(value)
    cleaned = re.sub(r"^(course name|kursname)\s*", "", cleaned, flags=re.IGNORECASE).strip()
    cleaned = re.sub(r"\b(course image|kursbild)\b", "", cleaned, flags=re.IGNORECASE).strip()
    return clean_text(cleaned)


def _strip_html(value: str) -> str:
    if not value:
        return ""
    return clean_text(BeautifulSoup(unescape(value), "lxml").get_text(" ", strip=True))


def _myoverview_settings(html: str) -> dict[str, str | int]:
    soup = BeautifulSoup(html, "lxml")
    node = soup.select_one('[data-region="courses-view"]')

    settings: dict[str, str | int] = {
        "grouping": "all",
        "sort": "shortname",
        "customfieldname": "",
        "customfieldvalue": "",
        "limit": 12,
    }
    if not isinstance(node, Tag):
        return settings

    settings["grouping"] = str(node.get("data-grouping") or settings["grouping"])
    settings["sort"] = str(node.get("data-sort") or settings["sort"])
    settings["customfieldname"] = str(node.get("data-customfieldname") or "")
    settings["customfieldvalue"] = str(node.get("data-customfieldvalue") or "")

    try:
        settings["limit"] = int(str(node.get("data-paging") or settings["limit"]))
    except ValueError:
        settings["limit"] = 12
    return settings


def _course_id_from_url(url: str) -> str | None:
    query = parse_qs(urlparse(normalize_url(url)).query)
    values: Iterable[str] = query.get("id", [])
    for value in values:
        if value:
            return value
    return None
