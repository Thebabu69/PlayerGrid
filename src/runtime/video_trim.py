"""Nicht-destruktives Entfernen langer Silence-/Freeze-Intervalle."""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import tempfile
import threading
import uuid
from pathlib import Path
from typing import Any, Iterable

from src.runtime.core import resolve_command, run_supervised_process


DEFAULT_SILENCE_THRESHOLD = 30.0
DEFAULT_FREEZE_THRESHOLD = 120.0
MIN_INTERVAL_SECONDS = 1.0
_TRIM_LOCK = threading.Lock()


def _same_source(event: dict[str, Any], input_path: Path) -> bool:
    """Prüft, ob ein Log-Ereignis zur angegebenen Eingabedatei gehört.

    Input:
        event (dict[str, Any]): Wörterbuch des geloggten Erkennungs-Ereignisses.
        input_path (Path): Dateipfad der Ziel-Videodatei.

    Was passiert:
        1. Extrahieren möglicher Pfadschlüssel ('source', 'input', 'video', 'file', 'path', 'output_file') aus dem Event.
        2. Bildung einer Menge gesuchter Pfaddarstellungen (String, absoluter Pfad, Dateiname).
        3. Exakter String-Vergleich oder Auflösung des Pfads zur Identifikation von Übereinstimmungen.
        4. Rückgabe von True bei Treffer, andernfalls False.

    Output:
        bool: True, wenn das Log-Ereignis der Eingabedatei zugeordnet werden kann, sonst False.
    """
    candidates = (
        event.get("source"),
        event.get("input"),
        event.get("video"),
        event.get("file"),
        event.get("path"),
        event.get("output_file"),
    )
    wanted = {str(input_path), str(input_path.resolve()), input_path.name}
    for value in candidates:
        if not value:
            continue
        text = str(value)
        if text in wanted:
            return True
        try:
            if Path(text).expanduser().resolve() == input_path.resolve():
                return True
        except OSError:
            continue
    return False


def read_detection_events(log_path: Path, input_path: Path) -> list[dict[str, Any]]:
    """Liest gültige Silence-, Freeze- und Standbild-Ereignisse für eine Aufnahme aus einer Logdatei ein.

    Input:
        log_path (Path): Pfad zur JSON-Lines-Logdatei.
        input_path (Path): Pfad der zugehörigen Videodatei zur Filterung.

    Was passiert:
        1. Prüfung der Dateiexistenz von `log_path`.
        2. Zeilenweises Einlesen und Dekodieren der JSON-Objekte.
        3. Filtern nach relevanten Ereignistypen ('silence_detected', 'freeze_detected', 'media_image_detected').
        4. Abgleich mit der Quellendatei via `_same_source` und Sammeln der Treffer.

    Output:
        list[dict[str, Any]]: Gefilterte Liste zutreffender Erkennungs-Ereignisse.
    """
    if not log_path.exists():
        return []
    events: list[dict[str, Any]] = []
    with log_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(event, dict):
                continue
            if event.get("error_type") not in {
                "silence_detected",
                "freeze_detected",
                "media_image_detected",
            }:
                continue
            if not _same_source(event, input_path):
                continue
            events.append(event)
    return events


def events_to_remove_intervals(
    log_path: Path,
    input_path: Path,
    *,
    silence_threshold: float = DEFAULT_SILENCE_THRESHOLD,
    freeze_threshold: float = DEFAULT_FREEZE_THRESHOLD,
    aggressive: bool = False,
    conservative: bool = False,
) -> list[tuple[float, float]]:
    """Liest ein Aufnahme-Log ein und liefert direkt die zu entfernenden Schnittintervalle.

    Input:
        log_path (Path): Pfad zur Aufnahme-Logdatei.
        input_path (Path): Pfad zur Videodatei.
        silence_threshold (float): Mindestdauer für Silence-Intervalle in Sekunden (Standard: 30.0).
        freeze_threshold (float): Mindestdauer für Freeze-Intervalle in Sekunden (Standard: 120.0).
        aggressive (bool): Falls True, werden bereits Intervalle ab 5 Sekunden entfernt.
        conservative (bool): Falls True, werden nur Intervalle ab doppelter Schwelle entfernt.

    Was passiert:
        1. Einlesen relevanter Ereignisse über `read_detection_events`.
        2. Übergabe der Ereignisse und Schwellenwerte an `build_remove_intervals`.
        3. Zusammenführen und Rückgabe der resultierenden Zeitabschnitte.

    Output:
        list[tuple[float, float]]: Liste disjunkter Zeitabschnitte als (start, end) in Sekunden.
    """
    return build_remove_intervals(
        read_detection_events(log_path, input_path),
        silence_threshold=silence_threshold,
        freeze_threshold=freeze_threshold,
        aggressive=aggressive,
        conservative=conservative,
    )


def _event_interval(event: dict[str, Any]) -> tuple[float, float] | None:
    """Normalisiert ein strukturiertes Detection-Event zu einem Start-/Ende-Zeitintervall.

    Input:
        event (dict[str, Any]): Wörterbuch eines Silence-, Freeze- oder Bild-Events.

    Was passiert:
        1. Ermittlung des Ereignistyps ('image', 'freeze' oder 'silence').
        2. Auslesen von Start- und End- bzw. Dauerangaben aus dem Ereigniswörterbuch.
        3. Validierung und Umwandlung der Zeitwerte in Gleitkommazahlen.
        4. Normalisierung der Grenzen (Start <= End) und Filterung von Intervallen unter `MIN_INTERVAL_SECONDS`.

    Output:
        tuple[float, float] | None: Intervall (Start, Ende) in Sekunden oder None bei ungültigen Daten.
    """
    if event.get("error_type") == "media_image_detected":
        kind = "image"
    else:
        kind = "freeze" if event.get("error_type") == "freeze_detected" else "silence"
    start_raw = event.get(f"{kind}_start_seconds", event.get(f"{kind}_start"))
    if start_raw is None:
        return None
    duration_raw = event.get(f"{kind}_duration")
    end_value = event.get(f"{kind}_end_seconds", event.get(f"{kind}_end"))
    try:
        start = float(start_raw)
        if end_value is not None:
            end = float(end_value)
        elif duration_raw is not None:
            end = start + float(duration_raw)
        else:
            return None
    except (TypeError, ValueError):
        return None
    if end < start:
        start, end = end, start
    if end - start < MIN_INTERVAL_SECONDS:
        return None
    return start, end


def build_remove_intervals(
    events: Iterable[dict[str, Any]],
    *,
    silence_threshold: float = DEFAULT_SILENCE_THRESHOLD,
    freeze_threshold: float = DEFAULT_FREEZE_THRESHOLD,
    aggressive: bool = False,
    conservative: bool = False,
) -> list[tuple[float, float]]:
    """Ermittelt und verschmilzt überlappende, zu entfernende Zeitintervalle anhand von Schwellenwerten.

    Input:
        events (Iterable[dict[str, Any]]): Sammlung von Erkennungs-Ereignissen.
        silence_threshold (float): Schwellenwert für Audio-Stille in Sekunden.
        freeze_threshold (float): Schwellenwert für Bild-Einfrieren in Sekunden.
        aggressive (bool): Verkürzt Schwellenwert auf 5.0 Sekunden bei True.
        conservative (bool): Verdoppelt den Schwellenwert bei True.

    Was passiert:
        1. Iteration über Ereignisse und Konvertierung in Zeitintervalle via `_event_interval`.
        2. Bewertung der Dauer gegen die konfigurierten Schwellenwerte (Bild-Ereignisse werden direkt übernommen).
        3. Sortierung aller akzeptierten Intervalle nach Startzeitpunkt.
        4. Verschmelzen überlappender oder aneinandergrenzender Abschnitte zu zusammenhängenden Intervallen.

    Output:
        list[tuple[float, float]]: Liste sortierter und verschmolzener Intervalle (Start, Ende).
    """
    selected: list[tuple[float, float]] = []
    for event in events:
        interval = _event_interval(event)
        if interval is None:
            continue
        if event.get("error_type") == "media_image_detected":
            selected.append(interval)
            continue
        kind = "freeze" if event.get("error_type") == "freeze_detected" else "silence"
        threshold = freeze_threshold if kind == "freeze" else silence_threshold
        start, end = interval
        duration = end - start
        if aggressive:
            keep = duration >= 5.0
        elif conservative:
            keep = duration >= threshold * 2
        else:
            keep = duration >= threshold
        if keep:
            selected.append((start, end))

    merged: list[tuple[float, float]] = []
    for start, end in sorted(selected):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def _run(command: list[str], timeout: float = 3.0) -> subprocess.CompletedProcess[str]:
    """Führt einen FFmpeg-/FFprobe-Befehl überwacht aus mit Timeout-Schutz gegen Deadlocks.

    Input:
        command (list[str]): Auszuführender Befehl samt Parametern als Liste von Strings.
        timeout (float): Maximale Ausführungszeit in Sekunden (Standard: 3.0).

    Was passiert:
        1. Aufruf von `run_supervised_process` mit Ausgabenerfassung, Texterkennung und strikter Fehlerprüfung.
        2. Überwachung des Prozesses gegen Hänger über den definierten Timeout.
        3. Rückgabe des abgeschlossenen Prozessergebnisses.

    Output:
        subprocess.CompletedProcess[str]: Ergebnisobjekt mit stdout und stderr.
    """
    return run_supervised_process(
        command, check=True, text=True, capture_output=True, timeout=timeout
    )


def probe_duration(input_path: Path) -> float:
    """Liest die Gesamtdauer einer Videodatei via ffprobe aus, mit Demuxing-Fallback für unvollständige Dateien.

    Input:
        input_path (Path): Pfad zur zu analysierenden Mediendatei.

    Was passiert:
        1. Validierung des Pfads und Prüfung der Dateiexistenz.
        2. Versuch der Schnellauslesung von Format- und Streamdauer mittels `ffprobe`.
        3. Falls ungültig: Schneller Demux-Scan-Fallback via `ffmpeg -c copy -f null -` zur Ermittlung des letzten Zeitstempels bei unvollständigen Containern.
        4. Rückgabe der ermittelten Dauer in Sekunden oder 0.0 bei Fehlern.

    Output:
        float: Videodauer in Sekunden als Gleitkommazahl (0.0 bei Fehlschlag).
    """
    if not input_path:
        return 0.0
    p = Path(input_path).expanduser().resolve() if not isinstance(input_path, Path) else input_path
    if not p.exists() or not p.is_file():
        return 0.0
    try:
        result = _run(
            [
                resolve_command("ffprobe"),
                "-v",
                "error",
                "-show_entries",
                "format=duration:stream=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(p),
            ],
            timeout=3.0,
        )
        for line in (result.stdout or "").strip().splitlines():
            line = line.strip()
            if line and line != "N/A":
                try:
                    val = float(line)
                    if val > 0 and math.isfinite(val):
                        return val
                except ValueError:
                    pass
    except Exception:
        pass

    # Schneller Demux-Scan-Fallback für unvollständige / unterbrochene MKV/TS-Dateien ohne Header-Dauer
    try:
        ffmpeg_bin = resolve_command("ffmpeg")
        res = run_supervised_process(
            [
                ffmpeg_bin,
                "-v",
                "info",
                "-i",
                str(p),
                "-c",
                "copy",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=3.0,
        )
        matches = re.findall(r"time=(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr or "")
        if matches:
            hours, mins, secs = matches[-1]
            calc_dur = int(hours) * 3600 + int(mins) * 60 + float(secs)
            if calc_dur > 0 and math.isfinite(calc_dur):
                return calc_dur
    except Exception:
        pass

    return 0.0


def _keep_intervals(
    duration: float, remove_intervals: Iterable[tuple[float, float]]
) -> list[tuple[float, float]]:
    """Berechnet die komplementären, zu behaltenden Zeitabschnitte anhand der Schnittliste.

    Input:
        duration (float): Gesamtdauer des Videos in Sekunden.
        remove_intervals (Iterable[tuple[float, float]]): Zu entfernende Zeitintervalle (Start, Ende).

    Was passiert:
        1. Bereinigung und Normalisierung der Entfernungsintervalle (Zahlenbereich, Mindestdauer, Sortierung).
        2. Durchwandern der Timeline von 0.0 bis `duration` über einen Cursor.
        3. Bildung von Behalte-Intervallen für Lücken zwischen den Schnittabschnitten.
        4. Filterung auf Segmente mit einer Mindestlänge von mindestens `MIN_INTERVAL_SECONDS`.

    Output:
        list[tuple[float, float]]: Liste der zu behaltenden Segmente (Start, Ende) in Sekunden.
    """
    normalized: list[tuple[float, float]] = []
    for raw_start, raw_end in remove_intervals:
        try:
            start = float(raw_start)
            end = float(raw_end)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(start) or not math.isfinite(end):
            continue
        if end < start:
            start, end = end, start
        if end - start >= MIN_INTERVAL_SECONDS:
            normalized.append((start, end))

    keep: list[tuple[float, float]] = []
    cursor = 0.0
    for start, end in sorted(normalized):
        start = max(0.0, min(duration, start))
        end = max(0.0, min(duration, end))
        if start > cursor:
            keep.append((cursor, start))
        cursor = max(cursor, end)
    if cursor < duration:
        keep.append((cursor, duration))
    return [(start, end) for start, end in keep if end - start >= MIN_INTERVAL_SECONDS]


def calculate_remove_intervals(
    total_duration: float,
    intervals: list[tuple[float, float]],
    mode: str = "remove",
) -> list[tuple[float, float]]:
    """Berechnet die an _trim_video_impl zu übergebenden Entfernungs-Intervalle.

    Input:
        total_duration (float): Gesamtlaufzeit der Mediendatei in Sekunden.
        intervals (list[tuple[float, float]]): Liste von Schnitt-Intervallen (Start, Ende).
        mode (str): 'remove' (Abschnitte herausschneiden) oder 'keep' (nur Abschnitte behalten).

    Output:
        list[tuple[float, float]]: Bereinigte Liste von Intervallen, die herausgeschnitten werden müssen.
    """
    total = max(0.0, float(total_duration))
    cleaned: list[tuple[float, float]] = []
    for s, e in intervals:
        s = max(0.0, min(total, float(s)))
        e = max(0.0, min(total, float(e)))
        if e < s:
            s, e = e, s
        if e - s >= MIN_INTERVAL_SECONDS:
            cleaned.append((s, e))

    cleaned.sort(key=lambda x: x[0])
    # Verschmelzen überlappender Intervalle
    merged: list[tuple[float, float]] = []
    for s, e in cleaned:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))

    if mode.strip().lower() == "remove":
        return merged

    # Bei 'keep': Invertieren gegen [0.0, total]
    # Zu entfernende Abschnitte sind die Lücken zwischen den Behalte-Intervallen
    removes: list[tuple[float, float]] = []
    cursor = 0.0
    for s, e in merged:
        if s > cursor and (s - cursor) >= MIN_INTERVAL_SECONDS:
            removes.append((cursor, s))
        cursor = max(cursor, e)
    if total - cursor >= MIN_INTERVAL_SECONDS:
        removes.append((cursor, total))
    return removes


def _write_concat_list(path: Path, segments: Iterable[Path]) -> None:
    """Schreibt eine für den FFmpeg-Concat-Demuxer formatierte und escapte Dateiliste.

    Input:
        path (Path): Zieldateipfad der Concat-Textdatei.
        segments (Iterable[Path]): Reihenfolge der zusammenzuführenden Segment-Dateipfade.

    Was passiert:
        1. Maskieren von Hochkommas innerhalb der Pfade für die FFmpeg-Syntax über eine Hilfsfunktion.
        2. Generieren von 'file ...'-Zeilen im Textformat.
        3. Schreiben der Liste im UTF-8-Zeichensatz auf die Festplatte.

    Output:
        None: Erstellt die Textdatei für FFmpeg concat.
    """
    def quote(value: Path) -> str:
        """Maskiert einen Dateipfad sicher für das FFmpeg-Concat-Dateiformat.

        Input:
            value (Path): Zu maskierender Dateipfad.

        Was passiert:
            1. Konvertierung in einen String und Ersetzen von einfachen Hochkommas durch '\\''.
            2. Einfassen des gesamten Strings in einfache Anführungszeichen.

        Output:
            str: Maskierter String für die Concat-Zeile.
        """
        return "'" + str(value).replace("'", "'\\''") + "'"

    path.write_text(
        "".join(f"file {quote(segment)}\n" for segment in segments),
        encoding="utf-8",
    )


def concat_video_parts(parts: list[Path], output_path: Path) -> Path:
    """Fügt mehrere Videoteile verlustfrei über den FFmpeg Concat-Demuxer (-c copy) zusammen.

    Input:
        parts (list[Path]): Geordnete Liste der zusammenzuführenden Videoteile.
        output_path (Path): Zieldateipfad der kombinierten Datei.

    Output:
        Path: Pfad der erzeugten Ausgabedatei.
    """
    existing_parts = [p.resolve() for p in parts if p.is_file() and p.stat().st_size > 0]
    if not existing_parts:
        raise ValueError("Keine gültigen Part-Dateien zum Zusammenfügen vorhanden.")
    if len(existing_parts) == 1:
        # Nur ein Teil: Einfaches Umbenennen/Kopieren
        if existing_parts[0] != output_path.resolve():
            import shutil
            shutil.copy2(existing_parts[0], output_path)
        return output_path

    output_path = output_path.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_target = output_path.with_name(
        f".{output_path.stem}.concat-{os.getpid()}-{uuid.uuid4().hex}{output_path.suffix}"
    )

    with tempfile.TemporaryDirectory(prefix="playergrid-concat-") as tmp_dir:
        concat_file = Path(tmp_dir) / "concat_list.txt"
        _write_concat_list(concat_file, existing_parts)

        cmd = [
            resolve_command("ffmpeg"),
            "-y",
            "-hide_banner",
            "-loglevel", "error",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_file),
            "-c", "copy",
            str(temp_target),
        ]
        _run(cmd, timeout=30.0)

    if not temp_target.is_file() or temp_target.stat().st_size <= 0:
        try:
            temp_target.unlink(missing_ok=True)
        except OSError:
            pass
        raise RuntimeError("FFmpeg konnte die Segmente nicht zusammenfügen.")

    os.replace(temp_target, output_path)
    return output_path


def _trim_video_impl(
    input_path: Path,
    output_path: Path,
    remove_intervals: list[tuple[float, float]],
) -> list[tuple[float, float]]:
    """Schneidet Videosegmente nicht-destruktiv heraus und fügt die verbleibenden Teile verlustfrei zusammen.

    Input:
        input_path (Path): Quellpfad der Videodatei.
        output_path (Path): Zielpfad der neuen, geschnittenen Videodatei.
        remove_intervals (list[tuple[float, float]]): Zu entfernende Zeitintervalle (Start, Ende).

    Was passiert:
        1. Validierung von Ein- und Ausgabepfaden (Existenz, Pfadgleichheit, Zieldateikonflikt).
        2. Ermittlung der Dauer via `probe_duration` und Berechnung der Behalte-Intervalle via `_keep_intervals`.
        3. Erstellung eines temporären Verzeichnisses und verlustfreies Herausschneiden der Segmente via `ffmpeg -c copy`.
        4. Erzeugung der Concat-Liste und Zusammenfügen der Segmente in eine temporäre Datei.
        5. Atomares Verschieben der temporären Zieldatei an den finalen Ausgabepfad via `os.replace`.
        6. Rückgabe der behaltenen Intervalle.

    Output:
        list[tuple[float, float]]: Liste der tatsächlich behaltenen Zeitabschnitte.
    """
    input_path = input_path.expanduser().resolve()
    output_path = output_path.expanduser().resolve()
    if input_path == output_path:
        raise ValueError("Ausgabe darf nicht identisch mit der Eingabedatei sein.")
    if not input_path.is_file():
        raise FileNotFoundError(f"Eingabedatei nicht gefunden: {input_path}")
    if output_path.exists():
        raise FileExistsError(f"Ausgabedatei existiert bereits: {output_path}")
    duration = probe_duration(input_path)
    keep = _keep_intervals(duration, remove_intervals)
    if not keep:
        raise RuntimeError("Nach dem Schnitt bliebe kein gültiges Segment übrig.")

    with tempfile.TemporaryDirectory(prefix="playergrid-trim-") as temp_dir:
        temp_path = Path(temp_dir)
        segments: list[Path] = []
        for index, (start, end) in enumerate(keep):
            segment = temp_path / f"segment-{index:04d}.mkv"
            _run(
                [
                    resolve_command("ffmpeg"),
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-ss",
                    f"{start:.3f}",
                    "-to",
                    f"{end:.3f}",
                    "-i",
                    str(input_path),
                    "-c",
                    "copy",
                    str(segment),
                ]
            )
            segments.append(segment)
        concat_list = temp_path / "filelist.txt"
        _write_concat_list(concat_list, segments)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_output = output_path.with_name(
            f".{output_path.stem}.tmp-{os.getpid()}-{uuid.uuid4().hex}{output_path.suffix}"
        )
        try:
            _run(
                [
                    resolve_command("ffmpeg"),
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(concat_list),
                    "-c",
                    "copy",
                    str(temporary_output),
                ]
            )
            if not temporary_output.is_file() or temporary_output.stat().st_size <= 0:
                raise RuntimeError("FFmpeg erzeugte keine gültige Trim-Ausgabe.")
            os.replace(temporary_output, output_path)
        except Exception:
            try:
                temporary_output.unlink(missing_ok=True)
            except OSError:
                pass
            raise
    return keep


def trim_video(
    input_path: Path,
    output_path: Path,
    remove_intervals: list[tuple[float, float]],
) -> list[tuple[float, float]]:
    """Führt einen threadsicheren Trim-Auftrag unter Sperrschutz aus.

    Input:
        input_path (Path): Quellpfad des Originalvideos.
        output_path (Path): Zielpfad der geschnittenen Datei.
        remove_intervals (list[tuple[float, float]]): Zu entfernende Zeitabschnitte.

    Was passiert:
        1. Erwerb des modulweiten Locks `_TRIM_LOCK` zur Vermeidung paralleler Ressourcenkonflikte.
        2. Delegation der Ausführung an `_trim_video_impl`.
        3. Freigabe des Locks und Rückgabe der behaltenen Segmente.

    Output:
        list[tuple[float, float]]: Liste der im Video verbliebenen Segmente.
    """
    with _TRIM_LOCK:
        return _trim_video_impl(input_path, output_path, remove_intervals)


def _format_intervals(intervals: Iterable[tuple[float, float]]) -> str:
    """Formatiert eine Liste von Schnittintervallen für die CLI- oder Log-Ausgabe.

    Input:
        intervals (Iterable[tuple[float, float]]): Sammlung von Zeitabschnitten (Start, Ende).

    Was passiert:
        1. Formatieren jedes Intervalls auf drei Nachkommastellen ('start-ends').
        2. Verbinden der Intervalle mit Kommas oder Rückgabe von 'keine' bei leerer Liste.

    Output:
        str: Formatierter Intervall-String.
    """
    return ", ".join(f"{start:.3f}-{end:.3f}s" for start, end in intervals) or "keine"


def main(argv: list[str] | None = None) -> int:
    """Verarbeitet CLI-Argumente zur Vorschau oder Durchführung des Videoschnitts.

    Input:
        argv (list[str] | None): Optionale Befehlszeilenargumente (Standard: sys.argv).

    Was passiert:
        1. Parsen der Argumente (--input, --log, --output, Schwellenwerte, Flags).
        2. Validierung gegenseitig ausschließender Optionen (--aggressive vs. --conservative).
        3. Einlesen der Erkennungs-Events und Bilden der Schnittintervalle.
        4. Ausgabe der berechneten Intervalle; bei --preview oder --dry-run Beendigung mit Code 0.
        5. Durchführung des eigentlichen Schnitts über `trim_video` und Rückgabe des Statuscodes.

    Output:
        int: Prozess-Exit-Code (0 bei Erfolg).
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--log", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--silence-threshold", type=float, default=DEFAULT_SILENCE_THRESHOLD)
    parser.add_argument("--freeze-threshold", type=float, default=DEFAULT_FREEZE_THRESHOLD)
    parser.add_argument("--aggressive", action="store_true")
    parser.add_argument("--conservative", action="store_true")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.aggressive and args.conservative:
        parser.error("--aggressive und --conservative schließen sich aus.")

    events = read_detection_events(args.log, args.input)
    intervals = build_remove_intervals(
        events,
        silence_threshold=args.silence_threshold,
        freeze_threshold=args.freeze_threshold,
        aggressive=args.aggressive,
        conservative=args.conservative,
    )
    print(f"Entfernen: {_format_intervals(intervals)}")
    if args.preview or args.dry_run:
        return 0
    if args.output is None:
        parser.error("--output ist ohne --dry-run/--preview erforderlich.")
    if not args.input.exists():
        parser.error(f"Eingabedatei nicht gefunden: {args.input}")
    trim_video(args.input, args.output, intervals)
    print(f"Geschrieben: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
