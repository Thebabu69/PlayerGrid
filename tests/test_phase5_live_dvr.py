"""Tests for Phase 5: Live DVR & Handoff Playback.

Covers:
1. PlayerCardBuilder:
   - Instantiation of player_live_button, player_live_dot, player_live_text.
   - Visibility of player_live_button when is_live_cache=True or HTTP/HLS URL.
2. PlayerRenderMixin._update_player_card_progress_ui:
   - At dur_ms = 60000, pos_ms = 59000 (delay 1s <= 3s):
     - live_dot.bgcolor == ft.Colors.RED_400
     - live_text.value == "LIVE"
     - live_btn.tooltip == "Am Live-Ende (<3s Versatz)"
   - At dur_ms = 60000, pos_ms = 40000 (delay 20s > 3s, rewound / DVR delay):
     - live_dot.bgcolor == ft.Colors.GREY_400
     - live_text.value == "-00:20"
     - "hinter Live" in live_btn.tooltip
3. PlayerRenderMixin._jump_player_to_live_task:
   - Resets live_text.value = "LIVE" and live_dot.bgcolor = ft.Colors.RED_400.
4. PlayerSourcesMixin._handle_live_cache_close_action:
   - Calls cleanup_dvr_heartbeat and returns True.
"""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import patch
import flet as ft
import pytest

from src.player.player_sources_mixin import PlayerSourcesMixin
from src.player.player_state_mixin import PlayerStateMixin
from src.ui.player_card_builder import PlayerCardBuilder
from src.ui.player_render_mixin import PlayerRenderMixin


class DummyHost:
    """Minimal dummy host for PlayerCardBuilder providing real controls and required methods."""

    def __init__(self, player_only_mode: bool = False) -> None:
        self.player_only_mode = player_only_mode
        self.app_settings = {"roomcard_favorites": ["fav-1"], "master_volume": 100.0}
        self.page = type(
            "Page",
            (),
            {
                "update": lambda self: None,
                "window": type("Window", (), {"full_screen": False, "fullscreen": False})(),
            },
        )()

    def _new_player_state(self, state: dict | None = None) -> dict:
        base = {
            "playing": True,
            "volume": 80.0,
            "muted": False,
            "playback_rate": 1.0,
        }
        if state:
            base.update(state)
        return base

    def _player_action_button(self, icon, tooltip, on_click, icon_size=18):
        return ft.IconButton(icon=icon, tooltip=tooltip, on_click=on_click, icon_size=icon_size)

    def _player_favorite_key(self, source: str) -> str | None:
        return "fav-1"

    def _toggle_player_favorite(self, source: str) -> None:
        pass

    def _is_playback_only_source(self, source: str) -> bool:
        return False

    def keep_auto_recording_now(self, entry_id: int) -> None:
        pass

    def start_download_for_source(self, source: str) -> None:
        pass

    def _build_player_action_menu_items(self, entry_id: int, source=None, original_src=None):
        return []

    def remove_source(self, entry_id: int) -> None:
        pass

    def _on_volume_slider_change(self, entry_id: int, val: float) -> None:
        pass

    def _toggle_player_mute(self, entry_id: int) -> None:
        pass

    def _toggle_player_play_pause(self, entry_id: int) -> None:
        pass

    def _cycle_player_speed(self, entry_id: int) -> None:
        pass

    def _set_player_speed(self, entry_id: int, speed: float) -> None:
        pass

    def _set_player_volume_level(self, entry_id: int, level: float) -> None:
        pass

    def _jump_player_to_live(self, entry_id: int) -> None:
        pass

    def _open_player_pip(self, entry_id: int) -> None:
        pass

    def _toggle_window_fullscreen(self, entry_id: int) -> None:
        pass

    def _audio_solo_player(self, entry_id: int) -> None:
        pass

    def _on_player_card_hover(self, event, entry_id: int) -> None:
        pass

    def _on_progress_slider_change_start(self, entry_id: int) -> None:
        pass

    def _on_progress_slider_change(self, entry_id: int, val: float) -> None:
        pass

    def _on_progress_slider_seek(self, entry_id: int, val: float) -> None:
        pass

    def _on_player_video_ready(self, entry_id: int) -> None:
        pass

    def _on_player_video_complete(self, entry_id: int) -> None:
        pass

    def _on_player_video_duration_change(self, entry_id: int, data) -> None:
        pass

    def _on_player_video_position_change(self, entry_id: int, data) -> None:
        pass

    def _grid_card_width(self) -> float:
        return 360.0

    def _find_entry(self, entry_id: int) -> dict | None:
        return {"id": entry_id, "is_live": True, "auto_record": False, "active_download_id": None}


class DummyRenderHost(PlayerStateMixin, PlayerRenderMixin):
    """Host implementing PlayerStateMixin and PlayerRenderMixin for progress and jump testing."""

    def __init__(self) -> None:
        self.status = ft.Text("")
        self.page = type("Page", (), {"update": lambda self: None})()
        self.entries: list[dict[str, Any]] = []

    def _sync_player_play_pause_icon(self, entry: dict) -> None:
        pass

    def _sync_player_stream_health(self, entry: dict) -> None:
        pass

    def _find_entry(self, entry_id: int):
        for e in self.entries:
            if e.get("id") == entry_id:
                return e
        return None


class DummySourcesHost(PlayerSourcesMixin):
    """Host implementing PlayerSourcesMixin for live cache close action testing."""

    def __init__(self) -> None:
        self.status = ft.Text("")
        self.page = type("Page", (), {"update": lambda self: None})()


# ============================================================================
# Test Cases
# ============================================================================

def test_player_card_builder_live_controls_initialization():
    """Prüfe PlayerCardBuilder:

    - Instanziiert player_live_button, player_live_dot, player_live_text.
    - Sichtbarkeit von player_live_button bei is_live_cache=True oder HTTP/HLS URL.
    """
    host = DummyHost()
    builder = PlayerCardBuilder(host)

    # 1. Test mit is_live_cache=True
    card_live_cache, _ = builder.build_player_card(
        entry_id=1,
        src="C:/temp/cache_segment.mp4",
        label="Live Cache Test",
        is_live_cache=True,
    )

    assert hasattr(card_live_cache, "player_live_button"), "player_live_button must be attached to card"
    assert hasattr(card_live_cache, "player_live_dot"), "player_live_dot must be attached to card"
    assert hasattr(card_live_cache, "player_live_text"), "player_live_text must be attached to card"
    assert card_live_cache.player_is_live_cache is True
    assert card_live_cache.player_live_button.visible is True, "player_live_button should be visible for live cache"
    assert isinstance(card_live_cache.player_live_dot, ft.Container)
    assert isinstance(card_live_cache.player_live_text, ft.Text)
    assert card_live_cache.player_live_text.value == "LIVE"

    # 2. Test mit HTTP/HLS Stream URL
    card_http_stream, _ = builder.build_player_card(
        entry_id=2,
        src="https://live.example.com/stream.m3u8",
        label="HTTP Stream Test",
        is_live_cache=False,
    )
    assert card_http_stream.player_live_button.visible is True, "player_live_button should be visible for HTTP/HTTPS"

    # 3. Test mit rein lokaler Datei ohne is_live_cache und ohne is_live
    host_local = DummyHost()
    host_local._find_entry = lambda eid: {"id": eid, "is_live": False, "auto_record": False, "active_download_id": None}
    builder_local = PlayerCardBuilder(host_local)
    card_local, _ = builder_local.build_player_card(
        entry_id=3,
        src="C:/videos/my_recording.mp4",
        label="Local Recording",
        is_live_cache=False,
    )
    assert card_local.player_live_button.visible is False, "player_live_button should be invisible for local file"


def test_update_player_card_progress_ui_live_and_delay():
    """Prüfe _update_player_card_progress_ui:

    - Bei dur_ms = 60000, pos_ms = 59000 (Versatz 1s <= 3s):
      - live_dot.bgcolor == ft.Colors.RED_400
      - live_text.value == "LIVE"
      - live_btn.tooltip == "Am Live-Ende (<3s Versatz)"
    - Bei dur_ms = 60000, pos_ms = 40000 (Versatz 20s > 3s, zurückgespult / DVR Delay):
      - live_dot.bgcolor == ft.Colors.GREY_400
      - live_text.value == "-00:20"
      - "hinter Live" in live_btn.tooltip
    """
    host = DummyHost()
    builder = PlayerCardBuilder(host)
    card, video = builder.build_player_card(
        entry_id=1,
        src="https://live.example.com/hls.m3u8",
        label="Stream 1",
        is_live_cache=True,
    )

    render_host = DummyRenderHost()

    entry = {
        "id": 1,
        "src": "https://live.example.com/hls.m3u8",
        "is_live_cache": True,
        "is_live": True,
        "card": card,
        "video": video,
        "player_state": {"duration_ms": 60000, "position_ms": 59000},
    }
    render_host.entries.append(entry)

    # Case A: Live-Ende (1 Sekunde Versatz <= 3s)
    render_host._update_player_card_progress_ui(entry)

    assert card.player_live_dot.bgcolor == ft.Colors.RED_400
    assert card.player_live_text.value == "LIVE"
    assert card.player_live_button.tooltip == "Am Live-Ende (<3s Versatz)"

    # Case B: Zurückgespult / DVR Delay (20 Sekunden Versatz > 3s)
    entry["player_state"]["position_ms"] = 40000  # 40000ms position -> 20000ms delay
    render_host._update_player_card_progress_ui(entry)

    assert card.player_live_dot.bgcolor == ft.Colors.GREY_400
    assert card.player_live_text.value == "-00:20"
    assert "hinter Live" in card.player_live_button.tooltip
    assert "Klicken um zum Live-Ende zu springen" in card.player_live_button.tooltip


def test_jump_player_to_live_task():
    """Prüfe _jump_player_to_live_task:

    - Setzt live_text.value = "LIVE" und live_dot.bgcolor = ft.Colors.RED_400 zurück.
    """
    host = DummyHost()
    builder = PlayerCardBuilder(host)
    card, _ = builder.build_player_card(
        entry_id=1,
        src="https://live.example.com/hls.m3u8",
        label="Stream 1",
        is_live_cache=True,
    )

    # Initial verändern, um Delayed-Zustand zu simulieren
    card.player_live_dot.bgcolor = ft.Colors.GREY_400
    card.player_live_text.value = "-00:25"
    card.player_live_button.tooltip = "00:25 hinter Live"

    render_host = DummyRenderHost()

    class FakeVideo:
        def __init__(self):
            self.seek_called_with = None
            self.play_calls = 0

        def seek(self, target_ms: int):
            self.seek_called_with = target_ms
            return None

        def play(self):
            self.play_calls += 1

    fake_video = FakeVideo()

    entry = {
        "id": 1,
        "src": "https://live.example.com/hls.m3u8",
        "is_live_cache": True,
        "is_live": True,
        "card": card,
        "video": fake_video,
        "player_state": {
            "duration_ms": 120000,
            "position_ms": 95000,
            "playing": False,
            "user_paused": False,
        },
    }
    render_host.entries.append(entry)

    # Ausführen der synchronen Event-Loop für den async Task
    asyncio.run(render_host._jump_player_to_live_task(1))

    assert card.player_live_text.value == "LIVE"
    assert card.player_live_dot.bgcolor == ft.Colors.RED_400
    assert card.player_live_button.tooltip == "Am Live-Ende (<3s Versatz)"
    assert fake_video.seek_called_with == 119000  # dur_ms - 1000 = 120000 - 1000
    assert fake_video.play_calls == 1
    assert entry["player_state"]["playing"] is True


def test_handle_live_cache_close_action():
    """Prüfe _handle_live_cache_close_action:

    - Ruft cleanup_dvr_heartbeat auf und gibt True zurück.
    """
    sources_host = DummySourcesHost()
    entry = {
        "id": 42,
        "recording_key": "rec_test_key_123",
        "is_live_cache": True,
    }

    with patch("src.runtime.dvr_handoff.cleanup_dvr_heartbeat") as mock_cleanup:
        result = sources_host._handle_live_cache_close_action(entry)

        assert result is True, "_handle_live_cache_close_action must return True"
        mock_cleanup.assert_called_once_with("rec_test_key_123")

    # Fallback auf id als key falls recording_key fehlt
    entry_without_key = {
        "id": 99,
        "is_live_cache": True,
    }

    with patch("src.runtime.dvr_handoff.cleanup_dvr_heartbeat") as mock_cleanup:
        result = sources_host._handle_live_cache_close_action(entry_without_key)

        assert result is True
        mock_cleanup.assert_called_once_with("99")
