# SRD: eduDownload

## Systemübersicht

eduDownload ist ein asynchrones Python-CLI-Tool zum Login in Eduvidual, Kursauslesen und Download von Kursmaterialien.

## Projektstruktur

```text
eduDownload/
├── eduDownload/
│   ├── __init__.py
│   ├── __main__.py
│   ├── Session.py
│   ├── Course.py
│   ├── Resource.py
│   ├── Downloader.py
│   ├── cli_tool.py
│   ├── exceptions.py
│   └── utils.py
├── docs/
│   ├── ADR.md
│   ├── PRD.md
│   ├── SRD.md
│   ├── ARCHITECTURE.md
│   ├── INSTALLATION.md
│   ├── USAGE.md
│   ├── SECURITY.md
│   ├── TESTING.md
│   ├── TROUBLESHOOTING.md
│   ├── ROADMAP.md
│   └── CODEX_PROMPT.md
├── README.md
├── requirements.txt
└── setup.py
```

## Module

### `Session.py`

Zuständig für HTTP-Session, Login, `logintoken`, Login-Erfolg, GET/POST Wrapper.

### `Course.py`

Zuständig für `Course` Dataclass, Kursliste aus Dashboard, Course-Cards parsen und Kursauswahl vorbereiten.

### `Resource.py`

Zuständig für `CourseSection`, `Resource`, Aktivitäten extrahieren, `/mod/resource/` zu `/pluginfile.php/` auflösen und Folder/Page/Assign analysieren.

### `Downloader.py`

Zuständig für Downloads, Dateinamen, Zielordner, Duplikate, Fortschritt und DownloadResult.

### `cli_tool.py`

Zuständig für Terminal-Menü, User Input und Ablaufsteuerung.

### `utils.py`

Zuständig für URL-Normalisierung, Dateiname säubern, Extension erkennen und Content-Disposition auswerten.

### `exceptions.py`

Custom Exceptions:

```python
class EduDownloadError(Exception): ...
class LoginFailedError(EduDownloadError): ...
class TokenNotFoundError(EduDownloadError): ...
class CourseNotFoundError(EduDownloadError): ...
class ResourceResolveError(EduDownloadError): ...
class DownloadFailedError(EduDownloadError): ...
```

## Funktionale Anforderungen

- Login-Seite laden
- `logintoken` extrahieren
- Login-Daten posten
- Login-Erfolg prüfen
- Dashboard laden
- Kurse extrahieren
- Kursauswahl anzeigen
- Kursseite laden
- Sections und Aktivitäten extrahieren
- echte Dateilinks auflösen
- Dateien herunterladen
- Logs schreiben

## Nicht-funktionale Anforderungen

- keine Speicherung von Passwörtern
- keine sensiblen Daten in Logs
- robuste Fehlerbehandlung
- kompatibel mit Windows, macOS und Linux
- leicht wartbare Parser
- modulare Architektur
