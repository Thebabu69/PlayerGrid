# src/runtime/video_converter.py
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

from .core import (
    append_runtime_log,
    is_command_available,
    resolve_command,
    run_supervised_process,
)

logger = logging.getLogger(__name__)


def probe_video_metadata(video_path: Path) -> dict[str, Any]:
    """Liest Auflösung (Breite und Höhe) einer Videodatei via ffprobe aus.

    Input:
        video_path (Path): Dateipfad zur zu analysierenden Videodatei.

    Was passiert:
        1. Prüfung, ob die Videodatei existiert und ob `ffprobe` verfügbar ist.
        2. Ausführung von `ffprobe` im JSON-Format zur Ermittlung der Stream-Eigenschaften.
        3. Parsen der Stream-Informationen, Auffinden des ersten Videostreams und Extrahieren von Breite und Höhe.
        4. Rückgabe des Wörterbuchs mit 'width' und 'height' (oder Nullen bei Fehlern).

    Output:
        dict[str, Any]: Wörterbuch mit den Schlüsseln 'width' und 'height' (Ganzzahlen).
    """
    if not video_path.exists():
        return {"width": 0, "height": 0}

    if is_command_available("ffprobe"):
        cmd = [
            resolve_command("ffprobe"),
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_streams",
            str(video_path),
        ]
        try:
            res = run_supervised_process(
                cmd, capture_output=True, text=True, timeout=10, check=True
            )
            data = json.loads(res.stdout)
            for stream in data.get("streams", []):
                if stream.get("codec_type") == "video":
                    w = int(stream.get("width", 0) or 0)
                    h = int(stream.get("height", 0) or 0)
                    if w > 0 and h > 0:
                        return {"width": w, "height": h}
        except Exception:
            pass

    return {"width": 0, "height": 0}


def is_nvenc_available() -> bool:
    """Prüft, ob NVIDIA NVENC Hardware-Beschleunigung (h264_nvenc) in ffmpeg verfügbar ist.

    Input:
        Keine.

    Was passiert:
        1. Prüfung der Verfügbarkeit des Befehls `ffmpeg`.
        2. Ausführung von `ffmpeg -encoders` zur Ermittlung aller registrierten Encoder.
        3. Suche nach der Zeichenkette 'h264_nvenc' in der Befehlsausgabe.
        4. Rückgabe von True bei gefundener Unterstützung, andernfalls False.

    Output:
        bool: True, wenn der NVENC H.264 Encoder vorhanden ist, sonst False.
    """
    if not is_command_available("ffmpeg"):
        return False
    try:
        res = run_supervised_process(
            [resolve_command("ffmpeg"), "-encoders"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return "h264_nvenc" in res.stdout
    except Exception:
        return False


def convert_4k_to_2k(
    input_path: Path, output_path: Path | None = None
) -> Path:
    """Konvertiert 4K-Videos (>=2160p) automatisch in 2K (1440p) via NVIDIA NVENC oder CPU-Fallback.

    Input:
        input_path (Path): Quellpfad der zu überprüfenden und ggf. herunterzurechnenden Videodatei.
        output_path (Path | None): Optionaler Zielpfad; bei None wird in-place über eine temporäre Datei konvertiert.

    Was passiert:
        1. Überprüfung der Dateiexistenz und Auslesen der Auflösung via `probe_video_metadata`.
        2. Vorzeitiger Abbruch und Rückgabe von `input_path`, wenn Höhe < 2160 und Breite < 3840 (kein 4K).
        3. Festlegung von Ziel- und temporären Dateipfaden sowie Encoder-Parametern (NVENC bevorzugt, CPU-Fallback).
        4. Transkodierung des Videostreams auf 1440p (`scale=-2:1440`) bei verlustfreiem Audio-Passthrough (`-c:a copy`) mit reduzierter Prozesspriorität unter Windows.
        5. Bei In-Place-Ersetzung: Erstellung eines Backups, atomare Umbenennung und Bereinigung temporärer Dateien.
        6. Fehlerbehandlung mit Rollback, Protokollierung über `append_runtime_log` und Rückgabe des Pfads.

    Output:
        Path: Pfad zur konvertierten Zieldatei oder Quellpfad bei Abbruch bzw. Fehlern.
    """
    input_path = Path(input_path).expanduser().resolve()
    if not input_path.exists():
        return input_path

    meta = probe_video_metadata(input_path)
    height = meta.get("height", 0)
    width = meta.get("width", 0)

    # Wenn kein 4K (Höhe < 2160 und Breite < 3840), unberührt lassen
    if height < 2160 and width < 3840:
        return input_path

    use_temp = output_path is None or output_path == input_path
    if output_path is None:
        target_path = input_path.with_name(
            f"{input_path.stem}_2k{input_path.suffix}"
        )
    else:
        target_path = Path(output_path).expanduser().resolve()

    temp_target = (
        target_path.with_name(f"{target_path.stem}_tmp{target_path.suffix}")
        if use_temp
        else target_path
    )

    use_nvenc = is_nvenc_available()

    if use_nvenc:
        video_codec_args = [
            "-c:v",
            "h264_nvenc",
            "-preset",
            "p4",
            "-cq",
            "24",
        ]
    else:
        video_codec_args = [
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "23",
        ]

    cmd = [
        resolve_command("ffmpeg"),
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(input_path),
        "-vf",
        "scale=-2:1440",
        *video_codec_args,
        "-c:a",
        "copy",
        str(temp_target),
    ]

    run_kwargs: dict[str, Any] = {"check": True, "timeout": 1800}
    if os.name == "nt":
        # BELOW_NORMAL_PRIORITY_CLASS (0x00004000) verhindert, dass ffmpeg die
        # GPU/CPU/Festplatte vor laufenden Player-Wiedergaben im Grid blockiert.
        run_kwargs["creationflags"] = 0x00004000

    try:
        try:
            run_supervised_process(cmd, **run_kwargs)
        except Exception as exc:
            if not use_nvenc:
                raise
            cpu_args = ["-c:v", "libx264", "-preset", "fast", "-crf", "23"]
            cpu_cmd = cmd[:]
            codec_start = cpu_cmd.index("-c:v")
            cpu_cmd[codec_start:codec_start + 6] = cpu_args
            append_runtime_log(
                "system_resilience",
                "convert_4k_downscale_fallback_cpu",
                output_file=str(input_path),
                error=str(exc),
            )
            run_supervised_process(cpu_cmd, **run_kwargs)
        if use_temp and temp_target.exists():
            # Ersetze die ursprüngliche 4K Datei durch die 2K Datei
            backup_path = input_path.with_suffix(".4k_bak")
            try:
                if backup_path.exists():
                    backup_path.unlink(missing_ok=True)
                input_path.rename(backup_path)
                try:
                    temp_target.rename(input_path)
                except Exception as replace_exc:
                    if backup_path.exists() and not input_path.exists():
                        try:
                            backup_path.rename(input_path)
                        except Exception:
                            pass
                    raise replace_exc
                backup_path.unlink(missing_ok=True)
                return input_path
            except Exception as rename_exc:
                append_runtime_log(
                    "system_resilience",
                    "convert_4k_downscale_failed",
                    output_file=str(input_path),
                    error=f"Dateiersetzung fehlgeschlagen: {rename_exc}",
                )
                if temp_target.exists():
                    return temp_target
        return target_path
    except Exception as exc:
        if temp_target.exists():
            temp_target.unlink(missing_ok=True)
        append_runtime_log(
            "system_resilience",
            "convert_4k_downscale_failed",
            output_file=str(input_path),
            error=str(exc),
        )
        logger.warning("4K->2K Konvertierung fehlgeschlagen: %s", exc)
        return input_path
