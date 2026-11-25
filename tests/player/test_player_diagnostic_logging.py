import asyncio
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import src.player.player_download_mixin as player_download_module
import src.player.player_state_mixin as player_state_module
from src.player.growing_file_manager import GrowingFileManager
from src.player.player_download_mixin import PlayerDownloadMixin
from src.player.player_state_mixin import PlayerStateMixin


def test_safe_video_play_failure_logs_matching_entry(monkeypatch):
    mixin = PlayerStateMixin()
    video = SimpleNamespace(play=Mock(side_effect=TimeoutError("bridge timeout")))
    entry = {
        "id": 42,
        "label": "diagnostic-player",
        "source_type": "Site-URL",
        "video": video,
    }
    mixin.entries = [entry]
    events = []
    monkeypatch.setattr(
        mixin,
        "_log_player_event",
        lambda event, entry=None, **fields: events.append((event, entry, fields)),
    )

    assert asyncio.run(mixin._safe_video_play(video)) is False

    assert events == [
        (
            "video_play_failed",
            entry,
            {"error_type": "TimeoutError", "error": "bridge timeout"},
        )
    ]


def test_growing_playback_failure_logs_entry_context_without_full_path():
    events = []
    host = SimpleNamespace(
        _safe_video_play=lambda _video: _failed_play(),
        _log_player_event=lambda event, entry=None, **fields: events.append(
            (event, entry, fields)
        ),
    )
    manager = GrowingFileManager(host)
    file_path = Path("C:/recordings/private-room.part1.mkv")
    entry = {
        "id": 7,
        "label": "diagnostic-player",
        "source_type": "Site-URL",
        "video": object(),
        "file_path": file_path,
        "is_live_cache": True,
        "last_playlist_refresh_size": 4096,
        "active_download_id": 19,
        "stream_status": {"state": "running"},
        "player_state": {"user_paused": False},
    }

    asyncio.run(manager._confirm_growing_playback(entry, entry["video"]))

    assert entry["player_state"]["playing"] is False
    assert len(events) == 1
    event, logged_entry, fields = events[0]
    assert event == "growing_playback_start_failed"
    assert logged_entry is entry
    assert fields == {
        "error_type": "RuntimeError",
        "error": "video.play() returned failure",
        "is_live_cache": True,
        "file_name": file_path.name,
        "file_size_bytes": 4096,
        "active_download_id": 19,
        "stream_state": "running",
        "user_paused": False,
    }
    assert str(file_path) not in str(fields)


async def _failed_play():
    return False


def test_load_latest_recordings_logs_grid_replacement(tmp_path):
    mixin = PlayerDownloadMixin()
    events = []
    mixin.download_dir = tmp_path
    mixin.status = SimpleNamespace(value="")
    mixin.page = SimpleNamespace(update=Mock())
    mixin.grid = SimpleNamespace(controls=[object()])
    mixin.entries = [{"id": 1}]
    mixin.sources = ["old-source"]
    mixin._latest_completed_recording_files = Mock(
        return_value=[tmp_path / "one.mkv", tmp_path / "two.mkv"]
    )
    mixin._update_grid_height = Mock()
    mixin._log_player_event = lambda event, entry=None, **fields: events.append(
        (event, fields)
    )

    def add_sources(_paths):
        assert mixin.entries == []
        mixin.entries.extend([{"id": 2}, {"id": 3}])

    mixin.add_sources = add_sources

    mixin.load_latest_recordings(limit=2)

    assert events == [
        (
            "latest_recordings_grid_replace_started",
            {
                "entry_count_before": 1,
                "entry_ids_before": [1],
                "recordings_found": 2,
                "requested_limit": 2,
            },
        ),
        (
            "latest_recordings_grid_replace_completed",
            {"entry_count_after": 2, "entry_ids_after": [2, 3]},
        ),
    ]


def _make_refresh_host():
    host = PlayerDownloadMixin()
    host._shutdown_started = False
    host._download_state_lock = threading.RLock()
    host._download_queue_jobs = []
    host.active_downloads = []
    host.entries = [{"id": 17, "player_state": {}, "stream_status": {}}]
    host._consume_pending_player_links = lambda: False
    host._consume_pending_download_requests = lambda: False
    host._consume_pending_roomcards_web_request = lambda: False
    host._refresh_entry_stream_statuses = _noop_async
    host._refresh_player_detail_controls = lambda: None
    host._snapshot_player_runtime_states = _noop_async
    host._refresh_growing_file_players_async = _noop_async
    return host


async def _noop_async():
    return None


def test_player_events_carry_grid_and_page_identity_without_source(monkeypatch):
    host = PlayerStateMixin()
    host.page = object()
    log = Mock()
    monkeypatch.setattr(player_state_module, "append_runtime_log", log)

    host._log_player_event("diagnostic", entry={"id": 17, "src": "private-url"})

    log.assert_called_once_with(
        "player", "diagnostic", grid_id=id(host), page_id=id(host.page),
        entry_id=17, label=None,
    )


def test_cancelled_refresh_loop_records_stop_reason():
    async def run():
        host = _make_refresh_host()
        host.page = SimpleNamespace(update=Mock())
        events = []
        host._log_player_event = lambda event, entry=None, **fields: events.append(
            (event, fields)
        )
        task = asyncio.create_task(host._download_refresh_loop())
        await asyncio.sleep(0)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        assert [name for name, _ in events] == [
            "download_refresh_loop_started",
            "download_refresh_loop_stopped",
        ]
        assert events[1][1]["reason"] == "cancelled"
        assert events[0][1]["loop_id"] == events[1][1]["loop_id"]

    asyncio.run(run())


def test_refresh_loop_correlates_grid_page_entries_and_lifecycle(monkeypatch):
    host = _make_refresh_host()
    host.page = SimpleNamespace(
        update=Mock(side_effect=RuntimeError("Cannot update destroyed session"))
    )
    events = []
    host._log_player_event = lambda event, entry=None, **fields: events.append(
        (event, fields)
    )
    monkeypatch.setattr(player_download_module, "append_runtime_log", Mock())

    async def immediate_sleep(_delay):
        await asyncio.sleep(0)

    monkeypatch.setattr(
        player_download_module, "asyncio", SimpleNamespace(sleep=immediate_sleep)
    )

    asyncio.run(host._download_refresh_loop())

    by_name = {name: fields for name, fields in events}
    started = by_name["download_refresh_loop_started"]
    failed = by_name["download_refresh_session_destroyed"]
    stopped = by_name["download_refresh_loop_stopped"]
    assert started["grid_id"] == id(host)
    assert started["page_id"] == id(host.page)
    assert started["loop_id"]
    assert failed["grid_id"] == stopped["grid_id"] == started["grid_id"]
    assert failed["page_id"] == stopped["page_id"] == started["page_id"]
    assert failed["loop_id"] == stopped["loop_id"] == started["loop_id"]
    assert failed["entry_ids"] == [17]
    assert stopped["reason"] == "session_destroyed"


def test_slow_refresh_reports_actual_stage_durations(monkeypatch):
    host = _make_refresh_host()
    clock = [10.0]
    events = []

    def refresh_details():
        clock[0] += 3.0

    def update():
        clock[0] += 0.25

    def log_event(event, entry=None, **fields):
        events.append((event, fields))
        if event == "download_refresh_slow_cycle":
            host._shutdown_started = True

    host.page = SimpleNamespace(update=update)
    host._refresh_player_detail_controls = refresh_details
    host._log_player_event = log_event
    monkeypatch.setattr(player_download_module, "append_runtime_log", Mock())
    monkeypatch.setattr(
        player_download_module, "time", SimpleNamespace(monotonic=lambda: clock[0])
    )

    async def immediate_sleep(_delay):
        await asyncio.sleep(0)

    monkeypatch.setattr(
        player_download_module, "asyncio", SimpleNamespace(sleep=immediate_sleep)
    )
    asyncio.run(host._download_refresh_loop())

    slow = next(fields for name, fields in events if name == "download_refresh_slow_cycle")
    assert slow["elapsed_ms"] == 3250
    assert slow["stage_elapsed_ms"]["refresh_player_detail_controls"] == 3000
    assert slow["stage_elapsed_ms"]["page_update"] == 250


def test_refresh_loop_reports_observed_entry_changes(monkeypatch):
    host = _make_refresh_host()
    events = []
    cycles = []

    async def snapshot():
        cycles.append(True)
        if len(cycles) == 2:
            host.entries.clear()

    host._snapshot_player_runtime_states = snapshot
    host.page = SimpleNamespace(
        update=Mock(side_effect=[None, RuntimeError("destroyed session")])
    )
    host._log_player_event = lambda event, entry=None, **fields: events.append(
        (event, fields)
    )
    monkeypatch.setattr(player_download_module, "append_runtime_log", Mock())

    async def immediate_sleep(_delay):
        await asyncio.sleep(0)

    monkeypatch.setattr(
        player_download_module, "asyncio", SimpleNamespace(sleep=immediate_sleep)
    )
    asyncio.run(host._download_refresh_loop())

    change = next(fields for name, fields in events if name == "download_refresh_entries_changed")
    assert change["entry_ids_before"] == [17]
    assert change["entry_ids_after"] == []
    failure = next(fields for name, fields in events if name == "download_refresh_session_destroyed")
    assert failure["loop_id"] == change["loop_id"]
    assert failure["entry_count"] == 0


def test_refresh_loop_failure_logs_stage_and_entry_ids(monkeypatch):
    host = _make_refresh_host()
    host.page = SimpleNamespace(update=Mock(side_effect=RuntimeError("update failed")))
    events = []

    def log_event(event, entry=None, **fields):
        events.append((event, fields))
        if event == "download_refresh_failed":
            host._shutdown_started = True

    host._log_player_event = log_event
    monkeypatch.setattr(player_download_module, "append_runtime_log", Mock())

    async def immediate_sleep(_delay):
        await asyncio.sleep(0)

    monkeypatch.setattr(
        player_download_module,
        "asyncio",
        SimpleNamespace(sleep=immediate_sleep),
    )

    asyncio.run(host._download_refresh_loop())

    assert [name for name, _ in events] == [
        "download_refresh_loop_started",
        "download_refresh_failed",
        "download_refresh_loop_stopped",
    ]
    start, failed, stopped = (fields for _, fields in events)
    assert failed == {
        "grid_id": id(host),
        "page_id": id(host.page),
        "loop_id": start["loop_id"],
        "error_type": "RuntimeError",
        "error": "update failed",
        "stage": "page_update",
        "entry_count": 1,
        "entry_ids": [17],
    }
    assert stopped["reason"] == "shutdown"


def test_refresh_loop_destroyed_session_logs_before_stopping(monkeypatch):
    host = _make_refresh_host()
    host.page = SimpleNamespace(
        update=Mock(side_effect=RuntimeError("Cannot update destroyed session"))
    )
    events = []
    host._log_player_event = lambda event, entry=None, **fields: events.append(
        (event, fields)
    )
    append_runtime_log = Mock()
    monkeypatch.setattr(
        player_download_module,
        "append_runtime_log",
        append_runtime_log,
    )

    async def immediate_sleep(_delay):
        await asyncio.sleep(0)

    monkeypatch.setattr(
        player_download_module,
        "asyncio",
        SimpleNamespace(sleep=immediate_sleep),
    )

    asyncio.run(host._download_refresh_loop())

    assert [name for name, _ in events] == [
        "download_refresh_loop_started",
        "download_refresh_session_destroyed",
        "download_refresh_loop_stopped",
    ]
    start, failed, stopped = (fields for _, fields in events)
    assert failed == {
        "grid_id": id(host),
        "page_id": id(host.page),
        "loop_id": start["loop_id"],
        "error_type": "RuntimeError",
        "error": "Cannot update destroyed session",
        "stage": "page_update",
        "entry_count": 1,
        "entry_ids": [17],
    }
    assert stopped["reason"] == "session_destroyed"
    append_runtime_log.assert_not_called()


def test_slow_refresh_cycle_logs_duration_and_stage(monkeypatch):
    host = _make_refresh_host()
    clock = [10.0]
    host.page = SimpleNamespace(update=Mock(side_effect=lambda: clock.__setitem__(0, 12.25)))
    events = []

    def log_event(event, entry=None, **fields):
        events.append((event, fields))
        if event == "download_refresh_slow_cycle":
            host._shutdown_started = True

    host._log_player_event = log_event
    monkeypatch.setattr(player_download_module, "append_runtime_log", Mock())
    monkeypatch.setattr(
        player_download_module,
        "time",
        SimpleNamespace(monotonic=lambda: clock[0]),
    )

    async def immediate_sleep(_delay):
        await asyncio.sleep(0)

    monkeypatch.setattr(
        player_download_module,
        "asyncio",
        SimpleNamespace(sleep=immediate_sleep),
    )

    asyncio.run(host._download_refresh_loop())

    assert [name for name, _ in events] == [
        "download_refresh_loop_started",
        "download_refresh_slow_cycle",
        "download_refresh_loop_stopped",
    ]
    slow = events[1][1]
    assert slow["stage"] == "page_update"
    assert slow["elapsed_ms"] == 2250
    assert slow["stage_elapsed_ms"]["page_update"] == 2250
    assert slow["entry_count"] == 1
    assert slow["entry_ids"] == [17]
