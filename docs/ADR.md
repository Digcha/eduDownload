# ADR-001: Eduvidual Downloader als Python-CLI mit Moodle-orientiertem Scraping

**Status:** Accepted  
**Projekt:** eduDownload  
**Datum:** 2026-05-11  
**Technologie:** Python 3.11+, `httpx.AsyncClient`, `BeautifulSoup`, optional `Playwright`

## Kontext

Eduvidual ist Moodle-basiert. Ziel ist ein Tool, das sich mit dem eigenen Account anmeldet, sichtbare Kurse ausliest und Kursmaterialien herunterlädt.

Die analysierten Eduvidual-Seiten zeigen:

- Login: `/login/index.php`
- Dashboard: `/my/`
- Kurse: `/course/view.php?id=...`
- Abschnitte: `/course/section.php?id=...`
- Aktivitäten: `/mod/resource/`, `/mod/page/`, `/mod/folder/`, `/mod/assign/`
- echte Dateien: `/pluginfile.php/...`

## Entscheidung

Version 1 wird als Python-CLI umgesetzt.

Der bevorzugte technische Ansatz:

```text
httpx.AsyncClient + BeautifulSoup + lxml
```

Für SSO/Bildungsportal wird ein späterer Playwright-Fallback vorgesehen.

## Begründung

- Moodle-Seiten liefern viele wichtige Links bereits serverseitig im HTML.
- `httpx.AsyncClient` passt zu einem modularen async Downloader.
- CLI ist schneller und stabiler als eine GUI für Version 1.
- Die Architektur bleibt erweiterbar für Playwright, GUI oder Sync-Modus.

## Konsequenzen

### Vorteile

- schnelle Umsetzung
- gute Wartbarkeit
- keine Browser-Automation nötig, falls normaler Login funktioniert
- einfache Tests
- klare Modulstruktur

### Nachteile

- SSO kann problematisch sein
- HTML-Änderungen können Parser brechen
- manche Ressourcen müssen über mehrere Schritte aufgelöst werden

## Sicherheitsentscheidung

Das Tool darf nicht:

- Passwörter speichern
- Tokens loggen
- Captchas umgehen
- nicht sichtbare Kurse erraten
- Rechte umgehen
- private HTML-Dateien ins Repository aufnehmen
