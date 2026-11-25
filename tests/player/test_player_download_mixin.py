# tests/test_player_download_mixin.py
"""Unit‑tests for selected methods in ``src/player/player_download_mixin.py``.

These tests focus on the UI‑helper methods that build Flet controls. They
verify that the returned ``ft.Container`` objects contain the expected text
and styling. The tests run without requiring a full Flet app – they only
instantiate the mixin class in isolation.
"""

import pytest
import flet as ft
from src.player.player_download_mixin import PlayerDownloadMixin

class DummyMixin(PlayerDownloadMixin):
    """A minimal subclass that provides the attributes accessed by the mixin.
    """
    def __init__(self):
        # Dummy page with an update method.
        self.page = type("Page", (), {"update": lambda self: None})()
        # Placeholder UI elements used by the mixin.
        self.download_summary = ft.Text()
        self.download_metrics = ft.Text()
        self.tab_active_text = ft.Text()
        self.tab_kept_text = ft.Text()
        self.tab_deleted_text = ft.Text()
        self.download_tab = "active"
        self._download_session_start_time = None
        self._download_refresh_started = False
        self._shutdown_started = False
        self.active_downloads = []
        self.completed_downloads = []
        self.entries = []
        self._download_refresh_task = None
        self.download_dir = None
        self.status = ft.Text()
        self.live_recording_badge = None
        self.network_status_badge = None
        self.download_list = ft.Column()
        self.download_stats_text = ft.Text()
        self._visible_download_jobs = lambda jobs: jobs
        self._update_download_states = lambda: None
        self._refresh_player_detail_controls = lambda: None
        self._refresh_growing_file_players = lambda: None
        self._refresh_entry_stream_statuses = lambda: None
        self._save_app_settings = lambda **kw: None

def test_download_cell_header():
    mixin = DummyMixin()
    cell = mixin._download_cell("Header", 120, bold=True)
    assert isinstance(cell, ft.Container)
    text = cell.content
    assert isinstance(text, ft.Text)
    assert text.value.upper() == "HEADER"
    assert text.weight == ft.FontWeight.W_600
    assert text.color == ft.Colors.OUTLINE
    assert cell.width == 120

def test_download_cell_regular():
    mixin = DummyMixin()
    cell = mixin._download_cell("value", 80, bold=False)
    text = cell.content
    assert isinstance(text, ft.Text)
    assert text.value == "value"
    assert text.weight is None
    assert text.color is None
    assert cell.width == 80

def test_download_file_cell_empty():
    mixin = DummyMixin()
    cell = mixin._download_file_cell("-", 150)
    assert isinstance(cell, ft.Container)
    inner = cell.content
    assert isinstance(inner, ft.Text)
    assert inner.value == "-"

def test_download_file_cell_filled():
    mixin = DummyMixin()
    filename = "example.mp4"
    cell = mixin._download_file_cell(filename, 200)
    assert isinstance(cell, ft.Container)
    inner = cell.content
    assert isinstance(inner, ft.Container)
    chip = inner.content
    assert isinstance(chip, ft.Text)
    assert chip.value == filename
    assert chip.color == ft.Colors.BLUE_200
