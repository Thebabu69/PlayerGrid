import asyncio
import types
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from src.player.stream_reconnect_manager import StreamReconnectManager
from src.player.player_grid import PLAYER_RECONNECT_INTERVALS_SECONDS


class DummyHost:
    def __init__(self):
        self.entries = []
        self.page = types.SimpleNamespace(update=MagicMock(), run_task=MagicMock())
        self._stop_auto_record_for_entry = MagicMock(return_value=None)
        self._cancel_growing_monitor = MagicMock()
        self._safe_video_stop = AsyncMock()
        self._safe_video_play = AsyncMock()
        self._sync_player_play_pause_icon = MagicMock()
        self._refresh_player_detail_entry = MagicMock()

    def _find_entry(self, entry_id: int):
        for e in self.entries:
            if e.get("id") == entry_id:
                return e
        return None

    def _ensure_entry_player_state(self, entry):
        return entry.setdefault("player_state", {"playing": True, "muted": True, "volume": 100.0})

    def _ensure_entry_stream_status(self, entry):
        return entry.setdefault("stream_status", {"state": "playing", "reason": ""})

    def _set_entry_stream_status(self, entry, state, reason=""):
        status = self._ensure_entry_stream_status(entry)
        status["state"] = state
        status["reason"] = reason

    def _classify_room_probe_failure(self, err):
        text = str(err).lower()
        if "offline" in text:
            return "offline", "Stream offline"
        if "private" in text:
            return "private", "Private Show"
        return "interrupted", "Netzwerk unterbrochen"


def test_transient_network_errors_trigger_backoff_stages():
    """Flapping Network / Vorübergehender Fehler: Durchläuft Backoff-Phasen 1 bis 3."""
    async def _test():
        host = DummyHost()
        mgr = StreamReconnectManager(host)

        entry = {
            "id": 1,
            "src": "https://example.com/live.m3u8",
            "stream_status": {"state": "playing", "reconnect_attempts": 0},
            "player_state": {"playing": True},
        }
        host.entries = [entry]

        # Versuch 1: Temporärer Netzwerkfehler (z. B. DNS timeout)
        with patch("src.player.room_playback.resolve_room_playback_source", side_effect=OSError("DNS Timeout")):
            await mgr.async_reconnect_stream_task(1, entry["src"], reconnect_count=0)

        # Muss in Stufe 1 gehen (5s Delay)
        st = entry["stream_status"]
        assert st["state"] == "checking"
        assert st["reconnect_attempts"] == 1
        assert "Reconnect 1/3" in st["reason"]
        assert st["next_reconnect_at"] is not None

        # Versuch 2
        with patch("src.player.room_playback.resolve_room_playback_source", side_effect=OSError("Connection reset")):
            await mgr.async_reconnect_stream_task(1, entry["src"], reconnect_count=1)

        assert entry["stream_status"]["reconnect_attempts"] == 2
        assert "Reconnect 2/3" in entry["stream_status"]["reason"]

        # Versuch 3
        with patch("src.player.room_playback.resolve_room_playback_source", side_effect=OSError("Host unreachable")):
            await mgr.async_reconnect_stream_task(1, entry["src"], reconnect_count=2)

        assert entry["stream_status"]["reconnect_attempts"] == 3
        assert "Reconnect 3/3" in entry["stream_status"]["reason"]

    asyncio.run(_test())


def test_terminal_error_aborts_backoff_immediately():
    """Terminaler Fehler (z. B. Room offline) bricht den Backoff sofort ab, ohne Retries."""
    async def _test():
        host = DummyHost()
        mgr = StreamReconnectManager(host)

        entry = {
            "id": 2,
            "src": "https://example.com/live.m3u8",
            "video": types.SimpleNamespace(),
            "stream_status": {"state": "playing", "reconnect_attempts": 1},
            "player_state": {"playing": True},
        }
        host.entries = [entry]

        with patch("src.player.room_playback.resolve_room_playback_source", side_effect=RuntimeError("Room offline")):
            await mgr.async_reconnect_stream_task(2, entry["src"], reconnect_count=1)

        st = entry["stream_status"]
        # Kein weiterer Reconnect geplant
        assert st["state"] == "offline"
        assert st["reconnect_attempts"] == 0
        assert st["next_reconnect_at"] is None
        # Ohne lokale Wiedergabe stoppt das Video
        host._safe_video_stop.assert_called_once()

    asyncio.run(_test())


def test_reconnect_success_resets_attempts_and_restores_stream():
    """Erfolgreicher Reconnect setzt Zähler zurück und stellt Wiedergabe wieder her."""
    async def _test():
        host = DummyHost()
        mgr = StreamReconnectManager(host)

        mock_video = types.SimpleNamespace()
        entry = {
            "id": 3,
            "src": "https://example.com/live.m3u8",
            "video": mock_video,
            "stream_status": {"state": "checking", "reconnect_attempts": 2},
            "player_state": {"playing": True},
        }
        host.entries = [entry]

        with patch("src.player.room_playback.resolve_room_playback_source", return_value="https://example.com/new_live.m3u8"), \
             patch("flet_video.VideoMedia") as mock_vm:
            await mgr.async_reconnect_stream_task(3, entry["src"], reconnect_count=2)

        assert entry["stream_status"]["state"] == "playing"
        assert entry["stream_status"]["reconnect_attempts"] == 0
        assert entry["stream_status"]["next_reconnect_at"] is None
        assert entry["src"] == "https://example.com/new_live.m3u8"
        mock_vm.assert_called_once_with("https://example.com/new_live.m3u8")

    asyncio.run(_test())
