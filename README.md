# pdf2md-watch

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Linux%20%7C%20Ubuntu-orange.svg)](#voraussetzungen)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg?logo=python&logoColor=white)](#voraussetzungen)

Ein schlanker Watch-Folder-Daemon für Linux: **neue PDF-Dateien werden automatisch in gleichnamige Markdown-Dateien konvertiert**. PDF in den Ordner werfen, fertig.

## Features

- 🗂️ Überwacht einen Ordner im Hintergrund (systemd-Service)
- ⏳ Copy-Schutz: wird erst konvertiert, wenn die PDF vollständig kopiert ist
- 📝 Neue oder bestehende `.md`-Dateien: Inhalt wird mit `---`-Trenner ergänzt (oder mit `--overwrite` überschrieben)
- 🔁 Keine Doppelverarbeitung: einmal konvertierte PDFs bleiben liegen und werden ignoriert
- 🚀 Keine pip-Abhängigkeiten, nur Python-Standardbibliothek + `poppler-utils`

## Schnellstart

```bash
git clone https://github.com/YOUR-USERNAME/pdf2md-watch.git
cd pdf2md-watch
chmod +x install.sh
./install.sh
```

Das Installationsskript:

1. installiert falls nötig `poppler-utils` (`pdftotext`)
2. kopiert den Daemon nach `~/pdf2md-watch/`
3. legt den Watch-Ordner `~/PDF-MD-Watch/` und den Ausgabeordner `~/PDF-MD-Watch/md/` an
4. richtet einen systemd-User-Service ein, der beim Login automatisch startet

**Nutzung:** PDF in `~/PDF-MD-Watch/` kopieren. Nach wenigen Sekunden liegt der Text als `bericht.md` in `~/PDF-MD-Watch/md/`.

## Projektstruktur

```text
pdf2md-watch/
├── pdf2md_watch.py       # Daemon (eine Datei, keine Abhängigkeiten)
├── install.sh            # Installation als systemd-User-Service
├── systemd/
│   └── pdf2md.service    # systemd-Unit (User-Service)
├── CHANGELOG.md
├── LICENSE
└── README.md
```

## Service steuern

```bash
systemctl --user status pdf2md      # Status
systemctl --user stop pdf2md        # Stoppen
systemctl --user start pdf2md       # Starten
systemctl --user disable pdf2md    # Autostart deaktivieren
journalctl --user -u pdf2md -f      # Live-Log
```

Logdatei: `~/.local/state/pdf2md_watch.log`

## Manuelle Nutzung

```bash
python3 pdf2md_watch.py [ORDNER] [OPTIONEN]
```

| Option | Bedeutung | Standard |
|---|---|---|
| `ORDNER` | Zu überwachender Ordner | `~/PDF-MD-Watch` |
| `--md-folder F` | Zielordner für `.md`-Dateien | gleicher Ordner |
| `--interval N` | Prüfintervall in Sekunden | `5` |
| `--overwrite` | Bestehende `.md` überschreiben statt ergänzen | aus |
| `--no-existing` | Beim Start vorhandene PDFs ignorieren | aus |
| `--once` | Einmal konvertieren und beenden | aus |
| `--no-prompt` | Interaktive Ordnerabfrage unterdrücken | aus |
| `--stop` | Laufenden Daemon zuverlässig beenden | – |
| `--version` | Version anzeigen | – |

**Interaktive Auswahl:** Startet man das Skript in einem Terminal ohne Argumente, werden Watch-Ordner und MD-Zielordner live abgefragt (Enter übernimmt jeweils den Standard). Im systemd-Service-Betrieb entfällt die Abfrage automatisch, da dort kein Terminal verfügbar ist.

Beispiele:

```bash
# Bestehenden Ordner einmalig konvertieren
python3 pdf2md_watch.py ~/Dokumente/Rechnungen --once

# Eigenen Ordner dauerhaft überwachen, MDs separat ablegen
python3 pdf2md_watch.py ~/Eingang --md-folder ~/Notizen
```

## Anderen Ordner überwachen

Service-Datei anpassen:

```bash
nano ~/.config/systemd/user/pdf2md.service
# Pfad hinter ExecStart= ändern, dann:
systemctl --user daemon-reload && systemctl --user restart pdf2md
```

## Voraussetzungen

- Linux mit systemd (getestet auf Ubuntu, läuft auch auf 26.04 LTS)
- `poppler-utils` (`sudo apt install poppler-utils`)
- Python 3.10+

## Beiträge & Fehler

Issues und Pull Requests sind willkommen. Bitte Änderungen in `CHANGELOG.md` dokumentieren.

## Lizenz

[MIT](LICENSE) © Benny Teichmann
