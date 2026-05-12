# PRD: eduDownload

## Produktziel

eduDownload soll Nutzern ermöglichen, die eigenen Eduvidual-Kursmaterialien gesammelt und strukturiert herunterzuladen.

## Zielgruppe

- Schüler/innen
- HTL-Schüler/innen
- Studierende
- Personen mit vielen Eduvidual-Kursen

## Problem

Materialien liegen in vielen Kursen und Abschnitten verteilt. Manuelles Öffnen und Herunterladen ist zeitaufwendig und unübersichtlich.

## Lösung

Ein CLI-Tool automatisiert:

1. Login
2. Kursübersicht
3. Kursauswahl
4. Analyse der Kursstruktur
5. Erkennung von Materialien
6. Download in lokale Ordnerstruktur

## User Stories

### US-001: Login

Als User möchte ich mich mit meinem eigenen Eduvidual-Account anmelden, damit das Tool meine sichtbaren Kurse abrufen kann.

### US-002: Kurse anzeigen

Als User möchte ich alle meine Kurse nummeriert sehen, damit ich schnell ein Fach auswählen kann.

### US-003: Kurs herunterladen

Als User möchte ich einen Kurs auswählen und alle verfügbaren Dateien herunterladen.

### US-004: Struktur behalten

Als User möchte ich, dass Dateien nach Kurs und Abschnitt sortiert werden.

### US-005: Fehler verstehen

Als User möchte ich verständliche Fehlermeldungen sehen, wenn Login oder Download fehlschlägt.

## Kernfunktionen

- Login mit `username`, `password`, `logintoken`
- Dashboard `/my/` auslesen
- Course-Cards erkennen
- Kurslinks extrahieren
- Kursseite analysieren
- Sections erkennen
- Aktivitäten erkennen
- echte `/pluginfile.php/...` Links auflösen
- Downloads streamen
- Dateinamen säubern
- Duplikate vermeiden
- Logging

## Nicht-Ziele Version 1

- Noten auslesen
- Aufgaben abgeben
- Nachrichten lesen
- Kalender synchronisieren
- fremde Kurs-IDs erraten
- SSO vollständig automatisieren
- GUI
- Cloud-Sync

## Erfolgskriterien

Das Projekt ist erfolgreich, wenn:

- Login über normales Moodle-Formular funktioniert
- Kurse angezeigt werden
- ein Kurs ausgewählt werden kann
- Dateien heruntergeladen werden
- Resource-Seiten korrekt zu echten Dateien aufgelöst werden
- keine Passwörter gespeichert werden
- Fehler geloggt und verständlich angezeigt werden
