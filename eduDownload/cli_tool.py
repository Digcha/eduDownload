"""Command line interface and workflow orchestration."""

from __future__ import annotations

import argparse
import asyncio
import getpass
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from . import __version__
from .Course import Course, load_courses
from .Downloader import DownloadResult, Downloader
from .Resource import ResourceResolver
from .Session import EduSession
from .exceptions import (
    CourseNotFoundError,
    EduDownloadError,
    LoginFailedError,
    TokenNotFoundError,
    UserAbortError,
)
from .utils import redact_sensitive

LOG_FILE = Path("logs") / "edudownload.log"
LOGGER = logging.getLogger("eduDownload")
CONSOLE = Console()


@dataclass
class RunSummary:
    """Aggregated counters for one CLI run."""

    courses_processed: int = 0
    resources_found: int = 0
    downloaded: int = 0
    failures: int = 0


def setup_logging() -> Path:
    """Configure file logging without exposing sensitive runtime data."""

    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    root_logger = logging.getLogger("eduDownload")
    root_logger.setLevel(logging.DEBUG)
    root_logger.propagate = False

    for handler in list(root_logger.handlers):
        root_logger.removeHandler(handler)

    handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    handler.setLevel(logging.DEBUG)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root_logger.addHandler(handler)

    logging.getLogger("httpx").setLevel(logging.WARNING)
    return LOG_FILE


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m eduDownload",
        description="Eduvidual-Kursmaterialien herunterladen.",
    )
    parser.add_argument(
        "-a",
        "--all",
        action="store_true",
        help="alle sichtbaren Kurse ohne Kursauswahl herunterladen",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Login, Kursanalyse und Link-Auflösung testen, aber keine Dateien herunterladen",
    )
    return parser.parse_args(argv)


async def run_cli(argv: Sequence[str] | None = None) -> int:
    """Run the complete eduDownload workflow."""

    args = parse_args(argv)
    log_file = setup_logging()
    LOGGER.info("eduDownload %s started", __version__)

    CONSOLE.print(Panel.fit(f"eduDownload {__version__}", subtitle="Eduvidual course downloader"))
    if args.all:
        CONSOLE.print("[cyan]Alle-Kurse-Modus aktiv.[/cyan]")
    if args.dry_run:
        CONSOLE.print("[cyan]Dry-Run aktiv: Es werden keine Dateien heruntergeladen.[/cyan]")

    username = Prompt.ask("Username oder E-Mail").strip()
    password = getpass.getpass("Passwort: ")

    summary = RunSummary()

    try:
        async with EduSession() as session:
            CONSOLE.print("Login wird ausgeführt...")
            await session.login(username, password)
            password = ""
            CONSOLE.print("[green]Login erfolgreich.[/green]")

            courses = await load_courses(session)
            selected_courses = courses if args.all else [prompt_for_course(courses)]
            await process_courses(session, selected_courses, summary, dry_run=args.dry_run)

            print_summary(summary, log_file)
            return 0 if summary.failures == 0 else 1

    except UserAbortError:
        LOGGER.info("Interrupted by user")
        CONSOLE.print("\n[yellow]Abgebrochen.[/yellow]")
        summary.failures += 1
        print_summary(summary, log_file)
        return 130
    except (LoginFailedError, TokenNotFoundError, CourseNotFoundError) as exc:
        summary.failures += 1
        message = redact_sensitive(str(exc))
        LOGGER.error(message)
        CONSOLE.print(f"[red]{message}[/red]")
        print_summary(summary, log_file)
        return 1
    except EduDownloadError as exc:
        summary.failures += 1
        message = redact_sensitive(str(exc))
        LOGGER.error(message)
        CONSOLE.print(f"[red]{message}[/red]")
        print_summary(summary, log_file)
        return 1
    except asyncio.CancelledError:
        LOGGER.info("Interrupted by user")
        CONSOLE.print("\n[yellow]Abgebrochen.[/yellow]")
        summary.failures += 1
        print_summary(summary, log_file)
        return 130
    except KeyboardInterrupt:
        LOGGER.info("Interrupted by user")
        CONSOLE.print("\n[yellow]Abgebrochen.[/yellow]")
        summary.failures += 1
        print_summary(summary, log_file)
        return 130
    except Exception as exc:  # noqa: BLE001 - final CLI guard.
        summary.failures += 1
        message = redact_sensitive(str(exc))
        LOGGER.exception("Unexpected error: %s", message)
        CONSOLE.print(f"[red]Unerwarteter Fehler: {message}[/red]")
        print_summary(summary, log_file)
        return 1


async def process_courses(
    session: EduSession,
    courses: list[Course],
    summary: RunSummary,
    *,
    dry_run: bool = False,
) -> None:
    """Analyze, resolve, and optionally download one or more courses."""

    downloader = Downloader(session)
    total_courses = len(courses)

    for index, course in enumerate(courses, start=1):
        CONSOLE.print(f"[bold]Kurs {index}/{total_courses}:[/bold] {course.title}")
        summary.courses_processed += 1

        try:
            resolver = ResourceResolver(session)
            CONSOLE.print("Kurs wird analysiert...")
            resources = await resolver.analyze_course(course)
            summary.resources_found += len(resources)

            if not resources:
                CONSOLE.print("[yellow]Keine Ressourcen in diesem Kurs gefunden.[/yellow]")
                continue

            CONSOLE.print(f"{len(resources)} Resource-Kandidaten gefunden. Links werden aufgelöst...")
            resolved = await resolver.resolve_all(resources)
            summary.failures += len(resolver.errors)

            if not resolved:
                CONSOLE.print("[yellow]Keine herunterladbaren Dateien gefunden.[/yellow]")
                continue

            if dry_run:
                CONSOLE.print(f"[cyan]Dry-Run:[/cyan] {len(resolved)} Dateien würden heruntergeladen.")
                continue

            CONSOLE.print(f"{len(resolved)} herunterladbare Datei-Links gefunden. Download startet...")
            results = await downloader.download_all(course, resolved)
            summary.downloaded += sum(1 for result in results if result.success)
            summary.failures += sum(1 for result in results if not result.success)
            print_download_failures(results)
        except Exception as exc:  # noqa: BLE001 - keep all-courses mode moving.
            summary.failures += 1
            message = redact_sensitive(str(exc))
            LOGGER.exception("Course failed: %s | %s", course.title, message)
            CONSOLE.print(f"[red]Kurs fehlgeschlagen: {course.title}: {message}[/red]")


def prompt_for_course(courses: list[Course]) -> Course:
    """Show a numbered course list and return the selected course."""

    table = Table(title="Gefundene Kurse")
    table.add_column("#", justify="right", style="cyan", no_wrap=True)
    table.add_column("Kurs")

    for index, course in enumerate(courses, start=1):
        table.add_row(str(index), course.title)
    CONSOLE.print(table)

    while True:
        try:
            raw_value = Prompt.ask("Kursnummer auswählen").strip()
        except (KeyboardInterrupt, EOFError) as exc:
            raise UserAbortError("Abgebrochen.") from exc

        if raw_value.lower() in {"q", "quit", "exit", "abbrechen"}:
            raise UserAbortError("Abgebrochen.")

        try:
            index = int(raw_value)
        except ValueError:
            CONSOLE.print("[yellow]Bitte eine gültige Nummer eingeben.[/yellow]")
            continue

        if 1 <= index <= len(courses):
            return courses[index - 1]

        CONSOLE.print(f"[yellow]Bitte eine Nummer zwischen 1 und {len(courses)} eingeben.[/yellow]")


def print_download_failures(results: list[DownloadResult]) -> None:
    failed = [result for result in results if not result.success]
    if not failed:
        return

    CONSOLE.print("[yellow]Einige Downloads sind fehlgeschlagen. Details stehen im Log.[/yellow]")
    for result in failed[:5]:
        CONSOLE.print(f"- {result.resource.title}: {result.error}")


def print_summary(summary: RunSummary, log_file: Path) -> None:
    """Print the final run summary required by the docs."""

    table = Table(title="Zusammenfassung")
    table.add_column("Wert")
    table.add_column("Anzahl / Pfad", justify="right")
    table.add_row("Kurse verarbeitet", str(summary.courses_processed))
    table.add_row("Ressourcen gefunden", str(summary.resources_found))
    table.add_row("Dateien heruntergeladen", str(summary.downloaded))
    table.add_row("Fehler", str(summary.failures))
    table.add_row("Log-Datei", str(log_file))
    CONSOLE.print(table)


def main() -> None:
    try:
        raise SystemExit(asyncio.run(run_cli()))
    except KeyboardInterrupt:
        raise SystemExit(130) from None
