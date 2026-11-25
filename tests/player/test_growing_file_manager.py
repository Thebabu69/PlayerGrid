"""Tests für den GrowingFileManager."""

import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest

from src.player.growing_file_manager import GrowingFileManager
from tests.player.test_stream_lifecycle import DummyPlayerApp


class DummyHost:
    def __init__(self):
        self.entries = []
        self.active_downloads = []
        self._growing_prefetch_cache = {}
        self._growing_prefetch_sizes = {}
        self.GROWING_REFRESH_INTERVAL_SECONDS = 5.0
        self.GROWING_EOF_TOLERANCE_MS = 1500


def test_part_number_and_next_part():
    mgr = GrowingFileManager(DummyHost())
    p1 = Path("test.part1.mp4")
    assert mgr.part_number(p1) == 1

    p_norm = Path("test.mp4")
    assert mgr.part_number(p_norm) is None


def test_take_prefetched_growing_file():
    host = DummyHost()
    mgr = GrowingFileManager(host)
    out_path = Path("C:/videos/rec.mp4")
    target_part = Path("C:/videos/rec.part1.mp4")
    
    host._growing_prefetch_cache[str(out_path)] = target_part
    assert mgr.take_prefetched_growing_file(out_path) == target_part
    # Nach take sollte der Cache leer sein
    assert mgr.take_prefetched_growing_file(out_path) is None


def test_has_entry_near_part_eof_false():
    host = DummyHost()
    mgr = GrowingFileManager(host)
    # Keine Einträge
    assert not mgr.has_entry_near_part_eof()

    # Eintrag weit weg vom Dateiende
    host.entries = [{
        "file_path": Path("test.part1.mp4"),
        "player_state": {"position_ms": 1000, "duration_ms": 60000}
    }]
    assert not mgr.has_entry_near_part_eof()


def test_has_entry_near_part_eof_true():
    host = DummyHost()
    mgr = GrowingFileManager(host)
    # Eintrag innerhalb der Toleranz (EOF_TOLERANCE_MS * 2 = 3000ms)
    host.entries = [{
        "file_path": Path("test.part1.mp4"),
        "player_state": {"position_ms": 58000, "duration_ms": 60000}
    }]
    assert mgr.has_entry_near_part_eof()


def test_resolve_growing_file_for_output(tmp_path):
    host = DummyHost()
    mgr = GrowingFileManager(host)

    out_file = tmp_path / "recording.mp4"
    # Wenn Datei nicht existiert -> None
    assert mgr.resolve_growing_file_for_output(out_file) is None

    # Wenn Datei existiert mit Inhalt -> Pfad
    out_file.write_bytes(b"dummy")
    assert mgr.resolve_growing_file_for_output(out_file) == out_file


def test_resolve_growing_file_for_output_part_fallbacks(tmp_path):
    host = DummyHost()
    mgr = GrowingFileManager(host)

    out_file = tmp_path / "stream_rec.mp4"
    part_file = tmp_path / "stream_rec.mp4.part"
    part1_file = tmp_path / "stream_rec.part1.mp4"

    # 1. Nur .part existiert
    part_file.write_bytes(b"stream part data")
    assert mgr.resolve_growing_file_for_output(out_file) == part_file

    # 2. .part1 existiert ebenfalls -> wird bevorzugt
    part1_file.write_bytes(b"stream part1 data")
    assert mgr.resolve_growing_file_for_output(out_file) == part1_file


def test_source_switch_does_not_mark_playing_before_play_confirmation(tmp_path):
    app = DummyPlayerApp()
    part = tmp_path / "capture.part1.mkv"
    part.write_bytes(b"x" * (9 * 1024 * 1024))
    video = MagicMock(playlist=["remote"])
    entry = {
        "id": 1,
        "src": "https://example.com/live.m3u8",
        "file_path": None,
        "video": video,
        "active_download_id": 7,
        "player_state": {"playing": True, "user_paused": False},
    }
    app.entries = [entry]
    app.active_downloads = [{"id": 7, "output_file": tmp_path / "capture.mkv"}]
    app.page.run_task = MagicMock()

    GrowingFileManager(app).refresh_growing_file_players()

    assert entry["player_state"]["playing"] is False


@pytest.mark.parametrize(
    ("stream_status", "expected_reconnecting"),
    [
        pytest.param({"state": "offline"}, False, id="terminal-offline"),
        pytest.param({"state": "checking"}, True, id="checking"),
        pytest.param(
            {"state": "offline", "next_reconnect_at": 123.0},
            True,
            id="scheduled-reconnect",
        ),
    ],
)
def test_refresh_passes_reconnecting_state_to_frozen_frame_pause(
    tmp_path, stream_status, expected_reconnecting
):
    app = DummyPlayerApp()
    file_path = tmp_path / "recording.mp4"
    file_path.write_bytes(b"x")
    video = MagicMock()
    entry = {
        "id": 17,
        "file_path": file_path,
        "video": video,
        "stream_status": stream_status,
        "last_playlist_refresh_size": 1,
        "player_state": {"position_ms": 1000, "duration_ms": 1000},
    }
    app.entries = [entry]
    manager = GrowingFileManager(app)

    manager.refresh_growing_file_players()

    app.page.run_task.assert_called_once()
    call_args = app.page.run_task.call_args.args
    assert call_args[0] == manager._pause_frozen_frame_once
    assert call_args[1] is entry
    assert call_args[2] is video
    assert call_args[3] is expected_reconnecting


def test_frozen_frame_pause_failure_preserves_playback_and_overlay_state():
    app = DummyPlayerApp()
    app._log_player_event = MagicMock()
    video = MagicMock()
    video.pause.side_effect = RuntimeError("pause failed")
    overlay = SimpleNamespace(visible=False, bgcolor=None)
    overlay_text = SimpleNamespace(value="Wiedergabe")
    entry = {
        "id": 17,
        "video": video,
        "player_state": {
            "_frozen_frame_paused": False,
            "playing": True,
            "user_paused": False,
        },
        "status_overlay": overlay,
        "status_overlay_text": overlay_text,
    }
    app.entries = [entry]

    asyncio.run(
        GrowingFileManager(app)._pause_frozen_frame_once(
            entry, video, reconnecting=False
        )
    )

    assert entry["player_state"]["_frozen_frame_paused"] is False
    assert entry["player_state"]["playing"] is True
    assert entry["player_state"]["user_paused"] is False
    assert overlay.visible is False
    assert overlay_text.value == "Wiedergabe"
    video.pause.assert_called_once_with()
    app._log_player_event.assert_called_once_with(
        "video_pause_failed",
        entry=entry,
        error_type="RuntimeError",
        error="pause failed",
    )
    app.page.update.assert_not_called()


def test_segment_append_dispatches_target_and_size_without_global_throttle(tmp_path):
    app = DummyPlayerApp()
    app.GROWING_REFRESH_INTERVAL_SECONDS = 3600
    app._growing_last_refresh_at = 123.0
    target_path = tmp_path / "live.part1.mp4"
    other_path = tmp_path / "other.part1.mp4"
    target_path.write_bytes(b"disk")
    other_path.write_bytes(b"other")
    target = {
        "id": 31,
        "file_path": None,
        "src": target_path.as_uri(),
        "video": SimpleNamespace(playlist=[]),
        "is_live_cache": True,
        "last_playlist_refresh_size": 4,
        "player_state": {},
    }
    other = {
        "id": 32,
        "file_path": other_path,
        "src": other_path.as_uri(),
        "video": SimpleNamespace(playlist=[]),
        "is_live_cache": True,
        "last_playlist_refresh_size": 5,
        "player_state": {},
    }
    app.entries = [target, other]
    manager = GrowingFileManager(app)
    original_refresh = manager.refresh_growing_file_players
    refresh_observations = []

    def observe_refresh(entry_id=None):
        refresh_observations.append(
            (entry_id, dict(app._growing_prefetch_sizes))
        )
        return original_refresh(entry_id=entry_id)

    manager.refresh_growing_file_players = observe_refresh
    event_size = 9000

    assert manager.on_segment_appended(target, target_path, event_size) is True
    scheduled = app.page.run_task.call_args.args
    assert scheduled == (
        manager.refresh_growing_file_players_async,
        target["id"],
        event_size,
    )

    asyncio.run(scheduled[0](*scheduled[1:]))

    assert refresh_observations == [
        (target["id"], {str(target_path): event_size})
    ]
    assert target["last_playlist_refresh_size"] == event_size
    assert other["last_playlist_refresh_size"] == 5
    assert app._growing_last_refresh_at == 123.0

