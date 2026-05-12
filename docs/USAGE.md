# Nutzung

## Start

```bash
python -m eduDownload
```

Alle sichtbaren Kurse herunterladen:

```bash
python -m eduDownload --all
```

Alle sichtbaren Kurse analysieren und Download-Links prüfen, ohne Dateien herunterzuladen:

```bash
python -m eduDownload --all --dry-run
```

## Ablauf

1. Username oder E-Mail eingeben
2. Passwort verdeckt eingeben
3. Kurse werden geladen
4. Kursnummer auswählen oder mit `--all` alle sichtbaren Kurse verarbeiten
5. Tool analysiert Kurs
6. Dateien sowie Aufgabenangaben/Textseiten werden heruntergeladen
7. Zusammenfassung ansehen

## Beispiel

```text
Username or email: max.mustermann
Password:

Login successful.

Found courses:
[1] EL 25/26 5AHEL DIC1
[2] EL 25/26 5AHEL HWE1
[3] Helpdesk HTL Mödling

Select course: 1

Analyzing course...
Found 24 resources.
Downloading...
Downloaded: ATMega328.pdf
Downloaded: Schaltplan Multifunction Shield.png

Summary:
Courses processed: 1
Resources found: 24
Files downloaded: 18
Failed downloads: 1
Log file: logs/edudownload.log
```

## Download-Ordner

Standard:

```text
Eduvidual_Downloads/
```

Aufgabenstellungen und andere sichtbare Lehrertexte werden als Textdateien im passenden Abschnitt gespeichert, zum Beispiel:

```text
Eduvidual_Downloads/
└── Kursname/
    └── Abschnitt/
        ├── Aufgabe_Angaben.txt
        └── Angabe.pdf
```

Beispiel:

```text
Eduvidual_Downloads/
└── EL_25_26_5AHEL_DIC1/
    ├── Allgemeines/
    ├── Uebung_01_Git_GitHub_Markdown/
    └── Unknown_Section/
```

## Wenn ein Dateiname doppelt vorkommt

Dann wird automatisch nummeriert:

```text
Arbeitsblatt.pdf
Arbeitsblatt_1.pdf
Arbeitsblatt_2.pdf
```

## Was nicht funktioniert

- Login nur über Bildungsportal/SSO kann in Version 1 fehlschlagen.
- Manche dynamischen Inhalte können fehlen.
- Inhalte ohne Download-Link werden nicht heruntergeladen.
