#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
import time
import json
import shutil
import os
from urllib.parse import urlparse

from .core import app_path, is_command_available, resolve_command
from .settings import load_app_settings, load_download_dir

try:
    import tkinter as tk
    from tkinter import messagebox, simpledialog
except Exception:
    tk = None
    messagebox = None
    simpledialog = None


ROOM_URL_RE = re.compile(r"^https?://(www\.)?chaturbate\.com/[^/]+/?$")
STRIPCHAT_ROOM_URL_RE = re.compile(
    r"^https?://(?:[a-z0-9-]+\.)?stripchat\.(?:com|org|net)/[^/?#]+/?$",
    re.IGNORECASE,
)
XHAMSTER_LIVE_ROOM_URL_RE = re.compile(
    r"^https?://(?:[a-z0-9-]+\.)?xhamsterlive\.com/(?:room/)?[^/?#]+/?$",
    re.IGNORECASE,
)
DOWNLOAD_ERRORS_LOG_NAME = "download_errors.log"
FREEZE_START_RE = re.compile(r"freeze_start:\s*([\d.]+)")
FREEZE_END_RE = re.compile(r"freeze_end:\s*([\d.]+)")
FREEZE_DURATION_RE = re.compile(r"freeze_duration:\s*([\d.]+)")
SILENCE_START_RE = re.compile(r"silence_start:\s*([\d.]+)")
SILENCE_END_RE = re.compile(r"silence_end:\s*([\d.]+)")
SILENCE_DURATION_RE = re.compile(r"silence_duration:\s*([\d.]+)")
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)


def have_console() -> bool:
    """Prüft, ob eine nutzbare interaktive Konsole (TTY) verfügbar ist.

    Input:
        Keine.

    Was passiert:
        1. Prüfung, ob `sys.stdout` definiert ist.
        2. Abruf von `isatty()` auf dem Standardausgabestrom.
        3. Rückgabe des booleschen Ergebnisses (False bei Ausnahmen oder Umleitung).

    Output:
        bool: True, wenn eine interaktive Konsole vorhanden ist, sonst False.
    """
    try:
        return sys.stdout is not None and sys.stdout.isatty()
    except Exception:
        return False


def log(msg: str, fh):
    """Schreibt eine zeitgestempelte Protokollzeile in die Logdatei und optional auf die Konsole.

    Input:
        msg (str): Zu protokollierende Nachricht.
        fh (TextIO): Geöffnetes Dateihandle der Logdatei.

    Was passiert:
        1. Formatieren der Meldung mit aktuellem Zeitstempel [HH:MM:SS].
        2. Ausgabe auf der Standardausgabe, falls eine interaktive Konsole existiert.
        3. Schreiben in die Datei und sofortiges Leeren des Puffers via `flush()`.

    Output:
        None: Schreibt die Nachricht in den Log-Stream.
    """
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
    if have_console():
        print(line)
    fh.write(line + "\n")
    fh.flush()


def show_error(msg: str):
    """Zeigt eine Download-Fehlermeldung über einen GUI-Dialog oder die Konsole an.

    Input:
        msg (str): Fehlerbeschreibung.

    Was passiert:
        1. Prüfung auf Vorhandensein des Tkinter-Messagebox-Moduls.
        2. Falls verfügbar: Anzeige eines Fehlerdialogs über ein verstecktes Tk-Hauptfenster.
        3. Falls nicht verfügbar: Ausgabe auf `sys.stderr`, sofern eine Konsole existiert.

    Output:
        None: Stellt den Fehler visuell oder auf der Fehlerkonsole dar.
    """
    if messagebox is not None and tk is not None:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Download-Fehler", msg)
        root.destroy()
    elif have_console():
        print(msg, file=sys.stderr)


def show_info(msg: str):
    """Zeigt eine Erfolgsmeldung über einen GUI-Dialog oder die Konsole an.

    Input:
        msg (str): Informationsnachricht.

    Was passiert:
        1. Prüfung, ob Tkinter für Dialogfenster bereitsteht.
        2. Falls verfügbar: Öffnen eines Info-Dialogs via `messagebox.showinfo`.
        3. Andernfalls: Ausgabe auf `sys.stdout`, falls eine Konsole vorhanden ist.

    Output:
        None: Zeigt die Information an.
    """
    if messagebox is not None and tk is not None:
        root = tk.Tk()
        root.withdraw()
        messagebox.showinfo("Download", msg)
        root.destroy()
    elif have_console():
        print(msg)


def ask_url() -> str | None:
    """Fragt interaktiv eine Stream- oder Room-URL über einen Eingabedialog ab.

    Input:
        Keine.

    Was passiert:
        1. Prüfung, ob `simpledialog` und `tkinter` importiert werden konnten.
        2. Öffnen eines modalen Texteingabedialogs mit Aufforderung zur URL-Eingabe.
        3. Bereinigen der Benutzereingabe von Leerzeichen.
        4. Rückgabe der eingegebenen URL oder None bei Abbruch.

    Output:
        str | None: Eingegebene URL oder None bei Abbruch/Fehlen der GUI.
    """
    if simpledialog is None or tk is None:
        return None
    root = tk.Tk()
    root.withdraw()
    value = simpledialog.askstring("Download", "Bitte Stream-URL oder Room-URL eingeben:")
    root.destroy()
    if value:
        value = value.strip()
    return value or None


def extract_name(url: str, room_url: str | None = None) -> str:
    """Ermittelt einen stabilen Dateinamenbestandteil aus einer Stream- oder Room-URL.

    Input:
        url (str): Direkte Stream-URL (.m3u8 oder Segment).
        room_url (str | None): Optionale ursprüngliche Raum- oder Seiten-URL.

    Was passiert:
        1. Falls `room_url` vorhanden: Extrahieren des letzten Pfadsegments (Slug) als Name.
        2. Falls nicht: Regex-Suche nach Plattform-Mustern wie 'origin.<name>.' oder 'amlst:<name>-'.
        3. Fallback auf den Dateinamen ohne '.m3u8' oder 'stream' als Standard.

    Output:
        str: Dateinamensicherer Bezeichner des Models bzw. des Streams.
    """
    if room_url:
        parsed = urlparse(room_url)
        slug = Path(parsed.path.rstrip("/")).name.strip()
        if slug and slug.lower() not in ("room", ""):
            return slug
    m = re.search(r"origin\.([^.]+)\.", url)
    if m:
        return m[1]
    m = re.search(r"amlst:([^-]+)-", url)
    if m:
        return m[1]
    parsed = urlparse(url)
    slug = Path(parsed.path.rstrip("/")).name.strip()
    if slug and not slug.endswith(".m3u8"):
        return slug
    return "stream"



def run_cmd_capture_no_fail(cmd: list[str], fh, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """Führt einen Subprozess aus, protokolliert stdout/stderr und fängt Fehler ohne Ausnahme ab.

    Input:
        cmd (list[str]): Auszuführender Befehl als Liste von Argumenten.
        fh (TextIO): Dateihandle für die Protokollierung.
        cwd (Path | None): Optionales Arbeitsverzeichnis.

    Was passiert:
        1. Protokollierung des Befehlsaufrufs in das Log via `log`.
        2. Ausführung via `subprocess.run` mit Texterfassung (`text=True`, `capture_output=True`).
        3. Schreiben von stdout und stderr in das Logfile und Leeren des Puffers.
        4. Rückgabe des `CompletedProcess`-Objekts (unabhängig vom Returncode).

    Output:
        subprocess.CompletedProcess: Prozessergebnisobjekt mit Ausgaben und Exitcode.
    """
    log("RUN: " + " ".join(cmd), fh)
    proc = subprocess.run(cmd, text=True, capture_output=True, cwd=str(cwd) if cwd else None)
    if proc.stdout:
        fh.write(proc.stdout)
    if proc.stderr:
        fh.write(proc.stderr)
    fh.flush()
    return proc


def freezedetect_filter() -> str:
    """Liefert den FFmpeg-Filterausdruck für die Bild-Einfrier-Erkennung (Freeze-Detection).

    Input:
        Keine.

    Was passiert:
        1. Zusammensetzen des Filter-Parameters 'freezedetect=n=-60dB:d=2'.
        2. Rückgabe des Konfigurationsstrings.

    Output:
        str: FFmpeg-Filterstring für Freeze-Detection.
    """
    return "freezedetect=n=-60dB:d=2"


def silencedetect_filter() -> str:
    """Liefert den FFmpeg-Filterausdruck für die Ton-Stille-Erkennung (Silence-Detection).

    Input:
        Keine.

    Was passiert:
        1. Zusammensetzen des Filterausdrucks 'silencedetect=noise=-40dB:d=2'.
        2. Rückgabe des Konfigurationsstrings.

    Output:
        str: FFmpeg-Filterstring für Silence-Detection.
    """
    return "silencedetect=noise=-40dB:d=2"


def _write_detection_event(event: dict, fh=None) -> None:
    """Schreibt ein Freeze- oder Silence-Ereignis strukturiert in die Fehlerlogdatei.

    Input:
        event (dict): Wörterbuch des Erkennungs-Ereignisses.
        fh (TextIO | None): Optionales Log-Dateihandle für Statusmeldungen.

    Was passiert:
        1. Ermittlung des Fehlerlog-Pfads und Rotation bei Überschreiten von 10 MB.
        2. Serialisierung des Ereignisses als JSON-Zeile und Anhängen an die Datei.
        3. Optionale Ausgabe des Ereignistyps in das aktuelle Prozesslog.

    Output:
        None: Persistiert das Ereignis im Fehlerlog.
    """
    from src.runtime.core import rotate_log_file
    errors_log = app_path("data") / DOWNLOAD_ERRORS_LOG_NAME
    errors_log.parent.mkdir(parents=True, exist_ok=True)
    rotate_log_file(errors_log, max_bytes=10 * 1024 * 1024)
    with errors_log.open("a", encoding="utf-8") as ef:
        ef.write(json.dumps(event, ensure_ascii=False) + "\n")
    if fh is not None:
        log(event["error_type"], fh)


def _parse_detection_events(
    log_text: str,
    source: str,
    kind: str,
    fh=None,
    runner: str = "dl_cb",
) -> int:
    """Parst Freeze- oder Silence-Ereignisse aus Log-Text und prüft konfigurierte Abbruchschwellen.

    Input:
        log_text (str): FFmpeg-Ausgabetext mit Filter-Ergebnissen.
        source (str): Quellenbezeichner oder Zieldateiname.
        kind (str): Art des Ereignisses ('freeze' oder 'silence').
        fh (TextIO | None): Optionales Dateihandle für Logging.
        runner (str): Name des ausführenden Downloaders (Standard: 'dl_cb').

    Was passiert:
        1. Extrahieren aller Start-, End- und Dauerwerte via Regex aus `log_text`.
        2. Erstellen und Protokollieren strukturierter Ereignisobjekte via `_write_detection_event`.
        3. Laden der Einstellungen und Prüfung auf aktivierte Abbruchgrenzen.
        4. Auslösen einer `RuntimeError`-Ausnahme, falls die kumulierte Dauer die Schwelle überschreitet.
        5. Rückgabe der Gesamtanzahl erkannter Ereignisse.

    Output:
        int: Anzahl gefundener Diagnose-Ereignisse.
    """
    prefix = "freeze" if kind == "freeze" else "silence"
    starts = [float(value) for value in globals()[f"{prefix.upper()}_START_RE"].findall(log_text)]
    ends = [float(value) for value in globals()[f"{prefix.upper()}_END_RE"].findall(log_text)]
    durations = [
        float(value) for value in globals()[f"{prefix.upper()}_DURATION_RE"].findall(log_text)
    ]
    for index, duration in enumerate(durations):
        event = {
            "ts": datetime.now().isoformat(timespec="seconds"),
            "error_type": f"{kind}_detected",
            "source": source,
            "output_file": source,
            "runner": runner,
            f"{kind}_start": starts[index] if index < len(starts) else None,
            f"{kind}_end": ends[index] if index < len(ends) else None,
            f"{kind}_duration": duration,
        }
        _write_detection_event(event, fh)
    settings = load_app_settings()
    enabled = bool(settings.get(f"{kind}_detection_enabled", False))
    threshold = float(settings.get(f"{kind}_abort_threshold_seconds", 120))
    total = sum(durations)
    if enabled and total >= threshold:
        label = "Silence" if kind == "silence" else "Freeze"
        raise RuntimeError(
            f"{label}-Detection: Abbruch ({total:.1f}s >= {threshold:g}s)"
        )
    return len(durations)


def parse_and_log_freeze_events(log_text: str, source: str, fh=None, runner: str = "dl_cb") -> int:
    """Parst Standbild-Ereignisse (Freeze) aus dem FFmpeg-Log und protokolliert diese strukturiert.

    Input:
        log_text (str): Roher Ausgabetext von FFmpeg.
        source (str): Quell-URL oder Zieldateipfad.
        fh (TextIO | None): Optionales Logfile-Handle.
        runner (str): Ausführender Downloader-Name (Standard: 'dl_cb').

    Was passiert:
        1. Weiterleitung der Parameter an `_parse_detection_events` mit Art 'freeze'.
        2. Rückgabe der Anzahl gefundener Freeze-Intervalle.

    Output:
        int: Anzahl erkannter Standbild-Ereignisse.
    """
    return _parse_detection_events(log_text, source, "freeze", fh, runner)


def parse_and_log_silence_events(log_text: str, source: str, fh=None, runner: str = "dl_cb") -> int:
    """Parst Tonstille-Ereignisse (Silence) aus dem FFmpeg-Log und protokolliert diese strukturiert.

    Input:
        log_text (str): Roher Ausgabetext von FFmpeg.
        source (str): Quell-URL oder Zieldateipfad.
        fh (TextIO | None): Optionales Logfile-Handle.
        runner (str): Ausführender Downloader-Name (Standard: 'dl_cb').

    Was passiert:
        1. Weiterleitung der Parameter an `_parse_detection_events` mit Art 'silence'.
        2. Rückgabe der Anzahl gefundener Silence-Intervalle.

    Output:
        int: Anzahl erkannter Ton-Aussetzer.
    """
    return _parse_detection_events(log_text, source, "silence", fh, runner)


def run_cmd_stream(cmd: list[str], fh, fail_msg: str, cwd: Path | None = None) -> None:
    """Führt einen Subprozess mit Live-Streaming der Textausgabe in Datei und Konsole aus.

    Input:
        cmd (list[str]): Auszuführender CLI-Befehl samt Argumenten.
        fh (TextIO): Dateihandle für die Logausgabe.
        fail_msg (str): Fehlermeldung bei nicht-null Exitcode.
        cwd (Path | None): Optionales Arbeitsverzeichnis.

    Was passiert:
        1. Protokollieren des Befehls und Starten des Subprozesses via `subprocess.Popen`.
        2. Zeilenweises Lesen von `stdout` in Echtzeit, Schreiben ins Logfile und optionale Konsolenausgabe.
        3. Warten auf den Prozessabschluss und Prüfung des Exitcodes.
        4. Bei Fehlern oder Exceptions: Sauberes Beenden des Prozesses und Auslösen einer `RuntimeError`-Ausnahme.

    Output:
        None: Führt den Prozess aus und streamt dessen Ausgaben.
    """
    log("RUN: " + " ".join(cmd), fh)
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd) if cwd else None,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    try:
        assert proc.stdout is not None
        last_progress_log_time = 0.0
        for line in proc.stdout:
            # SSD-Schonung (Lösung B): Kontinuierliche ffmpeg frame= Fortschrittszeilen filtern
            is_progress_line = line.startswith("frame=") or " fps=" in line or " bitrate=" in line
            if is_progress_line:
                now = time.monotonic()
                # Nur alle 30 Sekunden eine Statuszeile ins Log schreiben, um die SSD zu schonen
                if now - last_progress_log_time >= 30.0:
                    last_progress_log_time = now
                    fh.write(line)
                    fh.flush()
            elif "Opening 'https://" in line and ("/seg_" in line or "/init_" in line or "chunklist_" in line):
                # HLS Segment-Download-Spam (Opening '...seg_...m4s') unterdrücken
                pass
            elif "Found duplicated MOOV Atom" in line:
                # Duplizierte MP4-Container-Meldung unterdrücken
                pass
            else:
                fh.write(line)
                fh.flush()
            if have_console():
                print(line, end="")
        code = proc.wait()
    except BaseException:
        if proc.poll() is None:
            try:
                if getattr(proc, "stdin", None) and proc.stdin is not None:
                    try:
                        proc.stdin.write("q\n")
                        proc.stdin.flush()
                    except Exception:
                        pass
                if sys.platform == "win32" and getattr(proc, "pid", None):
                    subprocess.run(
                        ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                    )
                proc.kill()
            except Exception:
                pass
        raise
    if code != 0:
        raise RuntimeError(f"{fail_msg} (ExitCode {code})")



def log_format_fallback(
    source: str, attempted_format: str, chosen_format: str, fh
) -> None:
    """Schreibt einen strukturierten Eintrag in das Fehlerlog bei einem Format-Fallback.

    Input:
        source (str): Quell-URL des Streams.
        attempted_format (str): Ursprünglich angefordertes Format.
        chosen_format (str): Tatsächlich gewähltes Ausweichformat.
        fh (TextIO): Dateihandle für das aktuelle Prozesslog.

    Was passiert:
        1. Zusammenstellen des Datenobjekts mit Zeitstempel, Typ 'format_fallback' und Formaten.
        2. Anhängen an `download_errors.log` im JSON-Lines-Format.
        3. Protokollierung einer erklärenden Meldung in das aktuelle Prozesslog.

    Output:
        None: Speichert die Fallback-Information.
    """
    entry = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "error_type": "format_fallback",
        "source": source,
        "attempted_format": attempted_format,
        "chosen_format": chosen_format,
        "runner": "dl_cb",
    }
    try:
        errors_log = app_path("data") / DOWNLOAD_ERRORS_LOG_NAME
        errors_log.parent.mkdir(parents=True, exist_ok=True)
        with errors_log.open("a", encoding="utf-8") as ef:
            ef.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError as exc:
        log(f"Strukturiertes Fallback-Log fehlgeschlagen: {exc}", fh)
    log(
        f"Format nicht verfuegbar - auf Format {chosen_format} zurueckgefallen.",
        fh,
    )


def resolve_room_url(url: str, fh) -> tuple[str, str | None]:
    """Löst eine Raum-URL für Chaturbate, Stripchat oder xHamster in direkte Video- und Audiostreams auf.

    Input:
        url (str): Raum-URL der Plattform.
        fh (TextIO): Dateihandle für Status-Logging.

    Was passiert:
        1. Prüfung auf Stripchat- oder xHamster-URLs und Delegation an plattformspezifische Resolver.
        2. Bei Chaturbate: Iterative Abfrage von 1440p (2K) und 1080p Auflösungen via `yt-dlp -g`.
        3. Wiederholungsversuche mit exponentiellem Backoff bei transienten Serverfehlern (429, 503, Timeout).
        4. Trennung und Rückgabe von Video- und Audiostream-URLs.

    Output:
        tuple[str, str | None]: 2-Tupel aus (video_stream_url, audio_stream_url_oder_none).
    """
    if STRIPCHAT_ROOM_URL_RE.match(url):
        from src.player.room_playback import resolve_stripchat_room_source

        return resolve_stripchat_room_source(url), None
    if XHAMSTER_LIVE_ROOM_URL_RE.match(url):
        from src.player.room_playback import resolve_xhamster_live_source

        return resolve_xhamster_live_source(url), None
    if not ROOM_URL_RE.match(url):
        return url, None

    attempts = [
        ("2560x1440", ("-f", "bestvideo[width=2560][height=1440]+bestaudio/best[width=2560][height=1440]")),
        ("1920x1080", ("-f", "bestvideo[width=1920][height=1080]+bestaudio/best[width=1920][height=1080]")),
    ]

    # Known transient error markers from yt-dlp / site responses
    permanent_markers = [
        "room is currently in a private show",
        "room is offline",
        "room offline",
        "hidden session",
    ]
    transient_markers = [
        "Performer is currently away",
        "temporär",
        "temporarily",
        "429 Too Many Requests",
        "503",
        "timed out",
        "Timeout",
        "could not resolve host",
        "transporterror",
        "connection reset",
        "failed to establish a new connection",
        "name resolution",
        "network is unreachable",
        "host unreachable",
        "temporary failure in name resolution",
    ]
    max_retries = 3
    base_backoff = 5.0

    for label, extra_args in attempts:
        for retry_index in range(max_retries + 1):
            attempt = retry_index + 1
            proc = run_cmd_capture_no_fail([resolve_command("yt-dlp"), "-g", *extra_args, url], fh)
            if proc.returncode == 0:
                lines = [x.strip() for x in (proc.stdout or "").splitlines() if x.strip()]
                video = next((u for u in lines if "_video_" in u), lines[0] if lines else None)
                audio = next((u for u in lines if "_audio_" in u), None)
                if video:
                    log(f"Gewaehlte Aufloesung: {label}", fh)
                    if label != attempts[0][0]:
                        log_format_fallback(url, attempts[0][0], label.lower(), fh)
                    return video, audio
                else:
                    # No usable URLs in output; treat as failure for this format
                    log(f"Aufloesung {label} lieferte keine URLs (leer).", fh)
                    break

            # Non-zero returncode: inspect output for transient markers
            combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).lower()
            is_permanent = any(m.lower() in combined for m in permanent_markers)
            is_transient = (
                not is_permanent
                and any(m.lower() in combined for m in transient_markers)
            )
            log(f"Aufloesung {label} Versuch {attempt} fehlgeschlagen (Exit {proc.returncode}). Transient={is_transient}", fh)
            if is_permanent:
                raise RuntimeError(
                    "Stream nicht verfügbar: Raum ist offline oder in einer privaten Show."
                )
            if is_transient and retry_index < max_retries:
                backoff = base_backoff * (2 ** retry_index)
                log(f"Transienter Fehler erkannt, warte {backoff}s und wiederhole...", fh)
                time.sleep(backoff)
                continue
            else:
                # Not transient or no retries left: stop trying this label
                break

    raise RuntimeError("Stream nicht verfügbar: Es werden nur 1080p und 2K (1440p) unterstützt.")


def derive_audio_url(video_url: str) -> str | None:
    """Leitet die URL der zugehörigen Audiowiedergabeliste aus einer Chaturbate-Video-URL ab.

    Input:
        video_url (str): Direkte HLS-Video-URL mit '_video_'-Markierung.

    Was passiert:
        1. Prüfung auf Vorhandensein von '_video_' im URL-String.
        2. Erkennung des Chunklist-Index via Regex und Auswahl der optimalen Audio-Chunklist (Präferenz 7 oder 6).
        3. Ersetzung der Videomarkierung durch das entsprechende Audio-Gegenstück.
        4. Rückgabe der Audio-URL oder None bei abweichendem Schema.

    Output:
        str | None: Abgeleitete Audio-Playlist-URL oder None.
    """
    if "_video_" not in video_url:
        return None
    if m := re.search(r"chunklist_(\d+)_video_", video_url):
        idx = int(m[1])
        pref = 7 if idx >= 5 else 6
        return re.sub(r"chunklist_\d+_video_", f"chunklist_{pref}_audio_", video_url)
    return video_url.replace("_video_", "_audio_", 1)


def _referer_for_download(
    url: str, is_chaturbate: bool = False, room_url: str | None = None
) -> str | None:
    """Ermittelt den passenden Referer für direkte Provider-Links (Vorlage: cbxh.sh).

    Input:
        url (str): Medien- oder Stream-URL.
        is_chaturbate (bool): Flag, ob es sich um einen Chaturbate-Stream handelt.
        room_url (str | None): Optionale ursprüngliche Raum-URL.

    Was passiert:
        1. Rückgabe von 'https://chaturbate.com' bei gesetztem Chaturbate-Flag.
        2. Host-Analyse des Ziel- oder Raum-Links auf bekannte Domains (Pornhub, xHamster, Stripchat).
        3. Fallback auf den URL-Origin (`scheme://netloc`) oder None.

    Output:
        str | None: Gültiger HTTP-Referer-Header-String oder None.
    """
    if is_chaturbate:
        return "https://chaturbate.com"
    target = room_url or url
    parsed = urlparse(target)
    host = parsed.netloc.lower()
    if "phncdn.com" in host or "pornhub.com" in host:
        return "https://pornhub.com"
    if "chaturbate.com" in host:
        return "https://chaturbate.com"
    if "xhamsterlive.com" in host:
        return "https://de.xhamsterlive.com"
    if "stripchat" in host or "doppiocdn" in host:
        return "https://stripchat.com"
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return None


def _measure_loudness(file_path: Path, fh) -> dict | None:
    """Führt einen FFmpeg-Analysepass zur Lautheitsmessung (loudnorm) durch und liefert die JSON-Messdaten.

    Input:
        file_path (Path): Dateipfad der zu analysierenden Videodatei.
        fh (TextIO): Dateihandle für Protokollausgaben.

    Was passiert:
        1. Aufruf von `ffmpeg` mit dem Audiofilter `loudnorm=...:print_format=json` gegen die Null-Senke.
        2. Extrahieren des JSON-Messdatenblocks aus der Fehlerausgabe (`stderr`) via Regex.
        3. Dekodieren des JSON-Objekts in ein Wörterbuch.
        4. Rückgabe des Messdaten-Wörterbuchs oder None bei Fehlschlag.

    Output:
        dict | None: Wörterbuch mit Lautheitsmesswerten (input_i, input_tp, input_lra etc.) oder None.
    """
    cmd = [
        resolve_command("ffmpeg"),
        "-hide_banner",
        "-nostdin",
        "-i",
        str(file_path),
        "-af",
        "loudnorm=I=-16:LRA=11:TP=-1.5:print_format=json",
        "-f",
        "null",
        "-",
    ]
    log("Measuring loudness (ffmpeg loudnorm analysis)", fh)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    combined = (proc.stderr or "") + "\n" + (proc.stdout or "")
    # extract last JSON object
    m = re.search(r"\{(?:.|\s)*\}\s*$", combined)
    if not m:
        # try a more relaxed search
        m = re.search(r"\{(?:.|\s)*\}", combined)
    if not m:
        log("Loudnorm: measurement JSON not found", fh)
        return None
    try:
        data = json.loads(m.group(0))
        return data
    except Exception as exc:
        log(f"Loudnorm: JSON parse failed: {exc}", fh)
        return None


def _apply_loudnorm(file_path: Path, fh, measurement: dict | None, target_db: float = -16.0) -> Path:
    """Wendet die EBU R128 Lautheitsnormalisierung auf die Audiodatei an und erzeugt eine neue Datei.

    Input:
        file_path (Path): Dateipfad des Quellvideos.
        fh (TextIO): Dateihandle für Protokollausgaben.
        measurement (dict | None): Vorher gemessene Loudness-Parameter oder None für Single-Pass.
        target_db (float): Ziel-Lautstärke in LUFS (Standard: -16.0).

    Was passiert:
        1. Aufbau des 2-Pass-Loudnorm-Filters mit Messwerten oder Fallback auf 1-Pass-Filter.
        2. Ausführung von FFmpeg mit Stream-Kopierung des Videos (`-c:v copy`) und AAC-Transkodierung des Audios.
        3. Erstellung der normalisierten Ausgabedatei ('_norm').
        4. Überprüfung der Dateiexistenz und Rückgabe des neuen Pfads.

    Output:
        Path: Dateipfad der lautheitsnormalisierten Videodatei.
    """
    out_path = file_path.with_name(file_path.stem + "_norm" + file_path.suffix)
    if measurement:
        try:
            # Safely extract numeric measured values; measured fields may be strings or contain noise.
            def _safe_num(key, default=0.0):
                """Liest einen Messwert sicher numerisch aus und verwendet bei Fehlern einen Standardwert.

                Input:
                    key (str): Schlüsselname im Messdaten-Wörterbuch.
                    default (float): Fallback-Wert bei Fehlen oder Fehlern.

                Was passiert:
                    1. Abruf des Werts; bei None direkte Rückgabe von `default`.
                    2. Versuch der Konvertierung in Float.
                    3. Fallback auf Extraktion der ersten numerischen Teilzeichenkette via Regex.

                Output:
                    float: Sicher extrahierter Gleitkommawert.
                """
                v = measurement.get(key)
                if v is None:
                    return float(default)
                try:
                    return float(str(v).strip())
                except Exception:
                    # fallback: extract first numeric substring
                    s = str(v)
                    m = re.search(r"-?\d+(?:\.\d+)?", s)
                    if m:
                        try:
                            return float(m.group(0))
                        except Exception:
                            return float(default)
                    return float(default)

            measured_I = _safe_num("input_i", -999.0)
            measured_LRA = _safe_num("input_lra", 0.0)
            measured_TP = _safe_num("input_tp", 0.0)
            measured_thresh = _safe_num("input_thresh", 0.0)
            measured_offset = _safe_num("target_offset", 0.0)

            # Format numbers with limited precision to avoid injecting extraneous characters
            loudnorm_filter = (
                f"loudnorm=I={target_db:.1f}:LRA=11:TP=-1.5:"
                f"measured_I={measured_I:.2f}:measured_LRA={measured_LRA:.2f}:"
                f"measured_TP={measured_TP:.2f}:measured_thresh={measured_thresh:.2f}:"
                f"offset={measured_offset:.3f}:linear=true:print_format=summary"
            )
            log(f"Applying measured two-pass loudnorm (target={target_db} LUFS)", fh)
        except Exception:
            loudnorm_filter = f"loudnorm=I={target_db:.1f}:LRA=11:TP=-1.5:print_format=json"
            log("Falling back to single-pass loudnorm (filter param build failed)", fh)
    else:
        loudnorm_filter = f"loudnorm=I={target_db:.1f}:LRA=11:TP=-1.5:print_format=json"
        log("Applying single-pass loudnorm (no measurement)", fh)

    ff = [
        resolve_command("ffmpeg"),
        "-hide_banner",
        "-nostdin",
        "-i",
        str(file_path),
        "-map",
        "0:v",
        "-map",
        "0:a",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-af",
        loudnorm_filter,
        "-y",
        str(out_path),
    ]
    run_cmd_stream(ff, fh, "Loudnorm application failed")
    if out_path.exists() and out_path.stat().st_size > 0:
        return out_path
    raise RuntimeError("Loudnorm output not created")


def _remux_fix_moov(file_path: Path, fh) -> Path:
    """Remuxt eine Videodatei verlustfrei mit der FFmpeg-Option +faststart zur Behebung von Moov-Header-Problemen.

    Input:
        file_path (Path): Pfad zur betroffenen Videodatei.
        fh (TextIO): Dateihandle für Protokollausgaben.

    Was passiert:
        1. Zusammenstellen des FFmpeg-Befehls mit Stream-Kopie (`-c copy`) und `-movflags +faststart`.
        2. Ausführung des Remux-Prozesses in eine temporäre Datei ('_remux').
        3. Validierung der Ausgabedatei und Rückgabe des neuen Pfads.

    Output:
        Path: Dateipfad der erfolgreich remuxten Videodatei.
    """
    out_path = file_path.with_name(file_path.stem + "_remux" + file_path.suffix)
    ff = [
        resolve_command("ffmpeg"),
        "-hide_banner",
        "-nostdin",
        "-i",
        str(file_path),
        "-c",
        "copy",
        "-movflags",
        "+faststart",
        "-y",
        str(out_path),
    ]
    run_cmd_stream(ff, fh, "Remux (moov fix) failed")
    if out_path.exists() and out_path.stat().st_size > 0:
        return out_path
    raise RuntimeError("Remux output not created")


def _postprocess_recorded_file(out_file: Path, fh) -> None:
    """Führt eine Nachbearbeitung einer Aufnahme mit Moov-Reparatur und Lautstärke-Normalisierung durch.

    Input:
        out_file (Path): Dateipfad zur fertiggestellten Aufnahme.
        fh (TextIO): Dateihandle oder Stream für Protokollausgaben.

    Was passiert:
        1. Prüfung des Stream-Logs auf doppelte Moov-Atome und ggf. Ausführen einer Moov-Reparatur via FFmpeg.
        2. Ermittlung der Audio-Lautheit aus dem Stream-Log oder via dedizierter EBU R128 Messung.
        3. Anwendung des FFmpeg-Loudnorm-Filters, falls die integrierte Lautheit unter dem Schwellenwert liegt.

    Output:
        None: Führt die Anpassungen direkt an der Videodatei durch.
    """
    fh.flush()
    try:
        log_contents = ""
        if hasattr(fh, "name") and os.path.exists(fh.name):
            with open(fh.name, "r", encoding="utf-8", errors="ignore") as _lf:
                log_contents = _lf.read()
    except Exception:
        log_contents = ""

    moov_found = bool(log_contents) and "found duplicated moov" in log_contents.lower()
    if moov_found:
        try:
            remuxed = _remux_fix_moov(out_file, fh)
            shutil.move(str(remuxed), str(out_file))
            log("Remux (moov fix) applied and replaced original file.", fh)
        except Exception as e:
            log(f"Remux failed: {e}", fh)

    settings = load_app_settings()
    loudness_enabled = bool(settings.get("loudness_measurement_enabled", True))
    threshold_db = float(settings.get("loudness_threshold_db", -20.0))
    target_db = float(settings.get("loudness_target_db", -16.0))

    if not loudness_enabled:
        log("Loudness measurement/normalization is disabled in settings; skipping.", fh)
        return

    measurement = None
    if log_contents and '"input_i"' in log_contents:
        try:
            # Suche das letzte JSON-Objekt mit input_i aus dem parallelen Live-Messzweig
            json_matches = re.findall(r"\{\s*\"input_i\"[\s\S]*?\"target_offset\"[\s\S]*?\}", log_contents)
            if json_matches:
                measurement = json.loads(json_matches[-1])
                log("Live-Lautheitsmessung aus Stream-Log verwendet (Disk-Scan übersprungen).", fh)
        except Exception:
            measurement = None

    if measurement is None:
        measurement = _measure_loudness(out_file, fh)
    input_i = None
    if measurement and isinstance(measurement, dict):
        try:
            raw = measurement.get("input_i")
            try:
                input_i = float(str(raw).strip())
            except Exception:
                m = re.search(r"-?\d+(?:\.\d+)?", str(raw))
                input_i = float(m.group(0)) if m else None
        except Exception:
            input_i = None

    if input_i is not None and input_i < threshold_db:
        try:
            normed = _apply_loudnorm(out_file, fh, measurement, target_db=target_db)
            shutil.move(str(normed), str(out_file))
            log(f"Applied loudnorm: input_i={input_i} (< {threshold_db} LUFS) -> normalized to {target_db} LUFS.", fh)
        except Exception as e:
            log(f"Loudnorm application failed: {e}", fh)
    else:
        if input_i is not None:
            log(f"Measured loudness input_i={input_i} (>= {threshold_db} LUFS). No normalization needed.", fh)
        else:
            log("Loudness measurement unavailable; skipping normalization.", fh)


def _download_stream_with_reconnect(
    video_url: str,
    audio_url: str | None,
    out_file: Path,
    fh,
    is_chaturbate: bool,
    room_url: str,
    max_reconnects: int = 200,
) -> Path:
    """Nimmt einen Livestream über mehrere Segmente mit automatischer Reconnect-Logik auf.

    Input:
        video_url (str): Initiale Video-Stream-URL.
        audio_url (str | None): Initiale Audio-Stream-URL (falls getrennt).
        out_file (Path): Zielpfad für die endgültige zusammengefügte Videodatei.
        fh (TextIO): Dateihandle für Protokollausgaben.
        is_chaturbate (bool): Flag, ob es sich um einen Chaturbate-Stream handelt.
        room_url (str): Ursprüngliche Raum-URL zur Neuauflösung abgelaufener Stream-Token.
        max_reconnects (int, optional): Maximale Anzahl an Reconnect-Versuchen. Standard ist 200.

    Was passiert:
        1. Kontinuierliche Aufnahme von Segmenten via FFmpeg mit optionalem Mouflon-Proxy und Live-Loudnorm.
        2. Automatisches Neuauflösen der Raum-URL bei Stream-Unterbrechung oder Token-Ablauf.
        3. Verlustfreies Zusammenfügen aller aufgezeichneten Segmente via FFmpeg-Concat und abschließendes Post-Processing.

    Output:
        Path: Pfad zur fertig zusammengefügten Aufnahme.
    """
    segment_files: list[Path] = []
    current_video_url, current_audio_url = video_url, audio_url
    reconnect_count = 0
    max_ff_retries = 3
    backoff_base = 2.0

    while True:
        segment_path = out_file.with_name(
            f"{out_file.stem}.part{len(segment_files) + 1}{out_file.suffix}"
        )
        ref_header = _referer_for_download(current_video_url, is_chaturbate, room_url)
        headers_arg = ["-headers", f"Referer: {ref_header}\r\n"] if ref_header else []

        proxy = None
        input_stream_target = current_video_url
        if any(h in current_video_url.lower() for h in ("doppiocdn", "stripchat", "xhamster")):
            try:
                from .mouflon import MouflonHLSProxy, load_mouflon_keys
                keys = load_mouflon_keys()
                if keys:
                    proxy = MouflonHLSProxy(
                        upstream_url=current_video_url,
                        referer=ref_header or "https://de.xhamsterlive.com",
                        user_agent=UA,
                        keys=keys,
                    )
                    input_stream_target = proxy.start()
                    log(f"Mouflon-HLS-Proxy aktiv auf {input_stream_target}", fh)
            except Exception as proxy_err:
                log(f"Mouflon-Proxy konnte nicht initialisiert werden: {proxy_err}", fh)

        try:
            loudnorm_live_arg = (
                ["-map", "1:a:0", "-af", "loudnorm=I=-16:LRA=11:TP=-1.5:print_format=json", "-f", "null", "-"]
                if current_audio_url
                else ["-map", "0:a:0?", "-af", "loudnorm=I=-16:LRA=11:TP=-1.5:print_format=json", "-f", "null", "-"]
            )
            if current_audio_url:
                ff_cmd = [
                    resolve_command("ffmpeg"),
                    "-user_agent",
                    UA,
                    *headers_arg,
                    "-i",
                    input_stream_target,
                    "-user_agent",
                    UA,
                    *headers_arg,
                    "-i",
                    current_audio_url,
                    "-map",
                    "0:v:0",
                    "-map",
                    "1:a:0",
                    "-c",
                    "copy",
                    "-reserve_index_space",
                    "200k",
                    "-flush_packets",
                    "1",
                    "-cluster_time_limit",
                    "1000",
                    "-y",
                    str(segment_path),
                    *loudnorm_live_arg,
                ]
            else:
                ff_cmd = [
                    resolve_command("ffmpeg"),
                    "-user_agent",
                    UA,
                    *headers_arg,
                    "-i",
                    input_stream_target,
                    "-c",
                    "copy",
                    "-reserve_index_space",
                    "200k",
                    "-flush_packets",
                    "1",
                    "-cluster_time_limit",
                    "1000",
                    "-y",
                    str(segment_path),
                    *loudnorm_live_arg,
                ]

            segment_ok = False
            for attempt in range(1, max_ff_retries + 1):
                try:
                    if attempt == 1:
                        run_cmd_stream(ff_cmd, fh, "Synchroner ffmpeg-Download fehlgeschlagen")
                    else:
                        proc = run_cmd_capture_no_fail(ff_cmd, fh)
                        if proc.returncode != 0:
                            raise RuntimeError(f"ffmpeg failed (Exit {proc.returncode})")
                    if segment_path.exists() and segment_path.stat().st_size > 0:
                        segment_ok = True
                        break
                    raise RuntimeError("Ausgabe konnte nicht erstellt werden.")
                except Exception as exc:
                    log(
                        f"ffmpeg segment {len(segment_files) + 1} attempt {attempt} failed: {exc}",
                        fh,
                    )
                    if attempt < max_ff_retries:
                        time.sleep(backoff_base * (2 ** (attempt - 1)))
                        continue
        finally:
            if proxy is not None:
                proxy.stop()

        if segment_ok:
            segment_files.append(segment_path)
            log(f"Segment {len(segment_files)} aufgezeichnet: {segment_path}", fh)

        if reconnect_count >= max_reconnects:
            log("Maximale Reconnect-Anzahl erreicht; beende Aufnahme.", fh)
            break

        try:
            fresh_video, fresh_audio = resolve_room_url(room_url, fh)
        except Exception as exc:
            log(f"Reconnect nicht moeglich (Room vermutlich offline): {exc}", fh)
            break
        current_video_url = fresh_video
        current_audio_url = fresh_audio or (derive_audio_url(fresh_video) if fresh_video else None) or current_audio_url
        reconnect_count += 1

    if not segment_files:
        raise RuntimeError("Ausgabe konnte nicht erstellt werden.")

    if len(segment_files) == 1:
        shutil.move(str(segment_files[0]), str(out_file))
    else:
        concat_list = out_file.with_name(f"{out_file.stem}.concat.txt")
        try:
            with concat_list.open("w", encoding="utf-8") as handle:
                for segment in segment_files:
                    escaped = str(segment.resolve()).replace("'", "'\\''")
                    handle.write(f"file '{escaped}'\n")
            concat_cmd = [
                resolve_command("ffmpeg"),
                "-hide_banner",
                "-nostdin",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_list),
                "-c",
                "copy",
                "-y",
                str(out_file),
            ]
            run_cmd_stream(concat_cmd, fh, "Zusammenfuegen der Aufnahme-Segmente fehlgeschlagen")
            if not (out_file.exists() and out_file.stat().st_size > 0):
                raise RuntimeError("Concat-Ausgabe wurde nicht erstellt.")
            for segment in segment_files:
                segment.unlink(missing_ok=True)
        except Exception as exc:
            log(f"Segment-Zusammenfuehrung fehlgeschlagen ({exc}); behalte groesstes Segment.", fh)
            largest = max(segment_files, key=lambda p: p.stat().st_size)
            shutil.move(str(largest), str(out_file))
            for segment in segment_files:
                if segment != largest:
                    segment.unlink(missing_ok=True)
        finally:
            concat_list.unlink(missing_ok=True)

    _postprocess_recorded_file(out_file, fh)
    return out_file


def download_stream(
    input_url: str,
    initial_audio_url: str | None,
    out_dir: Path,
    fh,
    output_file: str | Path | None = None,
    is_chaturbate: bool = True,
    room_url: str | None = None,
) -> Path:
    """Lädt einen Video- und Audiostream herunter, führt diese zusammen und normalisiert optional die Lautstärke.

    Input:
        input_url (str): Quell-URL des Videostreams.
        initial_audio_url (str | None): Optionale Quell-URL des separaten Audiostreams.
        out_dir (Path): Zielverzeichnis für die Aufnahme.
        fh (TextIO): Dateihandle für Protokollausgaben.
        output_file (str | Path | None, optional): Expliziter Zieldateipfad oder Dateiname. Standard ist None.
        is_chaturbate (bool, optional): Flag für Chaturbate-Referer-Konfiguration. Standard ist True.
        room_url (str | None, optional): Ursprüngliche Raum-URL für segmentierte Reconnect-Aufnahmen. Standard ist None.

    Was passiert:
        1. Ermittlung des Zieldateinamens und Ableitung der Audio-URL falls erforderlich.
        2. Delegierung an segmentierte Reconnect-Aufnahme bei vorhandener Raum-URL oder direkter Download via FFmpeg bzw. yt-dlp.
        3. Post-Processing inklusive Moov-Reparatur und Lautheitsnormalisierung.

    Output:
        Path: Pfad zur fertig heruntergeladenen Datei.
    """
    if output_file:
        out_file = Path(output_file).expanduser().resolve()
    else:
        name = extract_name(input_url, room_url)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_file = out_dir / f"{name}_{ts}.mkv"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    audio_url = initial_audio_url or derive_audio_url(input_url)

    if room_url:
        return _download_stream_with_reconnect(
            input_url, audio_url, out_file, fh, is_chaturbate, room_url
        )

    if audio_url:
        log(f"SYNCHRONER FFmpeg-Download: video={input_url}", fh)
        log(f"SYNCHRONER FFmpeg-Download: audio={audio_url}", fh)
        ref_header = _referer_for_download(input_url, is_chaturbate, room_url)
        headers_arg = ["-headers", f"Referer: {ref_header}\r\n"] if ref_header else []
        loudnorm_live_arg = ["-map", "1:a:0", "-af", "loudnorm=I=-16:LRA=11:TP=-1.5:print_format=json", "-f", "null", "-"]
        ff_cmd = [
            resolve_command("ffmpeg"),
            "-user_agent",
            UA,
            *headers_arg,
            "-i",
            input_url,
            "-user_agent",
            UA,
            *headers_arg,
            "-i",
            audio_url,
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c",
            "copy",
            "-reserve_index_space",
            "200k",
            "-y",
            str(out_file),
            *loudnorm_live_arg,
        ]

        max_ff_retries = 3
        backoff_base = 2.0
        for attempt in range(1, max_ff_retries + 1):
            try:
                # Stream output for the first attempt (interactive)
                if attempt == 1:
                    run_cmd_stream(ff_cmd, fh, "Synchroner ffmpeg-Download fehlgeschlagen")
                else:
                    # For retries, capture output to the log so we don't duplicate streaming
                    proc = run_cmd_capture_no_fail(ff_cmd, fh)
                    if proc.returncode != 0:
                        raise RuntimeError(f"ffmpeg failed (Exit {proc.returncode})")
                # success
                if out_file.exists() and out_file.stat().st_size > 0:
                    _postprocess_recorded_file(out_file, fh)
                    return out_file
                else:
                    raise RuntimeError("Ausgabe konnte nicht erstellt werden.")
            except Exception as exc:
                log(f"ffmpeg attempt {attempt} failed: {exc}", fh)
                if attempt < max_ff_retries:
                    sleep_t = backoff_base * (2 ** (attempt - 1))
                    log(f"Warte {sleep_t}s vor Retry...", fh)
                    time.sleep(sleep_t)
                    continue
                else:
                    log("ffmpeg alle Versuche fehlgeschlagen; breche ab.", fh)
                    raise

        # unreachable
        raise RuntimeError("Ausgabe konnte nicht erstellt werden.")

    log("Kein Audio-Stream erkannt. Nutze Standard-yt-dlp-Download.", fh)
    formats = ["bv+ba/b", "best[ext=mkv]/best"]
    for index, format_spec in enumerate(formats):
        referer = _referer_for_download(input_url, is_chaturbate)
        browser_attempts = [True, False]
        downloaded = False
        for browser_attempt_index, use_browser_impersonation in enumerate(browser_attempts):
            cmd = [
                resolve_command("yt-dlp"),
                "--hls-use-mpegts",
                "--no-part",
                "--continue",
                "--user-agent",
                UA,
            ]
            if referer:
                cmd.extend(["--referer", referer])
            if use_browser_impersonation:
                cmd.extend(["--impersonate", "chrome"])
            cmd.extend(
                [
                    "-f",
                    format_spec,
                    "--merge-output-format",
                    "mkv",
                    "-o",
                    str(out_file),
                    input_url,
                ]
            )
            try:
                run_cmd_stream(cmd, fh, "Download fehlgeschlagen")
                downloaded = True
                break
            except RuntimeError:
                if browser_attempt_index == 0:
                    log(
                        "Browser-Imitation fehlgeschlagen oder nicht verfügbar; "
                        "versuche yt-dlp ohne --impersonate.",
                        fh,
                    )
                    continue
                if index == len(formats) - 1:
                    raise
                log_format_fallback(input_url, format_spec, formats[index + 1], fh)
                break
        else:
            raise RuntimeError("Download fehlgeschlagen.")
        if downloaded:
            break
    return out_file


def _start_parent_watchdog(parent_pid: int, fh=None) -> None:
    """Startet einen Hintergrund-Watchdog zur ressourcenschonenden Überwachung des Elternprozesses.

    Input:
        parent_pid (int): Prozess-ID (PID) des überwachten Elternprozesses.
        fh (TextIO | None, optional): Dateihandle für Status- und Fehlerprotokollierung. Standard ist None.

    Was passiert:
        1. Validierung der übergebenen Eltern-PID.
        2. Definition der Überwachungsschleife und der Bereinigungsroutine für Kindprozesse.
        3. Starten des Watchdog-Threads als Hintergrund-Daemon.

    Output:
        None: Der Watchdog läuft asynchron in einem separaten Thread.
    """
    if not parent_pid or parent_pid <= 0:
        return
    import threading
    import psutil
    import os
    import time

    def _watch():
        """Überwacht die Lebensdauer des Elternprozesses in periodischen Abständen.

        Input:
            Keine (greift auf Closure-Variablen 'parent_pid' und '_kill_and_exit' zu).

        Was passiert:
            1. Initialisierung des psutil-Prozessobjekts für die Eltern-PID.
            2. Periodische Prüfung der Prozess-Existenz und des Zombie-Status alle zwei Sekunden.
            3. Signalisierung des Shutdowns via `_kill_and_exit`, sobald der Elternprozess nicht mehr existiert.

        Output:
            None: Beendet den aktuellen Prozess über die Abbruchroutine.
        """
        print(f"[*] Watchdog gestartet: Überwache Parent-PID {parent_pid}")
        try:
            # Das Prozess-Objekt NUR EINMAL initialisieren, nicht in der Schleife!
            parent_process = psutil.Process(parent_pid)
        except psutil.NoSuchProcess:
            # Parent existiert jetzt schon nicht mehr
            _kill_and_exit()
            return

        while True:
            time.sleep(2.0)  # 2 Sekunden reichen völlig aus und sparen CPU
            
            try:
                # 1. Blitzschneller Check, ob die PID überhaupt noch im OS registriert ist
                if not psutil.pid_exists(parent_pid):
                    break
                
                # 2. Status-Abfrage über das bestehende Objekt (kostet kaum Performance)
                if not parent_process.is_running() or parent_process.status() == psutil.STATUS_ZOMBIE:
                    break
                    
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                # Wenn der Prozess verschwindet oder der Zugriff verweigert wird -> Parent ist tot
                break
            except Exception:
                # Sicherer Fallback bei unvorhergesehenen Fehlern
                break

        _kill_and_exit()

    def _kill_and_exit():
        """Beendet alle laufenden Kindprozesse und stoppt den aktuellen Recorder-Prozess.

        Input:
            Keine (greift auf Closure-Variablen 'fh', 'parent_pid' und 'os' zu).

        Was passiert:
            1. Protokollierung des Beendigungsereignisses in die Logdatei.
            2. Ermittlung und rekursives Terminieren aller Kindprozesse (z. B. FFmpeg, yt-dlp).
            3. Unmittelbares Beenden des aktuellen Prozesses via `os._exit(0)`.

        Output:
            None: Kehrt nicht zurück (terminiert den Prozess).
        """
        if fh is not None:
            try:
                log(f"Elternprozess (PID {parent_pid}) beendet; schließe Recorder-Prozess.", fh)
            except Exception:
                pass
        
        # Laufende Kind-Prozesse (FFmpeg, yt-dlp) dieses Recorders sauber wegräumen
        try:
            current = psutil.Process()
            for child in current.children(recursive=True):
                try:
                    child.kill()
                except Exception:
                    pass
        except Exception:
            pass
            
        # WICHTIG: os._exit(0) NUR nutzen, wenn dieser Recorder in einem EIGENEN 
        # Betriebssystem-Prozess (via Multiprocessing) läuft! 
        # Wenn er innerhalb von Flets Threads läuft, crasht das die GUI.
        os._exit(0)

    t = threading.Thread(target=_watch, daemon=True, name="ParentWatchdog")
    t.start()



def main() -> int:
    """Verarbeitet den eigenständigen CLI-Aufruf des Downloaders.

    Input:
        Keine (liest Argumente aus sys.argv).

    Was passiert:
        1. Parsen der Kommandozeilenargumente (URL, no-gui, Zielverzeichnisse, Parent-PID).
        2. Initialisierung von Zielpfaden und Logdatei.
        3. Ausführen des Download-Prozesses und Fehlerbehandlung mit GUI- oder Konsolen-Feedback.

    Output:
        int: Exitcode (0 bei Erfolg, 1 bei Fehlern).
    """
    parser = argparse.ArgumentParser(description="Chaturbate downloader without console dependency.")
    parser.add_argument("url", nargs="?", help="Stream-URL oder Room-URL")
    parser.add_argument("--no-gui", action="store_true", help="Keine Dialoge anzeigen")
    parser.add_argument("--output-dir", help="Zielordner für Downloads")
    parser.add_argument("--log-file", help=argparse.SUPPRESS)
    parser.add_argument("--output-file", help=argparse.SUPPRESS)
    parser.add_argument("--parent-pid", type=int, default=0, help=argparse.SUPPRESS)
    args = parser.parse_args()

    script_dir = app_path()
    video_dir = Path(args.output_dir).expanduser().resolve() if args.output_dir else load_download_dir()
    logs_dir = script_dir / "logs"
    video_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = Path(args.log_file).expanduser().resolve() if args.log_file else logs_dir / f"dl_cb_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    log_file.parent.mkdir(parents=True, exist_ok=True)

    with log_file.open("w", encoding="utf-8") as fh:
        try:
            return run_download_process(args, fh, video_dir)
        except Exception as exc:
            err = f"Fehler: {exc}\nLog: {log_file}"
            log(err, fh)
            if not args.no_gui:
                show_error(err)
            elif have_console():
                print(err, file=sys.stderr)
            return 1


def run_download_process(args, fh, video_dir):
    """Führt einen vollständigen Downloadprozess basierend auf geparsten Argumenten aus.

    Input:
        args (argparse.Namespace): Geparste Kommandozeilenargumente.
        fh (TextIO): Geöffnetes Dateihandle der Logdatei.
        video_dir (Path): Zielverzeichnis für gespeicherte Videos.

    Was passiert:
        1. Starten des Parent-Watchdogs, falls eine Eltern-PID angegeben wurde.
        2. Überprüfung der Verfügbarkeit externer Werkzeuge ('ffmpeg', 'yt-dlp').
        3. Auflösen der Raum-URL, Starten des Downloads und Ausgabe der Erfolgsmeldung.

    Output:
        int: Statuscode (0 bei erfolgreichem Abschluss).
    """
    parent_pid = int(getattr(args, "parent_pid", 0) or 0)
    if parent_pid > 0:
        _start_parent_watchdog(parent_pid, fh)

    if not is_command_available("yt-dlp"):
        raise RuntimeError('Tool fehlt: "yt-dlp"')
    if not is_command_available("ffmpeg"):
        raise RuntimeError('Tool fehlt: "ffmpeg"')

    url = (args.url or "").strip()
    if not url and not args.no_gui:
        url = ask_url() or ""
    if not url:
        raise RuntimeError("Keine URL angegeben.")

    video_url, audio_url = resolve_room_url(url, fh)
    is_chaturbate_room = bool(ROOM_URL_RE.match(url))
    is_room = (
        is_chaturbate_room
        or bool(STRIPCHAT_ROOM_URL_RE.match(url))
        or bool(XHAMSTER_LIVE_ROOM_URL_RE.match(url))
    )
    out_file = download_stream(
        video_url,
        audio_url,
        video_dir,
        fh,
        output_file=getattr(args, "output_file", None),
        is_chaturbate=is_chaturbate_room,
        room_url=url if is_room else None,
    )
    msg = f"Download erfolgreich:\n{out_file}"
    log(msg, fh)
    if not args.no_gui:
        show_info(msg)
    return 0


def run_download_job(
    url: str,
    output_dir: str | Path,
    log_file: str | Path | None = None,
    output_file: str | Path | None = None,
    parent_pid: int = 0,
) -> int:
    """Startet einen Downloadjob programmatisch als Hintergrundprozess ohne GUI.

    Input:
        url (str): Stream- oder Raum-URL.
        output_dir (str | Path): Zielordner für die Aufnahme.
        log_file (str | Path | None, optional): Pfad zur Protokolldatei. Standard ist None.
        output_file (str | Path | None, optional): Expliziter Pfad für die Ausgabedatei. Standard ist None.
        parent_pid (int, optional): PID des überwachenden Hauptprozesses. Standard ist 0.

    Was passiert:
        1. Erstellung der Argumentstruktur und Vorbereitung der Verzeichnisse.
        2. Öffnen der Logdatei für die Aufzeichnung aller FFmpeg- und yt-dlp-Ausgaben.
        3. Ausführen des Downloadprozesses mit automatischer Fehlerprotokollierung.

    Output:
        int: Exitcode (0 bei Erfolg, 1 bei Fehlern).
    """
    args = argparse.Namespace(
        url=url,
        no_gui=True,
        output_dir=str(Path(output_dir).expanduser().resolve()),
        log_file=str(Path(log_file).expanduser().resolve()) if log_file else None,
        output_file=str(Path(output_file).expanduser().resolve()) if output_file else None,
        parent_pid=parent_pid,
    )
    video_dir = Path(args.output_dir)
    script_dir = app_path()
    logs_dir = script_dir / "logs"
    video_dir.mkdir(parents=True, exist_ok=True)
    logs_dir.mkdir(parents=True, exist_ok=True)
    chosen_log_file = Path(args.log_file).expanduser().resolve() if args.log_file else logs_dir / f"dl_cb_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    chosen_log_file.parent.mkdir(parents=True, exist_ok=True)
    with chosen_log_file.open("w", encoding="utf-8") as fh:
        try:
            return run_download_process(args, fh, video_dir)
        except Exception as exc:
            err = f"Fehler: {exc}\nLog: {chosen_log_file}"
            log(err, fh)
            if have_console():
                print(err, file=sys.stderr)
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
