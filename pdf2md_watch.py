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
    --stop          laufenden Daemon beenden (funktioniert immer)
    --log FILE      Logdatei (Standard: ~/.local/state/pdf2md_watch.log)

Verhalten:
    - Neue PDFs werden erst konvertiert, wenn der Kopiervorgang
      abgeschlossen ist (stabile Dateigroesse).
    - Existiert die .md-Datei schon, wird der Text mit einem
      '---'-Trenner angehaengt (ausser mit --overwrite).
    - Verarbeitete PDFs bleiben liegen und werden nicht erneut verarbeitet.
"""

import argparse
import atexit
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

__version__ = "1.0.3"

LOG_FILE = None
PIDFILE = Path.home() / ".local" / "state" / "pdf2md_watch.pid"


def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def find_running_pid() -> int | None:
    """Liefert die PID eines laufenden Daemons (Pidfile, sonst /proc-Scan)."""
    if PIDFILE.is_file():
        try:
            pid = int(PIDFILE.read_text().strip())
            if pid != os.getpid() and pid_alive(pid):
                return pid
        except (ValueError, OSError):
            pass
        PIDFILE.unlink(missing_ok=True)
    # Fallback: /proc nach dem Skriptnamen durchsuchen (Linux, kein pgrep noetig)
    try:
        entries = list(Path("/proc").iterdir())
    except OSError:
        return None
    for proc in entries:
        if not proc.name.isdigit():
            continue
        pid = int(proc.name)
        if pid in (os.getpid(), os.getppid()):
            continue
        try:
            args = [
                a.decode("utf-8", "replace")
                for a in (proc / "cmdline").read_bytes().split(b"\0") if a
            ]
        except OSError:
            continue
        # Treffer nur, wenn pdf2md_watch.py als Argument (Skriptpfad) uebergeben
        # wurde und es sich nicht um einen --stop-Aufruf handelt.
        if any(a.endswith("pdf2md_watch.py") for a in args) and "--stop" not in args:
            if pid_alive(pid):
                return pid
    return None


def stop_daemon() -> int:
    """Beendet einen laufenden Daemon: erst SIGTERM, nach 5s SIGKILL."""
    pid = find_running_pid()
    if pid is None:
        print("Kein laufender pdf2md-watch-Daemon gefunden.")
        return 0
    print(f"Beende Daemon (PID {pid}) ...")
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        pass
    for _ in range(25):
        time.sleep(0.2)
        if not pid_alive(pid):
            print("Daemon beendet.")
            PIDFILE.unlink(missing_ok=True)
            return 0
    print("Reagiert nicht, erzwinge Beenden (SIGKILL) ...")
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass
    PIDFILE.unlink(missing_ok=True)
    print("Daemon erzwungen beendet.")
    return 1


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
    parser.add_argument("folder", nargs="?", default=None, help="Zu ueberwachender Ordner (ohne Angabe: interaktive Abfrage bzw. ~/PDF-MD-Watch)")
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
    parser.add_argument(
        "--stop",
        action="store_true",
        help="Laufenden Daemon beenden und dieses Skript sofort verlassen",
    )
    args = parser.parse_args()

    global LOG_FILE
    LOG_FILE = Path.home() / ".local" / "state" / "pdf2md_watch.log"
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

    if args.stop:
        sys.exit(stop_daemon())

    # Doppelstart verhindern
    other = find_running_pid()
    if other is not None:
        sys.exit(
            f"FEHLER: Daemon laeuft bereits (PID {other}). "
            f"Beenden mit: python3 {sys.argv[0]} --stop"
        )

    # PID-Datei und Signal-Handling fuer sauberes Beenden
    PIDFILE.write_text(str(os.getpid()) + "\n")
    atexit.register(lambda: PIDFILE.unlink(missing_ok=True))

    def _terminate(signum, frame):
        raise SystemExit("\nBeendet.")

    signal.signal(signal.SIGTERM, _terminate)

    # Interaktive Ordnerauswahl NUR wenn ohne Ordner-Argument gestartet
    # und stdin ein Terminal ist (im Service-Betrieb entfaellt das).
    if args.folder is None:
        if not args.no_prompt and sys.stdin is not None and sys.stdin.isatty():
            entered = input(f"Zu ueberwachender Ordner [{default_folder}]: ").strip()
            args.folder = entered or str(default_folder)
            entered = input(
                "MD-Zielordner (Enter = gleicher Ordner): "
            ).strip()
            if entered:
                args.md_folder = entered
        else:
            args.folder = str(default_folder)

    watch = Path(args.folder).expanduser().resolve()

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
