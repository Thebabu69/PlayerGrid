from __future__ import annotations

import re
import subprocess
import threading
import time
from collections import deque
from pathlib import Path
from urllib.parse import urljoin
from .core import assign_process_to_kill_job, is_command_available, resolve_command  # noqa: F401
from .dl_cb import (
    freezedetect_filter,
    parse_and_log_freeze_events,
    silencedetect_filter,
    parse_and_log_silence_events,
)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)


from src.runtime.download_strategy import load_playlist_text as _load_playlist_text


def _parse_hls_attrs(line: str) -> dict[str, str]:
    """Parst HLS-Tag-Attribute (z. B. aus #EXT-X-STREAM-INF) unter Berücksichtigung von Anführungszeichen.

    Input:
        line (str): Textzeile mit HLS-Tag und Attribut-Schlüssel-Wert-Paaren.

    Was passiert:
        1. Abtrennen des Tag-Präfixes vor dem ersten Doppelpunkt.
        2. Extrahieren aller Schlüssel-Wert-Segmente via Regex unter Schutz von Strings in Anführungszeichen.
        3. Aufspalten nach dem Gleichheitszeichen und Entfernen umschließender Anführungszeichen und Leerzeichen.
        4. Rückgabe des Attribut-Wörterbuchs.

    Output:
        dict[str, str]: Wörterbuch mit geparsten Attributen (z. B. BANDWIDTH, RESOLUTION, URI).
    """
    attrs: dict[str, str] = {}
    payload = line.split(":", 1)[1] if ":" in line else line
    for part in re.findall(r'(?:[^,"]+|"[^"]*")+', payload):
        if "=" not in part:
            continue
        key, value = part.split("=", 1)
        attrs[key.strip()] = value.strip().strip('"')
    return attrs


def select_from_master(master_url: str) -> tuple[str, str | None]:
    """Wählt aus einer HLS-Master-Playlist die beste Video-Variante und den zugehörigen Audio-Stream aus.

    Input:
        master_url (str): Absolute URL zur HLS-Master-Playlist (.m3u8).

    Was passiert:
        1. Herunterladen des Playlist-Texts via `_load_playlist_text` und zeilenweises Parsen.
        2. Extrahieren von Audio-Tracks (`#EXT-X-MEDIA:TYPE=AUDIO`) und Video-Varianten (`#EXT-X-STREAM-INF`).
        3. Filterung nach hoher Auflösung (>=1080p bevorzugt) und Auswahl der Variante mit höchster Bandbreite.
        4. Zuordnung des passenden Audio-Streams über die AUDIO-Gruppen-ID, Standard- oder Autoselect-Flags.
        5. Rückgabe der absoluten URLs für Video- und Audiostreams.

    Output:
        tuple[str, str | None]: 2-Tupel bestehend aus (video_variant_url, audio_variant_url_oder_none).
    """
    lines = [
        line.strip()
        for line in _load_playlist_text(master_url).splitlines()
        if line.strip()
    ]
    audio_tracks: list[dict[str, str]] = []
    variants: list[dict[str, str | int]] = []

    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("#EXT-X-MEDIA:") and "TYPE=AUDIO" in line:
            attrs = _parse_hls_attrs(line)
            uri = attrs.get("URI")
            if uri:
                audio_tracks.append(
                    {
                        "group_id": attrs.get("GROUP-ID", ""),
                        "default": attrs.get("DEFAULT", ""),
                        "autoselect": attrs.get("AUTOSELECT", ""),
                        "uri": urljoin(master_url, uri),
                    }
                )
            index += 1
            continue
        if (
            line.startswith("#EXT-X-STREAM-INF:")
            and index + 1 < len(lines)
            and not lines[index + 1].startswith("#")
        ):
            attrs = _parse_hls_attrs(line)
            try:
                bandwidth = int(attrs.get("BANDWIDTH", "0") or 0)
            except ValueError:
                bandwidth = 0
            res = attrs.get("RESOLUTION", "")
            height = 0
            if "x" in res.lower():
                try:
                    height = int(res.lower().split("x")[1])
                except ValueError:
                    height = 0
            variants.append(
                {
                    "bandwidth": bandwidth,
                    "height": height,
                    "audio_group": attrs.get("AUDIO", ""),
                    "uri": urljoin(master_url, lines[index + 1]),
                }
            )
            index += 2
            continue
        index += 1

    if not variants:
        raise RuntimeError("Keine Varianten in Master-Playlist gefunden.")

    filtered_variants = [
        v for v in variants if int(v.get("height", 0)) >= 1080 or int(v.get("height", 0)) == 0
    ]
    candidate_variants = filtered_variants or variants

    selected_variant = max(candidate_variants, key=lambda item: int(item["bandwidth"]))
    group_matches = [
        t for t in audio_tracks if t["group_id"] == selected_variant["audio_group"]
    ]
    selected_audio = (
        next((t for t in group_matches if t["default"] == "YES"), None)
        or next((t for t in group_matches if t["autoselect"] == "YES"), None)
        or (group_matches[0] if group_matches else None)
        or next((t for t in audio_tracks if t["default"] == "YES"), None)
        or (audio_tracks[0] if audio_tracks else None)
    )
    return str(selected_variant["uri"]), (
        selected_audio["uri"] if selected_audio else None
    )
    
def download_master_playlist_async(
    master_url: str, 
    output_file: str | Path, 
    ui_tracker: dict | None = None,
    ffmpeg_path: str | None = None,
    stall_timeout: float = 30.0,
) -> Path:
    """Führt einen asynchronen, gedrosselten HLS-Download via FFmpeg mit Stall-Watchdog und Live-UI-Tracking aus.

    Input:
        master_url (str): HLS-Master-Playlist-URL.
        output_file (str | Path): Ziel-Dateipfad für das aufgenommene Video.
        ui_tracker (dict | None): Optionales Wörterbuch für Statusmeldungen an die Benutzeroberfläche.
        ffmpeg_path (str | None): Optionaler Pfad zum ffmpeg-Binary (sonst automatisch ermittelt).
        stall_timeout (float): Zeitspanne in Sekunden ohne Stream-Aktivität bis zum Abbruch (Standard: 30.0).

    Was passiert:
        1. Auflösen der Master-Playlist in Video- und Audiostreams via `select_from_master`.
        2. Aufbau der FFmpeg-Befehlszeile mit Stream-Merging, Freeze-/Silence-Erkennungsfiltern und Timeout-Schutz.
        3. Starten des FFmpeg-Subprozesses im Hintergrund mit Zuordnung zum Windows-Kill-Job.
        4. Initialisierung eines Watchdog-Hintergrundthreads zur Überwachung von Dateigrößenänderungen und Stall-Erkennung.
        5. Zeilenweises Auslesen von `stderr` im Haupt-Download-Thread, Aktualisierung des `ui_tracker` im gedrosselten 1-Sekunden-Takt.
        6. Nach Beendigung des Streams: Auswertung der Freeze- und Silence-Ereignisse über Parserfunktionen.

    Output:
        Path: Absoluter Pfad zur erfolgreich heruntergeladenen Videodatei.
    """
    if ui_tracker is None:
        ui_tracker = {}
    
    # 1. Deine originale Vorbereitung & Playlist-Auswahl bleibt exakt gleich
    video_url, audio_url = select_from_master(master_url)
    target = Path(output_file).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    
    # FFmpeg-Command mit Socket-Timeout (-rw_timeout 15000000)
    command = [
        ffmpeg_path or resolve_command("ffmpeg"),
        "-hide_banner",
        "-loglevel", "info",
        "-y",
        "-rw_timeout", "15000000",
        "-fflags", "+genpts+discardcorrupt",
        "-i", video_url,
    ]
    if audio_url:
        command.extend(["-rw_timeout", "15000000", "-i", audio_url, "-map", "0:v:0", "-map", "1:a:0", "-af", "aresample=async=1000:min_hard_comp=0.100000:first_pts=0"])
        command.extend(["-avoid_negative_ts", "make_zero", "-c:v", "copy", "-c:a", "aac", "-movflags", "+frag_keyframe+empty_moov+default_base_moof", str(target)])
    else:
        command.extend(["-map", "0:v:0", "-map", "0:a:0?"])
        command.extend(["-avoid_negative_ts", "make_zero", "-c", "copy", "-movflags", "+frag_keyframe+empty_moov+default_base_moof", str(target)])
        
    command.extend(["-map", "0:v:0", "-vf", freezedetect_filter(), "-f", "null", "-"])
    command.extend(["-map", "0:a:0?", "-af", silencedetect_filter(), "-f", "null", "-"])

    # 2. Popen statt run(), um den Stream live zu lesen (kein GUI-Freeze!)
    ui_tracker["status"] = "Verbinde mit HLS-Stream..."
    
    # FFmpeg schreibt seine "-loglevel info" Ausgaben auf stderr!
    process = None
    watchdog_thread = None
    watchdog_stop = threading.Event()
    stall_detected = threading.Event()

    try:
        process = subprocess.Popen(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        try:
            assign_process_to_kill_job(process)
        except Exception:
            pass

        accumulated_stderr: deque[str] = deque(maxlen=2000)
        last_ui_update = time.time()
        initial_size = 0
        if target.exists():
            try:
                initial_size = target.stat().st_size
            except OSError:
                initial_size = 0
        last_activity = {"time": time.time(), "size": initial_size}

        if stall_timeout > 0:
            watchdog_interval = min(0.5, max(0.05, stall_timeout / 2.0))

            def _watchdog_worker():
                """Überwacht das Dateiwachstum im Hintergrund und bricht FFmpeg bei Stream-Stall ab.

                Input:
                    Keine (Thread-Target-Funktion).

                Was passiert:
                    1. Periodisches Prüfen der Zieldateigröße im Intervall von `watchdog_interval`.
                    2. Aktualisierung des Aktivitätszeitstempels bei Größenzuwachs.
                    3. Signalisierung eines Stalls und sofortiger Prozessabbruch (`kill`), wenn die Inaktivität `stall_timeout` überschreitet.

                Output:
                    None: Beendet den Watchdog-Thread.
                """
                while not watchdog_stop.wait(timeout=watchdog_interval):
                    try:
                        if target.exists():
                            try:
                                current_size = target.stat().st_size
                            except OSError:
                                current_size = last_activity["size"]
                            if current_size > last_activity["size"]:
                                last_activity["size"] = current_size
                                last_activity["time"] = time.time()
                        now = time.time()
                        if now - last_activity["time"] > stall_timeout:
                            stall_detected.set()
                            try:
                                if callable(getattr(process, "kill", None)):
                                    process.kill()
                            except Exception:
                                pass
                            try:
                                stderr_pipe = getattr(process, "stderr", None)
                                if stderr_pipe and not getattr(stderr_pipe, "closed", False):
                                    close_fn = getattr(stderr_pipe, "close", None)
                                    if callable(close_fn):
                                        close_fn()
                            except Exception:
                                pass
                            break
                    except Exception:
                        pass

            watchdog_thread = threading.Thread(
                target=_watchdog_worker, daemon=True, name="hls_stall_watchdog"
            )
            watchdog_thread.start()

        # Zeilenweise Auswertung im Hintergrund-Thread
        while True:
            stderr_pipe = getattr(process, "stderr", None)
            line = stderr_pipe.readline() if stderr_pipe else ""  # type: ignore
            if not line and (process is None or process.poll() is not None):
                break
            if stall_detected.is_set():
                break
                
            if line:
                accumulated_stderr.append(line)
                lower_line = line.lower()
                if "opening '" in lower_line and any(
                    ext in lower_line for ext in (".ts", ".m4s", ".mp4", ".aac", "segment")
                ):
                    last_activity["time"] = time.time()
                
                # UI-SCHUTZ: Maximal alle 1.0 Sekunden die Flet-UI füttern
                now = time.time()
                if now - last_ui_update > 1.0:
                    try:
                        size_mb = (
                            target.stat().st_size / (1024 * 1024)
                            if target.exists()
                            else 0.0
                        )
                    except OSError:
                        size_mb = 0.0
                    
                    # Prüfe live, ob im Log gerade ein Freeze/Silence auftaucht
                    if "freeze" in lower_line:
                        ui_tracker["status"] = f"⚠️ Standbild erkannt! ({size_mb:.1f} MB)"
                    elif "silence" in lower_line:
                        ui_tracker["status"] = f"🔇 Ton-Aussetzer! ({size_mb:.1f} MB)"
                    else:
                        ui_tracker["status"] = f"Aufnahme läuft: {size_mb:.1f} MB"
                        
                    last_ui_update = now
    finally:
        watchdog_stop.set()
        if watchdog_thread is not None and watchdog_thread.is_alive():
            try:
                watchdog_thread.join(timeout=1.0)
            except Exception:
                pass
        if process is not None:
            try:
                poll_fn = getattr(process, "poll", None)
                kill_fn = getattr(process, "kill", None)
                wait_fn = getattr(process, "wait", None)

                if callable(poll_fn) and poll_fn() is None:
                    if callable(kill_fn):
                        kill_fn()
                if callable(wait_fn):
                    try:
                        wait_fn(timeout=1.0)
                    except Exception:
                        pass
            except Exception:
                pass
            stderr_pipe = getattr(process, "stderr", None)
            if stderr_pipe and not getattr(stderr_pipe, "closed", False):
                close_fn = getattr(stderr_pipe, "close", None)
                if callable(close_fn):
                    try:
                        close_fn()
                    except Exception:
                        pass

    if stall_detected.is_set():
        ui_tracker["status"] = "Abbruch (HLS-Stream Stall/Timeout)"
        raise RuntimeError("HLS-Download abgebrochen: Stream gestoppt (Stall-Watchdog 30s).")

    if process is None:
        ui_tracker["status"] = "FFmpeg nicht gestartet"
        raise RuntimeError("ffmpeg-Prozess konnte nicht gestartet werden.")

    # Nach Beendigung des Streams: Auswertung deiner originalen Callbacks
    full_stderr_text = "".join(accumulated_stderr)
    rc = process.poll()
    
    if rc != 0:
        ui_tracker["status"] = "FFmpeg abgebrochen"
        raise RuntimeError(f"ffmpeg ist mit ExitCode {rc} fehlgeschlagen.")

    try:
        # Hier übergibst du den gesammelten Text an deine originalen Parser
        parse_and_log_freeze_events(full_stderr_text, str(target), runner="hls_download")
        parse_and_log_silence_events(full_stderr_text, str(target), runner="hls_download")
        ui_tracker["status"] = "Fertig geladen!"
    except RuntimeError:
        ui_tracker["status"] = "Abbruch (Freeze/Silence Limit)"
        if target.exists():
            try:
                suspect_target = target.with_name(f"{target.stem}.suspect{target.suffix}")
                target.replace(suspect_target)
            except OSError:
                pass
        raise

    return target


def download_master_playlist(
    master_url: str,
    output_file: str | Path,
    ffmpeg_path: str | None = None,
    stall_timeout: float = 30.0,
) -> Path:
    """Synchroner und headless-tauglicher Wrapper für den HLS-Master-Playlist-Download.

    Input:
        master_url (str): Absolute URL der HLS-Master-Playlist.
        output_file (str | Path): Zielpfad für das aufgenommene Video.
        ffmpeg_path (str | None): Optionaler Pfad zum ffmpeg-Binary.
        stall_timeout (float): Timeout für Stream-Inaktivität in Sekunden (Standard: 30.0).

    Was passiert:
        1. Aufruf von `download_master_playlist_async` mit einem leeren UI-Tracker-Wörterbuch.
        2. Durchführung des Downloads und Rückgabe des Zielpfads.

    Output:
        Path: Absoluter Pfad zur gespeicherten Videodatei.
    """
    return download_master_playlist_async(
        master_url,
        output_file,
        ui_tracker={},
        ffmpeg_path=ffmpeg_path,
        stall_timeout=stall_timeout,
    )
