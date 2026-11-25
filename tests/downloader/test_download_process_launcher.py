"""Tests für den DownloadProcessLauncher."""

from pathlib import Path
import subprocess
from unittest.mock import MagicMock, patch
import pytest

from src.downloader.download_process_launcher import DownloadProcessLauncher


class DummyHost:
    def __init__(self, tmp_path):
        self.download_dir = tmp_path
        self.active_downloads = []
        self.status = MagicMock()
        self._start_keys = set()
        self.panel_shown = False

    def show_download_panel(self):
        self.panel_shown = True

    def _build_download_log_path(self, runner):
        return self.download_dir / f"{runner}.log"

    def _build_download_output_path(self, source, ext, target_dir=None):
        return (target_dir or self.download_dir) / f"out{ext}"

    def _append_download_job(self, source, proc, **kwargs):
        job = {"source": source, "proc": proc, **kwargs}
        self.active_downloads.append(job)

    def _find_active_download(self, source, **kwargs):
        for j in self.active_downloads:
            if j["source"] == source:
                return j
        return None

    def _start_guard_key(self, *args, **kwargs):
        return "guard_key"

    def _register_start_key(self, key):
        if key in self._start_keys:
            return False
        self._start_keys.add(key)
        return True

    def _display_label(self, source):
        return source


def test_start_hls_download_process(tmp_path):
    host = DummyHost(tmp_path)
    launcher = DownloadProcessLauncher(host)

    mock_proc = MagicMock()
    with patch("src.runtime.core.spawn_supervised_process", return_value=mock_proc):
        ok = launcher.start_hls_download_process("https://example.com/master.m3u8")
        assert ok is True
        assert host.panel_shown is True
        assert len(host.active_downloads) == 1
        assert host.active_downloads[0]["source"] == "https://example.com/master.m3u8"


def test_start_hls_download_process_duplicate_blocked(tmp_path):
    host = DummyHost(tmp_path)
    launcher = DownloadProcessLauncher(host)

    mock_proc = MagicMock()
    with patch("src.runtime.core.spawn_supervised_process", return_value=mock_proc):
        ok1 = launcher.start_hls_download_process("https://example.com/master.m3u8")
        assert ok1 is True
        ok2 = launcher.start_hls_download_process("https://example.com/master.m3u8")
        assert ok2 is False
        assert len(host.active_downloads) == 1


def test_create_recorder_process(tmp_path):
    host = DummyHost(tmp_path)
    launcher = DownloadProcessLauncher(host)

    mock_proc = MagicMock()
    with patch("src.runtime.core.spawn_supervised_process", return_value=mock_proc):
        ok = launcher.create_recorder_process("test_room")
        assert ok is True
        assert host.panel_shown is True
        assert len(host.active_downloads) == 1
        assert host.active_downloads[0]["source"] == "test_room"
