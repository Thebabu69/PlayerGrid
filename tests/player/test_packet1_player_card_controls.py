"""Tests für Paket 1: Player-Karten-Ergonomie, Lautstärke-Slider, Speed-Sync."""

from __future__ import annotations

import types
from pathlib import Path
from unittest.mock import MagicMock, patch

import flet as ft
import pytest

from src.player.player_grid import _build_dist2_selftest_instance


@pytest.fixture
def player_instance(tmp_path: Path):
    """Erstellt eine Testinstanz von PlayerGridFlet."""
    instance = _build_dist2_selftest_instance(download_dir=tmp_path)
    instance.entries = []
    instance.status = types.SimpleNamespace(value="")
    instance.page.update = MagicMock()
    return instance


def test_volume_slider_width_and_adjust_volume(player_instance):
    """Prüft, dass der Slider 110px breit ist und _adjust_player_volume funktioniert."""
    entry_id = 1
    card, video = player_instance._build_player_card(
        entry_id=entry_id,
        src="file:///test.mp4",
        label="Test Video",
    )
    # Slider ist 120px breit (konstante Breite laut Layout-Vorgabe)
    assert card.player_volume_slider.width == 120

    entry = {
        "id": entry_id,
        "src": "file:///test.mp4",
        "label": "Test Video",
        "card": card,
        "video": video,
        "player_state": {"volume": 80.0, "muted": False},
    }
    player_instance.entries.append(entry)

    # Lautstärke um +10% erhöhen
    player_instance._adjust_player_volume(entry_id, 10.0)
    assert entry["player_state"]["volume"] == 90.0
    assert card.player_volume_slider.value == 90.0

    # Lautstärke über 100% kappen
    player_instance._adjust_player_volume(entry_id, 20.0)
    assert entry["player_state"]["volume"] == 100.0
    assert card.player_volume_slider.value == 100.0

    # Lautstärke unter 0% kappen
    player_instance._adjust_player_volume(entry_id, -120.0)
    assert entry["player_state"]["volume"] == 0.0
    assert card.player_volume_slider.value == 0.0


def test_mouse_wheel_volume_scroll(player_instance):
    """Prüft, dass Mausrad-Events die Lautstärke in 5%-Schritten regeln."""
    entry_id = 2
    card, video = player_instance._build_player_card(
        entry_id=entry_id,
        src="file:///test.mp4",
        label="Test Video",
    )
    entry = {
        "id": entry_id,
        "src": "file:///test.mp4",
        "label": "Test Video",
        "card": card,
        "video": video,
        "player_state": {"volume": 50.0, "muted": False},
    }
    player_instance.entries.append(entry)

    # Scroll up (scroll_delta_y < 0) -> lauter (+5%)
    event_up = types.SimpleNamespace(scroll_delta_y=-10.0)
    player_instance._on_player_card_scroll(event_up, entry_id)
    assert entry["player_state"]["volume"] == 55.0

    # Scroll down (scroll_delta_y > 0) -> leiser (-5%)
    event_down = types.SimpleNamespace(scroll_delta_y=10.0)
    player_instance._on_player_card_scroll(event_down, entry_id)
    assert entry["player_state"]["volume"] == 50.0


def test_set_player_speed_syncs_badge_and_state(player_instance):
    """Prüft, dass _set_player_speed das Badge und den Player-State aktualisiert."""
    entry_id = 3
    card, video = player_instance._build_player_card(
        entry_id=entry_id,
        src="file:///test.mp4",
        label="Test Video",
    )
    entry = {
        "id": entry_id,
        "src": "file:///test.mp4",
        "label": "Test Video",
        "card": card,
        "video": video,
        "player_state": {"volume": 100.0, "playback_rate": 1.0},
    }
    player_instance.entries.append(entry)

    # Badge ist dauerhaft sichtbar (immer anklickbar)
    assert card.player_speed_badge.visible is True

    # Auf 1.5x setzen
    player_instance._set_player_speed(entry_id, 1.5)
    assert entry["player_state"]["playback_rate"] == 1.5
    assert card.player_speed_text.value == "1.5x"
    assert card.player_speed_badge.visible is True
    assert "Tempo 1.5x" in player_instance.status.value

    # Zurück auf 1.0x -> Badge bleibt sichtbar für Direktklick
    player_instance._set_player_speed(entry_id, 1.0)
    assert entry["player_state"]["playback_rate"] == 1.0
    assert card.player_speed_text.value == "1x"
    assert card.player_speed_badge.visible is True


def test_cycle_player_speed(player_instance):
    """Prüft, dass _cycle_player_speed die Raten 1.0 -> 1.25 -> 1.5 -> 2.0 -> 0.5 -> 1.0 durchschaltet."""
    entry_id = 4
    card, video = player_instance._build_player_card(
        entry_id=entry_id,
        src="file:///test.mp4",
        label="Test Video",
    )
    entry = {
        "id": entry_id,
        "src": "file:///test.mp4",
        "label": "Test Video",
        "card": card,
        "video": video,
        "player_state": {"volume": 100.0, "playback_rate": 1.0},
    }
    player_instance.entries.append(entry)

    # Ausgehend von 1.0 -> 1.25
    player_instance._cycle_player_speed(entry_id)
    assert entry["player_state"]["playback_rate"] == 1.25
    assert card.player_speed_badge.visible is True

    # 1.25 -> 1.5
    player_instance._cycle_player_speed(entry_id)
    assert entry["player_state"]["playback_rate"] == 1.5

    # 1.5 -> 2.0
    player_instance._cycle_player_speed(entry_id)
    assert entry["player_state"]["playback_rate"] == 2.0

    # 2.0 -> 0.5
    player_instance._cycle_player_speed(entry_id)
    assert entry["player_state"]["playback_rate"] == 0.5

    # 0.5 -> 1.0
    player_instance._cycle_player_speed(entry_id)
    assert entry["player_state"]["playback_rate"] == 1.0
    assert card.player_speed_badge.visible is True


def test_single_audio_mode_on_hover(player_instance):
    """Prüft, dass im Single-Audio-Modus nur der gehoverte Player hörbar ist."""
    player_instance.app_settings["single_audio_mode"] = True
    
    card1, video1 = player_instance._build_player_card(entry_id=1, src="file:///1.mp4", label="Slot 1")
    card2, video2 = player_instance._build_player_card(entry_id=2, src="file:///2.mp4", label="Slot 2")
    
    entry1 = {"id": 1, "src": "file:///1.mp4", "label": "Slot 1", "card": card1, "video": video1, "player_state": {"muted": False}}
    entry2 = {"id": 2, "src": "file:///2.mp4", "label": "Slot 2", "card": card2, "video": video2, "player_state": {"muted": False}}
    player_instance.entries.extend([entry1, entry2])

    # Hover auf Slot 1
    hover_ev1 = types.SimpleNamespace(data="true")
    player_instance._on_player_card_hover(hover_ev1, entry1["id"])
    player_instance._single_audio_hover_timer.join(timeout=1)
    
    assert entry1["player_state"]["muted"] is False
    assert entry2["player_state"]["muted"] is True
    assert video2.muted is True

    # Hover auf Slot 2
    hover_ev2 = types.SimpleNamespace(data="true")
    player_instance._on_player_card_hover(hover_ev2, entry2["id"])
    player_instance._single_audio_hover_timer.join(timeout=1)
    
    assert entry2["player_state"]["muted"] is False
    assert entry1["player_state"]["muted"] is True
    assert video1.muted is True


def test_keyboard_seek_navigation(player_instance):
    """Prüft, dass Pfeiltasten und J/K/L Relativ-Seek bzw. Pause auslösen."""
    card, video = player_instance._build_player_card(entry_id=1, src="file:///test.mp4", label="Video")
    entry = {"id": 1, "src": "file:///test.mp4", "label": "Video", "card": card, "video": video, "player_state": {"position_ms": 30000}}
    player_instance.entries.append(entry)
    player_instance._hovered_entry = entry

    with patch.object(player_instance, "_seek_player_relative") as mock_seek, \
         patch.object(player_instance, "_toggle_player_play_pause") as mock_toggle:
        
        # Pfeil links -> -5s (-5000ms)
        player_instance._on_keyboard_event(types.SimpleNamespace(key="ArrowLeft", shift=False, ctrl=False, alt=False, meta=False))
        mock_seek.assert_called_with(1, -5000)

        # Pfeil rechts -> +5s (+5000ms)
        player_instance._on_keyboard_event(types.SimpleNamespace(key="ArrowRight", shift=False, ctrl=False, alt=False, meta=False))
        mock_seek.assert_called_with(1, 5000)

        # J -> -10s (-10000ms)
        player_instance._on_keyboard_event(types.SimpleNamespace(key="j", shift=False, ctrl=False, alt=False, meta=False))
        mock_seek.assert_called_with(1, -10000)

        # L -> +10s (+10000ms)
        player_instance._on_keyboard_event(types.SimpleNamespace(key="l", shift=False, ctrl=False, alt=False, meta=False))
        mock_seek.assert_called_with(1, 10000)

        # K -> Toggle Pause
        player_instance._on_keyboard_event(types.SimpleNamespace(key="k", shift=False, ctrl=False, alt=False, meta=False))
        mock_toggle.assert_called_with(1)
