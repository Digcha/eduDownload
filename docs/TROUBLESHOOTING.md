# Troubleshooting

## Login fehlgeschlagen

Mögliche Ursachen:

- falscher Username
- falsches Passwort
- Account nutzt nur Bildungsportal/SSO
- `logintoken` wurde nicht gefunden
- Eduvidual hat Login-Struktur geändert

Lösung:

- Login im Browser testen
- prüfen, ob normales Login funktioniert
- Debug-Log aktivieren
- später Playwright-Fallback verwenden

## Keine Kurse gefunden

Mögliche Ursachen:

- Login war nicht erfolgreich
- Dashboard-HTML hat andere Struktur
- Kurse werden dynamisch geladen
- Parser sucht falsche Selektoren

Lösung:

- `/my/` im Browser öffnen
- HTML einer Kurskarte prüfen
- Parser für `div.card.course-card` und `course/view.php?id=` prüfen

## Resource wird als HTML gespeichert

Problem:

Das Tool lädt `/mod/resource/view.php?id=...` direkt herunter.

Lösung:

Resource-Seite zuerst öffnen und echten `/pluginfile.php/...` Link suchen.

## Download 403

Mögliche Ursachen:

- Session nicht korrekt
- Cookie fehlt
- Datei ist nicht sichtbar
- Link ist abgelaufen

Lösung:

- Download über gleiche `httpx.AsyncClient` Session machen
- keine neue Session für Downloads erstellen
- Redirects aktivieren

## Dateiname ist falsch

Mögliche Ursachen:

- kein Content-Disposition Header
- URL endet nicht mit Dateiname
- Resource-Titel hat keine Extension

Lösung:

- Content-Type prüfen
- Extension aus URL ableiten
- Fallback: Resource-Titel + Extension

## SSO/Bildungsportal funktioniert nicht

Version 1 fokussiert normales Moodle-Login.

Mögliche Lösung für spätere Version:

- Playwright Browser öffnen
- User loggt sich manuell ein
- Cookies aus Browser übernehmen
- Downloads mit httpx fortsetzen
