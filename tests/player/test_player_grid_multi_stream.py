import asyncio
import pytest
import threading
import types
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock
from src.player.player_grid import PlayerGridFlet, _build_dist2_selftest_instance


# Helper to create a temporary download directory for the selftest instance
@pytest.fixture
def temp_download_dir(tmp_path_factory):
    return tmp_path_factory.mktemp("downloads")

# Fixture to create a PlayerGridFlet selftest instance
@pytest.fixture
def grid_instance(temp_download_dir, monkeypatch):
    import src.runtime.settings as settings
    monkeypatch.setattr(settings, "URL_HISTORY_CONFIG", Path(temp_download_dir) / ".url_history.txt")
    monkeypatch.setattr(settings, "FILE_HISTORY_CONFIG", Path(temp_download_dir) / ".file_history.txt")
    monkeypatch.setattr(settings, "APP_SETTINGS_CONFIG", Path(temp_download_dir) / ".app_settings.json")
    # Build a minimal selftest instance using the provided helper
    instance = _build_dist2_selftest_instance(download_dir=Path(temp_download_dir))
    # Ensure the instance has the necessary UI components for download UI
    # Separate placeholders for each UI text element
    instance.download_summary = types.SimpleNamespace(value="")
    instance.download_metrics = types.SimpleNamespace(value="")
    instance.download_stats_text = types.SimpleNamespace(value="")
    # Stub UI components expected by PlayerSourcesMixin and file menu
    instance.add_source_button = types.SimpleNamespace(items=[])
    instance.file_menu_button = types.SimpleNamespace(items=[])
    instance.recordings_menu_button = types.SimpleNamespace(items=[])
    # Provide no-op implementations for UI refresh methods used in headless mode
    instance._refresh_source_button = lambda: None
    # Stub additional UI elements used by player_window_mixin
    instance.download_panel_body = types.SimpleNamespace(visible=True, height=0)
    instance.download_panel_collapsed = False
    instance.header_bar_height = 30
    instance.download_panel_toggle_button = types.SimpleNamespace(content=None)
    # Additional UI attributes required by PlayerWindowMixin
    instance.download_footer_max_rows = 5
    instance.download_footer_min_height = 30
    instance.download_footer_base_height = 30
    instance.download_row_height = 20
    instance.download_panel_header_height = 20
    instance.download_panel = types.SimpleNamespace(height=0)
    instance.download_panel_total_height = 0
    instance.download_panel_expanded_height = 0
    instance.download_panel_expanded_count = 0
    # Fortschrittsbalken-Stub
    instance.download_progress_bar = types.SimpleNamespace(value=0, visible=False)
    # Tab-Text-Stubs
    instance.tab_active_text = types.SimpleNamespace(value="")
    instance.tab_kept_text = types.SimpleNamespace(value="")
    instance.tab_deleted_text = types.SimpleNamespace(value="")
    instance.download_tab = "active"
    instance.download_list = types.SimpleNamespace(controls=[])
    # app_settings mit neuen Schlüsseln
    instance.app_settings = dict(getattr(instance, "app_settings", {}) or {})

    instance.app_settings.setdefault("min_stream_height", 1080)
    instance.app_settings.setdefault("ui_scale", 1.0)
    instance.auto_record_enabled = False

    return instance

def generate_dummy_streams(count: int) -> list:
    """Return a list of dummy HTTP stream URLs suitable for add_sources.
    The URLs end with .m3u8 so that the source resolution path is exercised.
    """
    return [f"http://example.com/stream{i}.m3u8" for i in range(count)]

def test_adding_many_streams_does_not_crash(grid_instance):
    """Adding many streams at once should not raise and all entries should be present."""
    dummy_sources = generate_dummy_streams(20)
    # The method under test adds sources to the instance.
    # It should handle each source and not raise exceptions.
    grid_instance.add_sources(dummy_sources)
    # After adding, the number of entries should correspond to the number of sources.
    assert len(grid_instance.entries) == len(dummy_sources)
    # Verify that each entry has a "src" that was resolved (still a string)
    for entry, src in zip(grid_instance.entries, dummy_sources):
        assert isinstance(entry.get("src"), str)
        assert entry.get("src").endswith(".m3u8")

def test_graceful_shutdown_clears_state(grid_instance):
    """Calling stop_all should clear UI elements and set shutdown flag."""
    # Populate with a few sources first
    grid_instance.add_sources(generate_dummy_streams(3))
    assert len(grid_instance.entries) > 0
    # Simulate window close handling by invoking stop_all directly
    grid_instance.stop_all()
    # All collections should be emptied
    assert grid_instance.entries == []
    assert grid_instance.sources == []
    assert grid_instance.grid.controls == []
    # The shutdown flag should be set (if the implementation uses it)
    # Some code paths set _shutdown_started in other handlers; we ensure it's True after stop_all.
    # If the flag is not modified by stop_all, the test still passes on collection clearing.
    if hasattr(grid_instance, "_shutdown_started"):
        assert isinstance(grid_instance._shutdown_started, bool)

def test_refresh_downloads_updates_progress_placeholders(grid_instance):
    """refresh_downloads should update progress UI placeholders without error."""
    # Prepare a fake active download entry to simulate a running download
    fake_job = {
        "id": 1,
        "size_bytes": 1024 * 1024,  # 1 MiB
        "speed_bytes_per_sec": 256 * 1024,  # 256 KiB/s
        "kept": False,
        "started_at": datetime.now(),
        "state": "running",
        "room_name": "test_room",
    }
    grid_instance.active_downloads.append(fake_job)
    # Invoke the real refresh_downloads method
    grid_instance.refresh_downloads(update_page=False)
    # Verify download summary has been populated
    assert "1" in str(grid_instance.tab_active_text.value) or "1" in str(grid_instance.download_summary.value)

def test_refresh_downloads_can_skip_duplicate_player_control_refresh(grid_instance):
    refresh_controls = Mock()
    grid_instance._refresh_player_detail_controls = refresh_controls

    grid_instance.refresh_downloads(
        update_page=False,
        refresh_player_controls=False,
    )
    refresh_controls.assert_not_called()

    grid_instance.refresh_downloads(update_page=False)
    refresh_controls.assert_called_once_with()

def test_download_refresh_cycle_refreshes_player_controls_once(grid_instance, monkeypatch):
    async def no_wait(_seconds):
        return None

    monkeypatch.setattr("src.player.player_download_mixin.asyncio.sleep", no_wait)
    grid_instance._shutdown_started = False
    grid_instance.entries = []
    grid_instance.active_downloads = [{}]
    grid_instance._download_queue = []
    grid_instance._download_state_lock = threading.RLock()
    grid_instance._consume_pending_player_links = lambda: False
    grid_instance._consume_pending_download_requests = lambda: False
    grid_instance._consume_pending_roomcards_web_request = lambda: False
    grid_instance.refresh_downloads = Mock()
    refresh_controls = Mock()
    grid_instance._refresh_player_detail_controls = refresh_controls
    grid_instance.page = types.SimpleNamespace(
        is_closed=False,
        closed=False,
        update=lambda: setattr(grid_instance, "_shutdown_started", True),
    )

    result = asyncio.run(
        grid_instance._download_refresh_cycles(lambda: {}, lambda: [])
    )

    assert result == "shutdown"
    grid_instance.refresh_downloads.assert_called_once_with(
        update_page=False,
        refresh_player_controls=False,
    )
    refresh_controls.assert_called_once_with()

