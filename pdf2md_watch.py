#!/usr/bin/env python3
"""
pdf2md-watch - Watch-Folder-Daemon: konvertiert neue PDF-Dateien
automatisch in gleichnamige Markdown-Dateien.

Abhaengigkeiten (Ubuntu):
    sudo apt install poppler-utils

Nutzung:
    ./pdf2md_watch.py [OPTIONEN] [ORDNER]

Optionen:
    ORDNER          Zu ueberwachender Ordner (Standard: ~/PDF-MD-Watch)
    --md-folder F   Zielordner fuer die .md-Dateien (Standard: gleicher Ordner)
    --interval N    Pruefintervall in Sekunden (Standard: 5)
    --once          Vorhandene PDFs einmalig konvertieren und beenden
    --no-existing   Vorhandene PDFs beim Start ignorieren
    --overwrite     Vorhandene .md-Dateien ueberschreiben statt ergaenzen
    --no-prompt     keine interaktive Ordnerabfrage (fuer Service-Betrieb)
    --log FILE      Logdatei (Standard: ~/.local/state/pdf2md_watch.log)

Verhalten:
    - Neue PDFs werden erst konvertiert, wenn der Kopiervorgang
      abgeschlossen ist (stabile Dateigroesse).
    - Existiert die .md-Datei schon, wird der Text mit einem
      '---'-Trenner angehaengt (ausser mit --overwrite).
    - Verarbeitete PDFs bleiben liegen und werden nicht erneut verarbeitet.
"""

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

__version__ = "1.0.1"

LOG_FILE = None


def log(msg: str) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    if LOG_FILE:
        try:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except OSError:
            pass


def find_pdftotext() -> str:
    for cand in ("pdftotext", "/usr/bin/pdftotext"):
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
        r = subprocess.run(["which", cand], capture_output=True)
        if r.returncode == 0:
            return cand
    sys.exit("FEHLER: pdftotext nicht gefunden. Installieren mit: sudo apt install poppler-utils")


PDFTOTEXT = find_pdftotext()


def is_stable(path: Path, checks: int = 2, wait: float = 1.0) -> bool:
    """True, wenn die Dateigroesse ueber mehrere Checks stabil bleibt."""
    try:
        size = path.stat().st_size
        mtime = path.stat().st_mtime
    except OSError:
        return False
    for _ in range(checks):
        time.sleep(wait)
        try:
            s = path.stat()
        except OSError:
            return False
        if s.st_size != size or s.st_mtime != mtime:
            return False
    return True


def convert(pdf: Path, md_folder: Path, overwrite: bool) -> None:
    """Extrahiert den Text einer PDF in die zugehoerige .md-Datei."""
    md = md_folder / (pdf.stem + ".md")
    try:
        result = subprocess.run(
            [PDFTOTEXT, "-layout", "-enc", "UTF-8", str(pdf), "-"],
            capture_output=True,
            timeout=120,
        )
    except subprocess.TimeoutExpired:
        log(f"  Zeitueberschreitung bei {pdf.name}, uebersprungen")
        return
    if result.returncode != 0:
        err = result.stderr.decode("utf-8", "replace").strip()
        log(f"  Fehler bei {pdf.name}: {err}")
        return
    text = result.stdout.decode("utf-8", "replace").strip()
    if not text:
        log(f"  Warnung: kein Text in {pdf.name}")

    md_folder.mkdir(parents=True, exist_ok=True)
    if md.exists() and not overwrite:
        with open(md, "a", encoding="utf-8") as f:
            f.write("\n\n---\n\n" + text + "\n")
        log(f"  Ergaenzt: {md}")
    else:
        with open(md, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        log(f"  Erstellt: {md}")


def convert_all(watch: Path, md_folder: Path, overwrite: bool) -> None:
    """Konvertiert alle PDFs im Ordner (Einmalmodus)."""
    pdfs = sorted(
        p for p in watch.iterdir()
        if p.is_file() and p.suffix.lower() == ".pdf"
    )
    for pdf in pdfs:
        convert(pdf, md_folder, overwrite)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="pdf2md-watch",
        description="Ueberwacht einen Ordner und konvertiert neue PDFs zu Markdown.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    default_folder = Path.home() / "PDF-MD-Watch"
    parser.add_argument("folder", nargs="?", default=str(default_folder), help="Zu ueberwachender Ordner")
    parser.add_argument("--md-folder", default=None, help="Zielordner fuer .md-Dateien")
    parser.add_argument("--interval", type=float, default=5.0, help="Pruefintervall in Sekunden")
    parser.add_argument("--overwrite", action="store_true", help="Vorhandene .md ueberschreiben")
    parser.add_argument("--no-existing", action="store_true", help="Vorhandene PDFs ignorieren")
    parser.add_argument("--once", action="store_true", help="Einmal konvertieren, dann beenden")
    parser.add_argument(
        "--no-prompt",
        action="store_true",
        help="Keine interaktive Abfrage des Ordners (z.B. fuer Service-Betrieb)",
    )
    args = parser.parse_args()

    global LOG_FILE
    LOG_FILE = Path.home() / ".local" / "state" / "pdf2md_watch.log"
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

    watch = Path(args.folder).expanduser().resolve()

    # Interaktive Ordnerauswahl, wenn ohne Argumente gestartet
    # und stdin ein Terminal ist (im Service-Betrieb entfaellt das).
    if not args.no_prompt and sys.stdin is not None and sys.stdin.isatty():
        default_folder = Path.home() / "PDF-MD-Watch"
        if args.folder == str(default_folder):
            entered = input(f"Zu ueberwachender Ordner [{default_folder}]: ").strip()
            if entered:
                watch = Path(entered).expanduser().resolve()
        if args.md_folder is None:
            entered = input(
                f"MD-Zielordner [{watch}] (Enter = gleicher Ordner): "
            ).strip()
            if entered:
                args.md_folder = entered

    md_folder = Path(args.md_folder).expanduser().resolve() if args.md_folder else watch
    watch.mkdir(parents=True, exist_ok=True)

    log(f"pdf2md-watch {__version__}")
    log(f"Ueberwache: {watch}")
    log(f"MD-Zielordner: {md_folder}")
    log(f"Intervall: {args.interval}s | Overwrite: {args.overwrite} | Existing: {not args.no_existing}")

    if args.once:
        convert_all(watch, md_folder, args.overwrite)
        return

    processed: set[str] = set()
    stable: dict[str, int] = {}

    if args.no_existing:
        processed = {p.name for p in watch.glob("*.pdf")}
        log(f"{len(processed)} vorhandene PDFs ignoriert")

    while True:
        pdfs = sorted(
            p for p in watch.iterdir()
            if p.is_file() and p.suffix.lower() == ".pdf" and p.name not in processed
        )
        for pdf in pdfs:
            if pdf.name in stable:
                if is_stable(pdf, checks=1, wait=1.0):
                    convert(pdf, md_folder, args.overwrite)
                    processed.add(pdf.name)
                    stable.pop(pdf.name, None)
            else:
                stable[pdf.name] = 0  # beim ersten Sichtkontakt nur merken

        time.sleep(max(1.0, args.interval))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nBeendet.")
