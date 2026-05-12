# eduDownload

**eduDownload** ist ein Python-CLI-Tool, mit dem ein User seine eigenen Eduvidual-Kurse anzeigen, ein Fach auswählen und herunterladbare Kursmaterialien lokal speichern kann.

## Hauptfunktionen

- Login bei `eduvidual.at`
- Kursübersicht aus `/my/` auslesen
- Kurse/Fächer nummeriert anzeigen
- Kurs auswählen
- optional alle sichtbaren Kurse herunterladen
- Moodle-Aktivitäten erkennen
- echte Download-URLs auflösen
- Dateien herunterladen
- Aufgabenangaben, Textseiten und sichtbare Lehrertexte als `.txt` sichern
- Ordnerstruktur nach Kurs und Abschnitt erstellen
- Logs für erfolgreiche und fehlgeschlagene Downloads schreiben

## Unterstützte Moodle-Strukturen

- `/course/view.php?id=...`
- `/course/section.php?id=...`
- `/mod/resource/view.php?id=...`
- `/mod/page/view.php?id=...`
- `/mod/folder/view.php?id=...`
- `/mod/assign/view.php?id=...`
- `/pluginfile.php/...`

## Wichtiges Prinzip

`/mod/resource/view.php?id=...` ist meistens nicht die echte Datei.

Das Tool muss diese Resource-Seite zuerst öffnen und daraus den echten Dateilink finden, meist:

```text
/pluginfile.php/.../mod_resource/content/1/dateiname.pdf
```

## Installation

```bash
git clone <repo-url>
cd eduDownload
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Nutzung

```bash
python -m eduDownload
```

Alle sichtbaren Kurse ohne Kursauswahl herunterladen:

```bash
python -m eduDownload --all
```

Nur Login, Kursanalyse und Link-Auflösung testen, ohne Dateien herunterzuladen:

```bash
python -m eduDownload --all --dry-run
```

Danach:

1. Username oder E-Mail eingeben
2. Passwort verdeckt eingeben
3. Kurs auswählen
4. Downloads abwarten

## Ziel-Ordnerstruktur

```text
Eduvidual_Downloads/
└── Kursname/
    ├── Abschnitt_1/
    │   └── Datei.pdf
    └── Unknown_Section/
        └── Datei_1.pdf
```

## Sicherheit

- Passwort wird nur zur Laufzeit abgefragt.
- Passwort darf nicht gespeichert werden.
- Cookies, Tokens und `sesskey` dürfen nicht geloggt werden.
- gespeicherte Eduvidual-HTML-Dateien dürfen nicht ins Repository committed werden.

## Rechtlicher Hinweis

Dieses Tool ist nur für Materialien gedacht, auf die der eingeloggte User rechtmäßig Zugriff hat. Nutzer müssen Schulregeln, Urheberrecht und Plattformbedingungen respektieren.
