"""Tests für Paket 3: Download- & Stream-Statusleiste oben, 0px Collapsed Footer & Ein-/Ausblenden."""

from __future__ import annotations

import types
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import flet as ft
import pytest

from src.player.player_grid import _build_dist2_selftest_instance


@pytest.fixture
def player_instance(tmp_path: Path):
    """Erstellt eine Testinstanz von PlayerGridFlet für Paket-3-Tests."""
    instance = _build_dist2_selftest_instance(download_dir=tmp_path)
    instance.entries = []
    instance.active_downloads = []
    instance.completed_downloads = []
    instance.status = types.SimpleNamespace(value="")
    instance.page.update = MagicMock()
    instance.top_speed_text = ft.Text("⚡ 0 B/s")
    instance.top_volume_text = ft.Text("📦 0 B")
    instance.top_streams_text = ft.Text("📺 0")
    instance.top_download_status_chip = ft.Container()
    instance.download_panel = ft.Container()
    instance.download_panel_body = ft.Container()
    instance.download_panel_toggle_button = ft.OutlinedButton()
    instance.download_list = ft.ListView()
    instance.grid = types.SimpleNamespace(height=900)
    return instance


def test_top_status_chip_metrics_calculation(player_instance):
    """Prüft, dass Live-Downloadrate, Volumen und aktive/inaktive Streams korrekt berechnet werden."""
    # 2 Streams: 1 aktiv (spielend), 1 inaktiv (stalled)
    player_instance.entries = [
        {
            "id": 1,
            "source_type": "HLS",
            "player_state": {"playing": True},
            "stream_status": {"state": "active"},
        },
        {
            "id": 2,
            "source_type": "HLS",
            "player_state": {"playing": True},
            "stream_status": {"state": "stalled"},
        },
    ]

    # 1 aktiver Download (2.5 MB/s, 50 MB) + 1 abgeschlossener Download (200 MB)
    now = datetime.now()
    player_instance.active_downloads = [
        {
            "id": 10,
            "room": "room1",
            "size_bytes": 50 * 1024 * 1024,
            "speed_bytes_per_sec": 2.5 * 1024 * 1024,
            "returncode": None,
            "is_live_cache": False,
            "started_at": now - timedelta(minutes=5),
        }
    ]
    player_instance.completed_downloads = [
        {
            "id": 11,
            "room": "room2",
            "size_bytes": 200 * 1024 * 1024,
            "returncode": 0,
            "kept": True,
            "is_live_cache": False,
            "started_at": now - timedelta(minutes=15),
        }
    ]
    player_instance._update_download_states = MagicMock()

    player_instance.refresh_downloads(update_page=False)

    # 1. Bandbreite oben
    assert "2.5 MB/s" in player_instance.top_speed_text.value
    # 2. Volumen oben: 250 MB gesamt (200 MB fertig)
    assert "250.0 MB" in player_instance.top_volume_text.value
    assert "200.0 MB fertig" in player_instance.top_volume_text.value
    # 3. Streams oben: 2 (1 aktiv · 1 inaktiv)
    assert "2 (1 aktiv · 1 inaktiv)" in player_instance.top_streams_text.value


def test_download_panel_collapsed_zero_height(player_instance):
    """Prüft, dass das Panel im eingeklappten Zustand 0px hoch und unsichtbar ist."""
    player_instance.download_panel_collapsed = True
    player_instance._update_download_panel_height()

    assert player_instance.download_panel_total_height == 0
    assert player_instance.download_panel.visible is False


def test_download_panel_toggle_and_height(player_instance):
    """Prüft das Umschalten des Panels und die dynamische Höhe im ausgeklappten Zustand."""
    player_instance.download_panel_collapsed = True
    player_instance.toggle_download_panel()

    assert player_instance.download_panel_collapsed is False
    assert player_instance.download_panel.visible is True
    assert player_instance.download_panel_total_height > 0

    # Nochmaliges Umschalten -> wieder 0px
    player_instance.toggle_download_panel()
    assert player_instance.download_panel_collapsed is True
    assert player_instance.download_panel_total_height == 0
    assert player_instance.download_panel.visible is False


def test_fullscreen_mode_hides_chrome_and_uses_100_percent_display(player_instance):
    """Prüft, dass der Vollbildmodus (Kinomodus) Header & Footer ausblendet und Padding auf 0 setzt."""
    player_instance.header_host = ft.Container(visible=True)
    player_instance.grid_area = ft.Container(padding=ft.Padding.only(left=4, top=4, right=4, bottom=4))
    player_instance.page.window = types.SimpleNamespace(full_screen=False, update=MagicMock())
    player_instance.cols = 3
    player_instance.set_cols = MagicMock()

    # Vollbild einschalten für Slot 1
    player_instance._toggle_window_fullscreen(entry_id=1)

    assert player_instance.page.window.full_screen is True
    pad = player_instance.grid_area.padding
    if hasattr(pad, "left"):
        assert pad.left == 0 and pad.top == 0 and pad.right == 0 and pad.bottom == 0
    else:
        assert pad == 0
    assert player_instance.download_panel.visible is False

    # Vollbild beenden
    player_instance._toggle_window_fullscreen()
    assert player_instance.page.window.full_screen is False
    assert player_instance.header_host.visible is True
    pad_after = player_instance.grid_area.padding
    if hasattr(pad_after, "left"):
        assert pad_after.left != 0 or pad_after.top != 0 or pad_after.right != 0 or pad_after.bottom != 0
    else:
        assert pad_after != 0

