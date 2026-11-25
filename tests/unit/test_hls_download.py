from __future__ import annotations

import collections
import subprocess
import threading
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.runtime.hls_download import (
    download_master_playlist,
    download_master_playlist_async,
)


class DummyProcess:
    """Mock process for testing HLS download lifecycle and cleanup."""

    def __init__(self, cmd=None, lines=None, exit_code=0, delay_per_line=0.0):
        self.cmd = cmd or []
        self.lines = list(lines or [])
        self.exit_code = exit_code
        self.delay_per_line = delay_per_line
        self.killed = False
        self.waited = False
        self.pid = 99999
        self.stderr = MagicMock()
        self.stderr.closed = False

        def _readline():
            if self.delay_per_line > 0:
                time.sleep(self.delay_per_line)
            if self.killed or self.stderr.closed:
                return ""
            if self.lines:
                return self.lines.pop(0)
            return ""

        def _close():
            self.stderr.closed = True

        self.stderr.readline.side_effect = _readline
        self.stderr.close.side_effect = _close

    def poll(self):
        if self.killed:
            return -9
        if not self.lines:
            return self.exit_code
        return None

    def kill(self):
        self.killed = True

    def wait(self, timeout=None):
        self.waited = True
        return self.poll()


def test_ffmpeg_command_includes_rw_timeout(tmp_path):
    captured = {}

    def _fake_popen(cmd, **kwargs):
        captured["cmd"] = cmd
        return DummyProcess(cmd=cmd, lines=["frame=100 fps=30", ""], exit_code=0)

    with patch("src.runtime.hls_download.select_from_master", return_value=("http://example.com/v.m3u8", "http://example.com/a.m3u8")), \
         patch("src.runtime.hls_download.subprocess.Popen", _fake_popen), \
         patch("src.runtime.hls_download.assign_process_to_kill_job") as mock_assign, \
         patch("src.runtime.hls_download.is_command_available", return_value=True), \
         patch("src.runtime.hls_download.resolve_command", return_value="ffmpeg"):
        out = tmp_path / "test.mp4"
        out.write_bytes(b"dummy")
        download_master_playlist_async("http://example.com/master.m3u8", out, stall_timeout=5.0)

    cmd = captured.get("cmd", [])
    assert "-rw_timeout" in cmd
    idx = cmd.index("-rw_timeout")
    assert cmd[idx + 1] == "15000000"
    mock_assign.assert_called_once()


def test_process_cleanup_in_finally_on_exception(tmp_path):
    proc = DummyProcess(lines=[f"line {i}" for i in range(20)], exit_code=0, delay_per_line=0.05)

    with patch("src.runtime.hls_download.select_from_master", return_value=("http://example.com/v.m3u8", None)), \
         patch("src.runtime.hls_download.subprocess.Popen", return_value=proc), \
         patch("src.runtime.hls_download.assign_process_to_kill_job"), \
         patch("src.runtime.hls_download.is_command_available", return_value=True), \
         patch("src.runtime.hls_download.resolve_command", return_value="ffmpeg"):
        out = tmp_path / "test.mp4"
        # Trigger an error by having stall_timeout very low while file never grows
        with pytest.raises(RuntimeError, match="Stall-Watchdog"):
            download_master_playlist_async("http://example.com/master.m3u8", out, stall_timeout=0.2)

    assert proc.killed is True
    assert proc.waited is True
    assert proc.stderr.closed is True


def test_stall_watchdog_triggers_when_no_progress(tmp_path):
    lines = [f"silence line {i}\n" for i in range(100)]
    proc = DummyProcess(lines=lines, exit_code=0, delay_per_line=0.05)

    tracker = {}
    with patch("src.runtime.hls_download.select_from_master", return_value=("http://example.com/v.m3u8", None)), \
         patch("src.runtime.hls_download.subprocess.Popen", return_value=proc), \
         patch("src.runtime.hls_download.assign_process_to_kill_job"), \
         patch("src.runtime.hls_download.is_command_available", return_value=True), \
         patch("src.runtime.hls_download.resolve_command", return_value="ffmpeg"):
        out = tmp_path / "stalled.mp4"
        t0 = time.time()
        with pytest.raises(RuntimeError, match="Stall-Watchdog"):
            download_master_playlist_async(
                "http://example.com/master.m3u8",
                out,
                ui_tracker=tracker,
                stall_timeout=0.3,
            )
        elapsed = time.time() - t0
        assert elapsed < 3.0, f"watchdog took too long: {elapsed}s"
        assert "Stall/Timeout" in tracker.get("status", "")
        assert proc.killed is True
        assert proc.stderr.closed is True


def test_bounded_stderr_buffer(tmp_path):
    lines = [f"log line {i}\n" for i in range(3000)]
    proc = DummyProcess(lines=lines, exit_code=0, delay_per_line=0.0)

    with patch("src.runtime.hls_download.select_from_master", return_value=("http://example.com/v.m3u8", None)), \
         patch("src.runtime.hls_download.subprocess.Popen", return_value=proc), \
         patch("src.runtime.hls_download.assign_process_to_kill_job"), \
         patch("src.runtime.hls_download.is_command_available", return_value=True), \
         patch("src.runtime.hls_download.resolve_command", return_value="ffmpeg"), \
         patch("src.runtime.hls_download.parse_and_log_freeze_events") as mock_freeze, \
         patch("src.runtime.hls_download.parse_and_log_silence_events"):
        out = tmp_path / "growth.mp4"
        out.write_bytes(b"data")
        download_master_playlist_async("http://example.com/master.m3u8", out, stall_timeout=5.0)

    called_text = mock_freeze.call_args[0][0]
    called_lines = called_text.splitlines()
    assert len(called_lines) <= 2000
    assert "log line 2999" in called_text
    assert "log line 0" not in called_text


def test_stall_timeout_zero_or_negative_disables_watchdog(tmp_path):
    """stall_timeout <= 0 should disable watchdog without crashing immediately."""
    proc = DummyProcess(lines=["line 1", "line 2", ""], exit_code=0)

    with patch("src.runtime.hls_download.select_from_master", return_value=("http://example.com/v.m3u8", None)), \
         patch("src.runtime.hls_download.subprocess.Popen", return_value=proc), \
         patch("src.runtime.hls_download.assign_process_to_kill_job"), \
         patch("src.runtime.hls_download.is_command_available", return_value=True), \
         patch("src.runtime.hls_download.resolve_command", return_value="ffmpeg"), \
         patch("src.runtime.hls_download.parse_and_log_freeze_events"), \
         patch("src.runtime.hls_download.parse_and_log_silence_events"):
        out = tmp_path / "nowatchdog.mp4"
        out.write_bytes(b"data")
        result = download_master_playlist_async("http://example.com/master.m3u8", out, stall_timeout=0.0)
        assert result == out


def test_existing_target_file_handles_stall(tmp_path):
    """Pre-existing target file with data must still trigger watchdog if no new progress happens."""
    out = tmp_path / "preexisting.mp4"
    out.write_bytes(b"existing 100 bytes")

    lines = [f"silence line {i}\n" for i in range(100)]
    proc = DummyProcess(lines=lines, exit_code=0, delay_per_line=0.05)

    with patch("src.runtime.hls_download.select_from_master", return_value=("http://example.com/v.m3u8", None)), \
         patch("src.runtime.hls_download.subprocess.Popen", return_value=proc), \
         patch("src.runtime.hls_download.assign_process_to_kill_job"), \
         patch("src.runtime.hls_download.is_command_available", return_value=True), \
         patch("src.runtime.hls_download.resolve_command", return_value="ffmpeg"):
        with pytest.raises(RuntimeError, match="Stall-Watchdog"):
            download_master_playlist_async("http://example.com/master.m3u8", out, stall_timeout=0.3)


def test_ffmpeg_command_uses_fragmented_mp4_movflags(tmp_path):
    """H-1: HLS-Downloads nutzen fragmentiertes MP4 (+frag_keyframe+empty_moov+default_base_moof) statt +faststart."""
    captured = {}

    def _fake_popen(cmd, **kwargs):
        captured["cmd"] = cmd
        return DummyProcess(cmd=cmd, lines=["frame=100 fps=30", ""], exit_code=0)

    with patch("src.runtime.hls_download.select_from_master", return_value=("http://example.com/v.m3u8", None)), \
         patch("src.runtime.hls_download.subprocess.Popen", _fake_popen), \
         patch("src.runtime.hls_download.assign_process_to_kill_job"), \
         patch("src.runtime.hls_download.is_command_available", return_value=True), \
         patch("src.runtime.hls_download.resolve_command", return_value="ffmpeg"):
        out = tmp_path / "frag.mp4"
        out.write_bytes(b"dummy")
        download_master_playlist_async("http://example.com/master.m3u8", out, stall_timeout=5.0)

    cmd = captured.get("cmd", [])
    assert "-movflags" in cmd
    idx = cmd.index("-movflags")
    assert cmd[idx + 1] == "+frag_keyframe+empty_moov+default_base_moof"


def test_freeze_error_renames_to_suspect_instead_of_deleting(tmp_path):
    """M-3: Bei Freeze/Silence-Limit wird die Aufnahme in .suspect.mp4 umbenannt statt gelöscht."""
    proc = DummyProcess(lines=["freeze detected", ""], exit_code=0)

    with patch("src.runtime.hls_download.select_from_master", return_value=("http://example.com/v.m3u8", None)), \
         patch("src.runtime.hls_download.subprocess.Popen", return_value=proc), \
         patch("src.runtime.hls_download.assign_process_to_kill_job"), \
         patch("src.runtime.hls_download.is_command_available", return_value=True), \
         patch("src.runtime.hls_download.resolve_command", return_value="ffmpeg"), \
         patch("src.runtime.hls_download.parse_and_log_freeze_events", side_effect=RuntimeError("Freeze/Silence Limit erreicht")), \
         patch("src.runtime.hls_download.parse_and_log_silence_events", return_value=[]):
        out = tmp_path / "rec.mp4"
        out.write_bytes(b"valuable_video_bytes")
        with pytest.raises(RuntimeError, match="Freeze/Silence"):
            download_master_playlist_async(
                "http://example.com/master.m3u8",
                out,
                stall_timeout=5.0,
            )

    suspect = tmp_path / "rec.suspect.mp4"
    assert not out.exists()
    assert suspect.exists()
    assert suspect.read_bytes() == b"valuable_video_bytes"
