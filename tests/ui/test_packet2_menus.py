"""Tests für Paket 2: Menüleiste, kaskadierende History-Listen, Download-Menü-Fixes."""

from __future__ import annotations

import types
from pathlib import Path
from unittest.mock import MagicMock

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
    instance.file_menu_button = ft.PopupMenuButton()
    instance.recordings_menu_button = ft.PopupMenuButton()
    instance.downloads_menu_button = ft.PopupMenuButton()
    instance.add_source_button = ft.PopupMenuButton()
    return instance


def test_file_menu_history_rendering_and_clearing(player_instance, tmp_path: Path):
    """Prüft, dass der Dateiverlauf inline gerendert und geleert werden kann."""
    test_files = [f"file:///C:/Videos/Clip_{i}.mp4" for i in range(5)]
    player_instance.file_history = test_files

    items = player_instance._build_file_action_items()
    labels = [getattr(it, "content", "") for it in items]
    text_labels = [l.value if isinstance(l, ft.Text) else str(l) for l in labels]

    # Header und Dateieinträge sind vorhanden
    assert any("Zuletzt geöffnet (Dateien)" in t for t in text_labels)
    assert any("Clip_0.mp4" in t for t in text_labels)
    assert any("Dateiverlauf leeren" in t for t in text_labels)

    # Dateiverlauf leeren
    player_instance._clear_file_history()
    assert player_instance.file_history == []
    assert "Dateiverlauf geleert" in player_instance.status.value


def test_recording_menu_history_rendering_and_clearing(player_instance):
    """Prüft, dass der URL-Verlauf inline gerendert und geleert werden kann."""
    test_urls = ["https://chaturbate.com/room1/", "https://stripchat.com/room2/"]
    player_instance.url_history = test_urls

    items = player_instance._build_recording_action_items()
    labels = [getattr(it, "content", "") for it in items]
    text_labels = [l.value if isinstance(l, ft.Text) else str(l) for l in labels]

    assert any("Zuletzt geöffnet (URLs)" in t for t in text_labels)
    assert any("chaturbate.com" in t for t in text_labels)
    assert any("URL-Verlauf leeren" in t for t in text_labels)

    player_instance._clear_url_history()
    assert player_instance.url_history == []
    assert "URL-Verlauf geleert" in player_instance.status.value


def test_downloads_menu_path_truncation_and_checkbox(player_instance):
    """Prüft die Kürzung langer Download-Pfade und die einfache Checkbox bei Nachfragen."""
    long_dir = "E:\\Very\\Long\\Path\\Nested\\Deeply\\Under\\Folder\\Downloads"
    player_instance.download_dir = Path(long_dir)
    player_instance.app_settings["download_prompt_on_complete"] = True

    player_instance._refresh_downloads_menu()
    items = player_instance.downloads_menu_button.items

    # Pfad-Item prüfen
    path_item = next(
        it for it in items
        if getattr(getattr(it, "content", None), "value", str(getattr(it, "content", ""))).startswith("Pfad:")
    )
    path_text = getattr(path_item.content, "value", str(path_item.content))
    assert len(path_text) <= 30
    assert "..." in path_text
    assert path_item.tooltip == long_dir

    # Nachfragen-Item prüfen: nur checked=True, kein redundantes icon
    prompt_item = next(it for it in items if getattr(it, "content", "") == "Nachfragen")
    assert prompt_item.checked is True
    assert prompt_item.icon is None
