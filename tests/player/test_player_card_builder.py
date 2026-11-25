"""Tests für PlayerCardBuilder (Entflechtung von player_render_mixin.py, Punkt 43)."""

from unittest.mock import MagicMock, patch
import flet as ft
import pytest

from src.ui.player_card_builder import PlayerCardBuilder
from src.ui.player_render_mixin import PlayerRenderMixin


@pytest.fixture
def dummy_host():
    """Erstellt ein Dummy-Host-Objekt mit den für den Card-Builder notwendigen Attributen und Callbacks."""
    host = MagicMock()
    host.player_only_mode = False
    host.app_settings = {"roomcard_favorites": []}
    host.page = MagicMock()
    host.page.window = MagicMock()
    host.page.window.full_screen = False
    host.page.window.fullscreen = False
    host._new_player_state = MagicMock(return_value={
        "playing": True,
        "muted": False,
        "volume": 80.0,
        "playback_rate": 1.0,
        "position_ms": 0,
        "duration_ms": 0,
    })
    host._player_favorite_key = MagicMock(return_value=None)
    host._is_playback_only_source = MagicMock(return_value=False)
    host._build_player_action_menu_items = MagicMock(return_value=[])
    host._player_action_button = MagicMock(
        side_effect=lambda *args, **kwargs: ft.IconButton(icon=args[0])
    )
    host._grid_card_width = MagicMock(return_value=360.0)
    return host


def test_card_builder_instantiation(dummy_host):
    """Testet die korrekte Initialisierung des Builders."""
    builder = PlayerCardBuilder(dummy_host)
    assert builder.host is dummy_host


def test_card_builder_builds_card_with_attributes(dummy_host):
    """Testet, dass build_player_card alle erforderlichen card.player_* Attribute anheftet."""
    builder = PlayerCardBuilder(dummy_host)
    with patch("src.ui.player_card_builder.append_runtime_log") as append_log:
        card, video = builder.build_player_card(
            entry_id=42,
            src="file:///C:/Videos/sample.mp4",
            label="sample.mp4",
        )

    append_log.assert_not_called()
    assert isinstance(card, ft.Container)
    assert card.key == "player-card-42"
    assert hasattr(card, "player_status_overlay")
    assert hasattr(card, "player_top_overlay")
    assert hasattr(card, "player_bottom_overlay")
    assert hasattr(card, "player_progress_slider")
    assert hasattr(card, "player_time_text")
    assert hasattr(card, "player_play_pause_button")
    assert hasattr(card, "player_mute_button")
    assert hasattr(card, "player_volume_slider")
    assert hasattr(card, "player_speed_badge")
    assert hasattr(card, "player_speed_text")


def test_card_builder_scale_card_controls(dummy_host):
    """Testet die responsive Skalierung der Bedienelemente."""
    builder = PlayerCardBuilder(dummy_host)
    card, _ = builder.build_player_card(
        entry_id=99,
        src="file:///C:/Videos/sample.mp4",
        label="sample.mp4",
    )

    # Skalieren auf größere Breite
    builder.scale_card_controls(card, 720.0)
    assert card.player_volume_slider.width == 120  # bleibt konstant
    assert card.player_play_pause_button.width > 22.0  # skaliert nach oben

    # Skalieren auf schmale Kachel
    builder.scale_card_controls(card, 220.0)
    assert card.player_play_pause_button.width < 22.0  # skaliert nach unten


def test_card_builder_does_not_offer_keep_action_for_normal_download(dummy_host):
    """Ein normaler Download darf keinen wirkungslosen Keep-Button anzeigen."""
    builder = PlayerCardBuilder(dummy_host)
    card, _ = builder.build_player_card(
        entry_id=100,
        src="https://example.com/live.m3u8",
        label="live",
        original_src="https://example.com/live.m3u8",
    )

    entry = {
        "auto_record": False,
        "card": card,
    }
    PlayerRenderMixin._sync_player_action_visibility(dummy_host, entry)

    assert card.player_record_toggle_button is not None
    assert card.player_record_toggle_button.visible is False
    assert card.player_download_button.visible is True
