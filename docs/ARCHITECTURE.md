# Architektur

## Überblick

eduDownload besteht aus klar getrennten Modulen:

```text
CLI → Session → Course → Resource → Downloader
```

## Datenfluss

```text
User startet CLI
        ↓
Login-Daten werden abgefragt
        ↓
Session.py meldet sich bei Eduvidual an
        ↓
Course.py liest Kurse aus /my/
        ↓
User wählt Kurs
        ↓
Resource.py analysiert Kursseite und Sections
        ↓
Resource.py löst echte Dateilinks auf
        ↓
Downloader.py lädt Dateien herunter
        ↓
CLI zeigt Zusammenfassung
```

## Komponenten

### CLI-Schicht

Datei: `cli_tool.py`

Aufgaben:

- User Input
- Kursauswahl
- Fortschritt anzeigen
- Zusammenfassung ausgeben

### Session-Schicht

Datei: `Session.py`

Aufgaben:

- `httpx.AsyncClient`
- Cookies
- Redirects
- Login
- GET/POST

### Kurs-Schicht

Datei: `Course.py`

Aufgaben:

- Dashboard analysieren
- Course-Cards erkennen
- Course-Objekte erzeugen

### Resource-Schicht

Datei: `Resource.py`

Aufgaben:

- Kursseite analysieren
- Abschnittslinks finden
- Aktivitäten finden
- Resource-Seiten öffnen
- echte Dateilinks finden

### Download-Schicht

Datei: `Downloader.py`

Aufgaben:

- Datei downloaden
- Fortschritt anzeigen
- Dateiname bestimmen
- Duplikate behandeln

## Warum Resource-Auflösung wichtig ist

Moodle verwendet oft Aktivitätsseiten:

```text
/mod/resource/view.php?id=123
```

Diese Seite ist nicht die Datei selbst. Sie kann weiterleiten oder einen Link zur echten Datei enthalten:

```text
/pluginfile.php/.../datei.pdf
```

Deshalb muss der Downloader zuerst die Resource-Seite analysieren.

## Erweiterbarkeit

Spätere Erweiterungen:

- Playwright-Login
- Alle-Kurse-Modus
- GUI
- Sync-Modus
- Dateityp-Filter
- Resume-Downloads
