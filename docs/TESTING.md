# Testing

## Teststrategie

Tests sollen zuerst Parser und Hilfsfunktionen prüfen. Danach können Integrationstests mit echten Eduvidual-Seiten gemacht werden.

## Unit Tests

### `utils.py`

Testen:

- Dateinamen säubern
- URL normalisieren
- Content-Disposition auslesen
- Dateiendung erkennen
- Duplikatnamen erzeugen

Beispiele:

```text
"EL 25/26 5AHEL DIC1" → "EL_25_26_5AHEL_DIC1"
"Datei?.pdf" → "Datei.pdf"
```

### `Course.py`

Testen mit gespeichertem, anonymisiertem HTML:

- Course-Cards werden gefunden
- Course-ID wird extrahiert
- Course-URL wird extrahiert
- Kurstitel wird extrahiert

### `Resource.py`

Testen:

- `/mod/resource/view.php?id=...` Links finden
- `/pluginfile.php/...` Links finden
- Section-Namen erkennen
- doppelte Links entfernen

## Integration Tests

Nur mit eigenem Account.

Testfälle:

1. Login erfolgreich
2. Login falsch
3. Kurse laden
4. Kurs ohne Materialien
5. Kurs mit PDF
6. Kurs mit Folder
7. Kurs mit Page
8. Download mit Duplikat

## Manuelle Tests

```bash
python -m eduDownload
```

Prüfen:

- Login klappt
- Kurse werden angezeigt
- Kursauswahl funktioniert
- Dateien landen im richtigen Ordner
- Logs enthalten keine sensiblen Daten

## Testdaten

Keine echten privaten HTML-Dateien ins Repository committen.

Falls HTML-Testdaten nötig sind:

- anonymisieren
- `sesskey` entfernen
- `userId` entfernen
- Namen entfernen
- Tokens entfernen
