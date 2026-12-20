# Changelog

Alle nennenswerten Änderungen an diesem Projekt werden in dieser Datei dokumentiert.
Das Format orientiert sich an [Keep a Changelog](https://keepachangelog.com/de/).

## [1.0.3] - 2026-12-20

### Hinzugefügt
- `--stop`: beendet einen laufenden Daemon zuverlässig, egal wie er gestartet wurde (erst SIGTERM, nach 5 Sekunden SIGKILL)
- PID-Datei (`~/.local/state/pdf2md_watch.pid`) mit automatischem Aufräumen beim Beenden
- Doppelstart-Schutz: läuft bereits ein Daemon, wird ein zweiter Start mit klarer Meldung abgewiesen
- Sauberes Beenden auch per `kill` (SIGTERM-Behandlung)

## [1.0.2] - 2026-12-20

### Behoben
- Die interaktive Ordnerabfrage erscheint jetzt nur noch, wenn das Skript **ohne** Ordner-Argument gestartet wird. Mit Argument (z.B. `pdf2md_watch.py ~/Sport`) startet der Daemon direkt ohne Rückfragen.

## [1.0.1] - 2026-12-16

### Hinzugefügt
- Interaktive Ordnerauswahl: startet man das Skript ohne Argumente in einem Terminal, werden Watch-Ordner und MD-Zielordner live abgefragt (Enter übernimmt jeweils den Standardwert)
- Neue Option `--no-prompt` unterdrückt die Abfrage (z.B. für den Service-Betrieb)

## [1.0.0] - 2026-12-15

### Hinzugefügt
- Watch-Folder-Daemon (`pdf2md_watch.py`): überwacht einen Ordner und konvertiert neue PDF-Dateien automatisch in Markdown
- Konvertierung via `pdftotext -layout` (Poppler) mit UTF-8-Kodierung
- Copy-Schutz: PDFs werden erst verarbeitet, wenn die Dateigröße stabil ist
- Bestehende `.md`-Dateien werden mit `---`-Trenner ergänzt; `--overwrite` überschreibt stattdessen
- Optionen: `--md-folder`, `--interval`, `--once`, `--no-existing`, `--overwrite`, `--version`
- `install.sh`: Installation als systemd-User-Service inkl. `poppler-utils`-Setup
- systemd-Service-Unit mit automatischem Neustart bei Fehlern
- Logdatei unter `~/.local/state/pdf2md_watch.log`
