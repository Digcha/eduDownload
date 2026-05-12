"""Streaming file downloader for resolved Eduvidual resources."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import httpx
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)

from .Course import Course
from .Resource import ResolvedResource, SECTION_UNKNOWN
from .Session import EduSession
from .exceptions import DownloadFailedError
from .utils import (
    clean_text,
    ensure_filename_extension,
    filename_from_content_disposition,
    filename_from_url,
    redact_sensitive,
    sanitize_filename,
    sanitize_path_part,
    unique_path,
)

LOGGER = logging.getLogger("eduDownload.downloader")


@dataclass(frozen=True)
class DownloadResult:
    """Result of one attempted file download."""

    resource: ResolvedResource
    success: bool
    path: Path | None = None
    error: str | None = None
    bytes_downloaded: int = 0


class Downloader:
    """Download files through the existing authenticated Eduvidual session."""

    def __init__(self, session: EduSession, *, root_dir: Path | str = "Eduvidual_Downloads") -> None:
        self.session = session
        self.root_dir = Path(root_dir)

    async def download_all(
        self,
        course: Course,
        resources: list[ResolvedResource],
    ) -> list[DownloadResult]:
        """Download all resolved resources sequentially with a Rich progress bar."""

        if not resources:
            return []

        results: list[DownloadResult] = []
        progress = Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            DownloadColumn(),
            TransferSpeedColumn(),
            TimeRemainingColumn(),
            transient=False,
        )

        with progress:
            for resource in resources:
                task_id = progress.add_task(clean_text(resource.title) or "Download", total=None)
                try:
                    result = await self.download_one(course, resource, progress=progress, task_id=task_id)
                except Exception as exc:  # noqa: BLE001 - convert to structured result for summary.
                    message = redact_sensitive(str(exc))
                    LOGGER.error("Download failed: %s | %s", resource.title, message)
                    result = DownloadResult(resource=resource, success=False, error=message)
                finally:
                    progress.remove_task(task_id)

                results.append(result)

        return results

    async def download_one(
        self,
        course: Course,
        resource: ResolvedResource,
        *,
        progress: Progress | None = None,
        task_id: int | None = None,
    ) -> DownloadResult:
        """Stream a single resolved file into the target course/section folder."""

        if resource.text_content is not None:
            return self._write_text_resource(course, resource, progress=progress, task_id=task_id)

        try:
            async with self.session.client.stream("GET", resource.file_url) as response:
                if response.status_code >= 400:
                    raise DownloadFailedError(f"HTTP {response.status_code} while downloading file.")

                content_type = response.headers.get("content-type")
                total = int(response.headers.get("content-length", "0") or "0") or None
                if progress is not None and task_id is not None:
                    progress.update(task_id, total=total)

                target_path = self._target_path(course, resource, response)
                target_path.parent.mkdir(parents=True, exist_ok=True)
                target_path = unique_path(target_path)

                bytes_downloaded = 0
                with target_path.open("wb") as file_handle:
                    async for chunk in response.aiter_bytes():
                        if not chunk:
                            continue
                        file_handle.write(chunk)
                        bytes_downloaded += len(chunk)
                        if progress is not None and task_id is not None:
                            progress.update(task_id, advance=len(chunk))

                LOGGER.info(
                    "Downloaded '%s' to '%s'",
                    resource.title,
                    target_path,
                )
                return DownloadResult(
                    resource=resource,
                    success=True,
                    path=target_path,
                    bytes_downloaded=bytes_downloaded,
                )
        except httpx.HTTPError as exc:
            message = redact_sensitive(str(exc)) or exc.__class__.__name__
            raise DownloadFailedError(message) from exc

    def _write_text_resource(
        self,
        course: Course,
        resource: ResolvedResource,
        *,
        progress: Progress | None = None,
        task_id: int | None = None,
    ) -> DownloadResult:
        content = resource.text_content or ""
        encoded = content.encode("utf-8")
        if progress is not None and task_id is not None:
            progress.update(task_id, total=len(encoded))

        target_path = self._target_path_for_text(course, resource)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path = unique_path(target_path)
        target_path.write_text(content, encoding="utf-8")

        if progress is not None and task_id is not None:
            progress.update(task_id, advance=len(encoded))

        LOGGER.info("Saved text '%s' to '%s'", resource.title, target_path)
        return DownloadResult(
            resource=resource,
            success=True,
            path=target_path,
            bytes_downloaded=len(encoded),
        )

    def _target_path(
        self,
        course: Course,
        resource: ResolvedResource,
        response: httpx.Response,
    ) -> Path:
        course_dir = sanitize_path_part(course.title, fallback=f"Course_{course.course_id}")
        section_dir = sanitize_path_part(resource.section_name or SECTION_UNKNOWN, fallback=SECTION_UNKNOWN)
        filename = self._filename_for_resource(resource, response)
        return self.root_dir / course_dir / section_dir / filename

    def _target_path_for_text(self, course: Course, resource: ResolvedResource) -> Path:
        course_dir = sanitize_path_part(course.title, fallback=f"Course_{course.course_id}")
        section_dir = sanitize_path_part(resource.section_name or SECTION_UNKNOWN, fallback=SECTION_UNKNOWN)
        filename = sanitize_filename(resource.suggested_filename or f"{resource.title}.txt", fallback="Angaben.txt")
        if not filename.lower().endswith(".txt"):
            filename = f"{filename}.txt"
        return self.root_dir / course_dir / section_dir / filename

    @staticmethod
    def _filename_for_resource(resource: ResolvedResource, response: httpx.Response) -> str:
        content_type = response.headers.get("content-type")
        raw_filename = (
            filename_from_content_disposition(response.headers.get("content-disposition"))
            or resource.suggested_filename
            or filename_from_url(str(response.url))
            or resource.title
            or "download"
        )
        safe_filename = sanitize_filename(raw_filename, fallback="download")
        safe_filename = ensure_filename_extension(
            safe_filename,
            url=str(response.url) or resource.file_url,
            content_type=content_type,
        )
        return sanitize_filename(safe_filename, fallback="download")
