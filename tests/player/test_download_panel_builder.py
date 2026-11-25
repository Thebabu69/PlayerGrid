"""Tests für DownloadPanelBuilder (Entflechtung von player_download_mixin.py, Paket A)."""

from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock
import flet as ft
import pytest

from src.ui.download_panel_builder import DownloadPanelBuilder


@pytest.fixture
def dummy_host():
    """Erstellt ein Dummy-Host-Objekt mit den für den Download-Panel-Builder notwendigen Attributen und Callbacks."""
    host = MagicMock()
    host._download_status_text = MagicMock(return_value="Laufend")
    host._format_duration = MagicMock(return_value="01:23")
    host._format_size = MagicMock(return_value="15.2 MB")
    host._format_speed = MagicMock(return_value="2.5 MB/s")
    host._download_log_path = MagicMock(return_value=Path("C:/logs/test.log"))
    host.play_download_file = MagicMock()
    host.open_download_log = MagicMock()
    host.stop_download = MagicMock()
    host.open_download_folder = MagicMock()
    host.remove_completed_download = MagicMock()
    host.toggle_download_kept = MagicMock()
    return host


def test_download_panel_builder_instantiation(dummy_host):
    """Testet die korrekte Initialisierung des Builders."""
    builder = DownloadPanelBuilder(dummy_host)
    assert builder.host is dummy_host


def test_download_panel_builder_empty_jobs(dummy_host):
    """Testet Hinweise bei leeren Joblisten."""
    builder = DownloadPanelBuilder(dummy_host)
    rows_active = builder.build_download_rows([], "active")
    assert len(rows_active) == 1
    assert "Keine aktiven Downloads" in rows_active[0].value

    rows_kept = builder.build_download_rows([], "kept")
    assert len(rows_kept) == 1
    assert "Keine beibehaltenen Downloads" in rows_kept[0].value


def test_download_panel_builder_active_rows(dummy_host):
    """Testet das Rendern von Zeilen für aktive Downloads."""
    builder = DownloadPanelBuilder(dummy_host)
    job = {
        "id": 1,
        "room_name": "test_room",
        "source_type": "HLS",
        "started_at": datetime.now(),
        "size_bytes": 1024 * 1024 * 5,
        "speed_bytes_per_sec": 500000.0,
        "output_file": Path("C:/videos/test.mp4"),
        "returncode": None,
    }

    rows = builder.build_download_rows([job], "active")
    assert len(rows) == 2  # Kopfzeile + 1 Datenzeile
    assert isinstance(rows[0], ft.Row)
    assert isinstance(rows[1], (ft.Row, ft.Container))


def test_download_panel_builder_kept_rows(dummy_host):
    """Testet das Rendern von Zeilen für behaltene Downloads (inkl. Explorer-Button)."""
    builder = DownloadPanelBuilder(dummy_host)
    job = {
        "id": 2,
        "room_name": "finished_room",
        "source_type": "MP4",
        "started_at": datetime.now(),
        "size_bytes": 1024 * 1024 * 50,
        "output_file": Path("C:/videos/finished.mp4"),
        "returncode": 0,
        "kept": True,
    }

    rows = builder.build_download_rows([job], "kept")
    assert len(rows) == 2
    data_row = rows[1]
    assert isinstance(data_row, (ft.Row, ft.Container))
    # Mindestens 8 Spalten / Controls in der Datenzeile
    assert len(data_row.controls) >= 8


def test_download_panel_builder_cells(dummy_host):
    """Testet Zellen- und Badge-Erzeugung."""
    builder = DownloadPanelBuilder(dummy_host)
    cell = builder.create_cell("Test", 100, bold=True)
    assert isinstance(cell, ft.Container)
    assert cell.content.value == "TEST"

    badge = builder.create_file_cell("sample.mp4", 150)
    assert isinstance(badge, ft.Container)
