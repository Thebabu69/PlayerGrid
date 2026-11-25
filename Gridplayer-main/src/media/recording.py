from __future__ import annotations

import asyncio
import shutil
import tempfile
from datetime import datetime
from pathlib import Path


RING_SEGMENT_SECONDS = 60
RING_SEGMENT_COUNT = 31  # one segment may be in progress while the last 30 are saved
RING_BUFFER_MINUTES = 30


def _ffmpeg_path() -> str:
    executable = shutil.which("ffmpeg")
    if executable is None:
        raise RuntimeError(
            "FFmpeg wurde nicht gefunden. Installiere FFmpeg und stelle sicher, "
            "dass ffmpeg im PATH verfügbar ist."
        )
    return executable


async def _run_ffmpeg(*arguments: str) -> None:
    executable = _ffmpeg_path()
    process = await asyncio.create_subprocess_exec(
        executable,
        "-hide_banner",
        "-loglevel",
        "error",
        *arguments,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        _, stderr = await process.communicate()
    except asyncio.CancelledError:
        process.terminate()
        await process.wait()
        raise
    if process.returncode:
        detail = (stderr or b"").decode("utf-8", errors="replace").strip()
        raise RuntimeError(detail[-1000:] or f"FFmpeg wurde mit Code {process.returncode} beendet.")


async def download_hls_vod(url: str, destination: Path) -> None:
    """Remux a finite HLS playlist to Matroska without re-encoding."""
    temporary = destination.with_name(f"{destination.stem}.part{destination.suffix}")
    temporary.unlink(missing_ok=True)
    try:
        await _run_ffmpeg(
            "-y",
            "-i",
            url,
            "-map",
            "0:v?",
            "-map",
            "0:a?",
            "-c",
            "copy",
            "-f",
            "matroska",
            str(temporary),
        )
        if not temporary.is_file() or temporary.stat().st_size == 0:
            raise RuntimeError("FFmpeg hat keine Videodaten gespeichert.")
        temporary.replace(destination)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


class RecordingService:
    """Desktop FFmpeg recording and a rolling 30-minute MPEG-TS buffer."""

    def __init__(self):
        self.record_process: asyncio.subprocess.Process | None = None
        self.record_temporary: Path | None = None
        self.record_destination: Path | None = None
        self.ring_process: asyncio.subprocess.Process | None = None
        self.ring_directory: Path | None = None

    @property
    def is_recording(self) -> bool:
        return self.record_process is not None and self.record_process.returncode is None

    @property
    def is_buffering(self) -> bool:
        return self.ring_process is not None and self.ring_process.returncode is None

    async def start_recording(self, source: str, destination: Path) -> None:
        if self.is_recording:
            raise RuntimeError("Es läuft bereits eine Aufnahme.")
        executable = _ffmpeg_path()
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(f"{destination.stem}.part{destination.suffix}")
        temporary.unlink(missing_ok=True)
        self.record_destination = destination
        self.record_temporary = temporary
        self.record_process = await asyncio.create_subprocess_exec(
            executable,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            source,
            "-map",
            "0:v?",
            "-map",
            "0:a?",
            "-c",
            "copy",
            "-f",
            "matroska",
            str(temporary),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )

    async def stop_recording(self) -> Path | None:
        process = self.record_process
        destination = self.record_destination
        temporary = self.record_temporary
        self.record_process = None
        self.record_destination = None
        self.record_temporary = None
        if process is None:
            return None
        await self._stop_process(process)
        if temporary is None or destination is None:
            return None
        if process.returncode not in (0, None):
            temporary.unlink(missing_ok=True)
            raise RuntimeError(f"Die Aufnahme wurde mit FFmpeg-Code {process.returncode} beendet.")
        if not temporary.is_file() or temporary.stat().st_size == 0:
            temporary.unlink(missing_ok=True)
            raise RuntimeError("Es wurden keine Videodaten aufgenommen.")
        temporary.replace(destination)
        return destination

    async def start_ring_buffer(self, source: str, directory: Path) -> None:
        if self.is_buffering:
            raise RuntimeError("Der Ringspeicher läuft bereits.")
        executable = _ffmpeg_path()
        directory.mkdir(parents=True, exist_ok=True)
        for old_segment in directory.glob("segment_*.ts"):
            old_segment.unlink(missing_ok=True)
        self.ring_directory = directory
        self.ring_process = await asyncio.create_subprocess_exec(
            executable,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            source,
            "-map",
            "0:v?",
            "-map",
            "0:a?",
            "-c",
            "copy",
            "-f",
            "segment",
            "-segment_time",
            str(RING_SEGMENT_SECONDS),
            "-segment_wrap",
            str(RING_SEGMENT_COUNT),
            "-reset_timestamps",
            "1",
            "-segment_format",
            "mpegts",
            str(directory / "segment_%03d.ts"),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )

    async def stop_ring_buffer(self) -> None:
        process = self.ring_process
        self.ring_process = None
        await self._stop_process(process)

    async def save_ring_buffer(self, destination: Path) -> Path:
        directory = self.ring_directory
        if directory is None:
            raise RuntimeError("Der Ringspeicher wurde noch nicht gestartet.")
        segments = list(directory.glob("segment_*.ts"))
        segments.sort(key=lambda item: item.stat().st_mtime)
        if self.is_buffering and segments:
            # FFmpeg is writing the newest segment; use only completed files.
            segments.pop()
        segments = segments[-RING_SEGMENT_COUNT + 1 :]
        if not segments:
            raise RuntimeError("Der Ringspeicher enthält noch keine abgeschlossenen Segmente.")

        destination.parent.mkdir(parents=True, exist_ok=True)
        snapshot_dir = Path(tempfile.mkdtemp(prefix="player-grid-ring-"))
        temporary_output = destination.with_name(f"{destination.stem}.part{destination.suffix}")
        try:
            copied: list[Path] = []
            for index, segment in enumerate(segments):
                snapshot = snapshot_dir / f"{index:03d}.ts"
                shutil.copy2(segment, snapshot)
                copied.append(snapshot)
            concat_file = snapshot_dir / "segments.txt"
            concat_lines = []
            for segment in copied:
                escaped_path = segment.as_posix().replace("'", "'\\''")
                concat_lines.append(f"file '{escaped_path}'\n")
            concat_file.write_text("".join(concat_lines), encoding="utf-8")
            temporary_output.unlink(missing_ok=True)
            await _run_ffmpeg(
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_file),
                "-map",
                "0:v?",
                "-map",
                "0:a?",
                "-c",
                "copy",
                "-f",
                "matroska",
                str(temporary_output),
            )
            if not temporary_output.is_file() or temporary_output.stat().st_size == 0:
                raise RuntimeError("FFmpeg hat keinen Ringspeicher-Clip erstellt.")
            temporary_output.replace(destination)
            return destination
        except Exception:
            temporary_output.unlink(missing_ok=True)
            raise
        finally:
            shutil.rmtree(snapshot_dir, ignore_errors=True)

    async def stop_all(self) -> None:
        try:
            await self.stop_recording()
        finally:
            await self.stop_ring_buffer()

    @staticmethod
    async def _stop_process(process: asyncio.subprocess.Process | None) -> None:
        if process is None or process.returncode is not None:
            return
        try:
            if process.stdin is not None:
                process.stdin.write(b"q\n")
                await process.stdin.drain()
                process.stdin.close()
            await asyncio.wait_for(process.wait(), timeout=12)
        except (BrokenPipeError, ConnectionResetError):
            await process.wait()
        except asyncio.TimeoutError:
            process.terminate()
            await process.wait()


def timestamped_recording_path(folder: Path, prefix: str) -> Path:
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    candidate = folder / f"{prefix}_{stamp}.mkv"
    index = 1
    while candidate.exists():
        candidate = folder / f"{prefix}_{stamp}_{index}.mkv"
        index += 1
    return candidate
