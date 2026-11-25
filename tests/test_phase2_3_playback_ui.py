"""Adversarial Unit Tests for Phase 2 & 3 Playback, Audio, UI & Grid.

Tested components:
1. MPV VideoConfiguration Parameter:
   - In `src/ui/player_card_builder.py`: Die erzeugte `VideoConfiguration` muss die Schlüssel
     `video-sync == "audio"`, `autosync == "30"`, `audio-pitch-correction == "yes"`
     und `demuxer-max-bytes == "16MiB"` enthalten.
2. Single-Audio 70ms Debounce:
   - In `src/player/player_sources_mixin.py`: Bei raschem Wechsel von Hover-Events
     (z. B. 3 Hover-Events innerhalb von 20ms) darf der vorherige Timer abgebrochen werden,
     und erst nach 70ms stabiler Zeit wird Audio tatsächlich gemuted/entmutet.
3. Audio-Solo self.entries Referenz:
   - In `src/ui/player_render_mixin.py`: Wenn `self.entries` mit Kacheln belegt ist (und `player_entries`
     leer oder nicht vorhanden ist), schaltet `_audio_solo_player(target_id)` die Zielkachel auf
     entstummt (`muted=False`, Lautstärke wiederhergestellt) und alle anderen Kacheln in `self.entries`
     auf stumm (`muted=True`, `volume=0.0`).
4. Geschwindigkeitstasten sofortiges Feedback:
   - In `src/ui/player_render_mixin.py`: `_set_player_speed` setzt `video.playback_rate` und
     ruft `video.update()` auf.
5. Kachel-Buttons Höhenbegrenzung:
   - In `src/ui/player_card_builder.py`: `keep_btn` und `download_btn` haben `height == 26` und `width == 26`.
6. Dynamisches Grid Spaltenfaktor 1 bis 6:
   - In `src/ui/player_window_mixin.py`: `_grid_card_col_value`:
     - cols=1 -> 12
     - cols=2 -> 6
     - cols=3 -> 4
     - cols=4 -> 3
     - cols=5 -> 2
     - cols=6 -> 2
"""

from __future__ import annotations

import time
import flet as ft
import flet_video as fv
import pytest

from src.player.player_sources_mixin import PlayerSourcesMixin
from src.ui.player_card_builder import PlayerCardBuilder
from src.ui.player_render_mixin import PlayerRenderMixin
from src.ui.player_window_mixin import PlayerWindowMixin


# ============================================================================
# Dummy Host Helper Classes (Anti-Mock: Echte Flet-Controls & reale Datenstrukturen)
# ============================================================================

class DummyCardBuilderHost:
    """Minimaler Host für PlayerCardBuilder mit echten Controls und Defaults."""

    def __init__(self, player_only_mode: bool = False) -> None:
        self.player_only_mode = player_only_mode
        self.app_settings = {"roomcard_favorites": ["fav-1"]}
        self.page = type(
            "Page",
            (),
            {"update": lambda self: None, "window": type("Window", (), {"full_screen": False, "fullscreen": False})()},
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
        btn = ft.IconButton(icon=icon, tooltip=tooltip, on_click=on_click, icon_size=icon_size)
        return btn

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

    def _audio_solo_player(self, entry_id: int) -> None:
        pass

    def _toggle_player_play_pause(self, entry_id: int) -> None:
        pass

    def _cycle_player_speed(self, entry_id: int) -> None:
        pass

    def _jump_player_to_live(self, entry_id: int) -> None:
        pass

    def _find_entry(self, entry_id: int):
        return {"id": entry_id, "auto_record": False, "active_download_id": None}

    def _on_player_card_hover(self, event, entry_id: int) -> None:
        pass

    def _toggle_window_fullscreen(self, entry_id: int) -> None:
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


class DummySourcesHost(PlayerSourcesMixin):
    """Host für PlayerSourcesMixin mit echten Flet-Controls."""

    def __init__(self) -> None:
        self.app_settings = {"single_audio_mode": True, "master_volume": 100.0}
        self.entries = []
        self._hovered_entry = None
        self._single_audio_hover_timer = None
        self._sync_called_for = []

    def _find_entry(self, entry_id: int):
        for e in self.entries:
            if e.get("id") == entry_id:
                return e
        return None

    def _sync_player_mute_icon(self, entry):
        self._sync_called_for.append(entry.get("id"))


class DummyRenderHost(PlayerRenderMixin):
    """Host für PlayerRenderMixin mit echten Controls zur Prüfung von Audio-Solo und Speed."""

    def __init__(self) -> None:
        self.status = ft.Text()
        self.page = type("Page", (), {"update": lambda self: None})()
        self.app_settings = {"master_volume": 100.0}
        self.entries = []
        # player_entries absichtlich NICHT vorhanden oder leer, um self.entries Fallback zu prüfen
        self.refreshed_detail_entries = []

    def _find_entry(self, entry_id: int):
        for e in self.entries:
            if e.get("id") == entry_id:
                return e
        return None

    def _ensure_entry_player_state(self, entry: dict) -> dict:
        if "player_state" not in entry or not isinstance(entry["player_state"], dict):
            entry["player_state"] = {
                "playing": True,
                "volume": 80.0,
                "saved_volume": 80.0,
                "muted": False,
                "playback_rate": 1.0,
            }
        return entry["player_state"]

    def _sync_player_mute_icon(self, entry: dict) -> None:
        pass

    def _refresh_player_detail_entry(self, entry: dict) -> None:
        self.refreshed_detail_entries.append(entry.get("id"))

    def _build_player_action_menu_items(self, entry_id: int, source=None, original_src=None):
        return []


class DummyWindowHost(PlayerWindowMixin):
    """Host für PlayerWindowMixin zur Prüfung der Grid-Spaltenfaktoren."""

    def __init__(self, cols: int = 3) -> None:
        self.cols = cols


# ============================================================================
# Test Cases
# ============================================================================

def test_card_builder_mpv_video_configuration_parameters():
    """1. MPV VideoConfiguration Parameter:

    Die erzeugte VideoConfiguration in build_player_card muss folgende mpv_properties haben:
    - 'video-sync' == 'audio'
    - 'autosync' == '30'
    - 'audio-pitch-correction' == 'yes'
    - 'demuxer-max-bytes' == '16MiB'
    """
    host = DummyCardBuilderHost()
    builder = PlayerCardBuilder(host=host)  # type: ignore[arg-type]

    card, video = builder.build_player_card(
        entry_id=1,
        src="https://example.com/stream.m3u8",
        label="Test Stream",
    )

    assert isinstance(video, fv.Video)
    config = video.configuration
    assert isinstance(config, fv.VideoConfiguration)
    mpv_props = config.mpv_properties
    assert isinstance(mpv_props, dict)

    assert mpv_props.get("video-sync") == "audio"
    assert mpv_props.get("autosync") == "30"
    assert mpv_props.get("audio-pitch-correction") == "yes"
    assert mpv_props.get("demuxer-max-bytes") == "16MiB"


def test_single_audio_hover_debounce_rapid_events():
    """2. Single-Audio 70ms Debounce:

    Bei raschem Wechsel von Hover-Events (z. B. 3 Hover-Events innerhalb von 20ms)
    wird der vorherige Timer abgebrochen. Erst nach Ablauf der 70ms stabilen Zeit
    wird Audio tatsächlich gemuted/entmutet.
    """
    host = DummySourcesHost()

    # Erzeuge 2 echte Video-Instanzen und Card-Container
    cfg = fv.VideoConfiguration(mpv_properties={})
    video1 = fv.Video(playlist=[fv.VideoMedia("https://example.com/1.m3u8")], configuration=cfg, volume=80.0, muted=False)
    video2 = fv.Video(playlist=[fv.VideoMedia("https://example.com/2.m3u8")], configuration=cfg, volume=80.0, muted=False)

    card1 = ft.Container()
    card2 = ft.Container()

    entry1 = {
        "id": 101,
        "video": video1,
        "card": card1,
        "player_state": {"volume": 80.0, "muted": False},
    }
    entry2 = {
        "id": 102,
        "video": video2,
        "card": card2,
        "player_state": {"volume": 80.0, "muted": False},
    }
    host.entries = [entry1, entry2]

    # Simuliere schnellen Wechsel: Hover auf 101, dann sofort 102, dann sofort wieder 101 (alle binnen 10ms)
    event_enter = type("Event", (), {"data": "enter"})()
    event_leave = type("Event", (), {"data": "leave"})()

    host._on_player_card_hover(event_enter, 101)
    timer1 = host._single_audio_hover_timer
    assert timer1 is not None
    assert timer1.is_alive()

    time.sleep(0.01)  # 10ms

    # Schnell auf 102 gewechselt
    host._on_player_card_hover(event_enter, 102)
    timer2 = host._single_audio_hover_timer
    # Timer 1 muss gecancelt/abgelöst worden sein
    assert timer1.finished.is_set()
    assert timer2 is not None

    time.sleep(0.01)  # 10ms

    # Schnell zurück auf 101 und dort stabil bleiben
    host._on_player_card_hover(event_enter, 101)
    timer3 = host._single_audio_hover_timer
    assert timer2.finished.is_set()
    assert timer3 is not None

    # VOR Ablauf der 70ms (z. B. nach 20ms) darf noch keine Audio-Umschaltung erfolgt sein
    time.sleep(0.02)
    assert timer3.is_alive()
    # entry2 darf noch nicht gemuted sein
    assert entry2["player_state"]["muted"] is False

    # Nach weiteren 70ms (insgesamt 90ms ab timer3 start) muss der Timer ausgelöst haben
    time.sleep(0.08)
    assert not timer3.is_alive()

    # Nun muss entry1 entmutet (muted=False) und entry2 stummgeschaltet sein (muted=True, volume=0.0)
    assert entry1["player_state"]["muted"] is False
    assert video1.muted is False
    assert video1.volume == 80.0

    assert entry2["player_state"]["muted"] is True
    assert video2.muted is True
    assert video2.volume == 0.0


def test_audio_solo_player_with_self_entries_reference():
    """3. Audio-Solo self.entries Referenz:

    Prüfe `_audio_solo_player` in `player_render_mixin.py`: Wenn `self.entries`
    mit Kacheln belegt ist (und `player_entries` leer oder nicht vorhanden ist),
    schaltet `_audio_solo_player(target_id)` die Zielkachel auf entstummt
    (`muted=False`, Lautstärke wiederhergestellt) und alle anderen Kacheln in `self.entries`
    auf stumm (`muted=True`, `volume=0.0`).
    """
    host = DummyRenderHost()

    video1 = fv.Video(configuration=fv.VideoConfiguration(), volume=70.0, muted=True)
    video2 = fv.Video(configuration=fv.VideoConfiguration(), volume=80.0, muted=False)
    video3 = fv.Video(configuration=fv.VideoConfiguration(), volume=90.0, muted=False)

    card1 = ft.Container()
    slider1 = ft.Slider(value=0)
    card1.player_volume_slider = slider1  # type: ignore[attr-defined]

    card2 = ft.Container()
    slider2 = ft.Slider(value=80)
    card2.player_volume_slider = slider2  # type: ignore[attr-defined]

    card3 = ft.Container()
    slider3 = ft.Slider(value=90)
    card3.player_volume_slider = slider3  # type: ignore[attr-defined]

    entry1 = {
        "id": 1,
        "label": "Kachel 1",
        "video": video1,
        "card": card1,
        "player_state": {"volume": 70.0, "saved_volume": 70.0, "muted": True},
    }
    entry2 = {
        "id": 2,
        "label": "Kachel 2",
        "video": video2,
        "card": card2,
        "player_state": {"volume": 80.0, "saved_volume": 80.0, "muted": False},
    }
    entry3 = {
        "id": 3,
        "label": "Kachel 3",
        "video": video3,
        "card": card3,
        "player_state": {"volume": 90.0, "saved_volume": 90.0, "muted": False},
    }

    # Nur self.entries gesetzt, self.player_entries existiert nicht
    host.entries = [entry1, entry2, entry3]

    # Audio-Solo für Kachel 1 aufrufen
    host._audio_solo_player(1)

    # Zielkachel 1 muss unmuted sein mit Lautstärke 70
    assert entry1["player_state"]["muted"] is False
    assert video1.muted is False
    assert video1.volume == 70.0
    assert slider1.value == 70.0

    # Kachel 2 und 3 müssen gemuted sein mit Volume 0.0, saved_volume muss gesichert sein
    assert entry2["player_state"]["muted"] is True
    assert video2.muted is True
    assert video2.volume == 0.0
    assert entry2["player_state"]["saved_volume"] == 80.0

    assert entry3["player_state"]["muted"] is True
    assert video3.muted is True
    assert video3.volume == 0.0
    assert entry3["player_state"]["saved_volume"] == 90.0

    # Status-Text muss auf Audio-Solo hinweisen
    assert "Audio-Solo: Kachel 1 aktiv" in host.status.value


def test_set_player_speed_updates_playback_rate_and_calls_video_update():
    """4. Geschwindigkeitstasten sofortiges Feedback:

    Prüfe `_set_player_speed`: `video.playback_rate` wird gesetzt und `video.update()`
    wird aufgerufen.
    """
    host = DummyRenderHost()

    update_called = {"called": False}

    class MockVideoControl(fv.Video):
        def update(self):
            update_called["called"] = True

    video = MockVideoControl(configuration=fv.VideoConfiguration(), volume=100.0)
    card = ft.Container()
    speed_text = ft.Text("1x")
    card.player_speed_badge = ft.Container()  # type: ignore[attr-defined]
    card.player_speed_text = speed_text  # type: ignore[attr-defined]

    entry = {
        "id": 42,
        "label": "Speed Slot",
        "video": video,
        "card": card,
        "player_state": {"volume": 100.0, "muted": False, "playback_rate": 1.0},
    }
    host.entries = [entry]

    # Test Tempoänderung auf 1.5x
    host._set_player_speed(42, 1.5)

    assert video.playback_rate == 1.5
    assert update_called["called"] is True
    assert entry["player_state"]["playback_rate"] == 1.5
    assert speed_text.value == "1.5x"
    assert "Speed Slot: Tempo 1.5x" in host.status.value


def test_card_builder_action_buttons_height_limit():
    """5. Kachel-Buttons Höhenbegrenzung:

    Prüfe, dass `keep_btn` und `download_btn` in `PlayerCardBuilder`
    `height == 26` und `width == 26` haben.
    """
    host = DummyCardBuilderHost(player_only_mode=False)
    builder = PlayerCardBuilder(host=host)  # type: ignore[arg-type]

    card, _video = builder.build_player_card(
        entry_id=7,
        src="https://example.com/livestream.m3u8",
        label="Action Buttons Test",
    )

    keep_btn = getattr(card, "player_record_toggle_button", None)
    download_btn = getattr(card, "player_download_button", None)

    assert keep_btn is not None
    assert download_btn is not None

    assert keep_btn.height == 26
    assert keep_btn.width == 26

    assert download_btn.height == 26
    assert download_btn.width == 26


@pytest.mark.parametrize(
    ("cols", "expected_col_value"),
    [
        (1, 12),
        (2, 6),
        (3, 4),
        (4, 3),
        (5, 2),
        (6, 2),
    ],
)
def test_dynamic_grid_card_col_values_1_to_6(cols: int, expected_col_value: int):
    """6. Dynamisches Grid Spaltenfaktor 1 bis 6:

    Prüfe `_grid_card_col_value`:
    - cols=1 -> 12
    - cols=2 -> 6
    - cols=3 -> 4
    - cols=4 -> 3
    - cols=5 -> 2
    - cols=6 -> 2
    """
    host = DummyWindowHost(cols=cols)
    assert host._grid_card_col_value() == expected_col_value
