from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

log = logging.getLogger("app.media_backend")


def source_from_local_path(raw_path: str) -> str:
    """Convert a picked local media path into a normalized file URI."""
    return Path(raw_path).expanduser().resolve().as_uri()


def normalize_http_url(value: str) -> str:
    """Validate and normalize a remote HTTP(S) media URL."""
    candidate = value.strip()
    if candidate and "://" not in candidate:
        candidate = f"https://{candidate}"
    parsed = urlparse(candidate)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Bitte eine gültige http- oder https-URL eingeben.")
    return candidate


def is_hls_url(url: str) -> bool:
    """Return whether a URL points to an HLS playlist by its path suffix."""
    return urlparse(url).path.lower().endswith((".m3u8", ".m3u"))


def _source_path(source: str) -> Path | None:
    source = source.strip()
    parsed = urlparse(source)
    if parsed.scheme.lower() == "file":
        raw_path = unquote(parsed.path)
        if os.name == "nt" and raw_path.startswith("/") and len(raw_path) > 2 and raw_path[2] == ":":
            raw_path = raw_path[1:]
        if parsed.netloc:
            raw_path = f"//{parsed.netloc}{raw_path}"
        return Path(raw_path)

    # urlparse treats a Windows drive letter as a URI scheme.
    is_windows_drive = len(parsed.scheme) == 1 and len(source) > 2 and source[1] == ":"
    if parsed.scheme and not is_windows_drive:
        return None
    return Path(unquote(source))


def is_growing_mkv_source(source: str) -> bool:
    """Return whether a source points to an MKV file or an MKV partial file."""
    path = _source_path(source)
    return bool(path and path.name.lower().endswith((".mkv", ".mkv.part")))


def _probe_duration_seconds(ffprobe: str, path: Path) -> float:
    """Read a growing Matroska file's currently available duration with ffprobe."""
    if not path.is_file():
        return 0.0

    command = [ffprobe, "-v", "error"]
    if path.name.lower().endswith(".mkv.part"):
        command.extend(["-f", "matroska"])
    command.extend(
        [
            "-show_entries",
            "format=duration:stream=duration",
            "-of",
            "json",
            str(path),
        ]
    )
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            creationflags=0x08000000 if os.name == "nt" else 0,
        )
        if result.returncode != 0:
            log.debug("ffprobe could not read growing media (exit=%s)", result.returncode)
            return 0.0
        payload = json.loads(result.stdout or "{}")
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as error:
        log.debug("ffprobe duration probe failed (%s)", type(error).__name__)
        return 0.0

    candidates: list[float] = []
    raw_values = [payload.get("format", {}).get("duration")]
    raw_values.extend(stream.get("duration") for stream in payload.get("streams", []))
    for raw_value in raw_values:
        try:
            value = float(raw_value)
        except (TypeError, ValueError):
            continue
        if value > 0:
            candidates.append(value)
    return max(candidates, default=0.0)


async def monitor_growing_media_duration(
    video: Any,
    *,
    source: str,
    is_active: Callable[[], bool],
    on_duration: Callable[[float], None],
    enable_ffprobe: bool = True,
    interval_seconds: float = 5.0,
) -> None:
    """Poll player duration and optionally ffprobe for a growing MKV source.

    Flet's duration-change event provides push updates. This slower poll is a
    fallback for growing files whose player backend does not report changes.
    """
    path = _source_path(source) if is_growing_mkv_source(source) else None
    if path is None:
        return
    ffprobe = (
        shutil.which(os.environ.get("FFPROBE_PATH", "ffprobe"))
        if enable_ffprobe
        else None
    )
    if enable_ffprobe and ffprobe is None:
        log.warning("ffprobe not found; using player duration polling only")

    last_duration = 0.0
    interval = max(0.5, float(interval_seconds))

    while is_active():
        candidates: list[float] = []
        try:
            duration = await video.get_duration()
            seconds = max(0.0, float(duration.in_microseconds) / 1_000_000)
            if seconds > 0:
                candidates.append(seconds)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.debug("Player duration is not available yet", exc_info=True)

        if ffprobe is not None:
            probed = await asyncio.to_thread(_probe_duration_seconds, ffprobe, path)
            if probed > 0:
                candidates.append(probed)

        current_duration = max(candidates, default=0.0)
        if current_duration > last_duration:
            last_duration = current_duration
            on_duration(current_duration)

        await asyncio.sleep(interval)
