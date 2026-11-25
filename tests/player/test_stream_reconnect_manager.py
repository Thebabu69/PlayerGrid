"""Tests für den StreamReconnectManager."""

import asyncio
import sys
import threading
import types
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from src.player.stream_reconnect_manager import StreamReconnectManager
from src.ui.player_render_mixin import PlayerRenderMixin


class DummyHost:
    def __init__(self):
        self._reconnect_semaphore_obj = None
        self.entries = []
        self.status = MagicMock()
        self.page = MagicMock()

    def _find_entry(self, entry_id):
        for e in self.entries:
            if e.get("id") == entry_id:
                return e
        return None

    def _ensure_entry_stream_status(self, entry):
        return entry.setdefault("stream_status", {})

    def _ensure_entry_player_state(self, entry):
        return entry.setdefault("player_state", {})

    def _set_entry_stream_status(self, entry, state, reason):
        status = self._ensure_entry_stream_status(entry)
        status["state"] = state
        status["reason"] = reason

    def _refresh_player_detail_entry(self, entry):
        pass

    async def _safe_video_play(self, video):
        pass

    async def _safe_video_stop(self, video):
        pass

    def _classify_room_probe_failure(self, err):
        return "offline", "Stream offline"

    def _stop_auto_record_for_entry(self, entry):
        return None


def test_get_reconnect_semaphore_singleton():
    host = DummyHost()
    mgr = StreamReconnectManager(host)

    sem1 = mgr.get_reconnect_semaphore()
    sem2 = mgr.get_reconnect_semaphore()
    assert sem1 is sem2
    assert isinstance(sem1, asyncio.Semaphore)


def test_dispatch_stream_reconnect_task_via_page_run_task():
    host = DummyHost()
    host.page.run_task = MagicMock()
    mgr = StreamReconnectManager(host)

    entry = {"id": 1, "label": "test_room"}
    mgr.dispatch_stream_reconnect_task(entry, "https://example.com/room", 1)
    host.page.run_task.assert_called_once()
    assert host.page.run_task.call_args[0][0] == mgr.async_reconnect_stream_task
    assert host.page.run_task.call_args[0][1] == 1


def test_dispatch_failure_releases_reconnect_guard():
    host = DummyHost()
    host.page.run_task = MagicMock(side_effect=RuntimeError("page unavailable"))
    entry = {
        "id": 2,
        "stream_status": {"check_running": True},
    }
    host.entries.append(entry)
    manager = StreamReconnectManager(host)

    with patch("src.player.stream_reconnect_manager.append_runtime_log") as log:
        manager.dispatch_stream_reconnect_task(
            entry, "https://example.com/room", 1
        )

    assert entry["stream_status"]["check_running"] is False
    log.assert_called_once()
    assert log.call_args.args[1] == "stream_reconnect_dispatch_failed"


def test_async_reconnect_stream_task_success():
    host = DummyHost()
    mgr = StreamReconnectManager(host)

    events = []
    video_mock = types.SimpleNamespace(autoplay=False, playlist=["old-playlist"])
    video_mock.update = lambda: events.append(("update", tuple(video_mock.playlist)))

    async def safe_video_play(video):
        events.append(("play", tuple(video.playlist)))
        return True

    host._safe_video_play = safe_video_play
    entry = {
        "id": 42,
        "label": "test_cam",
        "video": video_mock,
        "src": "old_src",
        "stream_status": {},
        "player_state": {
            "position_ms": 1_234_567,
            "duration_ms": 7_200_000,
        },
    }
    host.entries.append(entry)

    fresh_source = "https://cdn.example/live.m3u8"
    fake_flet_video = types.SimpleNamespace(VideoMedia=lambda src: src)
    with (
        patch(
            "src.player.room_playback.resolve_room_playback_source",
            return_value=fresh_source,
        ),
        patch.dict(sys.modules, {"flet_video": fake_flet_video}),
    ):
        asyncio.run(
            mgr.async_reconnect_stream_task(
                42, "https://example.com/test_cam", 1
            )
        )

    assert entry["src"] == fresh_source
    assert entry["playback_src"] == fresh_source
    assert entry["player_state"]["position_ms"] == 0
    assert entry["player_state"]["duration_ms"] == 0
    assert video_mock.playlist == [fresh_source]
    assert events == [
        ("update", (fresh_source,)),
        ("play", (fresh_source,)),
    ]
    assert entry["stream_status"]["state"] == "playing"
    assert entry["stream_status"]["reconnect_attempts"] == 0
    assert entry["stream_status"]["check_running"] is False


def test_reconnect_does_not_report_playing_when_play_fails():
    host = DummyHost()
    manager = StreamReconnectManager(host)
    host._safe_video_play = AsyncMock(return_value=False)
    video = MagicMock()
    entry = {
        "id": 43,
        "label": "play-fails",
        "video": video,
        "src": "old_src",
        "stream_status": {},
        "player_state": {},
    }
    host.entries.append(entry)

    with patch(
        "src.player.room_playback.resolve_room_playback_source",
        return_value="https://cdn.example/live.m3u8",
    ):
        asyncio.run(manager.async_reconnect_stream_task(43, "https://example.com/room", 1))

    assert entry["player_state"]["playing"] is False
    assert entry["player_state"]["user_paused"] is True
    assert entry["stream_status"]["state"] == "checking"


def test_closing_player_cancels_pending_stream_reconnect():
    async def _test():
        host = DummyHost()
        mgr = StreamReconnectManager(host)
        resolver_started = threading.Event()
        release_resolver = threading.Event()
        resolver_finished = threading.Event()

        def delayed_resolver(_room_url):
            resolver_started.set()
            try:
                if not release_resolver.wait(2):
                    raise TimeoutError("test resolver release timed out")
                return "https://cdn.example/fresh.m3u8"
            finally:
                resolver_finished.set()

        video = types.SimpleNamespace(autoplay=False, playlist=[])
        entry = {
            "id": 55,
            "src": "https://example.com/room",
            "video": video,
            "stream_status": {"check_running": True},
            "player_state": {"playing": False},
        }
        host.entries.append(entry)

        with patch(
            "src.player.room_playback.resolve_room_playback_source",
            side_effect=delayed_resolver,
        ):
            reconnect_task = asyncio.create_task(
                mgr.async_reconnect_stream_task(55, entry["src"], 1)
            )
            assert await asyncio.to_thread(resolver_started.wait, 1)

            PlayerRenderMixin._cancel_player_reconnect_tasks(host, 55)
            try:
                await reconnect_task
            except asyncio.CancelledError:
                pass

            release_resolver.set()
            assert await asyncio.to_thread(resolver_finished.wait, 1)
            await asyncio.sleep(0)

        assert entry["src"] == "https://example.com/room"
        assert video.autoplay is False
        assert video.playlist == []
        assert not host.__dict__.get("_stream_reconnect_tasks")
        assert not host.__dict__.get("_player_reconnect_tasks")

    asyncio.run(_test())


def test_terminal_reconnect_switches_to_available_recording(tmp_path):
    output_file = tmp_path / "room.mkv"
    recording_part = tmp_path / "room.part1.mkv"
    recording_part.write_bytes(b"recorded video")
    video = types.SimpleNamespace(
        autoplay=False,
        playlist=[],
        get_duration=AsyncMock(return_value=10000),
        seek=AsyncMock(),
    )
    entry = {
        "id": 73,
        "label": "test_room",
        "src": "https://cdn.example/expired.m3u8",
        "original_src": "https://example.com/room",
        "video": video,
        "stream_status": {"state": "checking", "check_running": True},
        "player_state": {"playing": False, "position_ms": 12000},
        "auto_record": True,
    }
    host = DummyHost()
    host.entries.append(entry)
    recording_job = {"id": 9, "output_file": output_file}
    host._stop_auto_record_for_entry = MagicMock(return_value=recording_job)
    host._safe_video_play = AsyncMock()
    manager = StreamReconnectManager(host)
    fake_flet_video = types.SimpleNamespace(VideoMedia=lambda src: src)

    with (
        patch(
            "src.player.room_playback.resolve_room_playback_source",
            return_value=None,
        ),
        patch.dict(sys.modules, {"flet_video": fake_flet_video}),
    ):
        asyncio.run(
            manager.async_reconnect_stream_task(
                entry_id=73,
                room_url="https://example.com/room",
                reconnect_count=3,
            )
        )

    expected_source = recording_part.as_uri()
    assert entry["src"] == expected_source
    assert entry["playback_src"] == expected_source
    assert entry["file_path"] == recording_part
    assert entry["pending_recording_job"] is recording_job
    assert entry["stream_offline"] is True
    assert entry["player_state"]["playing"] is True
    assert entry["player_state"]["position_ms"] == 9000
    assert entry["player_state"]["duration_ms"] == 10000
    assert video.playlist == [expected_source]
    video.seek.assert_awaited_once_with(9000)
    host._safe_video_play.assert_awaited_once_with(video)


def test_terminal_reconnect_without_recording_stops_remote_player(tmp_path):
    video = types.SimpleNamespace(autoplay=False, playlist=[])
    entry = {
        "id": 74,
        "src": "https://cdn.example/expired.m3u8",
        "original_src": "https://example.com/room",
        "video": video,
        "stream_status": {"state": "checking", "check_running": True},
        "player_state": {"playing": True, "user_paused": False},
        "auto_record": True,
    }
    host = DummyHost()
    host.entries.append(entry)
    host._stop_auto_record_for_entry = MagicMock(
        return_value={"id": 10, "output_file": tmp_path / "missing.mkv"}
    )
    host._safe_video_stop = AsyncMock()
    manager = StreamReconnectManager(host)

    with patch(
        "src.player.room_playback.resolve_room_playback_source",
        return_value=None,
    ):
        asyncio.run(
            manager.async_reconnect_stream_task(
                entry_id=74,
                room_url="https://example.com/room",
                reconnect_count=3,
            )
        )

    assert entry["stream_ended"] is True
    assert entry["player_state"]["playing"] is False
    host._safe_video_stop.assert_awaited_once_with(video)
