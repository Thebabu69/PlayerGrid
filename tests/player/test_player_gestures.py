from __future__ import annotations

from typing import Any
import pytest
import flet as ft

from src.ui.player_card_builder import PlayerCardBuilder


class DummyPage:
    def __init__(self):
        self.window = type("DummyWindow", (), {"full_screen": False, "fullscreen": False, "update": lambda: None})()
        self.controls = []

    def update(self):
        pass


class DummyHost:
    def __init__(self):
        self.page = DummyPage()
        self.player_only_mode = False
        self.app_settings = {"roomcard_favorites": [], "master_volume": 100.0}
        self.status = ft.Text()
        self.player_entries = []
        self.fullscreen_calls = []

    def _find_entry(self, entry_id: int):
        for e in self.player_entries:
            if e["id"] == entry_id:
                return e
        return None

    def _ensure_entry_player_state(self, entry: dict[str, Any]) -> dict[str, Any]:
        return entry.setdefault("player_state", {})

    def _new_player_state(self, player_state: dict[str, Any] | None = None) -> dict[str, Any]:
        base = {"playing": True, "muted": False, "volume": 100, "position_ms": 0, "duration_ms": 0}
        if player_state:
            base.update(player_state)
        return base

    def _player_favorite_key(self, src: str) -> str:
        return src

    def _is_player_favorite(self, key: str) -> bool:
        return False

    def _toggle_player_favorite(self, src: str):
        pass

    def _on_player_video_ready(self, eid: int):
        pass

    def _on_player_video_complete(self, eid: int):
        pass

    def _on_player_video_duration_change(self, eid: int, dur: str):
        pass

    def _on_player_video_position_change(self, eid: int, pos: str):
        pass

    def _on_progress_slider_change_start(self, eid: int):
        pass

    def _on_progress_slider_change(self, eid: int, val: float):
        pass

    def _on_progress_slider_seek(self, eid: int, val: float):
        pass

    def _on_volume_slider_change(self, eid: int, val: float):
        pass

    def _cycle_player_speed(self, eid: int):
        pass

    def _jump_player_to_live(self, eid: int):
        pass

    def _toggle_player_mute(self, entry_id: int):
        e = self._find_entry(entry_id)
        if e:
            st = self._ensure_entry_player_state(e)
            st["muted"] = not bool(st.get("muted", False))
            self._sync_player_mute_icon(e)

    def _sync_player_mute_icon(self, entry: dict[str, Any]):
        from src.ui.player_render_mixin import PlayerRenderMixin
        PlayerRenderMixin._sync_player_mute_icon(self, entry)

    def _refresh_player_detail_entry(self, entry: dict[str, Any]):
        pass

    def _audio_solo_player(self, entry_id: int):
        from src.ui.player_render_mixin import PlayerRenderMixin
        PlayerRenderMixin._audio_solo_player(self, entry_id)

    def _toggle_window_fullscreen(self, entry_id: int | None = None):
        self.fullscreen_calls.append(entry_id)

    def _toggle_player_play_pause(self, entry_id: int):
        pass

    def _on_player_card_scroll(self, event, entry_id: int):
        pass

    def _on_player_card_hover(self, event, entry_id: int):
        pass

    def _is_playback_only_source(self, src: str) -> bool:
        return False

    def _build_player_action_menu_items(self, *a, **k):
        return []

    def _player_action_button(self, icon, tooltip, on_click, icon_size=20):
        btn = ft.IconButton(icon=icon, tooltip=tooltip, on_click=on_click, icon_size=icon_size)
        return btn


def test_card_double_tap_triggers_fullscreen():
    host = DummyHost()
    builder = PlayerCardBuilder(host)
    initial_state = {"playing": True, "muted": False, "volume": 100}

    card, video = builder.build_player_card(
        entry_id=42,
        src="https://example.com/stream.m3u8",
        label="Test Stream",
        player_state=initial_state,
    )

    # In card.content (aspect_ratio Container) -> content (video_stack ft.Stack) -> controls[1] ist hover_layer (ft.GestureDetector)
    video_stack = card.content.content
    hover_layer = None
    for ctrl in video_stack.controls:
        if isinstance(ctrl, ft.GestureDetector):
            hover_layer = ctrl
            break

    assert hover_layer is not None
    assert hover_layer.on_double_tap is not None

    # Führe on_double_tap aus
    hover_layer.on_double_tap(None)
    assert host.fullscreen_calls == [42]


def test_audio_solo_and_indicator_sync():
    host = DummyHost()
    builder = PlayerCardBuilder(host)

    # Erstelle 2 Player-Einträge
    entry1 = {"id": 1, "label": "Stream 1", "player_state": {"muted": False, "volume": 80}}
    card1, vid1 = builder.build_player_card(
        entry_id=1,
        src="https://example.com/1.m3u8",
        label="Stream 1",
        player_state=entry1["player_state"],
    )
    entry1["card"] = card1
    entry1["video"] = vid1

    entry2 = {"id": 2, "label": "Stream 2", "player_state": {"muted": False, "volume": 70}}
    card2, vid2 = builder.build_player_card(
        entry_id=2,
        src="https://example.com/2.m3u8",
        label="Stream 2",
        player_state=entry2["player_state"],
    )
    entry2["card"] = card2
    entry2["video"] = vid2

    host.player_entries = [entry1, entry2]

    # Beide anfangs laut -> Indikatoren grün
    host._sync_player_mute_icon(entry1)
    host._sync_player_mute_icon(entry2)
    assert card1.player_audio_indicator_icon.icon == ft.Icons.VOLUME_UP
    assert card1.player_audio_indicator_icon.color == ft.Colors.GREEN_400
    assert card2.player_audio_indicator_icon.icon == ft.Icons.VOLUME_UP

    # Führe Audio-Solo auf Stream 2 aus
    host._audio_solo_player(2)

    assert entry2["player_state"]["muted"] is False
    assert entry2["player_state"]["volume"] == 70
    assert card2.player_audio_indicator_icon.icon == ft.Icons.VOLUME_UP
    assert card2.player_audio_indicator_icon.color == ft.Colors.GREEN_400

    # Stream 1 muss nun stummgeschaltet und Indikator inaktiv sein
    assert entry1["player_state"]["muted"] is True
    assert card1.player_audio_indicator_icon.icon == ft.Icons.VOLUME_OFF
