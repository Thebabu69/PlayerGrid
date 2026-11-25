import io
import json
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest

from src.runtime import dl_cb


def _completed(returncode: int, stdout: str = "") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout)


@pytest.fixture
def errors_log(tmp_path, monkeypatch):
    monkeypatch.setattr(dl_cb, "app_path", lambda *parts: tmp_path.joinpath(*parts))
    return tmp_path / "data" / dl_cb.DOWNLOAD_ERRORS_LOG_NAME


def _read_entries(errors_log: Path) -> list[dict]:
    text = errors_log.read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


class TestFfmpegNotFound:
    """ffmpeg nicht vorhanden → FileNotFoundError bei Prozessstart."""

    def test_run_cmd_stream_ffmpeg_not_found(self, monkeypatch):
        """run_cmd_stream wirft FileNotFoundError wenn ffmpeg nicht existiert."""
        def fake_popen(*args, **kwargs):
            raise FileNotFoundError("ffmpeg not found")

        monkeypatch.setattr(subprocess, "Popen", fake_popen)
        fh = io.StringIO()

        with pytest.raises(FileNotFoundError, match="ffmpeg not found"):
            dl_cb.run_cmd_stream(["ffmpeg", "-version"], fh, "Test failed")

    def test_download_stream_ffmpeg_missing_single_audio(self, tmp_path, monkeypatch):
        """download_stream schlägt fehl wenn ffmpeg bei Dual-Stream-Download nicht vorhanden."""
        def fake_popen(*args, **kwargs):
            raise FileNotFoundError("ffmpeg")

        monkeypatch.setattr(subprocess, "Popen", fake_popen)
        monkeypatch.setattr(dl_cb, "derive_audio_url", lambda url: "https://example.com/audio.m3u8")
        monkeypatch.setattr(dl_cb, "resolve_command", lambda name: name)
        fh = io.StringIO()

        with pytest.raises(FileNotFoundError):
            dl_cb.download_stream(
                "https://example.com/video.m3u8",
                None,
                tmp_path,
                fh,
            )


class TestIOErrors:
    """Schreibfehler und Berechtigungsprobleme."""

    def test_download_stream_mkdir_fails(self, tmp_path, monkeypatch):
        """download_stream schlägt fehl wenn mkdir Fehler hat."""
        # Erstelle ein schreibgeschütztes Parent-Verzeichnis
        blocked = tmp_path / "blocked.txt"
        blocked.write_text("blocking")

        # Versuche nested unter blocked zu erstellen — schlägt fehl
        def fake_mkdir(*args, **kwargs):
            raise PermissionError("Permission denied")

        monkeypatch.setattr(Path, "mkdir", fake_mkdir)
        fh = io.StringIO()

        with pytest.raises(PermissionError):
            dl_cb.download_stream(
                "https://example.com/video.m3u8",
                None,
                tmp_path / "some_dir",
                fh,
            )


class TestMultipleFormatFallbacks:
    """Format-Fallback mit mehreren Versuchen."""

    def test_download_stream_format_fallback_succeeds(self, tmp_path, monkeypatch, errors_log):
        """download_stream probiert Format-Fallback und erfolgreich bei zweiter Versuch."""
        attempts = []

        def fake_stream(cmd, fh, fail_msg, cwd=None):
            fmt = cmd[cmd.index("-f") + 1]
            attempts.append(fmt)
            if fmt == "bv+ba/b":
                raise RuntimeError("Download fehlgeschlagen (ExitCode 1)")
            # Zweiter Versuch erfolgreich
            output_file = cmd[cmd.index("-o") + 1]
            Path(output_file).write_bytes(b"video_data")

        monkeypatch.setattr(dl_cb, "run_cmd_stream", fake_stream)
        monkeypatch.setattr(dl_cb, "derive_audio_url", lambda url: None)
        monkeypatch.setattr(dl_cb, "resolve_command", lambda name: name)
        fh = io.StringIO()

        result = dl_cb.download_stream(
            "https://example.com/playlist.m3u8",
            None,
            tmp_path,
            fh,
        )

        assert result.exists()
        assert attempts == ["bv+ba/b", "bv+ba/b", "best[ext=mkv]/best"]
        entries = _read_entries(errors_log)
        assert len(entries) == 1
        assert entries[0]["error_type"] == "format_fallback"
        assert entries[0]["attempted_format"] == "bv+ba/b"
        assert entries[0]["chosen_format"] == "best[ext=mkv]/best"

    def test_download_stream_format_fallback_fails_too(self, tmp_path, monkeypatch):
        """download_stream schlägt fehl wenn auch Fallback-Format nicht funktioniert."""
        def fake_stream(cmd, fh, fail_msg, cwd=None):
            raise RuntimeError("Download fehlgeschlagen (ExitCode 1)")

        monkeypatch.setattr(dl_cb, "run_cmd_stream", fake_stream)
        monkeypatch.setattr(dl_cb, "derive_audio_url", lambda url: None)
        monkeypatch.setattr(dl_cb, "resolve_command", lambda name: name)
        fh = io.StringIO()

        with pytest.raises(RuntimeError, match="Download fehlgeschlagen"):
            dl_cb.download_stream(
                "https://example.com/playlist.m3u8",
                None,
                tmp_path,
                fh,
            )

    def test_resolve_room_url_format_fallback_logs_error(self, monkeypatch, errors_log):
        """resolve_room_url bei Format-Fallback schreibt strukturiertes Log."""
        attempts = []

        def fake_run(cmd, fh, cwd=None):
            attempts.append(cmd)
            if len(attempts) < 2:
                return _completed(1)
            return _completed(0, "https://example.com/chunklist_0_video_x.m3u8\n")

        monkeypatch.setattr(dl_cb, "run_cmd_capture_no_fail", fake_run)
        monkeypatch.setattr(dl_cb, "resolve_command", lambda name: name)

        fh = io.StringIO()
        video, audio = dl_cb.resolve_room_url("https://chaturbate.com/testroom/", fh)

        assert video == "https://example.com/chunklist_0_video_x.m3u8"
        assert errors_log.exists()
        entries = _read_entries(errors_log)
        assert len(entries) == 1
        assert entries[0]["error_type"] == "format_fallback"
        assert entries[0]["runner"] == "dl_cb"
