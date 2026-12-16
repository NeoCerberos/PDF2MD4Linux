#!/bin/bash
# Installation des pdf2md Watch-Daemons als systemd-User-Service.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "== 1/4 Pruefe pdftotext (poppler-utils) =="
if ! command -v pdftotext >/dev/null; then
    echo "pdftotext fehlt. Installiere poppler-utils ..."
    sudo apt update && sudo apt install -y poppler-utils
fi
echo "OK: $(pdftotext -v 2>&1 | head -n1)"

echo "== 2/4 Kopiere Skript nach ~/pdf2md-watch =="
mkdir -p "$HOME/pdf2md-watch"
cp "$SCRIPT_DIR/pdf2md_watch.py" "$HOME/pdf2md-watch/"
chmod +x "$HOME/pdf2md-watch/pdf2md_watch.py"

echo "== 3/4 Lege Watch-Ordner an =="
mkdir -p "$HOME/PDF-MD-Watch/md"

echo "== 4/4 Richte systemd-User-Service ein =="
mkdir -p "$HOME/.config/systemd/user"
cp "$SCRIPT_DIR/systemd/pdf2md.service" "$HOME/.config/systemd/user/"
systemctl --user daemon-reload
systemctl --user enable --now pdf2md.service

echo ""
echo "Fertig! Status:   systemctl --user status pdf2md"
echo "Logs:             journalctl --user -u pdf2md -f"
echo "Watch-Ordner:     $HOME/PDF-MD-Watch   (PDFs hier rein werfen)"
echo "MD-Ausgabe:       $HOME/PDF-MD-Watch/md"
