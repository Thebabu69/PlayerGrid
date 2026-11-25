import asyncio
import subprocess
import threading
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from src.player import player_download_mixin
from src.player.player_state_mixin import PlayerStateMixin
from src.player.player_download_mixin import PlayerDownloadMixin
from src.ui.player_window_mixin import PlayerWindowMixin
from src.runtime import video_converter


def _patch_one_refresh_cycle_sleep(monkeypatch, host):
    async def finish_after_one_cycle(seconds):
        assert seconds == 5
        host._shutdown_started = True

    monkeypatch.setattr(
        player_download_mixin,
        "asyncio",
        SimpleNamespace(
            sleep=finish_after_one_cycle,
            wait_for=asyncio.wait_for,
            TimeoutError=asyncio.TimeoutError,
            CancelledError=asyncio.CancelledError,
        ),
    )


def test_snapshot_skips_active_seek_without_waiting_for_blocking_state_call():
    class SlowVideo:
        async def get_current_position(self):
            await asyncio.sleep(2)

        async def get_duration(self):
            await asyncio.sleep(2)

        async def is_playing(self):
            await asyncio.sleep(2)

    host = PlayerStateMixin()
    host.entries = [{"id": 1, "video": SlowVideo(), "player_state": {"is_seeking": True}}]
    host._log_player_event = Mock()
    started = time.perf_counter()
    asyncio.run(host._snapshot_player_runtime_states())
    elapsed = time.perf_counter() - started
    assert elapsed < 0.25
    assert any(call.args[0] == "snapshot_skipped_during_seek" for call in host._log_player_event.call_args_list)


def test_destroyed_session_stops_refresh_after_one_log(monkeypatch):
    host = PlayerDownloadMixin()
    host.entries = [{}]
    host._shutdown_started = False
    host._download_state_lock = threading.RLock()
    host.active_downloads = {}
    host._download_queue_jobs = []
    host.page = SimpleNamespace(update=Mock(side_effect=RuntimeError("An attempt to fetch destroyed session.")))
    host._log_player_event = Mock()
    host._consume_pending_player_links = Mock(return_value=False)
    host._consume_pending_download_requests = Mock(return_value=False)
    host._consume_pending_roomcards_web_request = Mock(return_value=False)
    host._refresh_entry_stream_statuses = Mock(return_value=None)
    host._refresh_player_detail_controls = Mock(return_value=None)
    host._snapshot_player_runtime_states = Mock(return_value=None)
    host._refresh_growing_file_players_async = Mock(return_value=None)
    monkeypatch.setattr("src.player.player_download_mixin.append_runtime_log", Mock())
    _patch_one_refresh_cycle_sleep(monkeypatch, host)
    asyncio.run(host._download_refresh_loop())
    assert host._log_player_event.call_count == 3
    assert [call.args[0] for call in host._log_player_event.call_args_list].count("download_refresh_session_destroyed") == 1


def test_download_refresh_cycle_does_not_run_player_runtime_or_growing_refresh(monkeypatch):
    host = PlayerDownloadMixin()
    host.entries = [
        {
            "id": 11,
            "player_state": {"playing": False},
            "stream_status": {"state": "live"},
        }
    ]
    host._shutdown_started = False
    host._download_state_lock = threading.RLock()
    host.active_downloads = []
    host._download_queue_jobs = []
    host.page = SimpleNamespace(update=Mock())
    host._consume_pending_player_links = Mock(return_value=False)
    host._consume_pending_download_requests = Mock(return_value=False)
    host._consume_pending_roomcards_web_request = Mock(return_value=False)
    host._refresh_player_detail_controls = Mock()
    host._snapshot_player_runtime_states = AsyncMock()
    host._refresh_growing_file_players_async = AsyncMock()
    _patch_one_refresh_cycle_sleep(monkeypatch, host)

    asyncio.run(
        host._download_refresh_cycles(
            context={},
            entry_ids=lambda: [entry["id"] for entry in host.entries],
        )
    )

    host._snapshot_player_runtime_states.assert_not_awaited()
    host._refresh_growing_file_players_async.assert_not_awaited()
    host._refresh_player_detail_controls.assert_called_once()


def test_runtime_fallback_bounds_each_refresh_for_eligible_entries(monkeypatch):
    host = PlayerDownloadMixin()
    host.entries = [{"id": 12, "is_live_cache": True, "player_state": {}}]
    host._shutdown_started = False
    host.active_downloads = []
    host.page = SimpleNamespace()
    started = {}
    durations = {}

    async def slow_refresh(name):
        started[name] = True
        start = time.perf_counter()
        try:
            await asyncio.sleep(10)
        finally:
            durations[name] = time.perf_counter() - start

    host._snapshot_player_runtime_states = lambda: slow_refresh("snapshot")
    host._refresh_entry_stream_statuses = lambda: slow_refresh("status")
    host._refresh_growing_file_players_async = lambda: slow_refresh("growing")
    monkeypatch.setattr(
        "src.player.player_download_mixin.append_runtime_log", Mock()
    )
    _patch_one_refresh_cycle_sleep(monkeypatch, host)

    started_at = time.perf_counter()
    asyncio.run(host._player_runtime_fallback_loop())
    elapsed = time.perf_counter() - started_at

    assert set(started) == {"snapshot", "status", "growing"}
    assert set(durations) == {"snapshot", "status", "growing"}
    assert all(duration < 0.5 for duration in durations.values())
    assert elapsed < 1.5


def test_runtime_fallback_stops_when_snapshot_reports_destroyed_session(monkeypatch):
    host = PlayerDownloadMixin()
    host.entries = [{"id": 13, "is_live_cache": True, "player_state": {}}]
    host._shutdown_started = False
    host.active_downloads = []
    host.page = SimpleNamespace()
    host._snapshot_player_runtime_states = AsyncMock(
        side_effect=RuntimeError("An attempt to fetch destroyed session.")
    )
    host._refresh_entry_stream_statuses = AsyncMock()
    host._refresh_growing_file_players_async = AsyncMock()
    append_log = Mock()
    monkeypatch.setattr(
        "src.player.player_download_mixin.append_runtime_log", append_log
    )
    _patch_one_refresh_cycle_sleep(monkeypatch, host)

    asyncio.run(host._player_runtime_fallback_loop())

    host._snapshot_player_runtime_states.assert_awaited_once()
    host._refresh_entry_stream_statuses.assert_not_awaited()
    host._refresh_growing_file_players_async.assert_not_awaited()
    append_log.assert_called_once_with(
        "system_resilience",
        "player_runtime_fallback_stopped",
        reason="session_destroyed",
    )


def test_stall_detector_ignores_progress_and_playing_zero_position():
    host = PlayerStateMixin()
    host._log_player_event = Mock()
    for previous, current, playing in ((583, 1500, False), (1500, 2500, False), (0, 0, True)):
        entry = {
            "id": 1,
            "source_type": "hls",
            "session_id": "s1",
            "video": SimpleNamespace(get_current_position=lambda: current, is_playing=lambda: playing),
            "player_state": {"position_ms": previous, "playing": True},
            "stream_status": {"state": "live"},
        }
        asyncio.run(host._snapshot_single_entry_state(entry))
    assert not any(call.args[0] == "stall_started" for call in host._log_player_event.call_args_list)


def test_position_timeout_does_not_classify_previous_live_position_as_stall():
    def get_current_position():
        raise TimeoutError("position query timed out")

    host = PlayerStateMixin()
    host._log_player_event = Mock()
    entry = {
        "id": 1,
        "source_type": "HLS-Playlist",
        "src": "https://example.test/live.m3u8",
        "session_id": "s1",
        "video": SimpleNamespace(
            get_current_position=get_current_position,
            is_playing=lambda: True,
        ),
        "player_state": {
            "position_ms": 1500,
            "duration_ms": 10000,
            "playing": True,
            "stalled_since": None,
        },
        "stream_status": {"state": "live"},
    }

    asyncio.run(host._snapshot_single_entry_state(entry))

    assert entry["player_state"]["position_ms"] == 1500
    assert entry["player_state"]["playing"] is True
    assert entry["player_state"]["stalled_since"] is None
    assert not any(
        call.args[0] == "stall_started"
        for call in host._log_player_event.call_args_list
    )
    assert any(
        call.args[0] == "snapshot_position_timeout"
        for call in host._log_player_event.call_args_list
    )


def test_window_restore_burst_resumes_once():
    host = PlayerWindowMixin()
    host.app_settings = {"pause_on_minimize": True}
    host.entries = [{"id": 1, "player_state": {"playing": True}, "video": object()}]
    host.page = SimpleNamespace(run_task=Mock())
    host._safe_video_pause = Mock()
    host._safe_video_play = AsyncMock(return_value=True)
    host._handle_window_minimized()
    host._handle_window_restored("focus")
    host._handle_window_restored("restore")
    host.page.run_task.assert_called_once_with(host._resume_minimized_player, host.entries[0])


def test_nvenc_failure_retries_with_cpu_encoder(tmp_path, monkeypatch):
    source = tmp_path / "input.mp4"
    source.write_bytes(b"source")
    monkeypatch.setattr(video_converter, "probe_video_metadata", lambda _: {"width": 3840, "height": 2160})
    monkeypatch.setattr(video_converter, "is_nvenc_available", lambda: True)
    calls = []

    def run(command, **kwargs):
        calls.append(command)
        if "h264_nvenc" in command:
            raise subprocess.CalledProcessError(-28, command)
        output = video_converter.Path(command[-1])
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(b"converted")

    monkeypatch.setattr(video_converter, "run_supervised_process", run)
    result = video_converter.convert_4k_to_2k(source)
    assert result == source
    assert len(calls) == 2
    assert "h264_nvenc" in calls[0]
    assert "libx264" in calls[1]
