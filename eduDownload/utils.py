"""Shared helpers for URLs, filenames, content headers, and logging safety."""

from __future__ import annotations

import mimetypes
import re
from email.message import Message
from pathlib import Path
from typing import Iterable
from urllib.parse import parse_qsl, quote, unquote, urlencode, urljoin, urlparse, urlunparse

BASE_URL = "https://www.eduvidual.at"

COMMON_FILE_EXTENSIONS = {
    ".pdf",
    ".doc",
    ".docx",
    ".ppt",
    ".pptx",
    ".xls",
    ".xlsx",
    ".zip",
    ".png",
    ".jpg",
    ".jpeg",
    ".txt",
    ".csv",
    ".vhd",
    ".vhdl",
    ".c",
    ".cpp",
    ".h",
    ".py",
    ".html",
    ".htm",
    ".odt",
    ".ods",
    ".odp",
    ".rtf",
    ".mp3",
    ".mp4",
    ".webm",
    ".mov",
    ".svg",
    ".json",
    ".xml",
}

SENSITIVE_QUERY_KEYS = {
    "password",
    "passwd",
    "pwd",
    "cookie",
    "cookies",
    "authorization",
    "auth",
    "token",
    "logintoken",
    "sesskey",
    "moodlesession",
    "session",
    "userid",
    "userId",
}

WINDOWS_RESERVED_NAMES = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{number}" for number in range(1, 10)),
    *(f"LPT{number}" for number in range(1, 10)),
}

INVALID_FILENAME_CHARS = '<>:"|?*'
CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]")
WHITESPACE_RE = re.compile(r"\s+")


def normalize_url(url: str, base_url: str = BASE_URL) -> str:
    """Return an absolute URL and keep Moodle query strings intact."""

    return urljoin(base_url, url.strip())


def canonical_url(url: str, base_url: str = BASE_URL) -> str:
    """Normalize a URL for deduplication without fragments."""

    parsed = urlparse(normalize_url(url, base_url))
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, parsed.query, ""))


def url_without_sensitive_query(url: str) -> str:
    """Return a URL with sensitive query values redacted."""

    parsed = urlparse(url)
    if not parsed.query:
        return url

    safe_items: list[tuple[str, str]] = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        if key.lower() in {item.lower() for item in SENSITIVE_QUERY_KEYS}:
            safe_items.append((key, "<redacted>"))
        else:
            safe_items.append((key, value))
    return urlunparse(parsed._replace(query=urlencode(safe_items)))


def redact_sensitive(text: str) -> str:
    """Remove obvious credentials, tokens, and Moodle session data from log text."""

    redacted = text
    for key in SENSITIVE_QUERY_KEYS:
        redacted = re.sub(
            rf"({re.escape(key)}\s*[=:]\s*)[^&\s'\"]+",
            rf"\1<redacted>",
            redacted,
            flags=re.IGNORECASE,
        )
    redacted = re.sub(
        r"(MoodleSession=)[^;\s]+",
        r"\1<redacted>",
        redacted,
        flags=re.IGNORECASE,
    )
    return redacted


def clean_text(value: str | None) -> str:
    """Collapse whitespace and strip empty text safely."""

    if not value:
        return ""
    return WHITESPACE_RE.sub(" ", value).strip()


def sanitize_path_part(value: str | None, fallback: str = "untitled", max_length: int = 120) -> str:
    """Make a string safe as a cross-platform path segment."""

    name = clean_text(value) or fallback
    name = CONTROL_CHARS_RE.sub("", name)
    name = name.replace("/", "_").replace("\\", "_")
    for char in INVALID_FILENAME_CHARS:
        name = name.replace(char, "")
    name = WHITESPACE_RE.sub("_", name)
    name = re.sub(r"_+", "_", name)
    name = name.strip(" ._")

    if not name:
        name = fallback
    if name.upper() in WINDOWS_RESERVED_NAMES:
        name = f"{name}_"
    if len(name) > max_length:
        name = name[:max_length].rstrip(" ._")
    return name or fallback


def sanitize_filename(value: str | None, fallback: str = "download") -> str:
    """Sanitize a filename while preserving its extension when present."""

    raw_name = clean_text(value) or fallback
    raw_name = raw_name.replace("/", "_").replace("\\", "_")
    path = Path(raw_name)
    suffix = path.suffix
    stem = path.stem if suffix else raw_name

    safe_stem = sanitize_path_part(stem, fallback=fallback)
    safe_suffix = sanitize_path_part(suffix, fallback="") if suffix else ""
    if safe_suffix and not safe_suffix.startswith("."):
        safe_suffix = f".{safe_suffix.lstrip('.')}"

    filename = f"{safe_stem}{safe_suffix}"
    return filename[:180].rstrip(" ._") or fallback


def unique_path(path: Path) -> Path:
    """Return a non-existing path by appending _1, _2, ... when needed."""

    if not path.exists():
        return path

    stem = path.stem
    suffix = path.suffix
    parent = path.parent
    counter = 1

    while True:
        candidate = parent / f"{stem}_{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def filename_from_content_disposition(header_value: str | None) -> str | None:
    """Extract a filename from a Content-Disposition header."""

    if not header_value:
        return None

    message = Message()
    message["content-disposition"] = header_value

    filename = message.get_param("filename*", header="content-disposition")
    if isinstance(filename, tuple):
        charset, _language, encoded = filename
        try:
            return unquote(encoded, encoding=charset or "utf-8")
        except LookupError:
            return unquote(encoded)

    if isinstance(filename, str):
        return unquote(filename)

    fallback = message.get_filename()
    return unquote(fallback) if fallback else None


def filename_from_url(url: str) -> str | None:
    """Extract a filename from a URL path."""

    parsed = urlparse(url)
    path = unquote(parsed.path)
    if not path or path.endswith("/"):
        return None

    filename = Path(path).name
    return filename or None


def extension_from_url(url: str) -> str | None:
    """Return a known file extension from a URL path."""

    filename = filename_from_url(url)
    if not filename:
        return None

    suffix = Path(filename).suffix.lower()
    return suffix if suffix in COMMON_FILE_EXTENSIONS else None


def extension_from_content_type(content_type: str | None) -> str | None:
    """Guess a useful file extension from a Content-Type header."""

    if not content_type:
        return None

    mime_type = content_type.split(";", 1)[0].strip().lower()
    if not mime_type or mime_type in {"application/octet-stream", "binary/octet-stream"}:
        return None

    guessed = mimetypes.guess_extension(mime_type)
    if guessed == ".jpe":
        return ".jpg"
    return guessed


def is_html_content_type(content_type: str | None) -> bool:
    """Return True if a response content type is HTML-like."""

    if not content_type:
        return False
    mime_type = content_type.split(";", 1)[0].strip().lower()
    return mime_type in {"text/html", "application/xhtml+xml"}


def looks_like_direct_file_url(url: str) -> bool:
    """Return True for Moodle pluginfile links or URLs ending in common file types."""

    parsed = urlparse(url)
    lower_path = parsed.path.lower()
    if "/pluginfile.php/" in lower_path:
        return True
    return any(lower_path.endswith(extension) for extension in COMMON_FILE_EXTENSIONS)


def ensure_filename_extension(filename: str, *, url: str, content_type: str | None) -> str:
    """Add an extension when a filename lacks one and one can be inferred."""

    if Path(filename).suffix:
        return filename

    extension = extension_from_url(url) or extension_from_content_type(content_type)
    if extension:
        return f"{filename}{extension}"
    return filename


def first_non_empty(values: Iterable[str | None], fallback: str = "") -> str:
    """Return the first non-empty cleaned string."""

    for value in values:
        cleaned = clean_text(value)
        if cleaned:
            return cleaned
    return fallback


def quote_url_path(url: str) -> str:
    """Quote unsafe path characters while preserving query parameters."""

    parsed = urlparse(url)
    safe_path = quote(unquote(parsed.path), safe="/%")
    return urlunparse(parsed._replace(path=safe_path))
