"""Regression: Beenden eines Recorders muss dessen ffmpeg-Kindprozess mitnehmen.

Hinweis: Dieser Test verwendet Dummy-Python-Subprozesse, nicht echtes ffmpeg/yt-dlp. Für manuelle Akzeptanzprüfungen siehe docs/active/ACCEPTANCE_CRITERIA_ADDITIONS.md (Task Manager, ffprobe, Nachweise).
"""

from __future__ import annotations

import subprocess
import sys
import time

import pytest

from src.player.player_state_mixin import PlayerStateMixin

CHILD_SCRIPT = (
    "import subprocess, sys, time\n"
    "c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])\n"
    "print(c.pid, flush=True)\n"
    "time.sleep(120)\n"
)


def _pid_alive(pid: int) -> bool:
    if sys.platform != "win32":
        import os

        try:
            os.kill(pid, 0)
        except OSError:
            return False
        return True
    res = subprocess.run(
        ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
        capture_output=True,
        check=False,
    )
    out = (res.stdout or b"").decode("cp1252", errors="replace")
    return str(pid) in out



@pytest.mark.skipif(sys.platform != "win32", reason="Windows-Prozessbaum-Verhalten")
def test_terminate_process_tree_kills_child_process():
    parent = subprocess.Popen(
        [sys.executable, "-c", CHILD_SCRIPT],
        stdout=subprocess.PIPE,
        text=True,
    )
    child_pid = int(parent.stdout.readline().strip())
    try:
        assert _pid_alive(child_pid)
        PlayerStateMixin()._terminate_process_tree(parent)
        deadline = time.time() + 5
        while time.time() < deadline and _pid_alive(child_pid):
            time.sleep(0.2)
        assert parent.poll() is not None
        assert not _pid_alive(child_pid), "Kindprozess läuft nach Beenden weiter"
    finally:
        subprocess.run(
            ["taskkill", "/PID", str(child_pid), "/F"],
            capture_output=True,
            check=False,
        )
        parent.kill()
        parent.stdout.close()


def test_terminate_process_tree_graceful_stop_via_stdin():
    """Sanftes Beenden via stdin 'q' bevor der harte taskkill greift."""
    script = (
        "import sys, time\n"
        "line = sys.stdin.readline()\n"
        "if 'q' in line:\n"
        "    sys.exit(0)\n"
        "time.sleep(10)\n"
    )
    proc = subprocess.Popen(
        [sys.executable, "-c", script],
        stdin=subprocess.PIPE,
        text=True,
    )
    PlayerStateMixin()._terminate_process_tree(proc, graceful_timeout=2.0)
    assert proc.poll() is not None
    assert proc.returncode == 0


def test_metadata_finalization_includes_duration_and_size(tmp_path):
    """FA-DL-18b: Beim Beenden/Stoppen werden size_bytes, duration_seconds und ended_at finalisiert."""
    from datetime import datetime
    from pathlib import Path
    from src.player.player_download_mixin import PlayerDownloadMixin
    from src.player.player_settings_mixin import PlayerSettingsMixin

    test_file = tmp_path / "test_recording.mkv"
    test_file.write_bytes(b"dummy video data " * 100)

    class TestApp(PlayerDownloadMixin, PlayerSettingsMixin):
        def __init__(self):
            self.active_downloads = []
            self.completed_downloads = []
            self.download_dir = tmp_path
            self.app_settings = {}
            self._download_queue_jobs = []

        def _persist_completed_downloads(self):
            pass

        def _check_download_queue(self):
            pass

        def _retry_pending_auto_play_downloads(self):
            return False

    app = TestApp()

    dummy_proc = subprocess.Popen([sys.executable, "-c", "import sys; sys.exit(0)"])
    dummy_proc.wait()

    job = {
        "id": 1,
        "room": "https://example.com/testroom",
        "room_name": "testroom",
        "original_source": "https://example.com/testroom",
        "process": dummy_proc,
        "output_file": test_file,
        "started_at": datetime.now(),
        "state": "running",
        "size_bytes": 0,
        "duration_seconds": 12.5,
    }
    app.active_downloads.append(job)

    app._update_download_states()

    assert len(app.completed_downloads) == 1
    completed = app.completed_downloads[0]
    assert completed["size_bytes"] == len(b"dummy video data " * 100)
    assert completed["ended_at"] is not None
    assert completed["duration_seconds"] == 12.5
    assert completed["state"] == "finished"

    # Serialisierung & Deserialisierung prüfen
    serialized = app._serialize_completed_downloads()
    assert len(serialized) == 1
    assert serialized[0]["duration_seconds"] == 12.5
    assert serialized[0]["size_bytes"] == len(b"dummy video data " * 100)

