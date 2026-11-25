from __future__ import annotations

import types
from unittest.mock import MagicMock
import flet as ft

from src.player.player_grid import PlayerGridFlet


def _build_test_instance() -> PlayerGridFlet:
    """Creates an isolated PlayerGridFlet instance for unit testing."""
    page = MagicMock(spec=ft.Page)
    page.width = 1400
    page.height = 900
    page.window_width = 1400
    page.window_height = 900
    page.window = MagicMock()
    page.window.full_screen = False
    page.window.fullscreen = False
    page.open = MagicMock()
    page.close = MagicMock()
    page.show_dialog = MagicMock()
    page.update = MagicMock()

    inst = PlayerGridFlet.__new__(PlayerGridFlet)
    inst.page = page
    inst.cols = 3
    inst.status = ft.Text("")
    inst.entries = []
    inst.sources = []
    inst.file_history = []
    inst.url_history = []
    inst.app_settings = {}
    inst._active_dialog = None
    inst._hovered_entry = None
    inst.add_sources = MagicMock()
    inst.set_cols = MagicMock()
    return inst


def test_open_shortcuts_dialog_renders_categories():
    """Verifies that open_shortcuts_dialog builds a well-formed modal dialog with German categories."""
    inst = _build_test_instance()
    inst._show_dialog = MagicMock()

    inst.open_shortcuts_dialog()

    inst._show_dialog.assert_called_once()
    dlg = inst._show_dialog.call_args[0][0]
    assert isinstance(dlg, ft.AlertDialog)
    assert dlg.modal is True
    assert "Tastaturkürzel" in dlg.title.controls[1].value

    # Verify content structure contains all shortcut categories
    column = dlg.content.content
    category_titles = [c.controls[0].value for c in column.controls]
    assert "Raster & Fenster" in category_titles
    assert "Wiedergabe & Ton" in category_titles
    assert "Quellen & Dateien" in category_titles
    assert "Aufnahme & Tools" in category_titles
    assert "Hilfe & Support" in category_titles


def test_keyboard_shortcuts_trigger_dialog_and_cols():
    """Verifies that F1 / ? triggers shortcuts dialog and 1-9 changes cols."""
    inst = _build_test_instance()
    inst.open_shortcuts_dialog = MagicMock()

    # F1
    e_f1 = types.SimpleNamespace(key="F1", ctrl=False, alt=False, shift=False)
    inst._on_keyboard_event(e_f1)
    inst.open_shortcuts_dialog.assert_called_once()

    # ?
    inst.open_shortcuts_dialog.reset_mock()
    e_q = types.SimpleNamespace(key="?", ctrl=False, alt=False, shift=False)
    inst._on_keyboard_event(e_q)
    inst.open_shortcuts_dialog.assert_called_once()

    # Number keys 1-9
    for n in range(1, 10):
        inst.cols = 0
        e_num = types.SimpleNamespace(key=str(n), ctrl=False, alt=False, shift=False)
        inst._on_keyboard_event(e_num)
        inst.set_cols.assert_called_with(n)


def test_file_menu_contains_shortcuts_entry():
    """Verifies that _build_file_action_items includes Tastaturkürzel."""
    inst = _build_test_instance()
    inst.pick_local_files = MagicMock()
    inst.open_file_dialog = MagicMock()
    inst.open_file_history_dialog = MagicMock()
    inst.open_audio_settings_dialog = MagicMock()
    inst.open_settings_dialog = MagicMock()
    inst.open_shortcuts_dialog = MagicMock()

    items = inst._build_file_action_items()
    labels = [
        item.content if isinstance(item.content, str) else getattr(item.content, "value", "")
        for item in items
        if hasattr(item, "content") and item.content is not None
    ]
    assert any("Tastaturkürzel" in str(label) for label in labels)


def test_drag_and_drop_source_extraction_and_ingestion():
    """Verifies extraction of files/URLs from list, JSON, and strings into add_sources."""
    inst = _build_test_instance()

    # 1. List of file paths
    extracted = inst._extract_dropped_sources(["C:\\Videos\\cam1.mp4", "https://example.com/live.m3u8"])
    assert extracted == ["C:\\Videos\\cam1.mp4", "https://example.com/live.m3u8"]

    # 2. JSON string
    json_str = '["C:\\\\Videos\\\\stream1.mp4", "C:\\\\Videos\\\\stream2.mp4"]'
    extracted_json = inst._extract_dropped_sources(json_str)
    assert extracted_json == ["C:\\Videos\\stream1.mp4", "C:\\Videos\\stream2.mp4"]

    # 3. Newline delimited text
    multi_line = "https://example.com/1.m3u8\nhttps://example.com/2.m3u8\r\nhttps://example.com/1.m3u8"
    extracted_lines = inst._extract_dropped_sources(multi_line)
    assert extracted_lines == ["https://example.com/1.m3u8", "https://example.com/2.m3u8"]  # deduplicated

    # 4. Ingestion via handle_dropped_sources
    inst.handle_dropped_sources(["C:\\Videos\\test.mp4"])
    inst.add_sources.assert_called_once_with(["C:\\Videos\\test.mp4"])
    assert "1 Quelle(n) via Drag & Drop hinzugefügt" in inst.status.value


def test_window_event_drop_forwarding():
    """Verifies that _on_window_event forwards drop events to handle_dropped_sources."""
    import asyncio

    inst = _build_test_instance()
    inst.handle_dropped_sources = MagicMock()

    drop_event = types.SimpleNamespace(type="file_drop", data='["C:\\\\test.mp4"]')
    asyncio.run(inst._on_window_event(drop_event))

    inst.handle_dropped_sources.assert_called_once_with(drop_event)
