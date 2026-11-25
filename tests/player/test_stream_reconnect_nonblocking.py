import asyncio
import types
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.player.player_state_mixin import PlayerStateMixin
from src.player.player_sources_mixin import PlayerSourcesMixin
from src.player.player_recording_mixin import PlayerRecordingMixin
from src.player.player_download_mixin import PlayerDownloadMixin
from src.ui.player_render_mixin import PlayerRenderMixin


class DummyPlayerApp(
    PlayerSourcesMixin,
    PlayerRecordingMixin,
    PlayerDownloadMixin,
    PlayerStateMixin,
    PlayerRenderMixin,
):
    def __init__(self):
        self.entries = []
        self.active_downloads = []
        self.completed_downloads = []
        self.download_dir = None
        self.app_settings = {}
        self.status = types.SimpleNamespace(value="")
        self.page = types.SimpleNamespace(update=MagicMock(), run_task=MagicMock())
        self._shutdown_started = False
        self._active_start_keys = set()


def test_stream_disconnect_schedules_reconnect_without_blocking():
    """Wenn ein Stream stoppt/stalled, wird sofort Reconnect 1/3 eingeplant, ohne die Schleife zu blockieren."""
    app = DummyPlayerApp()
    room_url = "https://chaturbate.com/test_room/"
    entry = {
        "id": 1,
        "src": "https://edge.example.com/live/playlist.m3u8",
        "original_src": room_url,
        "player_state": {"playing": False, "user_paused": False},
        "stream_status": {"state": "playing", "reconnect_attempts": 0},
    }
    app.entries = [entry]

    async def run():
        await app._refresh_entry_stream_statuses()

    asyncio.run(run())

    status = entry["stream_status"]
    assert status["state"] == "checking"
    assert status["reconnect_attempts"] == 1
    assert status["next_reconnect_at"] is not None
    assert "Reconnect 1/3 in 5s..." in status["reason"]


def test_user_paused_stream_does_not_reconnect():
    """Wenn der Nutzer den Player bewusst pausiert, darf kein automatischer Reconnect getriggert werden."""
    app = DummyPlayerApp()
    room_url = "https://chaturbate.com/test_room/"
    entry = {
        "id": 1,
        "src": "https://edge.example.com/live/playlist.m3u8",
        "original_src": room_url,
        "player_state": {"playing": False, "user_paused": True},
        "stream_status": {"state": "playing", "reconnect_attempts": 0},
    }
    app.entries = [entry]

    async def run():
        await app._refresh_entry_stream_statuses()

    asyncio.run(run())

    status = entry["stream_status"]
    assert status["state"] == "paused"
    assert status["reconnect_attempts"] == 0
    assert status["next_reconnect_at"] is None


def test_reconnect_countdown_and_task_dispatch():
    """Nach Ablauf des Countdowns wird der Reconnect-Task asynchron angestoßen, ohne die Schleife zu blockieren."""
    app = DummyPlayerApp()
    room_url = "https://chaturbate.com/test_room/"
    entry = {
        "id": 1,
        "src": "https://edge.example.com/live/playlist.m3u8",
        "original_src": room_url,
        "player_state": {"playing": False, "user_paused": False},
        "stream_status": {
            "state": "checking",
            "reconnect_attempts": 1,
            # Countdown in der Vergangenheit -> sofort fällig
            "next_reconnect_at": datetime.now() - timedelta(seconds=1),
            "check_running": False,
        },
    }
    app.entries = [entry]

    async def run():
        with patch.object(app, "_dispatch_stream_reconnect_task") as mock_dispatch:
            await app._refresh_entry_stream_statuses()
            mock_dispatch.assert_called_once_with(entry, room_url, 1)

    asyncio.run(run())

    status = entry["stream_status"]
    assert status["check_running"] is True
    assert status["next_reconnect_at"] is None
    assert "Verbindung wird wiederhergestellt (1/3)..." in status["reason"]


def test_async_reconnect_task_success():
    """Der asynchrone Reconnect-Task löst die URL auf und aktualisiert Playlist & Status."""
    app = DummyPlayerApp()
    room_url = "https://chaturbate.com/test_room/"
    mock_video = types.SimpleNamespace(playlist=[], autoplay=False, play=AsyncMock())
    entry = {
        "id": 1,
        "src": "https://edge.example.com/live/old.m3u8",
        "original_src": room_url,
        "video": mock_video,
        "player_state": {"playing": False, "user_paused": False},
        "stream_status": {
            "state": "checking",
            "reconnect_attempts": 1,
            "check_running": True,
        },
    }
    app.entries = [entry]

    new_url = "https://edge.example.com/live/new.m3u8"
    async def run():
        with patch("src.player.room_playback.resolve_room_playback_source", return_value=new_url), \
             patch("flet_video.VideoMedia") as mock_vm:
            await app._async_reconnect_stream_task(1, room_url, 1)

    asyncio.run(run())

    assert entry["src"] == new_url
    assert entry["player_state"]["playing"] is True
    assert entry["stream_status"]["state"] == "playing"
    assert entry["stream_status"]["reconnect_attempts"] == 0
    assert entry["stream_status"]["check_running"] is False


def test_async_reconnect_task_failure_advances_attempt():
    """Transienter Fehlschlag beim Reconnect 1/3 schaltet sauber auf Reconnect 2/3 (10s Delay)."""
    app = DummyPlayerApp()
    room_url = "https://chaturbate.com/test_room/"
    entry = {
        "id": 1,
        "src": "https://edge.example.com/live/old.m3u8",
        "original_src": room_url,
        "player_state": {"playing": False, "user_paused": False},
        "stream_status": {
            "state": "checking",
            "reconnect_attempts": 1,
            "check_running": True,
        },
    }
    app.entries = [entry]

    async def run():
        with patch("src.player.room_playback.resolve_room_playback_source", side_effect=RuntimeError("Connection timed out")):
            await app._async_reconnect_stream_task(1, room_url, 1)

    asyncio.run(run())

    status = entry["stream_status"]
    assert status["reconnect_attempts"] == 2
    assert status["check_running"] is False
    assert status["next_reconnect_at"] is not None
    assert "Reconnect 2/3 in 10s..." in status["reason"]


def test_async_reconnect_task_fast_exit_on_offline():
    """Bei endgültigen Fehlern (z. B. Stream offline) erfolgt ein sofortiger Fast-Exit ohne 35s Warteschleife."""
    app = DummyPlayerApp()
    room_url = "https://chaturbate.com/test_room/"
    entry = {
        "id": 1,
        "src": "https://edge.example.com/live/old.m3u8",
        "original_src": room_url,
        "player_state": {"playing": False, "user_paused": False},
        "stream_status": {
            "state": "checking",
            "reconnect_attempts": 1,
            "check_running": True,
        },
    }
    app.entries = [entry]

    async def run():
        with patch("src.player.room_playback.resolve_room_playback_source", side_effect=RuntimeError("Room is offline")):
            await app._async_reconnect_stream_task(1, room_url, 1)

    asyncio.run(run())

    status = entry["stream_status"]
    assert status["state"] == "offline"
    assert status["reconnect_attempts"] == 0
    assert status["check_running"] is False
    assert status["reason"] == "Stream ist offline."


def test_ended_stream_does_not_retrigger_reconnect():
    """Ein Stream im Endzustand (ended/offline/private) darf nicht erneut einen Reconnect-Zyklus anstoßen."""
    app = DummyPlayerApp()
    room_url = "https://chaturbate.com/test_room/"
    entry = {
        "id": 1,
        "src": "https://edge.example.com/live/old.m3u8",
        "original_src": room_url,
        "player_state": {"playing": False, "user_paused": False},
        "stream_status": {
            "state": "offline",
            "reconnect_attempts": 0,
            "reason": "Stream ist offline.",
        },
    }
    app.entries = [entry]

    async def run():
        await app._refresh_entry_stream_statuses()

    asyncio.run(run())

    status = entry["stream_status"]
    assert status["state"] == "offline"
    assert status["reconnect_attempts"] == 0
    assert status.get("next_reconnect_at") is None


def test_active_download_prevents_player_reconnect():
    """Wenn ein Download aktiv ist, darf der Player keinen parallelen Reconnect starten (Download steuert Reconnect)."""
    app = DummyPlayerApp()
    room_url = "https://chaturbate.com/test_room/"
    entry = {
        "id": 1,
        "src": "https://edge.example.com/live/old.m3u8",
        "original_src": room_url,
        "active_download_id": 99,
        "player_state": {"playing": False, "user_paused": False},
        "stream_status": {
            "state": "checking",
            "reconnect_attempts": 0,
        },
    }
    app.entries = [entry]
    app.active_downloads = [{"id": 99, "room": room_url, "output_file": None}]

    async def run():
        await app._refresh_entry_stream_statuses()

    asyncio.run(run())

    status = entry["stream_status"]
    # Reconnect wurde NICHT auf Stufe 1 gesetzt, da der Download den Stream steuert
    assert status["reconnect_attempts"] == 0


def test_stop_auto_record_disables_autoplay_and_cancels_monitor():
    """Beim Stoppen der Auto-Aufnahme wird autoplay deaktiviert, die Playlist erhalten (verhindert media_kit Null check Crash) und der Monitor gestoppt."""
    app = DummyPlayerApp()
    mock_video = types.SimpleNamespace(autoplay=True, playlist=["some_file.mkv"])
    entry = {
        "id": 1,
        "auto_record": True,
        "active_download_id": 10,
        "video": mock_video,
    }
    app.entries = [entry]
    app.active_downloads = [{"id": 10, "room": "https://chaturbate.com/test/"}]
    with patch.object(app, "_cancel_growing_monitor") as mock_cancel, \
         patch.object(app, "stop_download") as mock_stop:
        stopped = app._stop_auto_record_for_entry(entry)

        assert stopped is not None
        assert mock_video.autoplay is False
        assert mock_video.playlist == ["some_file.mkv"]
        mock_cancel.assert_called_once_with(entry)
        mock_stop.assert_called_once_with(10)


def test_terminal_stream_exit_pauses_video_and_marks_state():
    """Bei endgültigem Stream-Ende wird das Video pausiert, die Playlist geleert, playing=False und stream_ended gesetzt."""
    app = DummyPlayerApp()
    room_url = "https://chaturbate.com/test_room/"
    mock_video = types.SimpleNamespace(stop=AsyncMock(), pause=AsyncMock(), autoplay=True, playlist=["dummy.m3u8"])
    entry = {
        "id": 1,
        "src": "https://edge.example.com/live/old.m3u8",
        "original_src": room_url,
        "video": mock_video,
        "player_state": {"playing": True, "user_paused": False},
        "stream_status": {
            "state": "checking",
            "reconnect_attempts": 1,
            "check_running": True,
        },
    }
    app.entries = [entry]

    async def run():
        with patch("src.player.room_playback.resolve_room_playback_source", side_effect=RuntimeError("Room is offline")), \
             patch.object(app, "_stop_auto_record_for_entry", return_value=None):
            await app._async_reconnect_stream_task(1, room_url, 1)

    asyncio.run(run())

    assert entry["player_state"]["playing"] is False
    assert entry["player_state"]["user_paused"] is True
    assert entry.get("stream_ended") is True
    assert entry["stream_status"]["state"] == "offline"
    assert mock_video.autoplay is False
    mock_video.pause.assert_awaited_once()
    assert mock_video.playlist == []


def test_refresh_entry_stream_statuses_preserves_terminal_state():
    """_refresh_entry_stream_statuses überschreibt einen terminalen/beendeten Status nicht mit playing."""
    app = DummyPlayerApp()
    entry = {
        "id": 1,
        "player_state": {"playing": True},
        "stream_status": {"state": "offline", "reconnect_attempts": 0},
        "stream_ended": True,
    }
    app.entries = [entry]

    async def run():
        await app._refresh_entry_stream_statuses()

    asyncio.run(run())

    assert entry["stream_status"]["state"] == "offline"


def test_refresh_entry_stream_statuses_logs_entry_failure_and_continues(monkeypatch):
    app = DummyPlayerApp()
    malformed_entry = {"id": 41, "malformed": True}
    valid_entry = {
        "id": 42,
        "player_state": {"playing": True},
        "stream_status": {"state": "checking", "reconnect_attempts": 0},
    }
    app.entries = [malformed_entry, valid_entry]
    processed_entry_ids = []
    append_runtime_log = MagicMock()
    monkeypatch.setattr(
        "src.player.player_state_mixin.append_runtime_log", append_runtime_log
    )
    refresh_single_entry = app._refresh_single_entry_stream_status

    def refresh_entry(entry):
        processed_entry_ids.append(entry["id"])
        if entry.get("malformed"):
            raise RuntimeError("malformed player state")
        refresh_single_entry(entry)

    monkeypatch.setattr(app, "_refresh_single_entry_stream_status", refresh_entry)
    app._refresh_player_detail_entry = MagicMock()

    asyncio.run(app._refresh_entry_stream_statuses())

    append_runtime_log.assert_called_once_with(
        "system_resilience",
        "stream_status_entry_refresh_failed",
        entry_id=41,
        error_type="RuntimeError",
        error="malformed player state",
    )
    assert processed_entry_ids == [41, 42]
    assert valid_entry["stream_status"]["state"] == "playing"


def test_snapshot_skips_ipc_for_ended_stream():
    """_snapshot_single_entry_state fragt keine IPC-Methoden an einem beendeten Player ab."""
    app = DummyPlayerApp()
    mock_video = MagicMock()
    entry = {
        "id": 1,
        "video": mock_video,
        "stream_ended": True,
        "stream_status": {"state": "offline"},
        "player_state": {"playing": True},
    }
    app.entries = [entry]

    async def run():
        await app._snapshot_single_entry_state(entry)

    asyncio.run(run())

    assert entry["player_state"]["playing"] is False
    mock_video.get_current_position.assert_not_called()
    mock_video.is_playing.assert_not_called()


def test_find_auto_record_job_finds_completed_download():
    """_find_auto_record_job findet Jobs auch dann, wenn sie bereits in completed_downloads verschoben wurden."""
    app = DummyPlayerApp()
    entry = {
        "id": 1,
        "auto_record": True,
        "active_download_id": 42,
        "src": "https://chaturbate.com/model/",
    }
    completed_job = {"id": 42, "room": "https://chaturbate.com/model/", "output_file": "path.mkv"}
    app.completed_downloads = [completed_job]

    found = app._find_auto_record_job(entry)
    assert found is not None
    assert found["id"] == 42


