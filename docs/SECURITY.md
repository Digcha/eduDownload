# Security

## Grundsatz

eduDownload darf nur Inhalte herunterladen, auf die der eingeloggte User normalen Zugriff hat.

## Erlaubt

- Login mit eigenem Account
- sichtbare Kurse auslesen
- sichtbare Materialien herunterladen
- eigene Session verwenden

## Nicht erlaubt

- fremde Accounts
- Passwortspeicherung im Klartext
- Captcha-Umgehung
- Rechte-Umgehung
- Erraten von Kurs-IDs
- Zugriff auf nicht sichtbare Inhalte
- Logs mit Cookies oder Tokens

## Sensible Daten

Folgende Daten dürfen nicht in Logs oder Git landen:

```text
password
cookie
MoodleSession
sesskey
logintoken
authorization
userId
private HTML dumps
```

## `.gitignore` Empfehlung

```gitignore
.venv/
__pycache__/
Eduvidual_Downloads/
logs/
*.html
*.har
.env
.env.*
```

## Warum gespeicherte HTML-Dateien gefährlich sein können

Gespeicherte Eduvidual-Seiten können enthalten:

- `sesskey`
- `userId`
- Logout-Link
- Namen
- Kursdaten
- private Links

Deshalb niemals ungeprüft committen.

## Passwort-Eingabe

Passwörter müssen mit `getpass` abgefragt werden.

## Logging-Regeln

Logs dürfen enthalten:

- Kursname
- Resource-Titel
- Status
- Fehlermeldung ohne Token
- Zielpfad

Logs dürfen nicht enthalten:

- Passwort
- Cookie
- komplette Request-Headers
- komplette HTML-Seiten
- Session-Daten
