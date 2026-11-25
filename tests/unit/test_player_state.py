from __future__ import annotations

import threading
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.player.player_download_mixin import PlayerDownloadMixin
from src.ui.player_window_mixin import PlayerWindowMixin
from src.player.player_recording_mixin import PlayerRecordingMixin
from src.player.player_sources_mixin import PlayerSourcesMixin
from src.player.player_settings_mixin import PlayerSettingsMixin


class DummyApp(PlayerDownloadMixin, PlayerWindowMixin, PlayerRecordingMixin, PlayerSourcesMixin, PlayerSettingsMixin):
    """Test harness combining player mixins."""

    def __init__(self):
        self.page = MagicMock()
        self.status = MagicMock()
        self.download_list = MagicMock()
        self.download_summary = MagicMock()
        self.download_metrics = MagicMock()
        self.tab_active_text = MagicMock()
        self.tab_kept_text = MagicMock()
        self.tab_deleted_text = MagicMock()
        self.tab_active_button = MagicMock()
        self.tab_kept_button = MagicMock()
        self.tab_deleted_button = MagicMock()
        self.download_stats_text = MagicMock()
        self.top_speed_text = MagicMock()
        self.top_volume_text = MagicMock()
        self.top_streams_text = MagicMock()
        self.top_download_status_chip = MagicMock()
        self.grid = MagicMock()
        self._update_grid_height = MagicMock()
        self.active_downloads = []
        self.completed_downloads = []
        self.entries = []
        self.sources = []
        self.next_download_id = 1
        self.download_dir = Path("C:/dummy_downloads")
        self.app_settings = {}
        self.download_tab = "active"
        self._shutdown_started = False
        self._termination_threads = []
        self._trace_player_flow = MagicMock()
        self._refresh_player_detail_controls = MagicMock()
        self._is_visible_download_job = lambda job: not bool(job.get("is_live_cache"))
        self._visible_download_jobs = lambda jobs: [j for j in jobs if self._is_visible_download_job(j)]
        self._terminate_process_tree = MagicMock()
        self._download_job_room_key = lambda job: str(job.get("room", ""))
        self._display_label = lambda src: str(src)
        self._room_name_from_url = lambda url: "test_room"
        self._format_speed = lambda spd: f"{spd} B/s"
        self._persist_completed_downloads = MagicMock()
        self._check_download_queue = MagicMock()
        self._show_download_complete_prompt = MagicMock()
        self._guess_output_file = lambda job, claimed: None
        self._sync_active_players_file = MagicMock()
        self._refresh_file_menu = MagicMock()


def test_download_state_lock_is_rlock():
    app = DummyApp()
    lock = app._download_state_lock
    assert isinstance(lock, type(threading.RLock()))
    with app._download_state_lock:
        with app._download_state_lock:
            pass


def test_stop_download_double_click_guard():
    app = DummyApp()
    proc = MagicMock()
    proc.poll.return_value = None
    app._append_download_job(
        source="https://chaturbate.com/testroom/",
        proc=proc,
        output_file=Path("C:/dummy/test.mp4"),
    )
    job = app.active_downloads[0]
    download_id = job["id"]

    assert job.get("stop_requested") is False

    # First stop click
    app.stop_download(download_id)
    assert job.get("stop_requested") is True
    time.sleep(0.05)
    assert app._terminate_process_tree.call_count == 1

    # Second click (double click)
    app.stop_download(download_id)
    time.sleep(0.05)
    # Must NOT spawn another termination thread or call terminate again
    assert app._terminate_process_tree.call_count == 1


def test_stop_download_nonexistent_id():
    """stop_download with an unknown id must be a safe no-op."""
    app = DummyApp()
    app.stop_download(9999)
    assert app._terminate_process_tree.call_count == 0


def test_stop_running_downloads_retains_alive_threads():
    app = DummyApp()

    stop_event = threading.Event()
    alive_thread = threading.Thread(target=lambda: stop_event.wait(timeout=5.0), daemon=True)
    alive_thread.start()

    app._termination_threads = [alive_thread]
    app._terminate_process_tree = lambda proc: stop_event.wait(timeout=5.0)

    proc = MagicMock()
    proc.poll.return_value = None
    app._append_download_job(
        source="https://chaturbate.com/room1/",
        proc=proc,
        output_file=Path("C:/dummy/room1.mp4"),
    )

    stopped = app._stop_running_downloads()
    assert stopped == 1
    assert alive_thread in app._termination_threads
    assert len(app._termination_threads) == 2

    # Second call should not spawn a duplicate thread for the already stop_requested job
    stopped_second = app._stop_running_downloads()
    assert len(app._termination_threads) == 2

    stop_event.set()


def test_concurrent_mutations_and_iterations():
    """Verify concurrent appends, state updates, reads, and removals never raise RuntimeError."""
    app = DummyApp()
    errors = []
    stop_event = threading.Event()

    def _worker_append(worker_id):
        idx = 0
        while not stop_event.is_set():
            idx += 1
            proc = MagicMock()
            proc.poll.return_value = None
            try:
                app._append_download_job(
                    source=f"https://chaturbate.com/room_{worker_id}_{idx}/",
                    proc=proc,
                )
            except Exception as e:
                errors.append(e)
            time.sleep(0.001)

    def _worker_update():
        while not stop_event.is_set():
            try:
                app._update_download_states()
            except Exception as e:
                errors.append(e)
            time.sleep(0.002)

    def _worker_refresh():
        while not stop_event.is_set():
            try:
                app.refresh_downloads(update_page=False)
            except Exception as e:
                errors.append(e)
            time.sleep(0.002)

    def _worker_read():
        while not stop_event.is_set():
            try:
                _ = app._current_download_jobs()
                _ = app._running_download_count()
                _ = app._latest_completed_recording_files()
            except Exception as e:
                errors.append(e)
            time.sleep(0.001)

    threads = [
        threading.Thread(target=_worker_append, args=(1,), daemon=True),
        threading.Thread(target=_worker_append, args=(2,), daemon=True),
        threading.Thread(target=_worker_update, daemon=True),
        threading.Thread(target=_worker_refresh, daemon=True),
        threading.Thread(target=_worker_read, daemon=True),
    ]

    for t in threads:
        t.start()

    time.sleep(0.5)
    stop_event.set()

    for t in threads:
        t.join(timeout=1.0)

    assert errors == [], f"Concurrent download access caused errors: {errors}"
    assert len(app.active_downloads) > 0
