# Installation

## Voraussetzungen

- Python 3.11 oder neuer
- Internetverbindung
- eigener Eduvidual-Account
- Terminal oder VS Code

## Projekt klonen

```bash
git clone <repo-url>
cd eduDownload
```

## Virtuelle Umgebung erstellen

### macOS/Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Windows PowerShell

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### Windows CMD

```cmd
python -m venv .venv
.venv\Scripts\activate.bat
```

## Abhängigkeiten installieren

```bash
pip install -r requirements.txt
```

## Starten

```bash
python -m eduDownload
```

## Häufige Installationsprobleme

### Python nicht gefunden

Prüfen:

```bash
python --version
python3 --version
```

### `lxml` Fehler

Aktualisieren:

```bash
pip install --upgrade pip setuptools wheel
pip install lxml
```

### Virtuelle Umgebung ist nicht aktiv

Man erkennt eine aktive venv meistens an:

```text
(.venv)
```

vor dem Terminal-Prompt.
