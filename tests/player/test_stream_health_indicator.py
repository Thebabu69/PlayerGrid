from __future__ import annotations

from datetime import datetime, timedelta
import unittest
from unittest.mock import MagicMock

import flet as ft

from src.ui.player_render_mixin import PlayerRenderMixin


class DummyRenderHost(PlayerRenderMixin):
    def __init__(self):
        self.entries = []
        self.page = MagicMock()
        self.reconnected_calls = []

    def _ensure_entry_player_state(self, entry):
        state = entry.setdefault("player_state", {})
        return state

    def _reconnect_player_source(self, entry_id, is_reload=False):
        self.reconnected_calls.append((entry_id, is_reload))


class TestStreamHealthIndicator(unittest.TestCase):
    def setUp(self):
        self.host = DummyRenderHost()
        self.card = MagicMock()
        self.dot = ft.Container(width=6, height=6, bgcolor=ft.Colors.GREEN_400)
        self.badge = ft.Container(content=self.dot, tooltip="")
        self.card.player_health_indicator_dot = self.dot
        self.card.player_health_indicator_badge = self.badge

    def test_health_indicator_green_when_streaming_and_advancing(self):
        entry = {
            "id": 1,
            "card": self.card,
            "stream_ended": False,
            "player_state": {
                "playing": True,
                "user_paused": False,
                "stalled_since": None,
            },
        }
        self.host._sync_player_stream_health(entry)
        self.assertEqual(self.dot.bgcolor, ft.Colors.GREEN_400)
        self.assertIn("Signal stabil", self.badge.tooltip)

    def test_health_indicator_amber_when_buffering(self):
        entry = {
            "id": 2,
            "card": self.card,
            "stream_ended": False,
            "player_state": {
                "playing": True,
                "user_paused": False,
                # Stall duration 3 seconds (between 1s and 8s -> Buffering)
                "stalled_since": datetime.now() - timedelta(seconds=3),
            },
        }
        self.host._sync_player_stream_health(entry)
        self.assertEqual(self.dot.bgcolor, ft.Colors.AMBER_400)
        self.assertIn("Pufferung", self.badge.tooltip)

    def test_health_indicator_red_when_stalled_or_ended(self):
        entry = {
            "id": 3,
            "card": self.card,
            "stream_ended": False,
            "player_state": {
                "playing": True,
                "user_paused": False,
                # Stall duration >= 8s -> Stall
                "stalled_since": datetime.now() - timedelta(seconds=9),
            },
        }
        self.host._sync_player_stream_health(entry)
        self.assertEqual(self.dot.bgcolor, ft.Colors.RED_500)
        self.assertIn("Signal unterbrochen", self.badge.tooltip)

        # Also red when stream_ended is set
        entry["stream_ended"] = True
        entry["player_state"]["stalled_since"] = None
        self.host._sync_player_stream_health(entry)
        self.assertEqual(self.dot.bgcolor, ft.Colors.RED_500)

    def test_health_indicator_paused_when_user_paused(self):
        entry = {
            "id": 4,
            "card": self.card,
            "stream_ended": False,
            "player_state": {
                "playing": False,
                "user_paused": True,
                "stalled_since": None,
            },
        }
        self.host._sync_player_stream_health(entry)
        self.assertEqual(self.dot.bgcolor, ft.Colors.BLUE_GREY_400)
        self.assertIn("Pausiert", self.badge.tooltip)


if __name__ == "__main__":
    unittest.main()
