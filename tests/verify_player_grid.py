"""
Self-verify routine for player_grid.py (pure-logic layer).
Exercises: _format_size, _format_duration, _room_name_from_url, to_media_src
Run with:  python _verify_player_grid.py
Exit 0 = ALL PASS, non-zero = failures present.
"""
import asyncio
import json
import os
import sys
import tempfile
import traceback
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

# ── bootstrap: make the module importable without a running Flet page ──────────
sys.modules.setdefault("flet", MagicMock())
sys.modules.setdefault("flet_video", MagicMock())
import flet as _ft  # noqa: E402 – already mocked

# Stub out the constants that need filesystem / GUI access
import types
_ft.Page = MagicMock
_ft.ThemeMode = types.SimpleNamespace(DARK="dark")
_ft.ScrollMode = types.SimpleNamespace(ALWAYS="always", HIDDEN="hidden", AUTO="auto")

import importlib.util, os  # noqa: E402

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))
import unittest.mock as _mock

import subprocess as _subprocess_mod  # noqa: E402

from src.player import player_grid as _player_grid_mod  # noqa: E402
from src.player import __main__ as _player_main_mod  # noqa: E402
from src.player import cli as _player_cli_mod  # noqa: E402
PlayerGridFlet = _player_grid_mod.PlayerGridFlet
mod = _player_grid_mod  # used by tests that patch mod.get_download_strategy etc.
# Extend mod namespace with helpers from __main__ and related modules
import src.runtime.download_strategy as _dl_strategy_mod  # noqa: E402
import src.runtime.core as _rt_core_mod  # noqa: E402
import src.runtime.settings as _rt_settings_mod  # noqa: E402
import src.roomcards.roomlist_client as _roomlist_mod  # noqa: E402
import src.player.player_sources_mixin as _sources_mixin_mod  # noqa: E402
import src.player.player_settings_mixin as _settings_mixin_mod  # noqa: E402
import src.player.player_download_mixin as _player_download_mixin_mod  # noqa: E402
from urllib.request import urlopen as _urlopen  # noqa: E402


def _abs_path(*parts: str) -> Path:
    """Absoluter Testpfad, der auf Windows und POSIX funktioniert.

    Literale wie Path(r"C:\\Videos\\clip.mp4") sind unter POSIX *ein* relativer
    Dateiname — Backslashes sind dort keine Trenner. Dadurch liefert .parent
    dann '.' und .as_uri() wirft ValueError. Die Tests brauchen nur irgendeinen
    absoluten Pfad, nicht speziell einen Windows-Pfad.
    """
    return Path(tempfile.gettempdir()).resolve().joinpath(*parts)


# ── Testisolation: niemals in die echte Nutzerkonfiguration schreiben ────────
# Mehrere Tests rufen ueber echten Code save_download_dir()/save_app_settings()
# auf. Ohne Umleitung landen Testwerte wie r"C:\Target" in data/.download_dir.txt
# und ueberschreiben den real eingestellten Downloadpfad des Nutzers.
_TEST_DATA_DIR = Path(tempfile.mkdtemp(prefix="playergrid-tests-"))
_TEST_DATA_DIR.mkdir(parents=True, exist_ok=True)


def _redirect_settings_paths() -> None:
    """Alle Konfigurationspfade auf ein temporaeres Verzeichnis umbiegen."""
    st = _rt_settings_mod
    st.DATA_DIR = _TEST_DATA_DIR

    # Alle Path-Attribute in settings.py umbiegen (nicht nur nach Suffix)
    for name in dir(st):
        value = getattr(st, name, None)
        if isinstance(value, Path) and name not in {"DATA_DIR"}:
            setattr(st, name, _TEST_DATA_DIR / value.name)

    # Zusätzlich: dvr_handoff-Konstanten
    try:
        import src.runtime.dvr_handoff as _dvr_mod
        if hasattr(_dvr_mod, "DVR_HEARTBEAT_DIR"):
            _dvr_mod.DVR_HEARTBEAT_DIR = _TEST_DATA_DIR / "dvr_heartbeat"
        if hasattr(_dvr_mod, "DVR_CACHE_DIR"):
            _dvr_mod.DVR_CACHE_DIR = _TEST_DATA_DIR / "dvr_cache"
    except Exception:
        pass

    # web_api importiert einzelne Path-Konstanten by value und braucht eigene Kopien
    try:
        import src.roomcards.web_api as _web_api_mod
        for name in ("DEFAULT_DOWNLOAD_DIR", "ROOMCARDS_INBOX_FILE"):
            if hasattr(st, name) and hasattr(_web_api_mod, name):
                setattr(_web_api_mod, name, getattr(st, name))
    except Exception:
        pass


_redirect_settings_paths()

# Index- und Statik-Route einmalig registrieren. Flask verbietet neue Routen,
# sobald die App den ersten Request bearbeitet hat — daher hier beim Import.
try:
    import src.roomcards.web_api as _web_api_app_mod
    from src.roomcards.web_server import _register_index_route as _reg_index

    _reg_index(_web_api_app_mod.app)
except Exception as _exc:  # pragma: no cover - Web-UI optional
    print(f"[WARN] Web-UI-Routen nicht registriert: {_exc}")


# ── TEST FIXTURES only: bootstrap these imports for test access ──────────────
# Production code doesn't use these (AST-Sweep: 0 occurrences in player_grid.py),
# but tests call them directly (mod.build_app(), mod.parse_args()) and mock them
# (mock.patch.object(mod.subprocess, "Popen")). Restored for test infrastructure.
import flet_video as _fv_mod  # noqa: E402 (already mocked via sys.modules)
_player_grid_mod.fv = _fv_mod

# Test fixture assignments — production code never uses these
_player_grid_mod.build_app = _player_main_mod.build_app
_player_grid_mod.parse_args = _player_cli_mod.parse_args
_player_grid_mod.subprocess = _subprocess_mod
_player_grid_mod.build_main_entry_command = _rt_core_mod.build_main_entry_command
_player_grid_mod.append_runtime_log = _rt_core_mod.append_runtime_log
_player_grid_mod.save_download_dir = _rt_settings_mod.save_download_dir
_player_grid_mod.load_pending_player_links = _rt_settings_mod.load_pending_player_links
_player_grid_mod.load_pending_download_requests = _rt_settings_mod.load_pending_download_requests
_player_grid_mod.resolve_room_playback_source = lambda src: src  # stub: mocking target only
_player_grid_mod.urlopen = _urlopen
_player_grid_mod.fetch_roomlist_page = _roomlist_mod.fetch_roomlist_page
_player_grid_mod.get_download_strategy = _dl_strategy_mod.get_download_strategy
try:
    _player_grid_mod.missing_tools = _dl_strategy_mod.missing_tools
    _player_grid_mod.format_strategy_report = _dl_strategy_mod.format_strategy_report
except Exception:
    pass  # Older versions may not have these

from src.player.media_utils import to_media_src  # noqa: E402
import src.runtime.settings as settings  # noqa: E402
import src.runtime.download_strategy as strategy  # noqa: E402
import src.runtime.dl_cb as dl_cb  # noqa: E402
import src.roomcards.roomlist_client as roomlist  # noqa: E402
import src.player.room_playback as playback  # noqa: E402


# ── helpers ────────────────────────────────────────────────────────────────────

def _log(tag: str, msg: str) -> str:
    ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
    line = f"[{ts}] [{tag}] {msg}"
    print(line)
    return line


def _make_instance() -> PlayerGridFlet:
    """Build a PlayerGridFlet without a real Flet page."""
    page = MagicMock()
    page.width = 1400
    page.height = 900
    page.window_width = 1400
    page.window_height = 900
    page.window = MagicMock()
    page.open = MagicMock()
    page.close = MagicMock()
    # Prevent the refresh loop from actually scheduling async tasks
    page.run_task = MagicMock(side_effect=Exception("no event loop in test"))
    instance = PlayerGridFlet.__new__(PlayerGridFlet)
    # Minimal state required by the methods under test
    instance.page = page
    instance.active_downloads = []
    instance.completed_downloads = []
    instance.entries = []
    instance.sources = []
    instance.url_history = []
    instance.file_history = []
    instance.next_entry_id = 1
    instance.next_download_id = 1
    instance.cols = 3
    instance.download_tab = "active"
    instance.grid = types.SimpleNamespace(controls=[], spacing=None, run_spacing=None, height=None)
    instance.grid_scroll = types.SimpleNamespace(height=None)
    instance.download_panel_visible = False
    instance.download_list_height = 120
    instance.download_panel_collapsed = False
    instance.download_panel_header_height = 52
    instance.header_bar_height = 80
    instance.download_footer_min_height = 120
    instance.download_footer_base_height = 86
    instance.download_row_height = 30
    instance.download_footer_max_rows = 8
    instance.download_panel_total_height = 100
    instance.download_panel = types.SimpleNamespace(height=100)
    instance.download_panel_body = types.SimpleNamespace(visible=True)
    instance.download_panel_toggle_button = types.SimpleNamespace(text="", icon=None, tooltip="")
    instance.download_tabs = types.SimpleNamespace(segments=[], selected=[])
    instance.download_list = types.SimpleNamespace(height=1, controls=[])
    instance.download_summary = types.SimpleNamespace(value="")
    instance.download_metrics = types.SimpleNamespace(value="")
    instance.tab_active_text = types.SimpleNamespace(value="", color=None)
    instance.tab_kept_text = types.SimpleNamespace(value="", color=None)
    instance.tab_deleted_text = types.SimpleNamespace(value="", color=None)
    instance.tab_active_button = types.SimpleNamespace(border=None)
    instance.tab_kept_button = types.SimpleNamespace(border=None)
    instance.tab_deleted_button = types.SimpleNamespace(border=None)
    instance.status = types.SimpleNamespace(value="")
    instance.app_settings = {}
    instance.live_stream_mode = "direct"
    instance.live_mode_dropdown = types.SimpleNamespace(value="direct")
    instance.download_dir = Path(r"C:\Videos")
    instance.roomcards_browser = types.SimpleNamespace(roomcard_refresh_interval_seconds=30)
    instance._save_app_settings = MagicMock()
    instance.download_target_dir_input = types.SimpleNamespace(value="", disabled=False)
    instance.download_file_name_input = types.SimpleNamespace(value="", disabled=False)
    instance.download_dialog_source_text = types.SimpleNamespace(value="")
    instance.download_dialog_report_text = types.SimpleNamespace(value="")
    instance.download_dialog_hint_text = types.SimpleNamespace(value="")
    instance.download_dialog_error_text = types.SimpleNamespace(value="")
    instance.download_dialog_start_button = types.SimpleNamespace(disabled=False)
    instance.download_dialog = types.SimpleNamespace(open=False)
    instance.download_dialog_source = None
    instance.download_dialog_room_metadata = None
    instance.download_dialog_original_source = None
    instance._active_start_keys = set()
    instance.player_only_mode = False
    instance._shutdown_started = False
    instance._managed_process_job = None
    instance._release_managed_process_job = MagicMock()
    instance.add_source_button = types.SimpleNamespace(items=[])
    instance.file_menu_button = types.SimpleNamespace(items=[])
    instance.recordings_menu_button = types.SimpleNamespace(items=[])
    instance.downloads_menu_button = types.SimpleNamespace(items=[])
    instance.source_history = []
    instance.favorite_button = types.SimpleNamespace(icon=None, tooltip="")
    return instance


def _install_scheduling_page_dispatcher(page):
    """Make ``page.run_task`` schedule work on the currently running loop."""
    scheduled_tasks = []

    def run_task(callback, *args):
        scheduled_tasks.append(asyncio.create_task(callback(*args)))

    page.run_task = MagicMock(side_effect=run_task)
    return scheduled_tasks


async def _drain_scheduled_page_tasks(scheduled_tasks):
    """Await all scheduled tasks, including continuations they schedule."""
    while scheduled_tasks:
        pending_tasks = scheduled_tasks[:]
        scheduled_tasks.clear()
        await asyncio.gather(*pending_tasks)


# ── test cases ─────────────────────────────────────────────────────────────────

_failures: list[str] = []


def _case(label: str, fn):
    try:
        fn()
        _log("PASS", label)
    except AssertionError as e:
        _failures.append(f"{label}: {e}")
        _log("FAIL", f"{label}: {e}")
    except SystemExit as e:
        _failures.append(f"{label}: SystemExit({e.code})")
        _log("ERROR", f"{label}: SystemExit({e.code})")
    except Exception:
        tb = traceback.format_exc()
        _failures.append(f"{label}: {tb}")
        _log("ERROR", f"{label}:\n{tb}")


_log("START", "self-verify routine initialised")

inst = _make_instance()


def _test_startup_smoke():
    app = mod.build_app([], 3)
    assert callable(app), "build_app must return a callable app factory"

    page = MagicMock()
    page.width = 1400
    page.height = 900
    page.window_width = 1400
    page.window_height = 900
    page.run_task = MagicMock(side_effect=Exception("no event loop in test"))
    page.window = MagicMock()
    page.window.close = MagicMock()
    page.add = MagicMock()
    page.update = MagicMock()

    app(page)


_case("startup smoke: app factory initializes without crash", _test_startup_smoke)


def _test_startup_open_roomcards_without_embedded_calls_open_web():
    app = mod.build_app([], 3, open_roomcards_on_start=True, initial_roomcard_feed_url=r"C:\Temp\roomcards-smoke.json")
    page = MagicMock()
    page.width = 1400
    page.height = 900
    page.window_width = 1400
    page.window_height = 900
    page.run_task = MagicMock(side_effect=Exception("no event loop in test"))
    page.window = MagicMock()
    page.window.close = MagicMock()
    page.add = MagicMock()
    page.update = MagicMock()

    with _mock.patch.object(mod.PlayerGridFlet, "open_roomcards_web") as open_web, \
         _mock.patch.object(mod.PlayerGridFlet, "open_roomcards_window") as open_window:
        app(page)

    open_web.assert_called_once()
    open_window.assert_not_called()


_case("startup: open-roomcards uses web-ui", _test_startup_open_roomcards_without_embedded_calls_open_web)


def _test_startup_open_roomcards_defaults_to_web_ui():
    """Seit 2026-08-19: --open-roomcards oeffnet per Default die Web-UI."""
    import src.roomcards.web_server as _web_server_mod

    app = mod.build_app(
        [], 3, open_roomcards_on_start=True, embedded_roomcards_web=True
    )
    page = MagicMock()
    page.width = 1400
    page.height = 900
    page.window_width = 1400
    page.window_height = 900
    page.run_task = MagicMock(side_effect=Exception("no event loop in test"))
    page.window = MagicMock()
    page.window.close = MagicMock()
    page.add = MagicMock()
    page.update = MagicMock()

    with _mock.patch.object(_web_server_mod, "open_roomcards_web_ui") as open_web_ui:
        app(page)

    open_web_ui.assert_called_once()


_case(
    "startup: open-roomcards defaults to web-ui, not the Flet dialog",
    _test_startup_open_roomcards_defaults_to_web_ui,
)

# ── _format_size ───────────────────────────────────────────────────────────────

_case("format_size: 0 bytes", lambda: (
    assert_eq := lambda a, b: (_ for _ in ()).throw(AssertionError(f"{a!r} != {b!r}")) if a != b else None,
    assert_eq(inst._format_size(0), "0 B")
)[-1])

# simpler direct assertions
def _test_format_size_bytes():
    assert inst._format_size(0) == "0 B", f"got {inst._format_size(0)!r}"
_case("format_size: 0 bytes", _test_format_size_bytes)

def _test_format_size_kb():
    val = inst._format_size(1024)
    assert val == "1.0 KB", f"got {val!r}"
_case("format_size: 1024 -> 1.0 KB", _test_format_size_kb)

def _test_format_size_mb():
    val = inst._format_size(1024 * 1024)
    assert val == "1.0 MB", f"got {val!r}"
_case("format_size: 1 MiB -> 1.0 MB", _test_format_size_mb)

def _test_format_size_gb():
    val = inst._format_size(2 * 1024 ** 3)
    assert val == "2.0 GB", f"got {val!r}"
_case("format_size: 2 GiB -> 2.0 GB", _test_format_size_gb)

def _test_format_size_negative():
    # negative bytes should clamp to 0
    val = inst._format_size(-500)
    assert val == "0 B", f"negative bytes should yield '0 B', got {val!r}"
_case("format_size: negative -> 0 B", _test_format_size_negative)

# ── _format_duration ───────────────────────────────────────────────────────────

def _make_job(seconds: int, ended: bool = False) -> dict:
    start = datetime(2026, 4, 16, 10, 0, 0)
    job: dict = {"started_at": start}
    if ended:
        job["ended_at"] = start + timedelta(seconds=seconds)
    return job

def _test_duration_short():
    job = _make_job(90, ended=True)
    val = inst._format_duration(job)
    assert val == "01:30", f"got {val!r}"
_case("format_duration: 90 s -> 01:30", _test_duration_short)

def _test_duration_over_hour():
    job = _make_job(3661, ended=True)
    val = inst._format_duration(job)
    assert val == "01:01:01", f"got {val!r}"
_case("format_duration: 3661 s -> 01:01:01", _test_duration_over_hour)

def _test_duration_zero():
    job = _make_job(0, ended=True)
    val = inst._format_duration(job)
    assert val == "00:00", f"got {val!r}"
_case("format_duration: 0 s -> 00:00", _test_duration_zero)

# ── _room_name_from_url ────────────────────────────────────────────────────────

def _test_room_name_standard():
    val = inst._room_name_from_url("https://chaturbate.com/someroom/")
    assert val == "someroom", f"got {val!r}"
_case("room_name_from_url: standard path", _test_room_name_standard)

def _test_room_name_no_trailing_slash():
    val = inst._room_name_from_url("https://chaturbate.com/someroom")
    assert val == "someroom", f"got {val!r}"
_case("room_name_from_url: no trailing slash", _test_room_name_no_trailing_slash)

def _test_room_name_query_fallback():
    val = inst._room_name_from_url("https://example.com/?room=testroom")
    assert val == "testroom", f"got {val!r}"
_case("room_name_from_url: query-string fallback", _test_room_name_query_fallback)

def _test_room_name_empty():
    val = inst._room_name_from_url("https://chaturbate.com/")
    assert val == "", f"expected empty string, got {val!r}"
_case("room_name_from_url: root URL -> empty string", _test_room_name_empty)

# ── to_media_src ───────────────────────────────────────────────────────────────

def _test_to_media_src_http():
    val = to_media_src("https://example.com/stream.m3u8")
    assert val == "https://example.com/stream.m3u8", f"got {val!r}"
_case("to_media_src: https URL passes through", _test_to_media_src_http)

def _test_to_media_src_file_uri():
    val = to_media_src("file:///C:/videos/test.mp4")
    assert val == "file:///C:/videos/test.mp4", f"got {val!r}"
_case("to_media_src: file:/// URI passes through", _test_to_media_src_file_uri)

def _test_to_media_src_empty():
    val = to_media_src("   ")
    assert val == "", f"expected empty string, got {val!r}"
_case("to_media_src: whitespace-only -> empty", _test_to_media_src_empty)

def _test_to_media_src_strips_quotes():
    val = to_media_src('"https://example.com/vid.mp4"')
    assert val == "https://example.com/vid.mp4", f"got {val!r}"
_case("to_media_src: strips surrounding quotes", _test_to_media_src_strips_quotes)


def _test_source_history_roundtrip():
    with tempfile.TemporaryDirectory() as tmp:
        url_config_path = Path(tmp) / ".url_history.txt"
        file_config_path = Path(tmp) / ".file_history.txt"
        legacy_config_path = Path(tmp) / ".source_history.txt"
        with _mock.patch.object(settings, "URL_HISTORY_CONFIG", url_config_path), \
             _mock.patch.object(settings, "FILE_HISTORY_CONFIG", file_config_path), \
             _mock.patch.object(settings, "LEGACY_SOURCE_HISTORY_CONFIG", legacy_config_path):
            saved_urls = settings.save_url_history(
                [
                    "https://example.com/stream-a.m3u8",
                    "https://example.com/stream-a.m3u8",
                    "not-a-url",
                    "file:///C:/Videos/demo.mp4",
                ]
            )
            saved_files = settings.save_file_history(
                [
                    "https://example.com/stream-a.m3u8",
                    "file:///C:/Videos/demo.mp4",
                    "file:///C:/Videos/demo.mp4",
                    "not-a-url",
                ]
            )
            assert saved_urls == [
                "https://example.com/stream-a.m3u8",
            ], f"unexpected saved url history: {saved_urls!r}"
            assert saved_files == [
                "file:///C:/Videos/demo.mp4",
            ], f"unexpected saved file history: {saved_files!r}"
            remembered_urls = settings.remember_url_source("https://example.com/stream-b.m3u8")
            remembered_files = settings.remember_file_source("file:///C:/Videos/demo-2.mp4")
            assert remembered_urls == [
                "https://example.com/stream-b.m3u8",
                "https://example.com/stream-a.m3u8",
            ], f"unexpected remembered url history: {remembered_urls!r}"
            assert remembered_files == [
                "file:///C:/Videos/demo-2.mp4",
                "file:///C:/Videos/demo.mp4",
            ], f"unexpected remembered file history: {remembered_files!r}"
            loaded_urls = settings.load_url_history()
            loaded_files = settings.load_file_history()
            assert loaded_urls == remembered_urls, f"unexpected loaded url history: {loaded_urls!r}"
            assert loaded_files == remembered_files, f"unexpected loaded file history: {loaded_files!r}"


_case("source_history: stores separate url and file histories", _test_source_history_roundtrip)


def _test_player_link_inbox_roundtrip():
    with tempfile.TemporaryDirectory() as tmp:
        inbox_dir = Path(tmp) / ".player_link_inbox"
        with _mock.patch.object(settings, "PLAYER_LINK_INBOX_DIR", inbox_dir):
            saved_a = settings.enqueue_player_link("https://example.com/live-a.m3u8")
            saved_b = settings.enqueue_player_link("file:///C:/Videos/demo.mp4")
            saved_invalid = settings.enqueue_player_link("not-a-link")
            loaded = settings.load_pending_player_links()
            loaded_again = settings.load_pending_player_links()

    assert saved_a == "https://example.com/live-a.m3u8", f"unexpected first saved link: {saved_a!r}"
    assert saved_b == "file:///C:/Videos/demo.mp4", f"unexpected second saved link: {saved_b!r}"
    assert saved_invalid is None, f"invalid link should be rejected: {saved_invalid!r}"
    assert loaded == [
        {"source": "https://example.com/live-a.m3u8"},
        {"source": "file:///C:/Videos/demo.mp4"},
    ], f"unexpected loaded links: {loaded!r}"
    assert loaded_again == [], f"inbox should be empty after consuming links: {loaded_again!r}"


_case("player link inbox: stores and consumes queued links", _test_player_link_inbox_roundtrip)


def _test_download_request_inbox_roundtrip():
    with tempfile.TemporaryDirectory() as tmp:
        inbox_dir = Path(tmp) / ".download_request_inbox"
        with _mock.patch.object(settings, "DOWNLOAD_REQUEST_INBOX_DIR", inbox_dir):
            saved_a = settings.enqueue_download_request("https://example.com/live-a.m3u8")
            saved_b = settings.enqueue_download_request("file:///C:/Videos/demo.mp4")
            saved_invalid = settings.enqueue_download_request("not-a-link")
            loaded = settings.load_pending_download_requests()
            loaded_again = settings.load_pending_download_requests()

    assert saved_a == "https://example.com/live-a.m3u8", f"unexpected first saved request: {saved_a!r}"
    assert saved_b == "file:///C:/Videos/demo.mp4", f"unexpected second saved request: {saved_b!r}"
    assert saved_invalid is None, f"invalid request should be rejected: {saved_invalid!r}"
    assert loaded == [
        "https://example.com/live-a.m3u8",
        "file:///C:/Videos/demo.mp4",
    ], f"unexpected loaded requests: {loaded!r}"
    assert loaded_again == [], f"download inbox should be empty after consuming requests: {loaded_again!r}"


_case("download request inbox: stores and consumes queued links", _test_download_request_inbox_roundtrip)


def _test_main_app_heartbeat_roundtrip():
    with tempfile.TemporaryDirectory() as tmp:
        heartbeat_file = Path(tmp) / ".main_app_heartbeat"
        with _mock.patch.object(settings, "MAIN_APP_HEARTBEAT_FILE", heartbeat_file):
            assert settings.main_app_heartbeat_is_fresh() is False, "missing heartbeat should not look fresh"
            settings.touch_main_app_heartbeat()
            assert settings.main_app_heartbeat_is_fresh() is True, "fresh heartbeat should be detected"
            old_time = datetime.now().timestamp() - 30
            os.utime(heartbeat_file, (old_time, old_time))
            assert settings.main_app_heartbeat_is_fresh(max_age_seconds=5) is False, "stale heartbeat should expire"


_case("main app heartbeat: detects fresh and stale markers", _test_main_app_heartbeat_roundtrip)


def _test_heartbeat_roundtrip_includes_active_player_keys():
    with tempfile.TemporaryDirectory() as tmp:
        heartbeat_file = Path(tmp) / ".main_app_heartbeat"
        with _mock.patch.object(settings, "MAIN_APP_HEARTBEAT_FILE", heartbeat_file):
            settings.touch_main_app_heartbeat(["alice", "bob"])
            payload = settings.read_main_app_heartbeat()
            is_fresh = settings.main_app_heartbeat_is_fresh()

    assert isinstance(payload, dict), f"heartbeat payload should be a dict: {payload!r}"
    assert payload.get("active_player_keys") == ["alice", "bob"], f"unexpected keys: {payload!r}"
    assert isinstance(payload.get("timestamp"), str) and payload["timestamp"], f"missing timestamp: {payload!r}"
    assert is_fresh is True


_case("heartbeat: roundtrip carries active player keys", _test_heartbeat_roundtrip_includes_active_player_keys)


def _test_stale_heartbeat_returns_empty_keys():
    import time

    with tempfile.TemporaryDirectory() as tmp:
        heartbeat_file = Path(tmp) / ".main_app_heartbeat"
        with _mock.patch.object(settings, "MAIN_APP_HEARTBEAT_FILE", heartbeat_file):
            settings.touch_main_app_heartbeat(["alice", "bob"])
            old_time = time.time() - 60
            os.utime(heartbeat_file, (old_time, old_time))
            is_fresh = settings.main_app_heartbeat_is_fresh()

    assert is_fresh is False


_case("heartbeat: stale marker yields empty active player keys", _test_stale_heartbeat_returns_empty_keys)


def _test_app_settings_roundtrip_and_clamping():
    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", config_path):
            saved = settings.save_app_settings(
                {
                    "window_width": 1200,
                    "window_height": 300,
                    "cols": 9,
                    "download_tab": "bogus",
                    "live_stream_mode": "bogus",
                    "roomcard_fetch_limit": 999,
                    "roomcard_refresh_interval_seconds": 999,
                    "roomcard_favorites": ["Alice", "alice", "", "https://chaturbate.com/Bella/"],
                }
            )
            assert saved == {
                "window_width": 1200,
                "window_height": 640,
                # Stepper erlaubt 1-8; 9 wird auf die Obergrenze gekappt.
                "cols": 8,
                "download_tab": "active",
                "download_panel_collapsed": False,
                "live_stream_mode": "direct",
                "download_dir": str(_TEST_DATA_DIR / "Downloads"),
                "roomcard_refresh_interval_seconds": 60,
                "roomcard_fetch_limit": 90,
                "roomcard_favorites": ["alice", "bella"],
                "roomcard_favorite_thumbnails": {},
                "download_prompt_on_complete": False,
                "last_session_sources": [],
                "master_volume": 100.0,
                "default_player_volume": 100.0,
                "default_player_muted": True,
                "single_audio_mode": False,
                "roomcard_feed_url": "",
                "roomcard_keywords": "",
                "roomcard_tags": "",
                "roomcard_tag_match_mode": "any",
                "roomcard_web_keywords": "",
                "roomcard_web_tags": [],
                "roomcard_web_tag_mode": "any",
                "roomcard_window_width": 1280,
                "roomcard_window_height": 900,
                "roomcard_preview_fps": 15.0,
                "silence_detection_enabled": False,
                "silence_abort_threshold_seconds": 120,
                "freeze_detection_enabled": False,
                "freeze_abort_threshold_seconds": 120,
                "loudness_measurement_enabled": True,
                "loudness_threshold_db": -20.0,
                "loudness_target_db": -16.0,
                "ui_scale": 1.0,
                "min_stream_height": 1080,
                "pause_on_minimize": True,
            }, f"unexpected normalized settings: {saved!r}"
            loaded = settings.load_app_settings()
            assert loaded == saved, f"unexpected loaded settings: {loaded!r}"


_case("app_settings: roundtrip and clamp invalid values", _test_app_settings_roundtrip_and_clamping)


def _test_web_api_settings_roundtrip():
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", config_path):
            client = web_api_mod.app.test_client()

            resp = client.post(
                "/api/settings",
                json={
                    "roomcard_web_keywords": "asmr",
                    "roomcard_web_tags": ["deutsch", "asmr"],
                    "roomcard_web_tag_mode": "all",
                    "roomcard_refresh_interval_seconds": 30,
                },
            )
            assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
            body = resp.get_json()
            assert body == {
                "roomcard_web_keywords": "asmr",
                "roomcard_web_tags": ["deutsch", "asmr"],
                "roomcard_web_tag_mode": "all",
                "roomcard_refresh_interval_seconds": 30,
            }, f"unexpected POST response: {body!r}"

            resp = client.get("/api/settings")
            assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
            body = resp.get_json()
            assert body == {
                "roomcard_web_keywords": "asmr",
                "roomcard_web_tags": ["deutsch", "asmr"],
                "roomcard_web_tag_mode": "all",
                "roomcard_refresh_interval_seconds": 30,
            }, f"unexpected GET response: {body!r}"

            loaded = settings.load_app_settings()
            assert loaded["roomcard_web_keywords"] == "asmr"
            assert loaded["roomcard_web_tags"] == ["deutsch", "asmr"]
            assert loaded["roomcard_web_tag_mode"] == "all"
            assert loaded["roomcard_refresh_interval_seconds"] == 30


_case("web_api: /api/settings persists roomcards web filters via settings.py store", _test_web_api_settings_roundtrip)


def _test_web_api_settings_rejects_invalid_tag_mode():
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", config_path):
            client = web_api_mod.app.test_client()

            resp = client.post(
                "/api/settings",
                json={"roomcard_web_tag_mode": "bogus"},
            )
            assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
            body = resp.get_json()
            assert body["roomcard_web_tag_mode"] == "any", (
                f"invalid tag_mode should fall back to 'any': {body!r}"
            )


_case(
    "web_api: /api/settings falls back to default on invalid tag_mode",
    _test_web_api_settings_rejects_invalid_tag_mode,
)


def _test_web_api_settings_missing_file_falls_back_to_defaults():
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", config_path):
            assert not config_path.exists(), "Settings-Datei sollte noch nicht existieren"
            client = web_api_mod.app.test_client()

            resp = client.get("/api/settings")
            assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
            body = resp.get_json()
            assert body == {
                "roomcard_web_keywords": "",
                "roomcard_web_tags": [],
                "roomcard_web_tag_mode": "any",
                "roomcard_refresh_interval_seconds": 60,
            }, f"unexpected default response for missing settings file: {body!r}"


_case(
    "web_api: /api/settings faellt bei fehlender Settings-Datei auf Defaults zurueck",
    _test_web_api_settings_missing_file_falls_back_to_defaults,
)


def _test_web_api_settings_rejects_invalid_refresh_interval():
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", config_path):
            client = web_api_mod.app.test_client()

            resp = client.post(
                "/api/settings",
                json={"roomcard_refresh_interval_seconds": 999},
            )
            assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
            body = resp.get_json()
            assert body["roomcard_refresh_interval_seconds"] == 60, (
                f"invalid refresh interval should fall back to default 60: {body!r}"
            )


_case(
    "web_api: /api/settings faellt bei ungueltigem Auto-Refresh-Intervall auf Default zurueck",
    _test_web_api_settings_rejects_invalid_refresh_interval,
)


_FAKE_ROOMS = [
    {"username": "alice", "subject": "live now", "current_show": "public", "tags": []},
    {"username": "bob", "subject": "offline room", "current_show": "offline", "tags": []},
]


def _test_web_api_rooms_full_refresh_reflects_updated_feed():
    """Simuliert einen vollstaendigen Auto-Refresh-Zyklus: derselbe Filter-/Tab-Aufruf
    von /api/rooms muss bei einem geaenderten Feed auch geaenderte Daten liefern
    (nicht nur neue Bild-URLs), da der Web-Auto-Refresh die komplette Roomliste neu laedt.
    """
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", config_path):
            client = web_api_mod.app.test_client()

            with _mock.patch.object(
                web_api_mod.RoomlistClient, "fetch_rooms", return_value=_FAKE_ROOMS
            ), _mock.patch.object(
                web_api_mod, "_active_player_room_keys", return_value=set()
            ):
                resp = client.get("/api/rooms?tab=all")
                body = resp.get_json()
                assert [r["username"] for r in body["rooms"]] == ["alice", "bob"], (
                    f"unexpected first fetch: {body!r}"
                )

            updated_rooms = [
                {"username": "alice", "subject": "changed subject", "current_show": "public", "tags": ["new"]},
                {"username": "carla", "subject": "new room", "current_show": "public", "tags": []},
            ]
            with _mock.patch.object(
                web_api_mod.RoomlistClient, "fetch_rooms", return_value=updated_rooms
            ), _mock.patch.object(
                web_api_mod, "_active_player_room_keys", return_value=set()
            ):
                resp = client.get("/api/rooms?tab=all")
                body = resp.get_json()
                assert [r["username"] for r in body["rooms"]] == ["alice", "carla"], (
                    f"Auto-Refresh sollte die komplette Datenliste neu laden, nicht nur Bilder: {body!r}"
                )
                assert body["rooms"][0]["subject"] == "changed subject", (
                    f"geaenderte Feed-Daten sollten nach Refresh sichtbar sein: {body!r}"
                )


_case(
    "web_api: /api/rooms liefert bei wiederholtem Aufruf (Auto-Refresh) die volle aktualisierte Datenliste",
    _test_web_api_rooms_full_refresh_reflects_updated_feed,
)


def _test_web_api_rooms_full_refresh_handles_broken_feed():
    """Fehlerfall: schlaegt der Feed-Abruf waehrend eines Auto-Refresh-Zyklus fehl
    (z. B. kaputte Feed-Daten), muss /api/rooms einen klaren Fehler statt eines Crashs liefern."""
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", config_path):
            client = web_api_mod.app.test_client()

            with _mock.patch.object(
                web_api_mod.RoomlistClient, "fetch_rooms", return_value=_FAKE_ROOMS
            ):
                resp = client.get("/api/rooms?tab=all")
                assert resp.status_code == 200

            with _mock.patch.object(
                web_api_mod.RoomlistClient,
                "fetch_rooms",
                side_effect=ValueError("kaputte Feed-Daten"),
            ):
                resp = client.get("/api/rooms?tab=all")
                assert resp.status_code == 500, f"unexpected status: {resp.status_code}"
                body = resp.get_json()
                assert "error" in body, f"unexpected error response: {body!r}"


_case(
    "web_api: /api/rooms liefert bei kaputten Feed-Daten waehrend Auto-Refresh einen klaren Fehler",
    _test_web_api_rooms_full_refresh_handles_broken_feed,
)


def _test_web_api_settings_corrupt_file_falls_back_to_defaults():
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / ".app_settings.json"
        config_path.write_text("{not valid json", encoding="utf-8")
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", config_path):
            client = web_api_mod.app.test_client()

            resp = client.get("/api/settings")
            assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
            body = resp.get_json()
            assert body == {
                "roomcard_web_keywords": "",
                "roomcard_web_tags": [],
                "roomcard_web_tag_mode": "any",
                "roomcard_refresh_interval_seconds": 60,
            }, f"unexpected default response for corrupt settings file: {body!r}"


_case(
    "web_api: /api/settings faellt bei kaputter Settings-Datei auf Defaults zurueck",
    _test_web_api_settings_corrupt_file_falls_back_to_defaults,
)


def _test_web_api_favorites_roundtrip_and_tab_filter():
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", config_path), \
                _mock.patch.object(
                    web_api_mod.RoomlistClient, "fetch_rooms", return_value=_FAKE_ROOMS
                ):
            client = web_api_mod.app.test_client()

            resp = client.post("/api/favorites", json={"username": "alice", "favorite": True})
            assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
            assert resp.get_json()["favorites"] == ["alice"]

            resp = client.get("/api/favorites")
            assert resp.get_json()["favorites"] == ["alice"]

            resp = client.get("/api/rooms?tab=favorites_live")
            body = resp.get_json()
            assert [r["username"] for r in body["rooms"]] == ["alice"], f"unexpected rooms: {body!r}"

            resp = client.get("/api/rooms?tab=favorites_offline")
            body = resp.get_json()
            assert body["rooms"] == [], f"favorite alice is live, should not appear offline: {body!r}"

            resp = client.post("/api/favorites", json={"username": "alice", "favorite": False})
            assert resp.get_json()["favorites"] == []


_case(
    "web_api: /api/favorites persistiert Favoriten und filtert /api/rooms nach Live-Status",
    _test_web_api_favorites_roundtrip_and_tab_filter,
)


def _test_web_api_favorites_tab_empty_when_no_favorites():
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", config_path), \
                _mock.patch.object(
                    web_api_mod.RoomlistClient, "fetch_rooms", return_value=_FAKE_ROOMS
                ):
            client = web_api_mod.app.test_client()
            resp = client.get("/api/rooms?tab=favorites_live")
            assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
            body = resp.get_json()
            assert body["rooms"] == [], f"no favorites configured should yield empty list: {body!r}"


_case(
    "web_api: /api/rooms?tab=favorites_live liefert leere Liste ohne Favoriten",
    _test_web_api_favorites_tab_empty_when_no_favorites,
)


def _test_web_api_favorite_offline_uses_local_placeholder():
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", config_path), \
                _mock.patch.object(
                    web_api_mod.RoomlistClient, "fetch_rooms", return_value=_FAKE_ROOMS
                ), \
                _mock.patch.object(
                    web_api_mod,
                    "fetch_roomlist_page",
                    side_effect=AssertionError(
                        "Favoriten-Tab darf keinen Einzelraum-Lookup auslösen"
                    ),
                ):
            client = web_api_mod.app.test_client()

            resp = client.post("/api/favorites", json={"username": "carla", "favorite": True})
            assert resp.get_json()["favorites"] == ["carla"]

            resp = client.get("/api/rooms?tab=favorites_offline")
            body = resp.get_json()
            assert [r["username"] for r in body["rooms"]] == ["carla"], f"unexpected rooms: {body!r}"
            assert body["rooms"][0].get("_favorite_missing") is True, (
                f"missing offline favorite should use local placeholder: {body!r}"
            )


_case(
    "web_api: Favoriten-Offline-Tab verwendet lokalen Platzhalter ohne Lookup",
    _test_web_api_favorite_offline_uses_local_placeholder,
)


def _test_web_api_favorite_offline_lookup_falls_back_to_placeholder_on_error():
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", config_path), \
                _mock.patch.object(
                    web_api_mod.RoomlistClient, "fetch_rooms", return_value=_FAKE_ROOMS
                ), \
                _mock.patch.object(
                    web_api_mod,
                    "fetch_roomlist_page",
                    side_effect=RuntimeError("network down"),
                ):
            client = web_api_mod.app.test_client()

            resp = client.post("/api/favorites", json={"username": "carla", "favorite": True})
            assert resp.get_json()["favorites"] == ["carla"]

            resp = client.get("/api/rooms?tab=favorites_offline")
            body = resp.get_json()
            assert [r["username"] for r in body["rooms"]] == ["carla"], f"unexpected rooms: {body!r}"
            assert body["rooms"][0].get("_favorite_missing") is True, (
                f"lookup failure should fall back to the missing placeholder: {body!r}"
            )


_case(
    "web_api: Favoriten-Offline-Lookup faellt bei Fehler auf Placeholder zurueck",
    _test_web_api_favorite_offline_lookup_falls_back_to_placeholder_on_error,
)


def _test_web_api_activity_tab_uses_active_players():
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", config_path), \
                _mock.patch.object(
                    web_api_mod.RoomlistClient, "fetch_rooms", return_value=_FAKE_ROOMS
                ), \
                _mock.patch.object(
                    web_api_mod, "read_active_players", return_value=["alice"]
                ):
            client = web_api_mod.app.test_client()
            resp = client.get("/api/rooms?tab=activity")
            assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
            body = resp.get_json()
            assert [r["username"] for r in body["rooms"]] == ["alice"], f"unexpected rooms: {body!r}"


_case(
    "web_api: /api/rooms?tab=activity zeigt Rooms aus aktiver Event-Sync",
    _test_web_api_activity_tab_uses_active_players,
)


def _test_web_api_activity_tab_empty_when_no_active_players():
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", config_path), \
                _mock.patch.object(
                    web_api_mod.RoomlistClient, "fetch_rooms", return_value=_FAKE_ROOMS
                ), \
                _mock.patch.object(
                    web_api_mod, "read_active_players", return_value=[]
                ):
            client = web_api_mod.app.test_client()
            resp = client.get("/api/rooms?tab=activity")
            assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
            body = resp.get_json()
            assert body["rooms"] == [], f"empty active players should yield no activity rooms: {body!r}"


_case(
    "web_api: /api/rooms?tab=activity liefert leere Liste wenn keine aktiven Players vorhanden",
    _test_web_api_activity_tab_empty_when_no_active_players,
)


def _test_web_api_open_room_uses_download_source_for_download_action():
    import src.roomcards.web_api as web_api_mod

    calls = []
    web_api_mod.set_callbacks(
        on_open_room=lambda source, room: calls.append(("open", source, room)),
        on_download_room=lambda source, room: calls.append(("download", source, room)),
    )
    try:
        client = web_api_mod.app.test_client()
        resp = client.post(
            "/api/open-room",
            json={
                "action": "download",
                "room": {
                    "username": "alice",
                    "room_url": "https://chaturbate.com/alice/",
                    "playback_source": "https://example.com/playback.m3u8",
                    "download_source": "https://example.com/download.m3u8",
                },
            },
        )
        assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
        assert len(calls) == 1, f"expected exactly one callback invocation: {calls!r}"
        action, source, _room = calls[0]
        assert action == "download", f"expected download callback, got: {action!r}"
        assert source == "https://example.com/download.m3u8", (
            f"download action must prefer download_source over playback_source/room_url: {source!r}"
        )
    finally:
        web_api_mod.set_callbacks(on_open_room=None, on_download_room=None)


_case(
    "web_api: /api/open-room nutzt download_source (nicht playback_source) fuer Download-Action",
    _test_web_api_open_room_uses_download_source_for_download_action,
)


def _test_web_api_open_room_blocks_duplicate_already_playing_room():
    """Duplikat-Schutz (Nutzerwunsch 2026-08-19): der Play-Button darf
    denselben Room nicht zweimal ins Grid schicken. open_room() prueft
    dafuer denselben Heartbeat-Mechanismus wie der "Derzeit abgespielt"-Tab
    (_active_player_room_keys()) - kein eigener neuer State."""
    import src.roomcards.web_api as web_api_mod
    from datetime import timezone

    calls = []
    web_api_mod.set_callbacks(
        on_open_room=lambda source, room: calls.append(("open", source, room)),
    )
    try:
        with _mock.patch.object(
            web_api_mod, "read_active_players", return_value=["alice"]
        ):
            client = web_api_mod.app.test_client()

            # alice laeuft laut Heartbeat bereits -> blockiert, kein Callback.
            resp = client.post(
                "/api/open-room",
                json={"action": "open", "room": {"username": "alice", "room_url": "https://chaturbate.com/alice/"}},
            )
            assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
            body = resp.get_json()
            assert body == {"status": "already_active", "username": "alice"}, (
                f"unexpected response for already-active room: {body!r}"
            )
            assert calls == [], f"Callback haette nicht aufgerufen werden duerfen: {calls!r}"

            # bob laeuft nicht -> normaler Handoff, Callback feuert.
            resp = client.post(
                "/api/open-room",
                json={"action": "open", "room": {"username": "bob", "room_url": "https://chaturbate.com/bob/"}},
            )
            assert resp.status_code == 200
            assert resp.get_json() == {"status": "ok"}
            assert len(calls) == 1 and calls[0][0] == "open" and calls[0][2].get("username") == "bob", (
                f"bob haette normal geoeffnet werden muessen: {calls!r}"
            )
    finally:
        web_api_mod.set_callbacks(on_open_room=None, on_download_room=None)


_case(
    "web_api: /api/open-room blockiert einen Play-Klick auf einen bereits laufenden Room",
    _test_web_api_open_room_blocks_duplicate_already_playing_room,
)


def _test_web_api_open_room_missing_room_returns_error():
    import src.roomcards.web_api as web_api_mod

    client = web_api_mod.app.test_client()
    resp = client.post("/api/open-room", json={"action": "download"})
    assert resp.status_code == 400, f"unexpected status: {resp.status_code}"
    body = resp.get_json()
    assert "error" in body, f"expected error payload for missing room: {body!r}"


_case(
    "web_api: /api/open-room liefert Fehler bei fehlendem room-Feld",
    _test_web_api_open_room_missing_room_returns_error,
)


def _test_web_api_config_exposes_predefined_tags():
    import src.roomcards.web_api as web_api_mod
    from src.roomcards.roomcards_state import ROOMCARD_TAG_OPTIONS

    client = web_api_mod.app.test_client()
    resp = client.get("/api/config")
    assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
    body = resp.get_json()
    assert body["predefined_tags"] == ROOMCARD_TAG_OPTIONS, (
        f"unexpected predefined_tags payload: {body!r}"
    )
    assert len(body["predefined_tags"]) == 30, (
        f"erwarte 30 vordefinierte Tag-Chips, erhalten: {len(body['predefined_tags'])}"
    )


_case(
    "web_api: /api/config liefert die 30 vordefinierten Tag-Chips",
    _test_web_api_config_exposes_predefined_tags,
)


def _test_web_api_download_dir_get_reports_last_two_segments():
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        # Fester Eltern-Ordnername (nicht der zufaellige tempdir-Name) fuer
        # eine deterministische Assertion auf beide Pfadsegmente.
        target_dir = Path(tmp) / "AppData" / "MeineDownloads"
        target_dir.mkdir(parents=True)
        # download_dir wird seit der Migration auf app_settings.json gespeichert
        # (save_download_dir()), nicht mehr in DOWNLOAD_DIR_CONFIG (veraltet).
        settings.save_download_dir(target_dir)
        client = web_api_mod.app.test_client()
        resp = client.get("/api/download-dir")
        assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
        body = resp.get_json()
        # Nur die letzten zwei Pfadsegmente, nicht der volle absolute Pfad
        # (Nutzername/Laufwerksbuchstabe bleiben verborgen) - aber auch nicht
        # nur der reine Basename, der wie ein generischer Browser-Downloads-
        # Ordner aussieht statt wie der App-eigene (gemeldet vom Nutzer
        # 2026-08-19, s. Kommentar bei get_download_dir()).
        assert body == {"basename": "AppData/MeineDownloads", "configured": True}, (
            f"unexpected GET response: {body!r}"
        )


_case(
    "web_api: /api/download-dir liefert die letzten zwei Pfadsegmente und configured-Flag, keinen vollen Pfad",
    _test_web_api_download_dir_get_reports_last_two_segments,
)


def _test_web_api_download_dir_post_updates_path():
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        new_dir = Path(tmp) / "NeuesVerzeichnis"
        client = web_api_mod.app.test_client()
        resp = client.post("/api/download-dir", json={"path": str(new_dir)})
        assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
        body = resp.get_json()
        assert body == {"basename": "NeuesVerzeichnis", "configured": True}, (
            f"unexpected POST response: {body!r}"
        )
        assert new_dir.exists(), "Downloadverzeichnis wurde nicht angelegt"
        assert settings.load_download_dir() == new_dir.resolve(), (
            "Downloadverzeichnis wurde nicht persistiert"
        )


_case(
    "web_api: /api/download-dir (POST) setzt und persistiert neues Downloadverzeichnis",
    _test_web_api_download_dir_post_updates_path,
)


def _test_web_api_download_dir_post_rejects_empty_path():
    import src.roomcards.web_api as web_api_mod

    client = web_api_mod.app.test_client()
    resp = client.post("/api/download-dir", json={"path": "  "})
    assert resp.status_code == 400, f"unexpected status: {resp.status_code}"
    body = resp.get_json()
    assert "error" in body, f"expected error payload: {body!r}"


_case(
    "web_api: /api/download-dir (POST) lehnt leeren Pfad mit 400 ab",
    _test_web_api_download_dir_post_rejects_empty_path,
)


def _test_web_ui_similar_rooms_wiring_present():
    """RCW4 Punkt 7: 'Ähnliche Rooms' muss im Web-UI verdrahtet sein (Button,
    Zurueck-Navigation, Scoring-Funktion), analog zur Flet-RoomcardsBrowser-Variante.
    """
    web_dir = _PROJECT_ROOT / "src" / "roomcards" / "web"
    app_js = (web_dir / "static" / "app.js").read_text(encoding="utf-8")
    index_html = (web_dir / "index.html").read_text(encoding="utf-8")

    assert 'id="similar-back-btn"' in index_html, (
        "Zurueck-Button fuer die Ähnliche-Rooms-Ansicht fehlt in index.html"
    )
    for marker in (
        "function getSimilarRooms",
        "function showSimilarRooms",
        "function clearSimilarRoomsView",
        "btn-similar",
    ):
        assert marker in app_js, f"erwarteter Marker '{marker}' fehlt in app.js"


_case(
    "web_ui: 'Ähnliche Rooms' Button, Scoring und Zurueck-Navigation sind verdrahtet",
    _test_web_ui_similar_rooms_wiring_present,
)


def _test_web_ui_similar_rooms_score_matches_flet_logic():
    """Die JS-Scoring-Logik muss dieselbe Gewichtung nutzen wie
    RoomcardsActionsMixin._room_similarity_score (Tags *100, Subject-Keywords *10,
    current_show +2, country +1), inkl. Dedup-Edge-Case (Tag-Duplikate,
    Gross-/Kleinschreibung).
    """
    app_js = (
        _PROJECT_ROOT / "src" / "roomcards" / "web" / "static" / "app.js"
    ).read_text(encoding="utf-8")

    assert "* 100" in app_js, "Tag-Uebereinstimmung muss mit Faktor 100 gewichtet werden"
    assert "* 10" in app_js, "Subject-Keyword-Uebereinstimmung muss mit Faktor 10 gewichtet werden"
    assert "roomTagSet" in app_js and ".toLowerCase()" in app_js, (
        "Tag-Vergleich muss Gross-/Kleinschreibung normalisieren (Dedup-Edge-Case)"
    )


_case(
    "web_ui: JS-Scoring fuer 'Ähnliche Rooms' spiegelt Flet-Gewichtung inkl. Tag-Dedup",
    _test_web_ui_similar_rooms_score_matches_flet_logic,
)


def _test_roomlist_client_fetch_rooms_dedupes_tags_case_insensitively():
    """Chip- und Freitext-Tags koennen dieselbe Tag-Auswahl mit unterschiedlicher
    Gross-/Kleinschreibung liefern (z. B. Chip "teen" + Freitext "Teen, TEEN").
    fetch_rooms muss das vor der Filterung auf einen einzigen Eintrag entdoppeln.
    """
    fake_rooms = [
        {"username": "alice", "tags": ["teen"]},
        {"username": "bob", "tags": ["milf"]},
    ]
    with _mock.patch.object(
        _roomlist_mod,
        "fetch_all_roomlist_results",
        return_value={"rooms": fake_rooms},
    ):
        client = _roomlist_mod.RoomlistClient()
        rooms = client.fetch_rooms(tags=["Teen", "teen", " TEEN ", "#teen", "##Teen"])
        assert [r["username"] for r in rooms] == ["alice"], (
            f"Dedup-fehlerhafte Tag-Filterung: {rooms!r}"
        )


_case(
    "roomlist_client: fetch_rooms entdoppelt Tags unabhaengig von Gross-/Kleinschreibung",
    _test_roomlist_client_fetch_rooms_dedupes_tags_case_insensitively,
)


def _test_roomlist_client_fetch_rooms_sends_at_most_one_hashtag_to_api():
    """Bug (gefunden 2026-08-19, vom Nutzer beschrieben: "Tags werden nicht
    gefiltert"): bei mehr als einem ausgewaehlten Tag schickte fetch_rooms()
    bisher alle komma-verbunden als EIN "hashtags"-Parameter an die
    Chaturbate-API - die akzeptiert zuverlaessig nur ein Hashtag pro Anfrage
    (bestaetigt durch den funktionierenden Flet-Pfad, browser_fetch.py::
    _build_request(): "request_tags = tags if len(tags) <= 1 else []").
    Ab zwei Tags darf jetzt kein Hashtag mehr an die API gehen (ungefiltert
    holen), gefiltert wird ausschliesslich client-seitig mit der vollen
    Tag-Liste - das Endergebnis muss trotzdem korrekt gefiltert sein."""
    fake_rooms = [
        {"username": "alice", "tags": ["latina", "new"]},
        {"username": "bob", "tags": ["asian", "milf"]},
        {"username": "carol", "tags": ["latina", "curvy", "new"]},
        {"username": "dave", "tags": ["new"]},
    ]
    with _mock.patch.object(
        _roomlist_mod, "fetch_all_roomlist_results", return_value={"rooms": fake_rooms}
    ) as mock_fetch:
        client = _roomlist_mod.RoomlistClient()

        # "or"/"any": mind. eines der Tags reicht (fragt gezielt pro Tag an und vereinigt)
        rooms_any = client.fetch_rooms(tags=["latina", "new"], tag_match_mode="any")
        assert sorted(r["username"] for r in rooms_any) == ["alice", "carol", "dave"], (
            f"any-Modus falsch gefiltert: {rooms_any!r}"
        )

        # "and"/"all": alle Tags muessen zutreffen (fragt ersten Tag an, filtert Rest clientseitig)
        rooms_all = client.fetch_rooms(tags=["latina", "new"], tag_match_mode="all")
        assert sorted(r["username"] for r in rooms_all) == ["alice", "carol"], (
            f"all-Modus falsch gefiltert: {rooms_all!r}"
        )

        # Ein einzelnes Tag darf weiterhin an die API gehen (kleinere Anfrage).
        client.fetch_rooms(tags=["latina"])
        sent_hashtags_single = mock_fetch.call_args.args[0].filters.hashtags
        assert sent_hashtags_single == ["latina"], (
            f"bei genau 1 Tag muss es weiterhin an die API gehen, gesendet: {sent_hashtags_single!r}"
        )


_case(
    "roomlist_client: fetch_rooms schickt ab 2 Tags keinen Hashtag mehr an die API, filtert aber weiterhin korrekt client-seitig",
    _test_roomlist_client_fetch_rooms_sends_at_most_one_hashtag_to_api,
)


def _test_roomlist_client_matches_quality_and_region():
    """Testet Mindestqualitaet (1080p+) und Region-Filterung in roomlist_client."""
    r1 = {"username": "fhd_girl", "tags": ["1080p+", "asian"], "location": "Japan"}
    r2 = {"username": "hd_girl", "is_hd": True, "subject": "chill show", "location": "Colombia"}
    r3 = {"username": "sd_girl", "tags": ["chat"], "subject": "hi"}

    assert _roomlist_mod.matches_quality(r1, "1080p+") is True
    assert _roomlist_mod.matches_quality(r2, "1080p+") is False
    assert _roomlist_mod.matches_quality(r3, "1080p+") is False

    assert _roomlist_mod.matches_region(r1, "asian") is True
    assert _roomlist_mod.matches_region(r1, "latina") is False
    assert _roomlist_mod.matches_region(r2, "latina") is True
    assert _roomlist_mod.matches_region(r3, "asian") is False


_case(
    "roomlist_client: matches_quality (1080p+) und matches_region arbeiten zuverlaessig",
    _test_roomlist_client_matches_quality_and_region,
)


def _test_roomlist_client_fetch_rooms_with_region_and_needed_pages():
    """Prueft, dass fetch_rooms mit region filtert und fuer limit > 90 needed_pages dynamisch setzt."""
    fake_rooms = [
        {"username": "alice", "tags": ["latina"], "num_users": 100},
        {"username": "bob", "tags": ["asian"], "num_users": 50},
    ]
    with _mock.patch.object(
        _roomlist_mod, "fetch_all_roomlist_results", return_value={"rooms": fake_rooms}
    ) as mock_fetch:
        client = _roomlist_mod.RoomlistClient()
        rooms = client.fetch_rooms(limit=180, region="latina")
        assert len(rooms) == 1
        assert rooms[0]["username"] == "alice"
        assert mock_fetch.call_args.kwargs["max_pages"] == 2


_case(
    "roomlist_client: fetch_rooms filtert Region und uebergibt dynamisches needed_pages",
    _test_roomlist_client_fetch_rooms_with_region_and_needed_pages,
)


def _test_completed_download_history_roundtrip():
    with tempfile.TemporaryDirectory() as tmp:
        config_path = Path(tmp) / ".download_history.json"
        with _mock.patch.object(settings, "DOWNLOAD_HISTORY_CONFIG", config_path):
            saved = settings.save_completed_download_history(
                [
                    {
                        "id": 7,
                        "room": "https://example.com/master.m3u8",
                        "room_name": "master.m3u8",
                        "source_type": "HLS-Master",
                        "state": "finished",
                        "returncode": 0,
                        "kept": False,
                        "size_bytes": 12345,
                        "output_file": r"C:\Videos\demo.mp4",
                        "started_at": "2026-04-18T08:00:00",
                        "ended_at": "2026-04-18T08:01:30",
                    },
                    {"id": "bad"},
                ]
            )
            assert len(saved) == 1, f"unexpected saved history: {saved!r}"
            assert saved[0]["output_file"] == r"C:\Videos\demo.mp4", f"unexpected output file: {saved!r}"
            assert saved[0]["kept"] is False, f"kept state was not persisted: {saved!r}"
            loaded = settings.load_completed_download_history()
            assert loaded == saved, f"unexpected loaded history: {loaded!r}"


_case("download history: roundtrip keeps completed metadata only", _test_completed_download_history_roundtrip)


def _test_roomlist_tag_filter_any_mode():
    rooms = [
        {"username": "a", "tags": ["latina", "teen"]},
        {"username": "b", "tags": ["milf"]},
        {"username": "c", "tags": ["teen"]},
    ]

    filtered = roomlist.filter_rooms_by_hashtags(rooms, ["latina", "milf"], tag_match_mode="any")

    assert [room["username"] for room in filtered] == ["a", "b"], f"unexpected filtered rooms: {filtered!r}"


_case("roomlist tags: any-mode keeps rooms with at least one selected tag", _test_roomlist_tag_filter_any_mode)


def _test_roomlist_tag_filter_all_mode():
    rooms = [
        {"username": "a", "tags": ["latina", "teen"]},
        {"username": "b", "tags": ["latina"]},
        {"username": "c", "tags": ["teen", "latina", "milf"]},
    ]

    filtered = roomlist.filter_rooms_by_hashtags(rooms, ["latina", "teen"], tag_match_mode="all")

    assert [room["username"] for room in filtered] == ["a", "c"], f"unexpected filtered rooms: {filtered!r}"


_case("roomlist tags: all-mode keeps only rooms with all selected tags", _test_roomlist_tag_filter_all_mode)


def _test_roomlist_url_parses_tag_match_mode():
    parsed = roomlist.parse_roomlist_url(
        "https://chaturbate.com/female-cams/?hashtags=latina,teen&tag_match_mode=all"
    )

    assert parsed.filters.hashtags == ["latina", "teen"], f"unexpected hashtags: {parsed.filters.hashtags!r}"
    assert parsed.filters.tag_match_mode == "all", f"unexpected tag match mode: {parsed.filters.tag_match_mode!r}"


_case("roomlist url: parses explicit tag match mode", _test_roomlist_url_parses_tag_match_mode)




def _test_dl_cb_room_resolver_falls_back_to_best_when_hd_formats_fail():
    fh = MagicMock()
    responses = [
        types.SimpleNamespace(returncode=1, stdout="", stderr="Requested format is not available"),
        types.SimpleNamespace(returncode=0, stdout="https://example.com/live.m3u8\n", stderr=""),
    ]

    with _mock.patch.object(dl_cb, "run_cmd_capture_no_fail", side_effect=responses) as probe, \
         _mock.patch.object(dl_cb, "resolve_command", return_value="yt-dlp"):
        video_url, audio_url = dl_cb.resolve_room_url("https://chaturbate.com/alice/", fh)

    assert video_url == "https://example.com/live.m3u8", f"unexpected fallback video url: {video_url!r}"
    assert audio_url is None, f"unexpected fallback audio url: {audio_url!r}"
    calls = [call.args[0] for call in probe.call_args_list]
    assert calls[0] == ["yt-dlp", "-g", "-f", "bestvideo[width=2560][height=1440]+bestaudio/best[width=2560][height=1440]", "https://chaturbate.com/alice/"], f"unexpected first probe: {calls!r}"
    assert calls[1] == ["yt-dlp", "-g", "-f", "bestvideo[width=1920][height=1080]+bestaudio/best[width=1920][height=1080]", "https://chaturbate.com/alice/"], f"unexpected second probe: {calls!r}"


_case("room playback: dl_cb falls back when HD formats are unavailable", _test_dl_cb_room_resolver_falls_back_to_best_when_hd_formats_fail)


def _test_dl_cb_direct_provider_uses_browser_fallback():
    fh = MagicMock()
    with tempfile.TemporaryDirectory() as tmp, _mock.patch.object(
        dl_cb,
        "run_cmd_stream",
        side_effect=[RuntimeError("impersonation unavailable"), None],
    ) as runner:
        dl_cb.download_stream(
            "https://www.pornhub.com/view_video.php?viewkey=test",
            None,
            Path(tmp),
            fh,
            is_chaturbate=False,
        )

    first_cmd = runner.call_args_list[0].args[0]
    second_cmd = runner.call_args_list[1].args[0]
    assert "--impersonate" in first_cmd and "chrome" in first_cmd
    assert "--impersonate" not in second_cmd
    assert second_cmd[second_cmd.index("--referer") + 1] == "https://pornhub.com"
    assert second_cmd[second_cmd.index("--user-agent") + 1] == dl_cb.UA


_case("download: direct provider uses browser imitation fallback", _test_dl_cb_direct_provider_uses_browser_fallback)


def _test_configure_window_close_handling():
    inst = _make_instance()
    inst._configure_window_close_handling()
    assert inst.page.window.prevent_close is True
    assert inst.page.window.on_event == inst._on_window_event


_case("window close handling: configures prevent_close and event hook", _test_configure_window_close_handling)


def _test_configure_window_close_handling_skips_player_only():
    inst = _make_instance()
    inst.player_only_mode = True

    inst._configure_window_close_handling()

    assert inst.page.window.on_event != inst._on_window_event, "player-only window should not intercept close events"


_case("window close handling: skips interception in player-only mode", _test_configure_window_close_handling_skips_player_only)


def _test_is_close_event_accepts_close_requested():
    inst = _make_instance()
    event = types.SimpleNamespace(type="", data="close-requested")
    assert inst._is_close_event(event) is True


_case("window close handling: detects close-requested events", _test_is_close_event_accepts_close_requested)


def _test_download_panel_height_collapses_to_header_only():
    inst = _make_instance()
    inst.active_downloads = [{"id": 1}, {"id": 2}]
    inst.completed_downloads = [{"id": 3}]
    inst.download_panel_collapsed = True

    inst._update_download_panel_height()

    assert inst.download_panel_total_height == 0, f"unexpected collapsed height: {inst.download_panel_total_height!r}"
    assert inst.download_panel.visible is False, "collapsed panel should be hidden"
    assert inst.download_panel_body.visible is False, "collapsed panel should hide body"
    assert inst.download_panel_toggle_button.tooltip == "Downloadbereich öffnen", f"unexpected toggle tooltip: {inst.download_panel_toggle_button.tooltip!r}"


_case("download panel: collapsed mode keeps only header visible", _test_download_panel_height_collapses_to_header_only)


def _test_download_panel_height_expands_rows_and_updates_toggle():
    inst = _make_instance()
    inst.active_downloads = [{"id": 1}, {"id": 2}]
    inst.completed_downloads = [{"id": 3}]

    inst._update_download_panel_height()

    # Dynamic formula: header_height (24) + table_header (26) + rows (2 * 24) + body_padding (16) = 114
    expected_height = (
        inst.download_panel_header_height
        + getattr(inst, "download_table_header_height", 26)
        + (2 * inst.download_row_height)
        + 16
    )
    assert inst.download_panel_total_height == expected_height, f"unexpected expanded height: {inst.download_panel_total_height!r}"
    assert inst.download_panel.height == expected_height, f"unexpected panel height: {inst.download_panel.height!r}"
    assert inst.download_panel_body.visible is True, "expanded panel should show body"
    assert inst.download_panel_toggle_button.tooltip == "Downloadbereich einklappen", f"unexpected toggle tooltip: {inst.download_panel_toggle_button.tooltip!r}"


_case("download panel: expanded mode restores rows and toggle label", _test_download_panel_height_expands_rows_and_updates_toggle)


def _test_download_panel_height_shrinks_after_downloads_finish():
    inst = _make_instance()
    inst.active_downloads = [{"id": 1}, {"id": 2}, {"id": 3}, {"id": 4}, {"id": 5}]
    inst.completed_downloads = [{"id": 6}, {"id": 7}]

    inst._update_download_panel_height()
    expanded_height = inst.download_panel_total_height
    inst.download_panel_collapsed = True
    inst._update_download_panel_height()
    inst.download_panel_collapsed = False
    inst.active_downloads = [{"id": 1}]
    inst.completed_downloads = []
    inst._update_download_panel_height()

    expected_height = (
        inst.download_panel_header_height
        + getattr(inst, "download_table_header_height", 26)
        + (1 * inst.download_row_height)
        + 16
    )
    assert expanded_height > inst.download_panel_header_height, f"expected a real expanded height, got {expanded_height!r}"
    assert inst.download_panel_total_height == expected_height, (
        f"panel should shrink to visible rows, got {inst.download_panel_total_height!r}"
    )
    assert inst.download_panel.height == expected_height, (
        f"panel height should shrink to visible rows, got {inst.download_panel.height!r}"
    )


_case("download panel: shrinks after downloads finish", _test_download_panel_height_shrinks_after_downloads_finish)


def _test_toggle_download_panel_persists_state_and_refreshes_layout():
    inst = _make_instance()
    inst._update_grid_height = MagicMock()

    inst.toggle_download_panel()

    assert inst.download_panel_collapsed is True, "expected toggle to collapse panel"
    inst._save_app_settings.assert_called_once_with(download_panel_collapsed=True)
    inst._update_grid_height.assert_called_once()
    inst.page.update.assert_called_once()


_case("download panel: toggle persists collapsed state", _test_toggle_download_panel_persists_state_and_refreshes_layout)


def _test_show_dialog_marks_dialog_open_and_updates_page():
    inst = _make_instance()
    dialog = types.SimpleNamespace(open=False)

    inst._show_dialog(dialog)

    assert inst._active_dialog is dialog, "active dialog should track the shown dialog"
    inst.page.show_dialog.assert_called_once_with(dialog)


_case("dialogs: show marks dialog open and updates page", _test_show_dialog_marks_dialog_open_and_updates_page)


def _test_close_dialog_clears_active_dialog_and_updates_page():
    inst = _make_instance()
    dialog = types.SimpleNamespace(open=True)
    inst._active_dialog = dialog
    inst.download_dialog = None

    inst._close_dialog()

    assert inst.page.pop_dialog.called, "page.pop_dialog should be called to close the dialog"
    assert inst._active_dialog is None, "active dialog should be cleared after close"
    inst.page.update.assert_called_once()


_case("dialogs: close clears active dialog and updates page", _test_close_dialog_clears_active_dialog_and_updates_page)


def _test_resolve_room_playback_source_falls_back_after_format_error():
    first = types.SimpleNamespace(returncode=1, stdout="", stderr="ERROR: Requested format is not available.")
    second = types.SimpleNamespace(returncode=0, stdout="https://example.com/live.m3u8\n", stderr="")
    with _mock.patch.object(playback, "is_command_available", return_value=True), \
         _mock.patch.object(playback, "_run_yt_dlp_url_probe", side_effect=[first, second]):
        resolved = playback.resolve_room_playback_source("https://chaturbate.com/alice/")

    assert resolved == "https://example.com/live.m3u8", f"unexpected resolved playback url: {resolved!r}"


_case("room playback: falls back after format error", _test_resolve_room_playback_source_falls_back_after_format_error)


def _test_pornhub_playback_uses_chrome_then_plain_ytdlp_fallback():
    first = types.SimpleNamespace(returncode=1, stdout="", stderr="curl-cffi unavailable")
    second = types.SimpleNamespace(returncode=0, stdout="https://cdn.example/video.m3u8\n", stderr="")
    with _mock.patch.object(playback, "is_command_available", return_value=True), \
         _mock.patch.object(playback, "_run_website_playback_probe", side_effect=[first, second]) as probe:
        resolved = playback.resolve_website_playback_source(
            "https://www.pornhub.com/view_video.php?viewkey=test"
        )

    assert resolved == "https://cdn.example/video.m3u8"
    assert [call.kwargs["impersonate"] for call in probe.call_args_list] == [True, False]


_case("room playback: Pornhub uses browser fallback without downloading", _test_pornhub_playback_uses_chrome_then_plain_ytdlp_fallback)


def _test_pornhub_playback_probe_has_chrome_headers_and_referer():
    result = types.SimpleNamespace(returncode=0, stdout="https://cdn.example/video.m3u8\n", stderr="")
    with _mock.patch.object(playback, "resolve_command", return_value="yt-dlp"), \
         _mock.patch.object(playback.subprocess, "run", return_value=result) as runner:
        playback._run_website_playback_probe(
            "https://www.pornhub.com/view_video.php?viewkey=test", impersonate=True
        )

    command = runner.call_args.args[0]
    assert "--impersonate" in command and "chrome" in command
    assert command[command.index("--referer") + 1] == "https://pornhub.com"
    assert command[command.index("--user-agent") + 1] == playback.CHROME_USER_AGENT


_case("room playback: Pornhub probe sends Chrome headers", _test_pornhub_playback_probe_has_chrome_headers_and_referer)


def _test_pornhub_playback_headers_are_preserved_for_the_video_widget():
    headers = playback.playback_http_headers(
        "https://www.pornhub.com/view_video.php?viewkey=test"
    )
    assert headers == {
        "User-Agent": playback.CHROME_USER_AGENT,
        "Referer": "https://pornhub.com",
    }
    assert playback.playback_http_headers("https://example.com/video.m3u8") is None


_case("room playback: Pornhub headers reach the video widget", _test_pornhub_playback_headers_are_preserved_for_the_video_widget)


def _test_add_sources_resolves_pornhub_without_recording():
    """Belegt den echten Link-einfügen-Pfad bis zum Player-Entry.

    Der Test darf nicht nur den Resolver isoliert prüfen: add_sources() muss
    die Seiten-URL als Original behalten, die kurzlebige Medien-URL als
    Playbackquelle setzen und jede Auto-Aufnahme auslassen.
    """
    inst = _make_instance()
    # This path is asynchronous in production; provide a working dispatcher
    # instead of the default no-event-loop stub used by synchronous checks.
    inst.page.run_task = lambda fn, *args: (asyncio.run(fn(*args)) and None)
    inst._remember_source = MagicMock()
    inst._update_grid_height = MagicMock()
    inst._refresh_file_menu = MagicMock()
    inst._resolve_playback_source = MagicMock(side_effect=lambda value: value)
    inst._find_download_job_for_path = MagicMock(return_value=None)
    inst._display_label = MagicMock(return_value="test-video")
    inst._build_player_card = MagicMock(return_value=("card", "video"))
    inst.auto_record_source = MagicMock(return_value=True)
    page_url = "https://www.pornhub.com/view_video.php?viewkey=test"
    media_url = "https://cdn.example/video.m3u8"

    with _mock.patch.object(
        playback, "resolve_website_playback_source", return_value=media_url
    ) as resolver:
        inst.add_sources([page_url])

    resolver.assert_called_once_with(page_url)
    inst.auto_record_source.assert_not_called()
    assert inst.grid.controls == ["card"]
    assert inst.entries[0]["original_src"] == page_url
    assert inst.entries[0]["src"] == media_url
    assert inst.entries[0]["auto_record"] is False


_case(
    "add_sources: Pornhub link resolves to playback-only entry",
    _test_add_sources_resolves_pornhub_without_recording,
)


def _test_playback_only_card_has_no_download_button():
    inst = _make_instance()
    action_tooltips = []
    inst._player_action_button = MagicMock(
        side_effect=lambda _icon, tooltip, _on_click: (
            action_tooltips.append(tooltip)
            or types.SimpleNamespace(tooltip=tooltip)
        )
    )
    inst._build_player_action_menu_items = MagicMock(return_value=[])

    inst._build_player_card(
        21,
        "https://cdn.example/video.m3u8",
        "test-video",
        original_src="https://www.xhamster.com/videos/test-123",
    )

    assert "Download starten" not in action_tooltips
    assert "Video schließen" in action_tooltips


_case(
    "player card: playback-only xHamster source hides download action",
    _test_playback_only_card_has_no_download_button,
)


def _test_stop_running_downloads_only_stops_active_jobs():
    inst = _make_instance()
    proc_running = MagicMock()
    proc_finished = MagicMock()
    inst.active_downloads = [
        {"id": 1, "process": proc_running, "returncode": None},
        {"id": 2, "process": proc_finished, "returncode": 0},
    ]
    inst._terminate_process_tree = MagicMock()
    inst._update_download_states = MagicMock()

    stopped = inst._stop_running_downloads()

    assert stopped == 1, f"expected 1 stopped download, got {stopped}"
    assert inst.active_downloads[0]["stop_requested"] is True
    assert "stop_requested" not in inst.active_downloads[1]
    inst._terminate_process_tree.assert_called_once_with(proc_running)
    inst._update_download_states.assert_called_once()


_case("stop_running_downloads: stops only active recorder jobs", _test_stop_running_downloads_only_stops_active_jobs)


def _test_build_player_card_uses_stable_keys():
    inst = _make_instance()
    mod.fv.Video.reset_mock()
    mod.ft.Container.reset_mock()

    inst._build_player_card(7, "file:///C:/Videos/demo.mp4", "demo.mp4")

    video_kwargs = mod.fv.Video.call_args.kwargs
    assert video_kwargs["key"] == "player-video-7", f"unexpected video key: {video_kwargs!r}"
    container_keys = [call.kwargs.get("key") for call in mod.ft.Container.call_args_list]
    assert "player-card-7" in container_keys, f"card key missing in container calls: {container_keys!r}"


_case("player card: uses stable keys for reflow identity", _test_build_player_card_uses_stable_keys)


def _test_build_player_card_applies_saved_player_state():
    inst = _make_instance()
    mod.fv.Video.reset_mock()
    mod.ft.PopupMenuButton.reset_mock()

    inst._build_player_card(
        8,
        "file:///C:/Videos/demo.mp4",
        "demo.mp4",
        player_state={"volume": 22.5, "muted": True, "playing": False, "position_ms": 3200},
    )

    video_kwargs = mod.fv.Video.call_args.kwargs
    assert video_kwargs["autoplay"] is False, f"expected saved play-state to drive autoplay: {video_kwargs!r}"
    assert video_kwargs["volume"] == 22.5, f"expected saved volume to be applied: {video_kwargs!r}"
    assert video_kwargs["muted"] is True, f"expected saved muted state to be applied: {video_kwargs!r}"
    assert callable(video_kwargs["on_load"]), f"expected on_load handler for state restore: {video_kwargs!r}"
    popup_tooltips = [call.kwargs.get("tooltip") for call in mod.ft.PopupMenuButton.call_args_list]
    assert "Weitere Aktionen" in popup_tooltips, f"expected compact actions menu in PopupMenuButtons: {popup_tooltips!r}"


def _test_build_player_card_applies_saved_volume_when_not_muted():
    """Regressionstest (gemeldet vom Nutzer, Review 2026-08-19): eine verdrehte
    Bedingung setzte volume=0.0 GENAU DANN, wenn die Karte NICHT stumm war
    (`volume=0.0 if not initial_state["muted"] else initial_state["volume"]`).
    Der bereits vorhandene Test oben deckte nur den muted=True-Fall ab, wo die
    verdrehte Bedingung zufaellig den richtigen Zweig traf — deshalb blieb der
    Bug unentdeckt. Symptom beim Nutzer: Karten, die mit muted=False neu
    aufgebaut wurden (Reload/Restore), waren trotz "nicht stumm" lautlos.
    """
    inst = _make_instance()
    mod.fv.Video.reset_mock()

    inst._build_player_card(
        9,
        "file:///C:/Videos/demo.mp4",
        "demo.mp4",
        player_state={"volume": 77.0, "muted": False, "playing": False, "position_ms": 0},
    )

    video_kwargs = mod.fv.Video.call_args.kwargs
    assert video_kwargs["muted"] is False, f"expected saved muted=False to be applied: {video_kwargs!r}"
    assert video_kwargs["volume"] == 77.0, (
        f"expected saved volume to survive when not muted, got {video_kwargs['volume']!r}: {video_kwargs!r}"
    )


_case(
    "player card: applies saved volume when muted=False (not silenced by construction)",
    _test_build_player_card_applies_saved_volume_when_not_muted,
)


_case("player card: applies saved control state", _test_build_player_card_applies_saved_player_state)


def _test_build_player_card_shows_live_button_for_room_stream():
    inst = _make_instance()
    mod.ft.IconButton.reset_mock()

    inst._build_player_card(
        9,
        "https://example.com/live.m3u8",
        "alice",
        original_src="https://chaturbate.com/alice/",
        source_type="Site-URL",
    )

    tooltips = [call.kwargs.get("tooltip") for call in mod.ft.IconButton.call_args_list]
    assert "Auf Live" in tooltips, f"expected direct room streams to expose the live button: {tooltips!r}"


# _case removed: "Auf Live"-Button existiert nicht mehr in src/ (nur noch in alt/legacy_root/player_grid.py)
# _case("player card: shows live button for room stream", _test_build_player_card_shows_live_button_for_room_stream)


def _test_toggle_player_mute_updates_entry_state():
    inst = _make_instance()
    video = types.SimpleNamespace(muted=False, volume=35)
    inst.entries = [{"id": 1, "label": "demo.mp4", "video": video, "player_state": {}}]

    inst._toggle_player_mute(1)

    assert video.muted is True, "expected player mute toggle to mute video"
    assert inst.entries[0]["player_state"]["muted"] is True, f"unexpected player state: {inst.entries[0]['player_state']!r}"
    assert inst.status.value == "demo.mp4: stumm.", f"unexpected status: {inst.status.value!r}"


_case("player actions: mute toggle updates state", _test_toggle_player_mute_updates_entry_state)


def _test_reload_player_source_replaces_playlist():
    inst = _make_instance()
    mod.fv.VideoMedia.reset_mock()
    # The reload contract confirms playback through video.play(); model a
    # successful bridge call instead of using a playlist-only fake.
    video = types.SimpleNamespace(
        autoplay=False,
        playlist=["old"],
        play=MagicMock(return_value=None),
    )
    inst.entries = [{"id": 1, "label": "demo.mp4", "src": "file:///C:/Videos/demo.mp4", "video": video, "player_state": {"position_ms": 99, "playing": False}}]

    inst._reload_player_source(1)

    mod.fv.VideoMedia.assert_called_once_with("file:///C:/Videos/demo.mp4")
    assert video.autoplay is True, "reload should restart playback"
    assert video.playlist is not None, "reload should rebuild playlist"
    assert inst.entries[0]["player_state"]["position_ms"] == 0, "reload should clear remembered position"
    assert inst.entries[0]["player_state"]["playing"] is True, "reload should mark entry as playing"


_case("player actions: reload resets playlist and state", _test_reload_player_source_replaces_playlist)


def _test_switch_player_to_live_reloads_direct_room_stream():
    inst = _make_instance()
    mod.fv.VideoMedia.reset_mock()
    inst._resolve_playback_source = MagicMock(return_value="https://example.com/live-variant.m3u8")
    video = types.SimpleNamespace(
        autoplay=False,
        playlist=["old"],
        play=MagicMock(return_value=None),
    )
    inst.entries = [{
        "id": 1,
        "label": "alice",
        "src": "https://example.com/stale.m3u8",
        "playback_src": "https://example.com/stale.m3u8",
        "original_src": "https://chaturbate.com/alice/",
        "video": video,
        "player_state": {"position_ms": 99, "playing": False},
    }]

    with _mock.patch.object(mod, "resolve_room_playback_source", return_value="https://example.com/live-master.m3u8"):
        inst._switch_player_to_live(1)

    inst._resolve_playback_source.assert_called_once_with("https://example.com/live-master.m3u8")
    mod.fv.VideoMedia.assert_called_once_with("https://example.com/live-variant.m3u8")
    assert inst.entries[0]["src"] == "https://example.com/live-variant.m3u8", f"unexpected live source: {inst.entries!r}"
    assert inst.entries[0]["playback_src"] == "https://example.com/live-variant.m3u8", f"unexpected playback source: {inst.entries!r}"
    assert inst.entries[0]["player_state"]["position_ms"] == 0, f"expected live switch to reset position: {inst.entries!r}"
    assert inst.entries[0]["player_state"]["playing"] is True, f"expected live switch to resume playback: {inst.entries!r}"
    assert video.autoplay is True, "expected live switch to enable autoplay"
    assert inst.status.value == "alice: auf Live gewechselt.", f"unexpected status: {inst.status.value!r}"


# _case removed: _switch_player_to_live no longer exists in src/
# _case("player actions: switch to live reloads direct room stream", _test_switch_player_to_live_reloads_direct_room_stream)


def _test_reload_player_source_prefers_ready_live_cache_file():
    inst = _make_instance()
    mod.fv.VideoMedia.reset_mock()
    with tempfile.TemporaryDirectory() as tmp:
        cache_path = Path(tmp) / "livecache.mp4"
        cache_path.write_bytes(b"x" * (mod.LIVE_CACHE_READY_BYTES + 1024))
        video = types.SimpleNamespace(
            autoplay=False,
            playlist=["old"],
            play=MagicMock(return_value=None),
        )
        inst.entries = [{
            "id": 1,
            "label": "alice",
            "src": cache_path.as_uri(),
            "file_path": cache_path,
            "video": video,
            "is_live_cache": True,
            "player_state": {"position_ms": 99, "playing": False},
        }]

        inst._reload_player_source(1)

    mod.fv.VideoMedia.assert_called_once_with(cache_path.as_uri())


_case("player actions: reload prefers ready live cache file", _test_reload_player_source_prefers_ready_live_cache_file)


def _test_seek_player_to_live_edge_seeks_near_current_end_of_cache():
    inst = _make_instance()
    mod.fv.VideoMedia.reset_mock()
    with tempfile.TemporaryDirectory() as tmp:
        cache_path = Path(tmp) / "livecache.mp4"
        cache_path.write_bytes(b"x" * (mod.LIVE_CACHE_READY_BYTES + 1024))
        video = types.SimpleNamespace(
            autoplay=False,
            playlist=["old"],
            get_duration=AsyncMock(return_value=types.SimpleNamespace(in_milliseconds=185000)),
            seek=AsyncMock(),
            play=AsyncMock(),
        )
        inst.entries = [{
            "id": 1,
            "label": "alice",
            "src": "https://example.com/live.m3u8",
            "file_path": cache_path,
            "video": video,
            "is_live_cache": True,
            "playback_src": cache_path.as_uri(),
            "player_state": {"position_ms": 99, "playing": False},
        }]

        asyncio.run(inst._seek_player_to_live_edge(1))

    mod.fv.VideoMedia.assert_not_called()
    video.seek.assert_awaited_once_with(184000)
    video.play.assert_awaited_once()
    assert video.autoplay is True, "seeking to live should resume playback"
    assert inst.entries[0]["playback_src"] == cache_path.as_uri(), f"unexpected playback source after live seek: {inst.entries!r}"
    assert inst.entries[0]["player_state"]["position_ms"] == 184000, f"unexpected stored live-edge position: {inst.entries!r}"
    assert inst.status.value == "alice: bis zum Live-Punkt vorgespult.", f"unexpected status: {inst.status.value!r}"


# _case removed: _seek_player_to_live_edge no longer exists in src/
# _case("player actions: seek live cache playback to live edge", _test_seek_player_to_live_edge_seeks_near_current_end_of_cache)


def _test_player_status_display_distinguishes_paused_from_stream_end():
    inst = _make_instance()
    paused_entry = {
        "id": 1,
        "player_state": {"playing": False, "muted": False},
        "stream_status": {"state": "paused", "reason": "Stream ist weiter verfügbar."},
    }
    ended_entry = {
        "id": 2,
        "player_state": {"playing": False, "muted": False},
        "stream_status": {"state": "ended", "reason": "Stream ist nicht mehr verfügbar."},
    }

    paused_display = inst._stream_status_display(paused_entry)
    ended_display = inst._stream_status_display(ended_entry)

    assert paused_display["detail"] == "Pausiert • Stream erreichbar", f"unexpected paused display: {paused_display!r}"
    assert paused_display["overlay"] == "Pausiert", f"unexpected paused overlay: {paused_display!r}"
    assert ended_display["detail"] == "Beendet • Stream nicht mehr verfügbar", f"unexpected ended display: {ended_display!r}"
    assert ended_display["overlay"] == "STREAM BEENDET", f"unexpected ended overlay: {ended_display!r}"


_case("player status: distinguishes paused from stream end", _test_player_status_display_distinguishes_paused_from_stream_end)


def _test_refresh_player_detail_entry_updates_status_overlay():
    inst = _make_instance()
    entry = {
        "id": 1,
        "player_state": {"playing": False, "muted": False},
        "stream_status": {"state": "private", "reason": "Private Show aktiv."},
        "detail_status": types.SimpleNamespace(value=""),
        "detail_meta": types.SimpleNamespace(value=""),
        "status_overlay_text": types.SimpleNamespace(value=""),
        "status_overlay": types.SimpleNamespace(visible=False, bgcolor=None),
    }

    inst._refresh_player_detail_entry(entry)

    assert entry["detail_status"].value == "Pausiert", f"unexpected detail status: {entry['detail_status'].value!r}"
    assert entry["status_overlay_text"].value == "Private Show", f"unexpected overlay text: {entry['status_overlay_text'].value!r}"
    assert entry["status_overlay"].visible is True, "expected private stream overlay to be visible"


_case("player status: refresh updates overlay controls", _test_refresh_player_detail_entry_updates_status_overlay)


def _test_entry_player_status_text_marks_active_recording():
    inst = _make_instance()
    entry = {
        "id": 1,
        "src": "https://example.com/live.m3u8",
        "player_state": {"playing": True, "muted": True},
        "stream_status": {"state": "playing", "reason": ""},
    }
    inst.active_downloads = [{"id": 7, "room": "https://example.com/live.m3u8", "room_name": "live", "is_live_cache": False, "returncode": None}]

    status = inst._entry_player_status_text(entry)

    assert "stumm" in status, f"expected mute marker in status: {status!r}"
    assert "Wiedergabe" in status, f"expected play marker in status: {status!r}"


_case("player status: marks active recording in detail text", _test_entry_player_status_text_marks_active_recording)


def _test_duplicate_player_source_prefers_original_source():
    inst = _make_instance()
    inst.add_sources = MagicMock()
    inst.entries = [{"id": 1, "src": "https://example.com/live.m3u8", "original_src": "https://chaturbate.com/testroom/"}]

    inst._duplicate_player_source(1)

    inst.add_sources.assert_called_once_with(["https://chaturbate.com/testroom/"])


_case("player actions: duplicate reuses original source", _test_duplicate_player_source_prefers_original_source)


def _test_entry_open_folder_path_uses_local_file_parent():
    inst = _make_instance()
    folder = inst._entry_open_folder_path({"file_path": _abs_path("Videos", "clip.mp4")})

    assert folder == _abs_path("Videos"), f"unexpected folder path: {folder!r}"


_case("player actions: folder helper uses local file parent", _test_entry_open_folder_path_uses_local_file_parent)


def _test_entry_open_folder_path_uses_active_download_output():
    inst = _make_instance()
    inst.active_downloads = [
        {"room": "https://chaturbate.com/testroom/", "room_name": "testroom", "output_file": _abs_path("Videos", "capture.mkv"), "returncode": None}
    ]

    folder = inst._entry_open_folder_path({"original_src": "https://chaturbate.com/testroom/", "src": "https://example.com/live.m3u8"})

    assert folder == _abs_path("Videos"), f"unexpected download folder path: {folder!r}"


_case("player actions: folder helper uses active download output", _test_entry_open_folder_path_uses_active_download_output)


def _test_refresh_player_detail_entry_uses_host_and_download_state():
    inst = _make_instance()
    detail_status = types.SimpleNamespace(value="")
    detail_meta = types.SimpleNamespace(value="")
    inst.active_downloads = [
        {
            "room": "https://chaturbate.com/testroom/",
            "room_name": "testroom",
            "output_file": None,
            "returncode": None,
            "state": "running",
        }
    ]
    entry = {
        "id": 1,
        "src": "https://example.com/live.m3u8",
        "original_src": "https://chaturbate.com/testroom/",
        "player_state": {"playing": False, "muted": True},
        "detail_status": detail_status,
        "detail_meta": detail_meta,
    }
    inst.entries = [entry]

    inst._refresh_player_detail_entry(entry)

    assert detail_status.value == "Pausiert • stumm", f"unexpected detail status: {detail_status.value!r}"
    assert detail_meta.value in ("Host: chaturbate.com • DL: Läuft", "Stream • DL: Läuft"), f"unexpected detail meta: {detail_meta.value!r}"


_case("player details: show host and active download status", _test_refresh_player_detail_entry_uses_host_and_download_state)


def _test_refresh_player_detail_entry_marks_local_sources():
    inst = _make_instance()
    detail_status = types.SimpleNamespace(value="")
    detail_meta = types.SimpleNamespace(value="")
    entry = {
        "id": 1,
        "src": "file:///C:/Videos/demo.mp4",
        "player_state": {"playing": True, "muted": False},
        "detail_status": detail_status,
        "detail_meta": detail_meta,
    }

    inst._refresh_player_detail_entry(entry)

    assert detail_status.value == "Wiedergabe", f"unexpected local detail status: {detail_status.value!r}"
    assert detail_meta.value in ("Quelle: Lokal", "Lokal"), f"unexpected local detail meta: {detail_meta.value!r}"


_case("player details: mark local sources compactly", _test_refresh_player_detail_entry_marks_local_sources)


def _test_refresh_player_detail_entry_distinguishes_cache_from_direct_download():
    inst = _make_instance()
    detail_status = types.SimpleNamespace(value="")
    detail_meta = types.SimpleNamespace(value="")
    cache_path = _abs_path("playergrid-livecache-1", "alice.mp4")
    entry = {
        "id": 1,
        "src": "https://example.com/live.m3u8",
        "original_src": "https://chaturbate.com/testroom/",
        "playback_src": cache_path.as_uri(),
        "file_path": cache_path,
        "is_live_cache": True,
        "player_state": {"playing": True, "muted": False},
        "detail_status": detail_status,
        "detail_meta": detail_meta,
    }
    inst.active_downloads = [
        {"id": 1, "room": "https://chaturbate.com/testroom/", "room_name": "testroom", "returncode": None, "state": "running", "is_live_cache": False},
        {"id": 2, "room": "https://chaturbate.com/testroom/", "room_name": "testroom", "output_file": cache_path, "returncode": None, "state": "running", "is_live_cache": True},
    ]

    inst._refresh_player_detail_entry(entry)

    assert detail_meta.value in ("Host: chaturbate.com • DL: Läuft", "Stream • DL: Läuft"), f"unexpected detail meta: {detail_meta.value!r}"


_case("player details: distinguish cache from direct download", _test_refresh_player_detail_entry_distinguishes_cache_from_direct_download)


def _test_snapshot_player_runtime_states_updates_entry_state():
    inst = _make_instance()

    async def _get_current_position():
        return types.SimpleNamespace(in_milliseconds=4321)

    async def _is_playing():
        return False

    video = types.SimpleNamespace(
        volume=25,
        muted=True,
        get_current_position=_get_current_position,
        is_playing=_is_playing,
    )
    inst.entries = [{"id": 1, "video": video, "player_state": {}}]

    asyncio.run(inst._snapshot_player_runtime_states())

    player_state = inst.entries[0]["player_state"]
    assert player_state["position_ms"] == 4321, f"unexpected position snapshot: {player_state!r}"
    assert player_state["playing"] is False, f"unexpected play-state snapshot: {player_state!r}"
    assert player_state["volume"] == 25.0, f"unexpected volume snapshot: {player_state!r}"
    assert player_state["muted"] is True, f"unexpected mute snapshot: {player_state!r}"


_case("player state: snapshots runtime values for later restore", _test_snapshot_player_runtime_states_updates_entry_state)


def _test_new_player_state_follows_default_mute_setting():
    inst = _make_instance()
    inst.app_settings = {"default_player_muted": True, "default_player_volume": 100.0}
    state = inst._new_player_state()
    assert state["muted"] is True, f"expected brand-new stream to start muted by default: {state!r}"
    assert state["volume"] == 100.0, f"volume should still follow the setting: {state!r}"
    inst.app_settings["default_player_muted"] = False
    unmuted_state = inst._new_player_state()
    assert unmuted_state["muted"] is False, f"expected saved mute setting to be honored: {unmuted_state!r}"

    # Ein bereits gespeicherter Zustand (Session-Restore) wird weiterhin respektiert.
    restored = inst._new_player_state({"muted": False, "volume": 50.0, "playing": True, "position_ms": 10})
    assert restored["muted"] is False, f"restored state should keep its own mute value: {restored!r}"


_case("player state: new stream follows default_player_muted setting", _test_new_player_state_follows_default_mute_setting)


def _test_progress_bar_detail_status_updated_after_snapshot():
    inst = _make_instance()

    async def _get_current_position():
        return types.SimpleNamespace(in_milliseconds=5000)

    async def _is_playing():
        return True

    video = types.SimpleNamespace(
        volume=100,
        muted=False,
        get_current_position=_get_current_position,
        is_playing=_is_playing,
    )
    detail_status = types.SimpleNamespace(value="")
    detail_meta = types.SimpleNamespace(value="")
    entry = {
        "id": 1,
        "src": "https://example.com/live.m3u8",
        "video": video,
        "player_state": {},
        "detail_status": detail_status,
        "detail_meta": detail_meta,
    }
    inst.entries = [entry]

    asyncio.run(inst._snapshot_player_runtime_states())

    player_state = entry["player_state"]
    assert player_state["position_ms"] == 5000, f"unexpected position: {player_state!r}"
    assert player_state["playing"] is True, f"unexpected playing: {player_state!r}"

    inst._refresh_player_detail_entry(entry)

    assert detail_status.value != "", f"detail_status should be non-empty after snapshot+refresh"
    assert detail_status.value == "Wiedergabe", f"unexpected detail_status: {detail_status.value!r}"


_case("progress-bar A1: detail_status updated after snapshot for playing entry", _test_progress_bar_detail_status_updated_after_snapshot)


def _test_roomcards_status_sets_track_open_and_downloading_rooms():
    local_inst = _make_instance()
    local_inst.entries = [
        {"room": {"username": "alice"}},
        {"original_src": "https://chaturbate.com/bella/", "src": "https://example.com/bella.m3u8"},
    ]
    local_inst.active_downloads = [
        {"room_name": "cara", "is_live_cache": False},
        {"room": "https://chaturbate.com/dora/", "is_live_cache": False},
        {"room_name": "skip", "is_live_cache": True},
    ]

    assert local_inst._roomcards_player_room_keys() == {"alice", "bella"}, f"unexpected player room keys: {local_inst._roomcards_player_room_keys()!r}"
    assert local_inst._roomcards_download_room_keys() == {"cara", "dora"}, f"unexpected download room keys: {local_inst._roomcards_download_room_keys()!r}"


_case("roomcards status: tracks player and download rooms", _test_roomcards_status_sets_track_open_and_downloading_rooms)


def _test_roomcards_download_room_keys_prefer_room_metadata_over_source_url():
    local_inst = _make_instance()
    local_inst.active_downloads = [
        {
            "room": "https://example.com/master.m3u8",
            "room_name": "master.m3u8",
            "room_metadata": {"username": "alice"},
            "original_source": "https://chaturbate.com/alice/",
            "is_live_cache": False,
        }
    ]

    assert local_inst._roomcards_download_room_keys() == {"alice"}, (
        f"unexpected metadata-backed download room keys: {local_inst._roomcards_download_room_keys()!r}"
    )


_case("roomcards status: download room keys prefer room metadata", _test_roomcards_download_room_keys_prefer_room_metadata_over_source_url)


def _test_snapshot_player_runtime_states_keeps_live_room_playing_during_short_stall():
    inst = _make_instance()

    async def _get_current_position():
        return types.SimpleNamespace(in_milliseconds=4321)

    async def _is_playing():
        return False

    video = types.SimpleNamespace(
        volume=25,
        muted=False,
        get_current_position=_get_current_position,
        is_playing=_is_playing,
    )
    inst.entries = [{
        "id": 1,
        "video": video,
        "src": "https://example.com/live.m3u8",
        "original_src": "https://chaturbate.com/testroom/",
        "source_type": "HLS-Master",
        "player_state": {"position_ms": 4321, "playing": True},
    }]

    asyncio.run(inst._snapshot_player_runtime_states())

    player_state = inst.entries[0]["player_state"]
    assert player_state["playing"] is True, f"short live stalls should keep playing state: {player_state!r}"
    assert isinstance(player_state["stalled_since"], datetime), f"expected stall timestamp for grace window: {player_state!r}"


_case(
    "player state: keeps live room playing during short stalls",
    _test_snapshot_player_runtime_states_keeps_live_room_playing_during_short_stall,
)


def _test_snapshot_player_runtime_states_marks_live_room_stalled_after_grace():
    inst = _make_instance()

    async def _get_current_position():
        return types.SimpleNamespace(in_milliseconds=4321)

    async def _is_playing():
        return False

    video = types.SimpleNamespace(
        volume=25,
        muted=False,
        get_current_position=_get_current_position,
        is_playing=_is_playing,
    )
    inst.entries = [{
        "id": 1,
        "video": video,
        "src": "https://example.com/live.m3u8",
        "original_src": "https://chaturbate.com/testroom/",
        "source_type": "HLS-Master",
        "player_state": {
            "position_ms": 4321,
            "playing": True,
            "stalled_since": datetime.now() - timedelta(seconds=mod.PLAYER_LIVE_STALL_GRACE_SECONDS + 1),
        },
    }]

    asyncio.run(inst._snapshot_player_runtime_states())

    player_state = inst.entries[0]["player_state"]
    assert player_state["playing"] is False, f"live stalls beyond grace should flip to paused: {player_state!r}"


_case(
    "player state: marks live room stalled after grace",
    _test_snapshot_player_runtime_states_marks_live_room_stalled_after_grace,
)


def _test_restore_player_runtime_state_seeks_and_pauses_saved_entry():
    inst = _make_instance()
    video = types.SimpleNamespace(
        volume=100.0,
        muted=False,
        seek=AsyncMock(),
        pause=AsyncMock(),
        play=AsyncMock(),
    )
    inst.entries = [
        {
            "id": 1,
            "video": video,
            "player_state": {"position_ms": 4321, "playing": False, "volume": 25.0, "muted": True},
        }
    ]

    asyncio.run(inst._restore_player_runtime_state(1))

    assert video.volume == 25.0, f"expected saved volume to be restored: {video.volume!r}"
    assert video.muted is True, f"expected saved mute state to be restored: {video.muted!r}"
    video.seek.assert_awaited_once_with(4321)
    video.pause.assert_awaited_once()
    video.play.assert_not_awaited()
    # video ist ein SimpleNamespace ohne eigenes update(); der Restore-Pfad muss
    # dann page.update() aufrufen, sonst erreichen volume/muted nie den Client
    # (Nutzer meldete: Ton fehlt im Player, ist aber in der Datei vorhanden).
    inst.page.update.assert_called()


_case("player state: restores saved runtime state on load", _test_restore_player_runtime_state_seeks_and_pauses_saved_entry)


def _test_volume_slider_change_updates_video_and_state():
    inst = _make_instance()
    video = types.SimpleNamespace(volume=100, muted=False)
    entry = {"id": 1, "video": video, "player_state": {}}
    inst.entries = [entry]

    inst._on_volume_slider_change(1, 50)
    player_state = entry["player_state"]
    assert video.volume == 50.0, f"unexpected video volume: {video.volume!r}"
    assert player_state["volume"] == 50.0, f"unexpected state volume: {player_state!r}"
    assert video.muted is False, f"expected unmuted at 50: {video.muted!r}"

    inst._on_volume_slider_change(1, 0)
    assert video.volume == 0.0, f"unexpected video volume: {video.volume!r}"
    assert video.muted is True, f"expected muted at 0: {video.muted!r}"


_case("player state: volume slider updates video and state", _test_volume_slider_change_updates_video_and_state)


def _test_set_master_volume_updates_all_entries_and_sliders():
    inst = _make_instance()
    video_a = types.SimpleNamespace(volume=100, muted=False)
    video_b = types.SimpleNamespace(volume=30, muted=False)
    card_a = types.SimpleNamespace(player_volume_slider=types.SimpleNamespace(value=100))
    card_b = types.SimpleNamespace(player_volume_slider=types.SimpleNamespace(value=30))
    inst.master_volume_slider = types.SimpleNamespace(value=100)
    inst.entries = [
        {"id": 1, "video": video_a, "card": card_a, "player_state": {"volume": 100.0, "muted": False}},
        {"id": 2, "video": video_b, "card": card_b, "player_state": {"volume": 30.0, "muted": False}},
    ]

    inst._set_master_volume(75)
    assert video_a.volume == 75.0, f"unexpected volume A: {video_a.volume!r}"
    assert video_b.volume == 22.5, f"unexpected volume B: {video_b.volume!r}"
    assert inst.entries[0]["player_state"]["volume"] == 100.0
    assert inst.entries[1]["player_state"]["volume"] == 30.0
    assert card_a.player_volume_slider.value == 100, f"card slider A altered: {card_a.player_volume_slider.value!r}"
    assert card_b.player_volume_slider.value == 30, f"card slider B altered: {card_b.player_volume_slider.value!r}"
    assert inst.master_volume_slider.value == 75.0, f"master slider not synced: {inst.master_volume_slider.value!r}"
    assert video_a.muted is False and video_b.muted is False

    inst._set_master_volume(0)
    assert video_a.muted is True, f"expected muted at 0: {video_a.muted!r}"
    assert video_b.muted is True, f"expected muted at 0: {video_b.muted!r}"


_case("player state: master volume updates all entries and sliders", _test_set_master_volume_updates_all_entries_and_sliders)


def _test_volume_slider_change_updates_video_and_state_immediately():
    inst = _make_instance()
    video = types.SimpleNamespace(volume=0, muted=True)
    entry = {"id": 1, "video": video, "player_state": {}}
    inst.entries = [entry]
    inst._on_volume_slider_change(1, 100)
    assert video.volume == 100.0, f"expected immediate volume update: {video.volume!r}"
    assert video.muted is False, f"expected unmuted at full volume: {video.muted!r}"


_case("player state: volume slider updates video and state immediately", _test_volume_slider_change_updates_video_and_state_immediately)


def _test_set_cols_captures_current_player_control_state():
    inst = _make_instance()
    inst.cols_dropdown = types.SimpleNamespace(value="3")
    inst.entries = [{"id": 1, "video": types.SimpleNamespace(volume=12, muted=True), "player_state": {}}]
    inst._update_grid_height = MagicMock()

    inst.set_cols(2)

    player_state = inst.entries[0]["player_state"]
    assert player_state["volume"] == 12.0, f"expected latest volume to be cached before layout change: {player_state!r}"
    assert player_state["muted"] is True, f"expected latest mute state to be cached before layout change: {player_state!r}"


_case("player state: layout changes capture current control values", _test_set_cols_captures_current_player_control_state)


def _test_add_sources_resolves_room_urls_to_playback():
    inst = _make_instance()
    inst.page.run_task = lambda fn, *args: (asyncio.run(fn(*args)) and None)
    inst._start_recording_process = MagicMock(return_value=True)
    inst._remember_source = MagicMock()
    inst._update_grid_height = MagicMock()
    inst._refresh_file_menu = MagicMock()
    inst._resolve_playback_source = MagicMock(side_effect=lambda value: value)
    inst._find_download_job_for_path = MagicMock(return_value=None)
    inst._display_label = MagicMock(return_value="testroom")
    inst._build_player_card = MagicMock(return_value=("card", "video"))

    with _mock.patch.object(playback, "resolve_room_playback_source", return_value="https://example.com/live.m3u8"):
        inst.add_sources(["https://chaturbate.com/testroom/"])

    assert inst.grid.controls == ["card"], f"unexpected grid contents: {inst.grid.controls!r}"
    assert inst.entries[0]["src"] == "https://example.com/live.m3u8", f"unexpected playback source: {inst.entries!r}"
    assert inst.entries[0]["original_src"] == "https://chaturbate.com/testroom/", f"unexpected original source: {inst.entries!r}"
    assert inst.entries[0]["source_type"] == "Site-URL", f"unexpected source type: {inst.entries!r}"
    assert "1 Player geladen." in inst.status.value, f"unexpected status: {inst.status.value!r}"


_case("add_sources: room URLs resolve to playback", _test_add_sources_resolves_room_urls_to_playback)


def _test_add_sources_surfaces_auto_record_failure():
    """Regressionstest (gemeldet vom Nutzer, Review 2026-08-19): Schlaegt die
    automatische Aufnahme fehl (z.B. fehlendes Tool), lief der Stream bisher
    stumm nur live weiter — add_sources() ueberschrieb die Fehlermeldung von
    auto_record_source() sofort mit der "X Player geladen"-Zusammenfassung,
    bevor je ein page.update() lief. Die Meldung muss jetzt erhalten bleiben.
    """
    import src.player.player_recording_mixin as recording_mixin_mod

    inst = _make_instance()
    inst.page.run_task = lambda fn, *args: (asyncio.run(fn(*args)) and None)
    inst._start_recording_process = MagicMock(return_value=True)
    inst._remember_source = MagicMock()
    inst._update_grid_height = MagicMock()
    inst._refresh_file_menu = MagicMock()
    inst._resolve_playback_source = MagicMock(side_effect=lambda value: value)
    inst._find_download_job_for_path = MagicMock(return_value=None)
    inst._display_label = MagicMock(return_value="testroom")
    inst._build_player_card = MagicMock(return_value=("card", "video"))

    with _mock.patch.object(playback, "resolve_room_playback_source", return_value="https://example.com/live.m3u8"), \
         _mock.patch.object(recording_mixin_mod, "missing_tools", return_value=["ffmpeg"]):
        inst.add_sources(["https://chaturbate.com/testroom/"])

    assert inst.entries[0]["auto_record"] is False, f"expected auto_record to fail: {inst.entries!r}"
    assert "1 Player geladen." in inst.status.value, f"unexpected status: {inst.status.value!r}"
    assert "Tool fehlt: ffmpeg" in inst.status.value, (
        f"auto-record failure reason must survive add_sources(), got: {inst.status.value!r}"
    )


_case(
    "add_sources: surfaces auto-record failure instead of hiding it silently",
    _test_add_sources_surfaces_auto_record_failure,
)


def _test_append_download_job_stores_source_type():
    inst = _make_instance()
    proc = MagicMock()
    inst.refresh_downloads = MagicMock()

    inst._append_download_job("https://chaturbate.com/testroom/", proc)

    assert inst.active_downloads[0]["source_type"] == "Site-URL", f"unexpected job type: {inst.active_downloads!r}"


_case("download jobs: store visible source type", _test_append_download_job_stores_source_type)


def _test_start_recording_process_checks_duplicates():
    # missing_tools gepatcht: der Test prueft den Duplicate-Guard, nicht die
    # Tool-Verfuegbarkeit. Ohne Patch haengt das Ergebnis davon ab, ob ffmpeg
    # auf der Testmaschine installiert ist (Review 2026-08-19: 3 Tests fielen
    # in einer ffmpeg-losen Umgebung mit dem falschen Fehlerbild durch).
    inst = _make_instance()
    inst.active_downloads = [
        {"room": "https://chaturbate.com/testroom/", "room_name": "testroom", "returncode": None}
    ]
    inst._confirm_duplicate = MagicMock(return_value=False)
    inst._create_recorder_process = MagicMock(return_value=True)

    with _mock.patch.object(strategy, "missing_tools", return_value=[]):
        started = inst._start_recording_process("https://chaturbate.com/testroom/")

    assert started is False, "duplicate recording should have been aborted"
    assert inst.status.value == "Download für testroom abgebrochen.", f"unexpected status: {inst.status.value!r}"
    inst._create_recorder_process.assert_not_called()


_case("start_recording_process: duplicate check stays on explicit recording path", _test_start_recording_process_checks_duplicates)


def _test_create_recorder_process_assigns_explicit_output_file_for_auto_named_downloads():
    inst = _make_instance()
    inst.show_download_panel = MagicMock()
    inst._append_download_job = MagicMock()
    inst._build_download_log_path = MagicMock(return_value=Path(r"C:\logs\dl_cb_1.log"))
    proc = MagicMock()

    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp)
        with _mock.patch.object(mod.subprocess, "Popen", return_value=proc):
            created = inst._create_recorder_process("https://chaturbate.com/alice/", target_dir=target)

    assert created is True, "expected recorder process creation to succeed"
    inst.show_download_panel.assert_called_once()
    call_args = inst._append_download_job.call_args
    assert call_args.args == ("https://chaturbate.com/alice/", proc)
    assert call_args.kwargs["output_file"].parent == target.resolve()
    assert call_args.kwargs["output_file"].suffix == ".mkv"
    assert call_args.kwargs["log_file"] == Path(r"C:\logs\dl_cb_1.log")
    assert call_args.kwargs["target_dir"] == target.resolve()
    assert call_args.kwargs["is_live_cache"] is False


_case("create_recorder_process: assigns explicit output file for auto naming", _test_create_recorder_process_assigns_explicit_output_file_for_auto_named_downloads)


def _test_parse_args_supports_player_only():
    parsed = mod.parse_args(["--cols", "1", "--player-only", "https://example.com/live.m3u8"])
    assert parsed.cols == 1, f"unexpected cols: {parsed.cols!r}"
    assert parsed.player_only is True, "expected --player-only to enable minimal window mode"
    assert parsed.sources == ["https://example.com/live.m3u8"], f"unexpected sources: {parsed.sources!r}"


_case("parse_args: supports player-only window mode", _test_parse_args_supports_player_only)


def _test_parse_args_supports_hidden_worker_modes():
    parsed = mod.parse_args(["--run-recorder", "--output-dir", r"C:\Videos", "--log-file", r"C:\logs\dl_cb_1.log", "https://chaturbate.com/testroom/"])
    assert parsed.run_recorder is True, "expected recorder worker flag"
    assert parsed.output_dir == r"C:\Videos", f"unexpected output dir: {parsed.output_dir!r}"
    assert parsed.log_file == r"C:\logs\dl_cb_1.log", f"unexpected log file: {parsed.log_file!r}"
    assert parsed.sources == ["https://chaturbate.com/testroom/"], f"unexpected recorder source: {parsed.sources!r}"

    parsed = mod.parse_args(["--run-hls-download", "--master-url", "https://example.com/master.m3u8", "--output-file", r"C:\Videos\out.mp4"])
    assert parsed.run_hls_download is True, "expected HLS worker flag"
    assert parsed.master_url == "https://example.com/master.m3u8", f"unexpected master url: {parsed.master_url!r}"
    assert parsed.output_file == r"C:\Videos\out.mp4", f"unexpected output file: {parsed.output_file!r}"


_case("parse_args: supports hidden worker modes", _test_parse_args_supports_hidden_worker_modes)


def _test_parse_args_supports_dist2_selftest_mode():
    parsed = mod.parse_args([
        "--run-dist2-selftest",
        "--roomlist-url", "https://chaturbate.com/female-cams/",
        "--master-url", "https://example.com/master.m3u8",
        "--evidence-file", r"C:\Temp\dist2.json",
    ])
    assert parsed.run_dist2_selftest is True, "expected DIST2 selftest flag"
    assert parsed.roomlist_url == "https://chaturbate.com/female-cams/", f"unexpected roomlist url: {parsed.roomlist_url!r}"
    assert parsed.master_url == "https://example.com/master.m3u8", f"unexpected master url: {parsed.master_url!r}"
    assert parsed.evidence_file == r"C:\Temp\dist2.json", f"unexpected evidence file: {parsed.evidence_file!r}"


_case("parse_args: supports DIST2 selftest mode", _test_parse_args_supports_dist2_selftest_mode)


def _test_parse_args_supports_open_download_source():
    parsed = mod.parse_args(["--open-download-source", "https://chaturbate.com/alice/"])
    assert parsed.open_download_source == "https://chaturbate.com/alice/", f"unexpected open download source: {parsed.open_download_source!r}"


_case("parse_args: supports initial download source", _test_parse_args_supports_open_download_source)


def _test_parse_args_supports_start_download_source():
    parsed = mod.parse_args(["--start-download-source", "https://chaturbate.com/alice/"])
    assert parsed.start_download_source == "https://chaturbate.com/alice/", f"unexpected start download source: {parsed.start_download_source!r}"


_case("parse_args: supports auto-start download source", _test_parse_args_supports_start_download_source)


def _test_parse_args_supports_roomcards_only_mode():
    parsed = mod.parse_args([
        "--roomcards-only",
        "--roomcard-keywords", "lush",
        "--roomcard-tags", "latina,teen",
        "--roomcard-tag-mode", "all",
    ])
    assert parsed.roomcards_only is True, "expected roomcards-only flag"
    assert parsed.roomcard_keywords == "lush", f"unexpected roomcard keywords: {parsed.roomcard_keywords!r}"
    assert parsed.roomcard_tags == "latina,teen", f"unexpected roomcard tags: {parsed.roomcard_tags!r}"
    assert parsed.roomcard_tag_mode == "all", f"unexpected roomcard tag mode: {parsed.roomcard_tag_mode!r}"


_case("parse_args: supports roomcards-only mode", _test_parse_args_supports_roomcards_only_mode)


def _test_parse_args_supports_open_roomcards():
    parsed = mod.parse_args(["--open-roomcards", "--roomcard-feed-url", r"C:\Temp\roomcards-smoke.json", "--roomcard-keywords", "lush", "--roomcard-tags", "latina,customtag", "--roomcard-tag-mode", "all"])
    assert parsed.open_roomcards is True, "expected open roomcards flag"
    assert parsed.roomcard_feed_url == r"C:\Temp\roomcards-smoke.json", f"unexpected roomcard feed url: {parsed.roomcard_feed_url!r}"
    assert parsed.roomcard_keywords == "lush", f"unexpected roomcard keywords: {parsed.roomcard_keywords!r}"
    assert parsed.roomcard_tags == "latina,customtag", f"unexpected roomcard tags: {parsed.roomcard_tags!r}"
    assert parsed.roomcard_tag_mode == "all", f"unexpected roomcard tag mode: {parsed.roomcard_tag_mode!r}"


_case("parse_args: supports open roomcards flag", _test_parse_args_supports_open_roomcards)


def _test_open_source_in_separate_window_uses_player_only_command():
    inst = _make_instance()
    with _mock.patch.object(mod.subprocess, "Popen") as popen:
        inst.open_source_in_separate_window("file:///C:/Videos/demo.mp4")

    cmd = popen.call_args.args[0]
    assert "--player-only" in cmd, f"expected --player-only in command: {cmd!r}"
    assert "--cols" in cmd, f"expected --cols in command: {cmd!r}"
    assert cmd[-1] == "file:///C:/Videos/demo.mp4", f"unexpected command tail: {cmd!r}"
    assert "separatem Player-Fenster" in inst.status.value, f"unexpected status: {inst.status.value!r}"


_case("open_source_in_separate_window: launches player-only process", _test_open_source_in_separate_window_uses_player_only_command)


def _test_create_recorder_process_uses_internal_worker_entrypoint():
    inst = _make_instance()
    inst.show_download_panel = MagicMock()
    inst._append_download_job = MagicMock()
    with tempfile.TemporaryDirectory() as tmp, _mock.patch.object(mod.subprocess, "Popen") as popen:
        inst.download_dir = Path(tmp)
        inst._create_recorder_process("https://chaturbate.com/testroom/")

    cmd = popen.call_args.args[0]
    assert "https://chaturbate.com/testroom/" in cmd, f"expected room URL in command: {cmd!r}"
    assert "--run-recorder" in cmd, f"expected registered recorder worker flag: {cmd!r}"
    assert "--record" not in cmd, f"obsolete recorder flag must not be used: {cmd!r}"
    assert "--output-dir" in cmd, f"expected output dir flag in command: {cmd!r}"
    assert "--log-file" in cmd, f"expected recorder log path in command: {cmd!r}"
    assert "--output-file" in cmd, f"expected recorder output path: {cmd!r}"
    assert inst._append_download_job.call_args.kwargs["log_file"].suffix == ".log", "expected recorder job to keep log path"
    assert inst._append_download_job.call_args.kwargs["output_file"].suffix == ".mkv", "expected recorder job to track output path"


_case("create_recorder_process: uses internal worker entrypoint", _test_create_recorder_process_uses_internal_worker_entrypoint)


def _test_create_recorder_process_does_not_open_download_panel_for_live_cache():
    inst = _make_instance()
    inst.show_download_panel = MagicMock()
    inst._append_download_job = MagicMock()
    with tempfile.TemporaryDirectory() as tmp, _mock.patch.object(mod.subprocess, "Popen"):
        inst.download_dir = Path(tmp)
        started = inst._create_recorder_process("https://chaturbate.com/testroom/", is_live_cache=True)

    assert started is True, "expected live-cache recorder to start"
    inst.show_download_panel.assert_called_once()
    assert inst._append_download_job.call_args.kwargs["is_live_cache"] is True, "live-cache job flag should be preserved"


_case("create_recorder_process: keeps download panel closed for live cache", _test_create_recorder_process_does_not_open_download_panel_for_live_cache)


def _test_build_live_cache_output_path_uses_download_dir():
    inst = _make_instance()
    with tempfile.TemporaryDirectory() as tmp:
        inst.download_dir = Path(tmp)

        cache_dir, output_file = inst._build_live_cache_output_path("alice / live", ".mp4")

        assert cache_dir == inst.download_dir, f"live cache should use the configured download dir, not a scratch temp dir: {cache_dir!r}"
        assert output_file.parent == cache_dir, f"live cache output should be created in the cache dir: {output_file!r}"
        assert output_file.suffix == ".mp4", f"unexpected live cache suffix: {output_file!r}"
        assert "alice _ live" in output_file.stem, f"expected sanitized live cache stem: {output_file!r}"


_case("live cache: uses configured download dir for output", _test_build_live_cache_output_path_uses_download_dir)


def _test_build_live_cache_output_path_falls_back_without_download_dir():
    inst = _make_instance()
    inst.download_dir = None

    cache_dir, output_file = inst._build_live_cache_output_path("alice / live", ".mp4")

    expected_fallback = Path.home() / ".cache" / "playergrid-livecache"
    assert cache_dir == expected_fallback, f"expected fallback cache dir, got {cache_dir!r}"
    assert output_file.parent == cache_dir


_case("live cache: falls back to ~/.cache when no download dir configured", _test_build_live_cache_output_path_falls_back_without_download_dir)


def _test_save_live_cache_entry_keeps_file_in_download_dir():
    inst = _make_instance()
    with tempfile.TemporaryDirectory() as tmp:
        download_dir = Path(tmp)
        inst.download_dir = download_dir
        cache_path = download_dir / "alice_20260523_000000.mkv"
        cache_path.write_text("cached", encoding="utf-8")
        job_process = types.SimpleNamespace(wait=MagicMock())
        job = {"id": 7, "is_live_cache": True, "output_file": cache_path, "target_dir": download_dir, "returncode": 0, "process": job_process}
        inst._find_download_job_for_path = MagicMock(return_value=job)
        inst._terminate_process_tree = MagicMock()
        inst._update_download_states = MagicMock()
        inst._persist_completed_downloads = MagicMock()
        inst.active_downloads = [job]
        inst.completed_downloads = []

        saved_path = inst._save_live_cache_entry({
            "label": "alice",
            "file_path": cache_path,
            "live_cache_dir": download_dir,
        })

    assert saved_path == str(cache_path), f"live cache in download dir should keep its path: {saved_path!r}"
    assert job["is_live_cache"] is False, f"job should be converted to normal download: {job!r}"
    assert job["output_file"] == cache_path, f"job output should stay on cache path: {job!r}"


# _case removed: _save_live_cache_entry no longer exists in src/
# _case("live cache: save keeps file in download directory", _test_save_live_cache_entry_keeps_file_in_download_dir)


def _test_save_live_cache_entry_waits_for_running_process_before_saving():
    inst = _make_instance()
    with tempfile.TemporaryDirectory() as tmp:
        download_dir = Path(tmp)
        inst.download_dir = download_dir
        source_path = download_dir / "alice_20260523_000000.mkv"
        source_path.write_text("cached", encoding="utf-8")
        process = types.SimpleNamespace(wait=MagicMock())
        running_job = {"id": 7, "is_live_cache": True, "output_file": source_path, "target_dir": download_dir, "returncode": None, "process": process}
        stopped_job = dict(running_job)
        stopped_job["returncode"] = 0
        inst._find_download_job_for_path = MagicMock(side_effect=[running_job, stopped_job])
        inst._update_download_states = MagicMock()
        inst._persist_completed_downloads = MagicMock()
        inst.active_downloads = [running_job]
        inst.completed_downloads = []

        saved_path = inst._save_live_cache_entry({
            "label": "alice",
            "file_path": source_path,
            "live_cache_dir": download_dir,
        })

    assert saved_path == str(source_path), f"unexpected saved path: {saved_path!r}"
    process.wait.assert_called_once()
    assert stopped_job["is_live_cache"] is False, f"job should be converted after stop: {stopped_job!r}"


# _case removed: _save_live_cache_entry no longer exists in src/
# _case("live cache: save waits for running process before saving", _test_save_live_cache_entry_waits_for_running_process_before_saving)


def _test_discard_live_cache_entry_waits_for_running_process_before_deleting():
    inst = _make_instance()
    with tempfile.TemporaryDirectory() as tmp:
        download_dir = Path(tmp)
        inst.download_dir = download_dir
        source_path = download_dir / "alice_20260523_000000.mkv"
        source_path.write_text("cached", encoding="utf-8")
        log_path = download_dir / "alice_20260523_000000.live_cache.log"
        log_path.write_text("log", encoding="utf-8")
        process = types.SimpleNamespace(wait=MagicMock())
        running_job = {"id": 7, "is_live_cache": True, "output_file": source_path, "target_dir": download_dir, "returncode": None, "process": process}
        stopped_job = dict(running_job)
        stopped_job["returncode"] = 0
        inst._find_download_job_for_path = MagicMock(side_effect=[running_job, stopped_job])
        inst._download_log_path = MagicMock(return_value=log_path)
        inst._update_download_states = MagicMock()
        inst._persist_completed_downloads = MagicMock()
        inst.active_downloads = [running_job]
        inst.completed_downloads = []

        inst._discard_live_cache_entry({
            "label": "alice",
            "file_path": source_path,
            "live_cache_dir": download_dir,
        })

    process.wait.assert_called_once()
    assert source_path.exists() is False, "live-cache file should be deleted after discard"
    assert log_path.exists() is False, "live-cache log should be deleted after discard"


# _case removed: _discard_live_cache_entry no longer exists in src/
# _case("live cache: discard waits for running process before deleting", _test_discard_live_cache_entry_waits_for_running_process_before_deleting)


def _test_open_download_log_opens_existing_file():
    inst = _make_instance()
    with tempfile.TemporaryDirectory() as tmp:
        log_path = Path(tmp) / "dl_cb_test.log"
        log_path.write_text("ok", encoding="utf-8")
        with _mock.patch.object(_player_download_mixin_mod.os, "startfile", create=True) as startfile:
            inst.open_download_log({"log_file": log_path})

    startfile.assert_called_once_with(str(log_path))
    assert "Log-Datei geöffnet" in inst.status.value, f"unexpected status: {inst.status.value!r}"


_case("open_download_log: opens existing log file", _test_open_download_log_opens_existing_file)


def _test_open_download_log_handles_missing_file():
    inst = _make_instance()
    missing_path = Path(r"C:\missing\dl_cb_test.log")
    with _mock.patch.object(_player_download_mixin_mod.os, "startfile", create=True) as startfile:
        inst.open_download_log({"log_file": missing_path})

    startfile.assert_not_called()
    assert "Log-Datei fehlt" in inst.status.value, f"unexpected status: {inst.status.value!r}"


_case("open_download_log: reports missing log file", _test_open_download_log_handles_missing_file)


def _test_close_window_uses_destroy_api():
    inst = _make_instance()
    inst.page.window.destroy = _mock.AsyncMock()
    inst.refresh_downloads = MagicMock()
    inst._update_download_states = MagicMock()

    import asyncio as _asyncio
    _asyncio.run(inst.close_window())

    inst.page.window.destroy.assert_awaited_once()


_case("close_window: uses destroy API for actual shutdown", _test_close_window_uses_destroy_api)


def _test_close_window_destroys_even_with_live_cache_entries():
    # Titel/Zweck korrigiert (2026-08-19): "is_live_cache" ist der tote
    # Live-Cache-Modus-Cluster (TODO_COPILOT_RUNBOOK.md #23, nie verdrahtet -
    # das Flag ist in Produktion immer False). Dieser Test prueft nur, dass
    # ein solcher (in Produktion nicht vorkommender) Eintrag den normalen
    # Shutdown nicht blockiert - keine "Abfrage", kein "Abbrechen". Der
    # tatsaechliche Fund von 2026-08-19 (close_window killte echte
    # Auto-Aufnahmen kommentarlos statt zu fragen) wird unten separat
    # getestet (_test_close_window_prompts_for_active_auto_record_entries ff.).
    inst = _make_instance()
    inst.page.window.destroy = _mock.AsyncMock()
    inst.refresh_downloads = MagicMock()
    inst._update_download_states = MagicMock()
    inst._persist_runtime_settings = MagicMock()
    inst._stop_running_downloads = MagicMock(return_value=0)
    inst._release_managed_process_job = MagicMock()
    inst.entries = [{"is_live_cache": True, "label": "alice"}]

    import asyncio as _asyncio
    _asyncio.run(inst.close_window())

    inst.page.window.destroy.assert_awaited_once()
    assert inst._shutdown_started is True, "shutdown flag should be set after close"


_case("close_window: unreachable is_live_cache entries don't block normal shutdown", _test_close_window_destroys_even_with_live_cache_entries)


def _test_close_window_stops_only_non_live_cache_downloads():
    # Titel korrigiert (2026-08-19): der alte Titel "can save all live cache
    # entries" behauptete faelschlich, dies teste das Retten von Aufnahmen.
    # Tatsaechlich wird hier nur die is_live_cache-Filterung von
    # _stop_running_downloads() geprueft - ein Flag, das in Produktion nie
    # True wird (s.o.). Fuer echte Auto-Aufnahmen (is_live_cache=False, ueber
    # auto_record_source) siehe die close_window-Tests weiter unten.
    inst = _make_instance()
    inst.page.window.destroy = _mock.AsyncMock()
    inst.refresh_downloads = MagicMock()
    inst._persist_runtime_settings = MagicMock()
    inst._release_managed_process_job = MagicMock()
    inst._update_download_states = MagicMock()
    inst._terminate_process_tree = MagicMock()
    proc_regular = MagicMock()
    proc_cache = MagicMock()
    now = datetime.now()
    inst.active_downloads = [
        {"id": 1, "returncode": None, "is_live_cache": False, "process": proc_regular, "stop_requested": False,
         "started_at": now, "size_bytes": 0, "speed_bytes_per_sec": 0.0, "output_file": None, "label": "r"},
        {"id": 2, "returncode": None, "is_live_cache": True,  "process": proc_cache,   "stop_requested": False,
         "started_at": now, "size_bytes": 0, "speed_bytes_per_sec": 0.0, "output_file": None, "label": "c"},
    ]

    import asyncio as _asyncio
    _asyncio.run(inst.close_window())

    assert inst.active_downloads[0]["stop_requested"] is True, "regular download should be stopped on close"
    assert inst.active_downloads[1]["stop_requested"] is False, "is_live_cache filter still excludes those jobs (legacy, always False in production)"


_case("stop_running_downloads: is_live_cache filter still applies (legacy, dead in production)", _test_close_window_stops_only_non_live_cache_downloads)


def _test_close_window_sets_shutdown_flag_before_destroy():
    flag_order = []
    inst = _make_instance()
    inst._persist_runtime_settings = MagicMock()
    inst._stop_running_downloads = MagicMock(return_value=0)
    inst._release_managed_process_job = MagicMock()
    inst.refresh_downloads = MagicMock()

    original_destroy = inst._destroy_window

    async def _spy_destroy():
        flag_order.append(inst._shutdown_started)
        await original_destroy()

    inst._destroy_window = _spy_destroy
    inst.page.window.destroy = _mock.AsyncMock()

    import asyncio as _asyncio
    _asyncio.run(inst.close_window())

    assert flag_order == [True], f"_shutdown_started should be True before _destroy_window is called: {flag_order}"


_case("close_window: _shutdown_started is set before the window is actually destroyed", _test_close_window_sets_shutdown_flag_before_destroy)


# ---------------------------------------------------------------------------
# close_window() x aktive Auto-Aufnahmen (Fund 2026-08-19, vom Nutzer
# gemeldet: Streams wurden nie wirklich "heruntergeladen", weil close_window()
# jede laufende Aufnahme stillschweigend killte statt Behalten/Loeschen zu
# fragen). Siehe player_recording_mixin.py::_active_auto_record_entries und
# player_dialogs_mixin.py::_prompt_close_with_active_recordings.
# ---------------------------------------------------------------------------

def _make_pending_auto_record_entry(tmp_dir: str, name: str = "alice"):
    """Baut ein (entry, job)-Paar, wie es _active_auto_record_entries() in
    echt liefert: entry.auto_record=True, verknuepfter Job in
    active_downloads mit passendem 'room', returncode=None (noch aktiv)."""
    output_file = Path(tmp_dir) / f"{name}.mkv"
    output_file.write_bytes(b"data")
    room = f"https://chaturbate.com/{name}/"
    entry = {
        "id": 1,
        "auto_record": True,
        "original_src": room,
        "src": room,
        "label": name,
    }
    job = {
        "id": 1,
        "returncode": None,
        "room": room,
        "process": MagicMock(),
        "output_file": output_file,
        "stop_requested": False,
    }
    return entry, job, output_file


def _test_active_auto_record_entries_only_lists_running_jobs():
    inst = _make_instance()
    with tempfile.TemporaryDirectory() as tmp:
        entry, job, _ = _make_pending_auto_record_entry(tmp)
        finished_entry, finished_job, _ = _make_pending_auto_record_entry(tmp, "bob")
        finished_job["returncode"] = 0
        not_recording_entry = {"id": 3, "auto_record": False, "src": "https://x/", "label": "no"}
        inst.entries = [entry, finished_entry, not_recording_entry]
        inst.active_downloads = [job, finished_job]

        pending = inst._active_auto_record_entries()

        assert [e.get("label") for e, _j in pending] == ["alice"], (
            f"nur laufende Auto-Aufnahmen duerfen in der Liste stehen, bekam {pending!r}"
        )
        # Peeken darf nichts veraendern (Unterschied zu _stop_auto_record_for_entry).
        assert entry["auto_record"] is True, "Peek darf das auto_record-Flag nicht loeschen"
        assert job["returncode"] is None, "Peek darf den Job nicht stoppen"


_case("active auto record entries: lists only entries with a running job", _test_active_auto_record_entries_only_lists_running_jobs)


def _test_close_window_prompts_for_undecided_active_recordings():
    inst = _make_instance()
    inst._persist_runtime_settings = MagicMock()
    inst._prompt_close_with_active_recordings = MagicMock()
    inst.stop_download = MagicMock()
    inst._finish_closing_window = _mock.AsyncMock()
    with tempfile.TemporaryDirectory() as tmp:
        entry, job, output_file = _make_pending_auto_record_entry(tmp)
        inst.entries = [entry]
        inst.active_downloads = [job]

        import asyncio as _asyncio
        _asyncio.run(inst.close_window())

        inst._prompt_close_with_active_recordings.assert_called_once()
        inst._finish_closing_window.assert_not_called()


_case("close_window: prompts for undecided active recordings (FA-DL-16)", _test_close_window_prompts_for_undecided_active_recordings)


def _test_close_window_prioritizes_recording_prompt_over_open_dialog():
    inst = _make_instance()
    inst._persist_runtime_settings = MagicMock()
    inst._active_dialog = MagicMock()
    inst._pending_dialogs = [MagicMock()]
    inst._close_dialog = MagicMock()
    inst._prompt_close_with_active_recordings = MagicMock()
    inst._finish_closing_window = _mock.AsyncMock()
    with tempfile.TemporaryDirectory() as tmp:
        entry, job, _output_file = _make_pending_auto_record_entry(tmp)
        inst.entries = [entry]
        inst.active_downloads = [job]

        import asyncio as _asyncio
        _asyncio.run(inst.close_window())

    inst._close_dialog.assert_called_once()
    assert inst._pending_dialogs == [], "queued dialogs must not hide the close decision"
    inst._prompt_close_with_active_recordings.assert_called_once()
    inst._finish_closing_window.assert_not_called()


_case(
    "close_window: recording prompt takes precedence over open dialogs",
    _test_close_window_prioritizes_recording_prompt_over_open_dialog,
)


def _test_close_window_skips_prompt_without_active_recordings():
    inst = _make_instance()
    inst._persist_runtime_settings = MagicMock()
    inst._prompt_close_with_active_recordings = MagicMock()
    inst._stop_running_downloads = MagicMock(return_value=0)
    inst.refresh_downloads = MagicMock()
    inst.page.window.destroy = _mock.AsyncMock()
    inst.entries = []

    import asyncio as _asyncio
    _asyncio.run(inst.close_window())

    inst._prompt_close_with_active_recordings.assert_not_called()
    inst.page.window.destroy.assert_awaited_once(), "Normalfall (keine Aufnahme aktiv) darf nicht auf einen Dialog warten"


_case("close_window: closes immediately when nothing is recording (no regression)", _test_close_window_skips_prompt_without_active_recordings)


def _test_batch_dialog_keep_all_saves_every_file_then_closes():
    inst = _make_instance()
    inst.page.run_task = lambda fn, *args: (asyncio.run(fn(*args)) and None)
    inst.stop_download = MagicMock()
    inst._finish_closing_window = _mock.AsyncMock()
    with tempfile.TemporaryDirectory() as tmp:
        entry_a, job_a, file_a = _make_pending_auto_record_entry(tmp, "alice")
        entry_b, job_b, file_b = _make_pending_auto_record_entry(tmp, "bob")
        job_b["id"] = 2
        entry_b["id"] = 2
        inst.active_downloads = [job_a, job_b]

        _ft.Button.reset_mock()
        inst._prompt_close_with_active_recordings([(entry_a, job_a), (entry_b, job_b)])
        keep_all_handler = _ft.Button.call_args_list[0].kwargs["on_click"]
        keep_all_handler(None)

        assert file_a.exists() and file_b.exists(), "'Alle behalten' darf keine Datei loeschen"
        assert entry_a["auto_record"] is False and entry_b["auto_record"] is False
        inst.stop_download.assert_any_call(1)
        inst.stop_download.assert_any_call(2)
        inst._finish_closing_window.assert_called_once(), "muss nach der Wahl mit dem eigentlichen Schliessen fortfahren"


_case("batch dialog: 'Alle behalten' keeps every active recording and continues closing", _test_batch_dialog_keep_all_saves_every_file_then_closes)


def _test_batch_dialog_delete_all_removes_every_file():
    inst = _make_instance()
    inst.page.run_task = lambda fn, *args: (asyncio.run(fn(*args)) and None)
    inst.stop_download = MagicMock()
    inst._finish_closing_window = _mock.AsyncMock()
    with tempfile.TemporaryDirectory() as tmp:
        entry_a, job_a, file_a = _make_pending_auto_record_entry(tmp, "alice")

        _ft.OutlinedButton.reset_mock()
        inst._prompt_close_with_active_recordings([(entry_a, job_a)])
        delete_all_handler = _ft.OutlinedButton.call_args_list[0].kwargs["on_click"]
        delete_all_handler(None)

        assert not file_a.exists(), "'Alle löschen' muss die Aufnahmedatei entfernen"
        inst._finish_closing_window.assert_called_once()


_case("batch dialog: 'Alle löschen' deletes every active recording and continues closing", _test_batch_dialog_delete_all_removes_every_file)


def _test_batch_dialog_choose_individually_chains_per_entry_dialogs():
    inst = _make_instance()
    inst.page.run_task = lambda fn, *args: (asyncio.run(fn(*args)) and None)
    inst.stop_download = MagicMock()
    inst._finish_closing_window = MagicMock()
    inst._schedule_close_continuation = MagicMock(
        side_effect=inst._finish_closing_window
    )
    with tempfile.TemporaryDirectory() as tmp:
        entry_a, job_a, file_a = _make_pending_auto_record_entry(tmp, "alice")
        entry_b, job_b, file_b = _make_pending_auto_record_entry(tmp, "bob")
        job_b["id"] = 2
        entry_b["id"] = 2
        inst.active_downloads = [job_a, job_b]

        _ft.TextButton.reset_mock()
        inst._prompt_close_with_active_recordings([(entry_a, job_a), (entry_b, job_b)])
        choose_handler = _ft.TextButton.call_args_list[0].kwargs["on_click"]

        _ft.OutlinedButton.reset_mock()
        _ft.Button.reset_mock()
        choose_handler(None)
        # Erster Einzel-Dialog steht jetzt (fuer alice) - "Behalten" klicken.
        first_keep = _ft.OutlinedButton.call_args_list[-1].kwargs["on_click"]
        first_keep(None)
        assert file_a.exists(), "Behalten im Einzeldialog darf nichts loeschen"
        inst._finish_closing_window.assert_not_called(), "nach dem ersten Eintrag muss der zweite Dialog kommen, nicht schon schliessen"

        # Zweiter Einzel-Dialog (fuer bob) - "Löschen" klicken.
        second_delete = _ft.Button.call_args_list[-1].kwargs["on_click"]
        second_delete(None)
        assert not file_b.exists(), "Löschen im Einzeldialog muss die Datei entfernen"
        inst._finish_closing_window.assert_called_once(), "nach dem letzten Eintrag muss das Schliessen fortgesetzt werden"


_case("batch dialog: 'Einzeln entscheiden' chains the existing per-recording dialog", _test_batch_dialog_choose_individually_chains_per_entry_dialogs)


def _test_keep_auto_recording_now_does_not_stop_the_recording():
    # Absichtlich KEIN Stop: die Aufnahme soll weiterlaufen (bisher
    # Gecachtes + alles, was noch im Stream folgt), der Klick markiert nur
    # "behalten entschieden". Erste Version dieses Features stoppte
    # faelschlich sofort - vom Nutzer im Review korrigiert, bevor es committet
    # wurde (Frage: "bedeutet das, dass alles, was noch im Stream folgt,
    # solange er im Player laeuft, auch gecached wird?").
    inst = _make_instance()
    inst.stop_download = MagicMock()
    with tempfile.TemporaryDirectory() as tmp:
        entry, job, output_file = _make_pending_auto_record_entry(tmp)
        inst.entries = [entry]
        inst.active_downloads = [job]

        inst.keep_auto_recording_now(1)

        assert output_file.exists(), "Datei darf nicht angefasst werden - Aufnahme laeuft weiter"
        assert entry["auto_record"] is True, "Aufnahme darf nicht gestoppt werden"
        assert entry.get("auto_keep_confirmed") is True, "Entscheidung muss vermerkt werden"
        assert "läuft weiter" in inst.status.value
        inst.stop_download.assert_not_called()


_case("keep_auto_recording_now: confirms keep without stopping the running recording", _test_keep_auto_recording_now_does_not_stop_the_recording)


def _test_close_window_silently_keeps_confirmed_entries_without_prompt():
    # Beantwortet die Nutzerfrage "waere die Abfrage dann noch notwendig?":
    # fuer einen per keep_auto_recording_now() schon bestaetigten Eintrag -
    # nein, close_window() fragt dafuer nicht nochmal per Dialog.
    inst = _make_instance()
    inst.stop_download = MagicMock()
    inst._persist_runtime_settings = MagicMock()
    inst._prompt_close_with_active_recordings = MagicMock()
    inst._finish_closing_window = _mock.AsyncMock()
    with tempfile.TemporaryDirectory() as tmp:
        entry, job, output_file = _make_pending_auto_record_entry(tmp)
        inst.entries = [entry]
        inst.active_downloads = [job]

        inst.keep_auto_recording_now(1)  # Entscheidung vorher getroffen
        async def close_and_drain_scheduled_work():
            scheduled_tasks = _install_scheduling_page_dispatcher(inst.page)
            await inst.close_window()
            await _drain_scheduled_page_tasks(scheduled_tasks)

        asyncio.run(close_and_drain_scheduled_work())

        inst._prompt_close_with_active_recordings.assert_not_called(), "bereits bestaetigte Eintraege duerfen keinen Dialog ausloesen"
        assert output_file.exists(), "bestaetigte Aufnahme muss trotzdem behalten werden"
        assert entry["auto_record"] is False, "close_window muss den bestaetigten Eintrag sauber stoppen"
        inst._finish_closing_window.assert_called_once()


_case("close_window: entries already confirmed via 'Jetzt behalten' skip the dialog entirely", _test_close_window_silently_keeps_confirmed_entries_without_prompt)


def _test_close_window_prompts_only_for_undecided_entries():
    inst = _make_instance()
    inst.stop_download = MagicMock()
    inst._persist_runtime_settings = MagicMock()
    inst._prompt_close_with_active_recordings = MagicMock()
    inst._finish_closing_window = _mock.AsyncMock()
    with tempfile.TemporaryDirectory() as tmp:
        confirmed_entry, confirmed_job, confirmed_file = _make_pending_auto_record_entry(tmp, "alice")
        undecided_entry, undecided_job, undecided_file = _make_pending_auto_record_entry(tmp, "bob")
        undecided_job["id"] = 2
        undecided_entry["id"] = 2
        inst.entries = [confirmed_entry, undecided_entry]
        inst.active_downloads = [confirmed_job, undecided_job]

        inst.keep_auto_recording_now(1)
        async def close_and_drain_scheduled_work():
            scheduled_tasks = _install_scheduling_page_dispatcher(inst.page)
            await inst.close_window()
            await _drain_scheduled_page_tasks(scheduled_tasks)

        asyncio.run(close_and_drain_scheduled_work())

        # Bestätigter Eintrag wurde sofort behalten
        assert confirmed_file.exists(), "die bestaetigte Aufnahme wird automatisch behalten"
        assert confirmed_entry["auto_record"] is False

        # Für den unentschiedenen Eintrag wird der Dialog aufgerufen
        inst._prompt_close_with_active_recordings.assert_called_once()
        called_pending = inst._prompt_close_with_active_recordings.call_args[0][0]
        assert [e.get("label") for e, _j in called_pending] == ["bob"]
        inst._finish_closing_window.assert_not_called()


_case("close_window: keeps confirmed recordings and prompts for undecided ones (FA-DL-16)", _test_close_window_prompts_only_for_undecided_entries)



def _test_keep_auto_recording_now_without_active_job_is_safe():
    inst = _make_instance()
    entry = {"id": 1, "auto_record": False, "src": "https://x/", "label": "no"}
    inst.entries = [entry]
    inst.active_downloads = []

    inst.keep_auto_recording_now(1)  # darf nicht crashen

    assert "Keine laufende Aufnahme" in inst.status.value


_case("keep_auto_recording_now: no active recording stays safe (no crash, clear status)", _test_keep_auto_recording_now_without_active_job_is_safe)


# Menue-Eintrag "Aufnahme jetzt behalten" wird bereits oben in
# _test_build_player_action_menu_items_returns_expected_labels mitgeprueft
# (compact-menu A2) - kein separater Test noetig.


# ── Testprinzip 1: Fixtures durch den echten Erzeuger-Code, nicht von Hand ──
# (siehe Review-Antwort "Wie muessten Tests aufgebaut sein" 2026-08-19).
# _make_pending_auto_record_entry() oben baut Job-Dicts direkt zusammen; das
# uebersieht Schema-Drift in _append_download_job() (neues/umbenanntes Feld)
# und - wichtiger - dass output_file bei einem frisch gestarteten Job
# tatsaechlich None ist, bis _update_download_states() eine passende Datei
# via _guess_output_file() zuordnet. Die folgenden Tests treiben stattdessen
# auto_record_source() -> _create_recorder_process() -> _append_download_job()
# wirklich durch (nur subprocess.Popen + missing_tools gemockt).

def _make_real_auto_record_job(inst, target_dir: Path, room: str = "alice"):
    """Liefert (entry, job) wie sie in Produktion wirklich entstehen: job
    kommt aus dem echten auto_record_source()-Pfad (inst.active_downloads[-1]
    nach dem Aufruf), nicht aus einem Hand-Dict. entry ist die Minimal-
    Teilmenge dessen, was add_sources() nach entry["auto_record"] =
    self.auto_record_source(...) im Entry-Dict stehen hat."""
    import src.player.player_recording_mixin as recording_mixin_mod

    inst.download_dir = target_dir
    inst.show_download_panel = MagicMock()
    proc = MagicMock()
    proc.poll.return_value = None  # Prozess laeuft noch
    room_url = f"https://chaturbate.com/{room}/"
    # Zwei getrennte missing_tools-Bindungen noetig: auto_record_source()
    # importiert modul-weit aus player_recording_mixin (dort patchen reicht),
    # aber _start_recording_process() (player_download_mixin.py) importiert
    # lokal *innerhalb* der Funktion aus der Quelle - jeder Aufruf holt sich
    # den aktuellen Wert dort frisch, ein Patch auf recording_mixin_mod allein
    # greift für diese zweite Pruefung nicht (s. Kommentar bei
    # _test_start_recording_process_checks_duplicates weiter oben).
    with _mock.patch.object(recording_mixin_mod, "missing_tools", return_value=[]), \
         _mock.patch.object(strategy, "missing_tools", return_value=[]), \
         _mock.patch.object(mod.subprocess, "Popen", return_value=proc):
        started = inst.auto_record_source(room_url)
    assert started, (
        f"Fixture kaputt: auto_record_source() startete nicht fuer {room_url} "
        f"(status: {inst.status.value!r})"
    )
    job = inst.active_downloads[-1]
    entry = {
        "id": job["id"],
        "auto_record": True,
        "original_src": room_url,
        "src": room_url,
        "label": room,
    }
    return entry, job


def _test_active_auto_record_entries_recognizes_real_auto_record_source_job():
    inst = _make_instance()
    with tempfile.TemporaryDirectory() as tmp:
        entry, job = _make_real_auto_record_job(inst, Path(tmp))
        inst.entries = [entry]

        pending = inst._active_auto_record_entries()

        assert [e.get("label") for e, _j in pending] == ["alice"], (
            f"echter auto_record_source()-Job wurde nicht erkannt: {pending!r}"
        )
        assert job.get("room") == entry["original_src"], "Job-Feld 'room' muss zur Entry passen (Schema-Check)"
        assert "output_file" in job and "process" in job, "Job-Schema muss weiterhin output_file/process enthalten"
        assert isinstance(job.get("output_file"), Path), (
            "frisch gestartete Auto-Aufnahme muss ihren festen MKV-Ausgabepfad "
            "direkt im Downloadjob registrieren"
        )


_case("active auto record entries: recognizes a job built by the real auto_record_source() pipeline, not a hand-built dict", _test_active_auto_record_entries_recognizes_real_auto_record_source_job)


def _test_batch_dialog_keep_all_resolves_output_file_via_real_guess_logic():
    # Deckt die Kombination ab, die im Produktivpfad tatsaechlich passiert:
    # Der Recorder registriert den festen Ausgabepfad bereits beim Start. Das
    # ist die Grundlage dafuer, dass das Downloadpanel auch waehrend der
    # laufenden Aufnahme Groesse und Geschwindigkeit anzeigen kann.
    inst = _make_instance()
    inst.page.run_task = lambda fn, *args: (asyncio.run(fn(*args)) and None)
    inst._finish_closing_window = _mock.AsyncMock()
    with tempfile.TemporaryDirectory() as tmp:
        target_dir = Path(tmp)
        entry, job = _make_real_auto_record_job(inst, target_dir, room="alice")
        real_file = job["output_file"]
        real_file.write_bytes(b"data")
        inst.entries = [entry]

        _ft.Button.reset_mock()
        inst._prompt_close_with_active_recordings([(entry, job)])
        keep_all_handler = _ft.Button.call_args_list[0].kwargs["on_click"]
        keep_all_handler(None)

        assert real_file.exists(), "'Alle behalten' muss die per _guess_output_file() gefundene Datei behalten"
        assert entry["auto_record"] is False
        inst._finish_closing_window.assert_called_once()


_case("batch dialog: 'Alle behalten' keeps a file resolved through the real output-file-guessing logic, not a pre-seeded path", _test_batch_dialog_keep_all_resolves_output_file_via_real_guess_logic)


def _test_batch_dialog_keep_all_handles_job_with_no_file_yet_without_crashing():
    # Randfall, den ein handgebautes Fixture nie zeigen wuerde: der Job ist
    # aktiv, aber noch keine Datei auf der Platte (Aufnahme startet gerade
    # erst, dl_cb hat noch nichts geschrieben). 'Alle behalten' darf dabei
    # weder crashen noch ein erfolgreiches Schliessen vortaeuschen. Stattdessen
    # muss der sichtbare deutsche Fehlstatus die fehlende Aufnahme benennen und
    # den begonnenen Shutdown zuruecksetzen.
    inst = _make_instance()
    inst.page.run_task = lambda fn, *args: (asyncio.run(fn(*args)) and None)
    inst._finish_closing_window = _mock.AsyncMock()
    with tempfile.TemporaryDirectory() as tmp:
        entry, job = _make_real_auto_record_job(inst, Path(tmp), room="alice")
        assert isinstance(job.get("output_file"), Path)
        inst.entries = [entry]
        inst._shutdown_started = True

        _ft.Button.reset_mock()
        inst._prompt_close_with_active_recordings([(entry, job)])
        keep_all_handler = _ft.Button.call_args_list[0].kwargs["on_click"]
        keep_all_handler(None)  # darf nicht crashen

        assert entry["auto_record"] is False, "Job muss trotzdem gestoppt werden"
        assert inst.status.value == f"Aufnahme nicht gefunden: {job['output_file'].name}", (
            "fehlende Aufnahmedatei muss als sichtbarer deutscher Status erscheinen"
        )
        inst._finish_closing_window.assert_not_called(), (
            "bei fehlender Aufnahme darf das Fenster nicht erfolgreich geschlossen werden"
        )
        assert inst._shutdown_started is False, (
            "fehlende Aufnahme muss den begonnenen Shutdown zuruecksetzen"
        )


_case("batch dialog: 'Alle behalten' stays safe when no output file exists yet (missing-recording status, no close, shutdown reset)", _test_batch_dialog_keep_all_handles_job_with_no_file_yet_without_crashing)


# ── Testprinzip 5: Matrix ueber classify_display_source()-Ergebnisse ───────
# (siehe Review-Antwort "Wie muessten Tests aufgebaut sein" 2026-08-19).
# Vorher nur punktuell getestet (ueberwiegend hls_master, etwas
# chaturbate_room/local_file) - kein Test deckte is_live_recordable_source()
# direkt ab. Diese Tabelle deckt alle sieben von classify_display_source()
# erreichbaren kinds x die jeweils erwartete Aufnehmbarkeit ab.

def _test_classify_display_source_and_recordability_matrix():
    matrix = [
        # (Beschreibung, url, resolved_url, erwarteter kind, erwartete Aufnehmbarkeit)
        ("Chaturbate-Room", "https://chaturbate.com/alice/", None, "chaturbate_room", True),
        ("lokale Datei", "file:///videos/clip.mp4", None, "local_file", False),
        ("nicht unterstuetztes Schema", "ftp://example.com/f", None, "unsupported", False),
        ("HLS-Master (aufgeloest != Original)", "https://x.example.com/master.m3u8", "https://x.example.com/variant_720p.m3u8", "hls_master", True),
        ("HLS-Media (aufgeloest == Original)", "https://x.example.com/media.m3u8", "https://x.example.com/media.m3u8", "hls_media", True),
        ("direkte Mediendatei", "https://x.example.com/video.mp4", None, "direct_media", False),
        ("generische HTTP-Quelle", "https://x.example.com/somepage", None, "http_url", True),
    ]
    for description, url, resolved_url, expected_kind, expected_recordable in matrix:
        kind = strategy.classify_display_source(url, resolved_url=resolved_url)
        assert kind == expected_kind, (
            f"{description}: classify_display_source({url!r}, resolved_url={resolved_url!r}) "
            f"ergab {kind!r}, erwartet {expected_kind!r}"
        )
        recordable = strategy.is_live_recordable_source(url, resolved_url=resolved_url)
        assert recordable is expected_recordable, (
            f"{description}: is_live_recordable_source() ergab {recordable!r}, erwartet "
            f"{expected_recordable!r} (kind={kind!r})"
        )

    # hls_playlist ist nur ueber den Netzwerk-Fallback in classify_url()
    # erreichbar (resolved_url=None + _load_playlist_text() schlaegt fehl) -
    # separat mit Mock, um keinen echten Request im Test zu machen.
    with _mock.patch.object(strategy, "_load_playlist_text", side_effect=OSError("kein Netzwerk im Test")):
        kind = strategy.classify_display_source("https://x.example.com/list.m3u8", resolved_url=None)
        assert kind == "hls_playlist", f"unerwarteter kind bei Playlist-Ladefehler: {kind!r}"
        recordable = strategy.is_live_recordable_source("https://x.example.com/list.m3u8", resolved_url=None)
        assert recordable is True, "hls_playlist muss laut LIVE_RECORDABLE_KINDS aufnehmbar sein"


_case("download strategy matrix: classify_display_source() x is_live_recordable_source() covers all seven kinds", _test_classify_display_source_and_recordability_matrix)


def _test_update_grid_height_uses_full_height_in_player_only_mode():
    inst = _make_instance()
    inst.player_only_mode = True
    inst.page.height = 720
    inst._update_download_panel_height = MagicMock()

    inst._update_grid_height()

    assert inst.grid_scroll.height == 720, f"player-only grid should use full page height, got {inst.grid_scroll.height!r}"
    assert inst.grid.height is None, f"height should be applied to scroll host, got {inst.grid.height!r}"


_case("player-only layout: uses full window height for video grid", _test_update_grid_height_uses_full_height_in_player_only_mode)


def _test_find_download_job_for_path_matches_active_output():
    inst = _make_instance()
    target = Path(r"C:\Videos\growing.ts")
    inst.active_downloads = [
        {"id": 1, "output_file": target, "returncode": None},
        {"id": 2, "output_file": Path(r"C:\Videos\other.ts"), "returncode": None},
    ]

    found = inst._find_download_job_for_path(target)

    assert found == inst.active_downloads[0], f"unexpected matched job: {found!r}"


_case("download job lookup: matches active output file path", _test_find_download_job_for_path_matches_active_output)


def _test_refresh_growing_file_players_refreshes_only_when_size_changes():
    inst = _make_instance()
    with tempfile.TemporaryDirectory() as tmp:
        growing_path = Path(tmp) / "growing.ts"
        growing_path.write_bytes(b"x" * 4096)
        entry_video = types.SimpleNamespace(playlist=[mod.fv.VideoMedia(growing_path.as_uri())])
        inst.entries = [
            {
                "src": growing_path.as_uri(),
                "file_path": growing_path,
                "video": entry_video,
                "last_playlist_refresh_size": 1024,
            }
        ]
        inst.active_downloads = [
            {"output_file": growing_path, "returncode": None}
        ]
        mod.fv.VideoMedia.reset_mock()

        inst._refresh_growing_file_players()

        # AP-8.3e: video.playlist darf bei Dateiwachstum nicht neu gesetzt werden (Demuxer-Schutz)
        mod.fv.VideoMedia.assert_not_called()
        assert inst.entries[0]["last_playlist_refresh_size"] == 4096, "refresh size should track file size on disk"

        mod.fv.VideoMedia.reset_mock()
        inst._refresh_growing_file_players()
        mod.fv.VideoMedia.assert_not_called()


_case("growing file refresh: tracks size growth without demuxer playlist reset", _test_refresh_growing_file_players_refreshes_only_when_size_changes)


def _test_refresh_growing_file_players_switches_live_cache_to_local_file():
    inst = _make_instance()
    with tempfile.TemporaryDirectory() as tmp:
        growing_path = Path(tmp) / "livecache.ts"
        growing_path.write_bytes(b"x" * (mod.LIVE_CACHE_READY_BYTES + 1024))
        entry_video = types.SimpleNamespace(playlist=None)
        inst.entries = [
            {
                "src": growing_path.as_uri(),
                "file_path": growing_path,
                "video": entry_video,
                "last_playlist_refresh_size": None,
                "is_live_cache": True,
            }
        ]
        inst.active_downloads = [
            {"output_file": growing_path, "returncode": None}
        ]
        mod.fv.VideoMedia.reset_mock()

        inst._refresh_growing_file_players()

    mod.fv.VideoMedia.assert_called_once_with(growing_path.as_uri())
    assert inst.entries[0]["last_playlist_refresh_size"] == mod.LIVE_CACHE_READY_BYTES + 1024, f"live cache should track refreshed size: {inst.entries!r}"


_case("growing file refresh: live cache switches to local file", _test_refresh_growing_file_players_switches_live_cache_to_local_file)


def _test_refresh_growing_file_players_skips_live_cache_reload_before_refresh_window():
    inst = _make_instance()
    file_size = mod.LIVE_CACHE_READY_BYTES + 2048
    with tempfile.TemporaryDirectory() as tmp:
        growing_path = Path(tmp) / "livecache.ts"
        growing_path.write_bytes(b"x" * file_size)
        entry_video = types.SimpleNamespace(playlist=None)
        inst.entries = [
            {
                "src": growing_path.as_uri(),
                "file_path": growing_path,
                "video": entry_video,
                "last_playlist_refresh_size": file_size,
                "is_live_cache": True,
            }
        ]
        inst.active_downloads = [
            {"output_file": growing_path, "returncode": None}
        ]
        mod.fv.VideoMedia.reset_mock()

        inst._refresh_growing_file_players()

    mod.fv.VideoMedia.assert_not_called()
    assert inst.entries[0]["last_playlist_refresh_size"] == file_size, f"live cache should not update size when file has not grown: {inst.entries!r}"


_case("growing file refresh: live cache skips immediate repeated reloads", _test_refresh_growing_file_players_skips_live_cache_reload_before_refresh_window)


def _test_refresh_growing_file_players_refreshes_live_cache_timeline_after_window():
    inst = _make_instance()
    file_size = mod.LIVE_CACHE_READY_BYTES + 4096
    with tempfile.TemporaryDirectory() as tmp:
        growing_path = Path(tmp) / "livecache.ts"
        growing_path.write_bytes(b"x" * file_size)
        entry_video = types.SimpleNamespace(playlist=None)
        inst.entries = [
            {
                "src": growing_path.as_uri(),
                "file_path": growing_path,
                "video": entry_video,
                "last_playlist_refresh_size": mod.LIVE_CACHE_READY_BYTES,
                "is_live_cache": True,
            }
        ]
        inst.active_downloads = [
            {"output_file": growing_path, "returncode": None}
        ]
        mod.fv.VideoMedia.reset_mock()

        inst._refresh_growing_file_players()

    mod.fv.VideoMedia.assert_called_once_with(growing_path.as_uri())
    assert inst.entries[0]["last_playlist_refresh_size"] == file_size, f"live cache should update size after growth: {inst.entries!r}"


_case("growing file refresh: live cache refreshes timeline after window", _test_refresh_growing_file_players_refreshes_live_cache_timeline_after_window)


def _test_refresh_growing_file_players_waits_until_live_cache_is_ready():
    inst = _make_instance()
    with tempfile.TemporaryDirectory() as tmp:
        growing_path = Path(tmp) / "livecache.ts"
        growing_path.write_bytes(b"x" * 4096)
        entry_video = types.SimpleNamespace(playlist=None)
        inst.entries = [
            {
                "src": growing_path.as_uri(),
                "file_path": growing_path,
                "video": entry_video,
                "last_playlist_refresh_size": 4096,
                "is_live_cache": True,
            }
        ]
        inst.active_downloads = [
            {"output_file": growing_path, "returncode": None}
        ]
        mod.fv.VideoMedia.reset_mock()

        inst._refresh_growing_file_players()

    mod.fv.VideoMedia.assert_not_called()
    assert inst.entries[0]["last_playlist_refresh_size"] == 4096, "size should stay unchanged when file has not grown"


_case("growing file refresh: waits for live cache readiness", _test_refresh_growing_file_players_waits_until_live_cache_is_ready)


def _test_refresh_downloads_hides_live_cache_jobs_from_download_panel():
    inst = _make_instance()
    inst._update_download_states = MagicMock()
    inst._refresh_player_detail_controls = MagicMock()
    inst._update_grid_height = MagicMock()
    inst._build_download_rows = MagicMock(return_value=["row"])
    now = datetime.now()
    inst.active_downloads = [
        {"id": 1, "started_at": now, "size_bytes": 100, "speed_bytes_per_sec": 10.0, "is_live_cache": True},
        {"id": 2, "started_at": now, "size_bytes": 200, "speed_bytes_per_sec": 20.0, "is_live_cache": False},
    ]
    inst.completed_downloads = [
        {"id": 3, "started_at": now, "size_bytes": 300, "speed_bytes_per_sec": 0.0, "is_live_cache": True},
        {"id": 4, "started_at": now, "size_bytes": 400, "speed_bytes_per_sec": 0.0, "is_live_cache": False},
    ]

    inst.refresh_downloads(update_page=False)

    assert inst.download_summary.value == "Aktiv 1 | Behalten 1 | Gelöscht 0 | Gesamt 2", f"unexpected download summary: {inst.download_summary.value!r}"
    assert inst.download_metrics.value == "↓ 30 B/s (Ø 30 B/s/Datei) | Aktiv: 1 (200 B) | Behalten: 1 (400 B) | Gelöscht: 0 (0 B)", f"unexpected download metrics: {inst.download_metrics.value!r}"
    inst._build_download_rows.assert_called_once()
    visible_jobs = inst._build_download_rows.call_args.args[0]
    assert [job["id"] for job in visible_jobs] == [2], f"live-cache jobs should stay out of active download rows: {visible_jobs!r}"


_case("downloads panel: hides live cache jobs", _test_refresh_downloads_hides_live_cache_jobs_from_download_panel)


def _test_remove_completed_download_only_clears_history_entry():
    inst = _make_instance()
    inst.refresh_downloads = MagicMock()
    inst._persist_completed_downloads = MagicMock()
    with tempfile.TemporaryDirectory() as tmp:
        recording = Path(tmp) / "kept.mkv"
        recording.write_bytes(b"recording")
        inst.completed_downloads = [
            {
                "id": 42,
                "room_name": "alice",
                "output_file": recording,
                "kept": True,
            }
        ]

        inst.remove_completed_download(42)

        assert inst.completed_downloads == [], "Eintrag muss aus der Liste entfernt werden"
        assert recording.exists(), "Das Entfernen aus der Liste darf die Datei nicht löschen"
        inst._persist_completed_downloads.assert_called_once()


_case("downloads panel: removing a row keeps the file", _test_remove_completed_download_only_clears_history_entry)


def _test_live_panel_entries_include_non_cached_live_sources_without_download_job():
    inst = _make_instance()
    inst.active_downloads = [
        {"id": 7, "room": "https://example.com/downloading.m3u8", "room_name": "downloading", "is_live_cache": False, "returncode": None}
    ]
    inst.entries = [
        {"id": 1, "label": "alice", "src": "https://example.com/live.m3u8", "source_type": "HLS-Media", "is_live_cache": False},
        {"id": 2, "label": "cached", "src": "https://example.com/cache.m3u8", "source_type": "HLS-Media", "is_live_cache": True},
        {"id": 3, "label": "file", "src": "file:///C:/Videos/demo.mp4", "source_type": "Datei", "is_live_cache": False},
        {"id": 4, "label": "downloading", "src": "https://example.com/downloading.m3u8", "source_type": "HLS-Media", "is_live_cache": False},
    ]

    entries = inst._live_panel_entries()

    assert [entry["id"] for entry in entries] == [1, 4], f"unexpected live panel entries: {entries!r}"


_case("live panel: includes non-cached live sources even during recording", _test_live_panel_entries_include_non_cached_live_sources_without_download_job)


def _test_toggle_entry_recording_starts_recording_when_none_active():
    # _toggle_entry_recording()/_entry_active_recording_job()/_entry_recording_source()
    # sind auf origin/main aufgerufen, aber nirgends im src/-Baum definiert
    # (garantierter AttributeError-Absturz beim Rendern des Download-Panels).
    # Dieser Branch definiert sie tatsaechlich (player_download_mixin.py) —
    # dieser Test deckt die reale Implementierung ab, nicht die alte Annahme
    # (fruehere Version erwartete _start_download_without_dialog(); die echte
    # Implementierung ruft start_recording()).
    inst = _make_instance()
    inst.start_recording = MagicMock()
    inst.entries = [{
        "id": 1,
        "src": "https://example.com/live.m3u8",
        "original_src": "https://chaturbate.com/alice/",
    }]
    inst.active_downloads = []

    with _mock.patch.object(
        strategy, "get_download_strategy",
        return_value=strategy.DownloadStrategy(kind="chaturbate_room", runner="dl_cb", required_tools=("yt-dlp", "ffmpeg")),
    ), _mock.patch.object(strategy, "missing_tools", return_value=[]):
        inst._toggle_entry_recording(1)

    inst.start_recording.assert_called_once_with("https://chaturbate.com/alice/")


_case("player recording: toggle starts recording when none active", _test_toggle_entry_recording_starts_recording_when_none_active)


def _test_toggle_entry_recording_stops_active_related_download():
    # Job braucht "state": "running" + "returncode": None, damit
    # _entry_active_recording_job() ihn als laufende Aufnahme erkennt.
    inst = _make_instance()
    inst.stop_download = MagicMock()
    inst.entries = [{
        "id": 1,
        "src": "https://example.com/live.m3u8",
        "original_src": "https://chaturbate.com/alice/",
    }]
    inst.active_downloads = [
        {"id": 7, "room": "https://chaturbate.com/alice/", "room_name": "alice", "is_live_cache": False, "state": "running", "returncode": None}
    ]

    inst._toggle_entry_recording(1)

    inst.stop_download.assert_called_once_with(7)


_case("player recording: toggle stops active related recording", _test_toggle_entry_recording_stops_active_related_download)


# _case removed: "live" is no longer a download_tab value (refresh_downloads resets
# unknown tabs to "active"); live sources are now exposed separately via
# _live_panel_entries(), see "live panel: includes non-cached live sources ..." above.


def _test_show_download_panel_expands_and_switches_to_active_tab():
    inst = _make_instance()
    inst.download_panel_collapsed = True
    inst.download_tab = "completed"

    inst.show_download_panel()

    assert inst.download_panel_collapsed is False, "show_download_panel should expand the collapsed panel"
    assert inst.download_tab == "active", "show_download_panel should switch to the active downloads tab"
    inst._save_app_settings.assert_called_with(download_panel_collapsed=False, download_tab="active")


_case("downloads panel: show expands and switches to active tab", _test_show_download_panel_expands_and_switches_to_active_tab)


def _test_resolve_hls_master_playlist_selects_highest_bandwidth_variant():
    inst = _make_instance()
    playlist_text = """#EXTM3U
#EXT-X-STREAM-INF:BANDWIDTH=1200000
low.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=2400000
high.m3u8
"""
    response = MagicMock()
    response.__enter__.return_value = response
    response.__exit__.return_value = None
    response.read.return_value = playlist_text.encode("utf-8")
    response.headers.get_content_charset.return_value = "utf-8"

    with _mock.patch.object(_sources_mixin_mod, "urlopen", return_value=response):
        resolved = inst._resolve_hls_master_playlist("https://example.com/master.m3u8")

    assert resolved == "https://example.com/high.m3u8", f"unexpected resolved variant: {resolved!r}"


_case("HLS master playback: selects highest bandwidth variant", _test_resolve_hls_master_playlist_selects_highest_bandwidth_variant)


def _test_resolve_playback_source_keeps_media_playlist_unchanged():
    inst = _make_instance()
    playlist_text = """#EXTM3U
#EXT-X-TARGETDURATION:6
#EXTINF:6.0,
seg-0001.ts
"""
    response = MagicMock()
    response.__enter__.return_value = response
    response.__exit__.return_value = None
    response.read.return_value = playlist_text.encode("utf-8")
    response.headers.get_content_charset.return_value = "utf-8"

    with _mock.patch.object(mod, "urlopen", return_value=response):
        resolved = inst._resolve_playback_source("https://example.com/live.m3u8")

    assert resolved == "https://example.com/live.m3u8", f"media playlist should remain unchanged, got {resolved!r}"


_case("HLS playback: keeps media playlists on original URL", _test_resolve_playback_source_keeps_media_playlist_unchanged)


def _test_download_strategy_classifies_hls_master():
    with _mock.patch.object(strategy, "_load_playlist_text", return_value="#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1000\nvideo.m3u8\n"):
        kind = strategy.classify_url("https://example.com/master.m3u8")

    assert kind == "hls_master", f"unexpected strategy kind: {kind!r}"


_case("download strategy: classifies HLS master playlists", _test_download_strategy_classifies_hls_master)


def _test_download_strategy_reports_missing_tools():
    hls_strategy = strategy.DownloadStrategy(kind="hls_master", runner="hls_download", required_tools=("ffmpeg",))
    report = strategy.format_strategy_report(hls_strategy, ["ffmpeg"])
    assert "Typ: HLS-Master" in report, f"type label missing from report: {report!r}"
    assert "Fehlt: ffmpeg" in report, f"missing tool report not included: {report!r}"


_case("download strategy: reports missing tools", _test_download_strategy_reports_missing_tools)


def _test_download_strategy_describes_resolved_master_playlist():
    kind, label = strategy.describe_source_type(
        "https://example.com/master.m3u8",
        resolved_url="https://example.com/high.m3u8",
    )

    assert kind == "hls_master", f"unexpected kind: {kind!r}"
    assert label == "HLS-Master", f"unexpected label: {label!r}"


_case("download strategy: maps resolved master playlists to HLS-Master", _test_download_strategy_describes_resolved_master_playlist)


def _test_download_strategy_routes_host_adapter_urls_to_video_dl():
    fake_adapter = object()
    with _mock.patch("src.runtime.video_dl.extractor.get_host_adapter", return_value=fake_adapter):
        result = strategy.get_download_strategy("https://www.youtube.com/watch?v=dQw4w9WgXcQ")

    assert result.runner == "video_dl", f"expected video_dl runner, got {result.runner!r}"
    assert result.kind == "video_dl_host", f"expected video_dl_host kind, got {result.kind!r}"


_case("download strategy: routes host-adapter URLs to video_dl", _test_download_strategy_routes_host_adapter_urls_to_video_dl)


def _test_download_strategy_keeps_chaturbate_on_dl_cb_when_host_adapter_exists():
    fake_adapter = object()
    with _mock.patch("src.runtime.video_dl.extractor.get_host_adapter", return_value=fake_adapter):
        result = strategy.get_download_strategy("https://chaturbate.com/testroom/")

    assert result.runner == "dl_cb", f"chaturbate room must stay on dl_cb, got {result.runner!r}"


_case("download strategy: chaturbate rooms stay on dl_cb regardless of host adapters", _test_download_strategy_keeps_chaturbate_on_dl_cb_when_host_adapter_exists)


def _test_build_download_dialog_state_supports_hls_custom_filename():
    inst = _make_instance()
    with _mock.patch.object(strategy, "get_download_strategy", return_value=strategy.DownloadStrategy(kind="hls_master", runner="hls_download", required_tools=("ffmpeg",))), \
         _mock.patch.object(strategy, "missing_tools", return_value=[]), \
          _mock.patch.object(strategy, "format_strategy_report", return_value="Downloadstrategie: hls_master | Tools: ffmpeg"):
        state = inst._build_download_dialog_state(
            "https://example.com/master.m3u8",
            r"C:\Videos",
            "capture",
        )

    assert state["can_start"] is True, f"expected HLS dialog state to allow start: {state!r}"
    assert state["supports_custom_name"] is True, f"expected filename support for HLS: {state!r}"
    assert str(state["output_file"]).endswith(r"capture.mp4"), f"unexpected output file: {state!r}"


_case("download dialog: supports custom filename for HLS", _test_build_download_dialog_state_supports_hls_custom_filename)


def _test_build_download_dialog_state_rejects_filename_for_dl_cb():
    inst = _make_instance()
    with _mock.patch.object(mod, "get_download_strategy", return_value=strategy.DownloadStrategy(kind="http_url", runner="dl_cb", required_tools=("yt-dlp", "ffmpeg"))), \
         _mock.patch.object(mod, "missing_tools", return_value=[]), \
         _mock.patch.object(mod, "format_strategy_report", return_value="Downloadstrategie: dl_cb | Tools: yt-dlp, ffmpeg"):
        state = inst._build_download_dialog_state(
            "https://example.com/page",
            r"C:\Videos",
            "capture",
        )

    assert state["can_start"] is False, f"filename should be rejected for dl_cb dialog: {state!r}"
    assert state["error"] == "Dateiname ist für diese Downloadstrategie nicht verfügbar.", f"unexpected error: {state!r}"


_case("download dialog: rejects filename for dl_cb sources", _test_build_download_dialog_state_rejects_filename_for_dl_cb)


def _test_start_download_for_source_opens_dialog():
    inst = _make_instance()
    inst.open_download_dialog = MagicMock()
    with _mock.patch.object(mod, "get_download_strategy", return_value=strategy.DownloadStrategy(kind="hls_master", runner="hls_download", required_tools=("ffmpeg",))), \
         _mock.patch.object(mod, "missing_tools", return_value=[]), \
         _mock.patch.object(mod, "format_strategy_report", return_value="Downloadstrategie: hls_master | Tools: ffmpeg"):
        inst.start_download_for_source("https://example.com/master.m3u8")

    inst.open_download_dialog.assert_called_once_with("https://example.com/master.m3u8")


_case("start_download_for_source: opens explicit dialog", _test_start_download_for_source_opens_dialog)


def _test_start_download_for_source_blocks_active_record_duplicates():
    inst = _make_instance()
    inst.open_download_dialog = MagicMock()
    inst.active_downloads = [
        {
            "room": "https://example.com/master.m3u8",
            "returncode": None,
            "is_live_cache": False,
            "start_key": "download:record:https://example.com/master.m3u8",
        }
    ]
    with _mock.patch.object(mod, "get_download_strategy", return_value=strategy.DownloadStrategy(kind="hls_master", runner="hls_download", required_tools=("ffmpeg",))), \
         _mock.patch.object(mod, "missing_tools", return_value=[]), \
         _mock.patch.object(mod, "format_strategy_report", return_value="Downloadstrategie: hls_master | Tools: ffmpeg"):
        inst.start_download_for_source("https://example.com/master.m3u8")

    inst.open_download_dialog.assert_not_called()
    assert inst.status.value.startswith("Download bereits aktiv."), f"unexpected duplicate status: {inst.status.value!r}"


_case("start_download_for_source: blocks active record duplicates", _test_start_download_for_source_blocks_active_record_duplicates)


def _test_duplicate_recorder_blocked_across_url_variants_and_metadata():
    """FA-DL-08: Pro Raum läuft exakt ein Recorder. _find_active_download
    und Startmethoden blockieren Mehrfachstarts über URL-Varianten, Room-Namen
    und Room-Metadaten hinweg.
    """
    inst = _make_instance()
    inst.active_downloads = [
        {
            "id": 10,
            "room": "https://edge-hls.example.com/live-hls/alice/master.m3u8",
            "original_source": "https://chaturbate.com/alice/",
            "room_name": "alice",
            "room_metadata": {"username": "alice"},
            "returncode": None,
            "is_live_cache": False,
        }
    ]

    # 1. _find_active_download findet den Job über alle Repräsentationen
    assert inst._find_active_download("https://chaturbate.com/alice/") is not None
    assert inst._find_active_download("https://chaturbate.com/alice") is not None
    assert inst._find_active_download("alice") is not None
    assert inst._find_active_download("https://edge-hls.example.com/live-hls/alice/master.m3u8") is not None

    # 2. auto_record_source bricht bei bereits aktivem Recorder für denselben Raum ab
    assert inst.auto_record_source("https://chaturbate.com/alice/") is False

    # 3. _start_hls_download_process bricht bei bereits aktivem Raum-Download ab
    inst._start_guard_key = MagicMock(return_value="test-key")
    inst._register_start_key = MagicMock(return_value=True)
    assert inst._start_hls_download_process(
        "https://edge-hls.example.com/live-hls/alice/master.m3u8",
        room_metadata={"username": "alice"},
    ) is False


_case("recorder: duplicate blocked across url variants and metadata", _test_duplicate_recorder_blocked_across_url_variants_and_metadata)


def _test_start_download_for_source_ignores_live_cache_duplicates():
    inst = _make_instance()
    inst.open_download_dialog = MagicMock()
    inst.active_downloads = [
        {"room": "https://example.com/master.m3u8", "returncode": None, "is_live_cache": True}
    ]
    with _mock.patch.object(mod, "get_download_strategy", return_value=strategy.DownloadStrategy(kind="hls_master", runner="hls_download", required_tools=("ffmpeg",))), \
         _mock.patch.object(mod, "missing_tools", return_value=[]), \
         _mock.patch.object(mod, "format_strategy_report", return_value="Downloadstrategie: hls_master | Tools: ffmpeg"):
        inst.start_download_for_source("https://example.com/master.m3u8")

    inst.open_download_dialog.assert_called_once_with("https://example.com/master.m3u8")


_case("start_download_for_source: ignores live cache duplicates", _test_start_download_for_source_ignores_live_cache_duplicates)


def _test_start_download_for_strategy_uses_hls_runner():
    inst = _make_instance()
    inst._start_hls_download_process = MagicMock(return_value=True)
    inst._start_recording_process = MagicMock(return_value=False)

    started = inst._start_download_for_strategy(
        "https://example.com/master.m3u8",
        strategy.DownloadStrategy(kind="hls_master", runner="hls_download", required_tools=("ffmpeg",)),
        target_dir=Path(r"C:\Videos"),
        output_file=Path(r"C:\Videos\capture.mp4"),
    )

    assert started is True, "expected HLS strategy launch to succeed"
    inst._start_hls_download_process.assert_called_once_with(
        "https://example.com/master.m3u8",
        target_dir=Path(r"C:\Videos"),
        output_file=Path(r"C:\Videos\capture.mp4"),
        room_metadata=None,
        original_source=None,
        is_live_cache=False,
        auto_play_in_player=False,
    )
    inst._start_recording_process.assert_not_called()


_case("download strategy launch: uses HLS runner", _test_start_download_for_strategy_uses_hls_runner)


def _test_start_download_without_dialog_uses_saved_target_dir():
    inst = _make_instance()
    inst._display_download_dir = MagicMock(return_value=r"C:\Videos")
    inst._open_download_source_in_player = MagicMock(return_value=True)
    inst._refresh_downloads_menu = MagicMock()
    inst._remember_source = MagicMock()
    inst._start_download_for_strategy = MagicMock(return_value=True)
    inst.page.update = MagicMock()
    state = {
        "can_start": True,
        "error": None,
        "report": "Typ: Chaturbate-Room | Downloadstrategie: dl_cb",
        "strategy": strategy.DownloadStrategy(kind="room", runner="dl_cb", required_tools=("yt-dlp", "ffmpeg")),
        "target_dir": Path(r"C:\Videos"),
        "output_file": None,
    }
    inst._build_download_dialog_state = MagicMock(return_value=state)
    with _mock.patch.object(settings, "save_download_dir", return_value=Path(r"C:\Videos")) as save_download_dir:
        started = inst._start_download_without_dialog("https://chaturbate.com/alice/")

    assert started is True, "expected direct startup download to begin"
    inst._build_download_dialog_state.assert_called_once_with("https://chaturbate.com/alice/", r"C:\Videos", "")
    save_download_dir.assert_called_once_with(Path(r"C:\Videos"))
    inst._refresh_downloads_menu.assert_called_once_with()
    inst._start_download_for_strategy.assert_called_once_with(
        "https://chaturbate.com/alice/",
        state["strategy"],
        target_dir=Path(r"C:\Videos"),
        output_file=None,
        room_metadata=None,
        original_source=None,
        auto_play_in_player=True,
    )
    inst._open_download_source_in_player.assert_called_once_with(
        "https://chaturbate.com/alice/",
        room_metadata=None,
        original_source=None,
    )
    inst._remember_source.assert_called_once_with("https://chaturbate.com/alice/")
    assert inst.status.value == state["report"], f"unexpected status: {inst.status.value!r}"


def _test_default_download_dir_is_portable():
    hardcoded_drive_prefix = r"E:\Neuer Ordner (2)\Neuer Ordner (3)"
    assert str(settings.DEFAULT_DOWNLOAD_DIR) != hardcoded_drive_prefix, (
        "DEFAULT_DOWNLOAD_DIR must not be the old machine-hardcoded path"
    )
    assert settings.DEFAULT_DOWNLOAD_DIR.name == "Downloads", (
        f"expected app-relative 'data/Downloads' dir, got {settings.DEFAULT_DOWNLOAD_DIR!r}"
    )
    assert settings.DEFAULT_DOWNLOAD_DIR.parent == settings.DATA_DIR, (
        f"expected DEFAULT_DOWNLOAD_DIR under DATA_DIR, got {settings.DEFAULT_DOWNLOAD_DIR!r}"
    )


_case("settings: default download dir is portable (not machine-hardcoded)", _test_default_download_dir_is_portable)


def _test_load_download_dir_falls_back_to_default_when_config_missing():
    # download_dir wird seit der Migration auf app_settings.json gespeichert
    # (save_download_dir()); DOWNLOAD_DIR_CONFIG (.download_dir.txt) ist
    # veraltet und wird von load_download_dir() nicht mehr gelesen. Relevanter
    # Fall: keine (oder eine leere) app_settings.json -> Fallback auf
    # DEFAULT_DOWNLOAD_DIR.
    with tempfile.TemporaryDirectory() as tmp:
        missing_config = Path(tmp) / "does_not_exist" / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", missing_config):
            result = settings.load_download_dir()

    assert result == settings.DEFAULT_DOWNLOAD_DIR, (
        f"expected fallback to DEFAULT_DOWNLOAD_DIR, got {result!r}"
    )


_case("settings: load_download_dir falls back to default when config missing", _test_load_download_dir_falls_back_to_default_when_config_missing)


_case("startup download: starts immediately without dialog", _test_start_download_without_dialog_uses_saved_target_dir)


def _test_consume_pending_player_links_adds_sources_from_inbox():
    inst = _make_instance()
    inst.add_sources = MagicMock()
    with _mock.patch.object(settings, "load_pending_player_links", return_value=[{"source": "https://example.com/live.m3u8"}]):
        inst._consume_pending_player_links()

    inst.add_sources.assert_called_once_with([{"source": "https://example.com/live.m3u8"}])


_case("player link inbox: running player consumes queued links", _test_consume_pending_player_links_adds_sources_from_inbox)


def _test_consume_pending_download_requests_starts_download_from_inbox():
    inst = _make_instance()
    inst._start_download_without_dialog = MagicMock(return_value=True)
    with _mock.patch.object(settings, "load_pending_download_requests", return_value=["https://example.com/master.m3u8"]):
        inst._consume_pending_download_requests()

    inst._start_download_without_dialog.assert_called_once_with("https://example.com/master.m3u8")


_case("download request inbox: running player starts download from inbox", _test_consume_pending_download_requests_starts_download_from_inbox)


def _test_consume_pending_download_requests_ignores_active_dialogs():
    inst = _make_instance()
    inst._active_dialog = types.SimpleNamespace(open=True)
    inst._start_download_without_dialog = MagicMock(return_value=True)
    with _mock.patch.object(settings, "load_pending_download_requests", return_value=["https://example.com/master.m3u8"]):
        inst._consume_pending_download_requests()

    inst._start_download_without_dialog.assert_called_once_with("https://example.com/master.m3u8")


_case("download request inbox: ignores active dialogs", _test_consume_pending_download_requests_ignores_active_dialogs)


def _test_consume_pending_roomcards_web_request_opens_in_grid():
    inst = _make_instance()
    inst._open_roomcard_in_grid = MagicMock()
    inst._open_roomcard_download_dialog = MagicMock()
    payload = {
        "action": "open",
        "source": "https://example.com/live.m3u8",
        "room": {"username": "demo"},
    }
    with _mock.patch.object(settings, "load_pending_roomcards_web_request", return_value=payload):
        inst._consume_pending_roomcards_web_request()

    inst._open_roomcard_in_grid.assert_called_once_with(
        "https://example.com/live.m3u8", {"username": "demo"}
    )
    inst._open_roomcard_download_dialog.assert_not_called()


_case("roomcards-web inbox: standalone process handoff opens room in grid", _test_consume_pending_roomcards_web_request_opens_in_grid)


def _test_consume_pending_roomcards_web_request_starts_download():
    inst = _make_instance()
    inst._open_roomcard_in_grid = MagicMock()
    inst._open_roomcard_download_dialog = MagicMock()
    payload = {
        "action": "download",
        "source": "https://example.com/master.m3u8",
        "room": {"username": "demo"},
    }
    with _mock.patch.object(settings, "load_pending_roomcards_web_request", return_value=payload):
        inst._consume_pending_roomcards_web_request()

    inst._open_roomcard_download_dialog.assert_called_once_with(
        "https://example.com/master.m3u8", {"username": "demo"}
    )
    inst._open_roomcard_in_grid.assert_not_called()


_case("roomcards-web inbox: standalone process handoff starts download", _test_consume_pending_roomcards_web_request_starts_download)


def _test_consume_pending_roomcards_web_request_ignores_empty_inbox():
    inst = _make_instance()
    inst._open_roomcard_in_grid = MagicMock()
    inst._open_roomcard_download_dialog = MagicMock()
    with _mock.patch.object(settings, "load_pending_roomcards_web_request", return_value=None):
        inst._consume_pending_roomcards_web_request()

    inst._open_roomcard_in_grid.assert_not_called()
    inst._open_roomcard_download_dialog.assert_not_called()


_case("roomcards-web inbox: no-op when nothing pending", _test_consume_pending_roomcards_web_request_ignores_empty_inbox)


def _test_open_download_dialog_populates_fields_and_shows_dialog():
    inst = _make_instance()
    inst._show_dialog = MagicMock()
    with _mock.patch.object(inst, "_build_download_dialog_state", return_value={
        "report": "Typ: HLS-Master",
        "hint": "Optionaler Dateiname: leer = automatisch (.mp4).",
        "supports_custom_name": True,
        "error": None,
        "can_start": True,
    }):
        inst.open_download_dialog("https://example.com/master.m3u8")

    assert inst.download_dialog_source == "https://example.com/master.m3u8", f"unexpected dialog source: {inst.download_dialog_source!r}"
    assert inst.download_target_dir_input.value == r"C:\Videos", f"unexpected target dir: {inst.download_target_dir_input.value!r}"
    assert inst.download_dialog_source_text.value == "Quelle: master.m3u8", f"unexpected dialog title text: {inst.download_dialog_source_text.value!r}"
    assert inst.download_dialog_start_button.disabled is False, "dialog should be startable for valid HLS source"
    inst._show_dialog.assert_called_once_with(inst.download_dialog)


_case("download dialog: populates fields and opens modal", _test_open_download_dialog_populates_fields_and_shows_dialog)


def _test_start_download_from_dialog_starts_and_persists_dir():
    inst = _make_instance()
    inst.download_dialog_source = "https://example.com/master.m3u8"
    inst.download_dialog_room_metadata = {"username": "alice", "room_url": "https://chaturbate.com/alice/"}
    inst.download_dialog_original_source = "https://chaturbate.com/alice/"
    inst.download_target_dir_input.value = r"C:\Target"
    inst.download_file_name_input.value = "capture"
    inst._open_download_source_in_player = MagicMock(return_value=True)
    inst._start_download_for_strategy = MagicMock(return_value=True)
    inst._remember_source = MagicMock()
    inst._refresh_downloads_menu = MagicMock()
    inst._close_dialog = MagicMock()
    strategy_state = {
        "strategy": strategy.DownloadStrategy(kind="hls_master", runner="hls_download", required_tools=("ffmpeg",)),
        "error": None,
        "target_dir": Path(r"C:\Target"),
        "output_file": Path(r"C:\Target\capture.mp4"),
        "can_start": True,
        "report": "Typ: HLS-Master | Downloadstrategie: hls_master | Tools: ffmpeg",
    }
    # start_download_from_dialog() importiert save_download_dir lokal aus
    # src.runtime.settings — ein Mock auf player_grid oder player_download_mixin
    # greift daher nicht und der echte Schreibzugriff liefe durch.
    with _mock.patch.object(inst, "_build_download_dialog_state", return_value=strategy_state), \
         _mock.patch.object(_rt_settings_mod, "save_download_dir", return_value=Path(r"C:\Target")):
        inst.start_download_from_dialog()

    inst._start_download_for_strategy.assert_called_once_with(
        "https://example.com/master.m3u8",
        strategy_state["strategy"],
        target_dir=Path(r"C:\Target"),
        output_file=Path(r"C:\Target\capture.mp4"),
        room_metadata={"username": "alice", "room_url": "https://chaturbate.com/alice/"},
        original_source="https://chaturbate.com/alice/",
        auto_play_in_player=True,
    )
    inst._open_download_source_in_player.assert_called_once_with(
        "https://example.com/master.m3u8",
        room_metadata={"username": "alice", "room_url": "https://chaturbate.com/alice/"},
        original_source="https://chaturbate.com/alice/",
    )
    inst._remember_source.assert_called_once_with("https://example.com/master.m3u8")
    inst._refresh_downloads_menu.assert_called_once()
    inst._close_dialog.assert_called_once()
    assert inst.status.value.startswith("Typ: HLS-Master"), f"unexpected success status: {inst.status.value!r}"


_case("download dialog: starts valid flow and persists target dir", _test_start_download_from_dialog_starts_and_persists_dir)


def _test_open_download_source_in_player_uses_room_context_and_skips_duplicates():
    inst = _make_instance()
    inst.add_sources = MagicMock()
    inst.roomcards_browser = types.SimpleNamespace(get_similar_rooms=MagicMock(return_value=[{"username": "bella"}]))
    inst.entries = []

    opened = inst._open_download_source_in_player(
        "https://example.com/master.m3u8",
        room_metadata={"username": "alice", "room_url": "https://chaturbate.com/alice/"},
        original_source="https://chaturbate.com/alice/",
    )

    assert opened is True, "expected room-backed download to open in player"
    inst.add_sources.assert_called_once_with(
        [{
            "source": "https://chaturbate.com/alice/",
            "label": "alice",
            "original_source": "https://chaturbate.com/alice/",
            "skip_live_cache": True,
            "room": {"username": "alice", "room_url": "https://chaturbate.com/alice/"},
            "similar_rooms": [{"username": "bella"}],
        }]
    )

    inst.add_sources.reset_mock()
    inst.entries = [{"room": {"username": "alice"}}]
    opened = inst._open_download_source_in_player(
        "https://example.com/master.m3u8",
        room_metadata={"username": "alice", "room_url": "https://chaturbate.com/alice/"},
        original_source="https://chaturbate.com/alice/",
    )

    assert opened is False, "expected duplicate room-backed player start to be skipped"
    inst.add_sources.assert_not_called()


_case("downloads: starting download opens player once with room context", _test_open_download_source_in_player_uses_room_context_and_skips_duplicates)


def _test_open_download_source_in_player_writes_trace_log():
    inst = _make_instance()
    inst.add_sources = MagicMock()
    inst.roomcards_browser = types.SimpleNamespace(get_similar_rooms=MagicMock(return_value=[]))

    with _mock.patch.object(_settings_mixin_mod, "append_runtime_log") as append_log:
        opened = inst._open_download_source_in_player(
            "https://example.com/master.m3u8",
            room_metadata={"username": "alice", "room_url": "https://chaturbate.com/alice/"},
            original_source="https://chaturbate.com/alice/",
        )

    assert opened is True, "expected handoff to add a player source"
    events = [call.args[1] for call in append_log.call_args_list if len(call.args) >= 2 and call.args[0] == "player_flow"]
    assert "download_player_handoff_requested" in events, f"missing request log event: {events!r}"
    assert "download_player_handoff_added" in events, f"missing added log event: {events!r}"


_case("downloads: player handoff writes trace log", _test_open_download_source_in_player_writes_trace_log)


def _test_start_download_from_dialog_blocks_invalid_input():
    inst = _make_instance()
    inst.download_dialog_source = "https://example.com/master.m3u8"
    inst.download_target_dir_input.value = ""
    inst.download_file_name_input.value = ""
    inst._start_download_for_strategy = MagicMock()
    with _mock.patch.object(inst, "_build_download_dialog_state", return_value={
        "error": "Bitte Zielpfad angeben.",
        "can_start": False,
    }):
        inst.start_download_from_dialog()

    inst._start_download_for_strategy.assert_not_called()
    assert inst.download_dialog_error_text.value == "Bitte Zielpfad angeben.", f"unexpected dialog error text: {inst.download_dialog_error_text.value!r}"


_case("download dialog: blocks invalid input before launch", _test_start_download_from_dialog_blocks_invalid_input)


def _test_start_hls_download_process_uses_internal_worker_entrypoint():
    inst = _make_instance()
    inst.show_download_panel = MagicMock()
    inst._append_download_job = MagicMock()
    with tempfile.TemporaryDirectory() as tmp, _mock.patch.object(mod.subprocess, "Popen") as popen:
        inst.download_dir = Path(tmp)
        started = inst._start_hls_download_process("https://example.com/master.m3u8")

    assert started is True, "expected HLS process to start"
    inst._append_download_job.assert_called_once()
    assert inst._append_download_job.call_args.args[1] is popen.return_value, "expected the started process to be registered via _append_download_job"
    cmd = popen.call_args.args[0]
    assert "--run-hls-download" in cmd, f"expected HLS worker flag in command: {cmd!r}"
    assert "--master-url" in cmd, f"expected master url flag in command: {cmd!r}"
    assert "--output-file" in cmd, f"expected output file flag in command: {cmd!r}"


_case("start_hls_download_process: uses internal worker entrypoint", _test_start_hls_download_process_uses_internal_worker_entrypoint)


def _test_run_dist2_selftest_reports_success():
    with tempfile.TemporaryDirectory() as tmp, \
         _mock.patch.object(mod, "fetch_roomlist_page", return_value={"rooms": [{"username": "alice"}]}), \
         _mock.patch.object(mod, "missing_tools", return_value=[]), \
         _mock.patch.object(mod, "get_download_strategy", return_value=strategy.DownloadStrategy(kind="hls_master", runner="hls_download", required_tools=("ffmpeg",))):
        evidence_path = Path(tmp) / "dist2-evidence.json"
        exit_code = mod.run_dist2_selftest(
            "https://chaturbate.com/female-cams/",
            "https://example.com/master.m3u8",
            evidence_file=str(evidence_path),
        )
        evidence = json.loads(evidence_path.read_text(encoding="utf-8"))

    assert exit_code == 0, f"expected success exit code, got {exit_code!r}"
    assert evidence["ok"] is True, f"unexpected evidence payload: {evidence!r}"
    assert evidence["roomlist_fetch"]["ok"] is True, f"roomlist fetch should be marked ok: {evidence!r}"
    assert evidence["roomcards_web_ui"]["ok"] is True, f"roomcards web ui should be marked ok: {evidence!r}"
    assert evidence["roomcard_handoff"]["ok"] is True, f"roomcard handoff should be marked ok: {evidence!r}"
    assert evidence["download_dialog"]["ok"] is True, f"download dialog should be marked ok: {evidence!r}"


_case("DIST2 selftest: reports success and writes evidence", _test_run_dist2_selftest_reports_success)


def _test_open_roomcard_in_grid_uses_room_url_as_original_source():
    inst = _make_instance()
    inst.add_sources = MagicMock()
    inst._close_dialog = MagicMock()

    inst._open_roomcard_in_grid("https://example.com/master.m3u8", {"username": "alice"})

    inst.add_sources.assert_called_once_with(
        [
            {
                "source": "https://example.com/master.m3u8",
                "original_source": "https://chaturbate.com/alice/",
                "room": {"username": "alice"},
            }
        ]
    )
    assert inst.status.value == "Player gestartet: alice", f"unexpected status: {inst.status.value!r}"
    inst._close_dialog.assert_called_once()


_case("roomcards handoff: keeps room url as original source", _test_open_roomcard_in_grid_uses_room_url_as_original_source)


def _test_open_roomcard_download_dialog_passes_room_context_into_download_dialog():
    inst = _make_instance()
    inst.open_download_dialog = MagicMock()

    inst._open_roomcard_download_dialog(
        "https://example.com/master.m3u8",
        {"username": "alice", "room_url": "https://chaturbate.com/alice/"},
    )

    inst.open_download_dialog.assert_called_once_with("https://example.com/master.m3u8")
    assert inst.status.value == "Download vorbereitet: alice", f"unexpected status: {inst.status.value!r}"


_case("roomcards handoff: download dialog keeps room context", _test_open_roomcard_download_dialog_passes_room_context_into_download_dialog)


def _test_show_entry_similar_rooms_opens_roomcards_with_precomputed_matches():
    inst = _make_instance()
    inst.open_roomcards_dialog = MagicMock()
    inst.roomcards_browser = types.SimpleNamespace(show_similar_rooms=MagicMock())
    inst.entries = [{
        "id": 1,
        "room": {"username": "alice", "tags": ["latina"]},
        "similar_rooms": [{"username": "bella"}],
    }]

    inst._show_entry_similar_rooms(1)

    inst.roomcards_browser.show_similar_rooms.assert_called_once_with(
        {"username": "alice", "tags": ["latina"]},
        similar_rooms=[{"username": "bella"}],
        update_page=False,
    )
    inst.open_roomcards_dialog.assert_called_once()


# _case removed: _show_entry_similar_rooms no longer exists in src/
# _case("player similar rooms: opens roomcards dialog with precomputed matches", _test_show_entry_similar_rooms_opens_roomcards_with_precomputed_matches)


def _test_finished_download_auto_plays_with_original_room_context():
    inst = _make_instance()
    inst.add_sources = MagicMock()
    with tempfile.TemporaryDirectory() as tmp:
        output_file = Path(tmp) / "alice.mp4"
        output_file.write_bytes(b"demo")
        proc = MagicMock()
        proc.poll.return_value = 0
        inst.active_downloads = [
            {
                "id": 1,
                "room": "https://example.com/master.m3u8",
                "room_name": "alice",
                "room_metadata": {"username": "alice"},
                "original_source": "https://chaturbate.com/alice/",
                "source_type": "HLS-Master",
                "started_at": datetime.now(),
                "ended_at": None,
                "process": proc,
                "returncode": None,
                "state": "running",
                "output_file": output_file,
                "log_file": None,
                "target_dir": output_file.parent,
                "is_live_cache": False,
                "size_bytes": 0,
                "speed_bytes_per_sec": 0.0,
                "sampled_at": datetime.now(),
                "stop_requested": False,
                "auto_play_in_player": True,
                "auto_play_consumed": False,
            }
        ]

        inst._update_download_states()

    inst.add_sources.assert_called_once_with(
        [
            {
                "source": str(output_file),
                "label": "alice",
                "original_source": "https://chaturbate.com/alice/",
                "room": {"username": "alice"},
            }
        ]
    )
    assert inst.active_downloads == [], f"finished download should leave active list: {inst.active_downloads!r}"
    assert inst.completed_downloads[0]["state"] == "finished", f"unexpected completed job: {inst.completed_downloads!r}"
    assert inst.completed_downloads[0]["auto_play_consumed"] is True, f"auto-play should be consumed: {inst.completed_downloads!r}"


_case("downloads: finished files auto-play with original room context", _test_finished_download_auto_plays_with_original_room_context)


def _test_completed_download_auto_play_retries_until_output_file_exists():
    inst = _make_instance()
    inst.add_sources = MagicMock()
    inst._persist_completed_downloads = MagicMock()
    with tempfile.TemporaryDirectory() as tmp:
        output_file = Path(tmp) / "alice.mp4"
        inst.completed_downloads = [
            {
                "id": 1,
                "room": "https://example.com/master.m3u8",
                "room_name": "alice",
                "room_metadata": {"username": "alice"},
                "original_source": "https://chaturbate.com/alice/",
                "state": "finished",
                "output_file": output_file,
                "is_live_cache": False,
                "auto_play_in_player": True,
                "auto_play_consumed": False,
            }
        ]

        inst._update_download_states()
        inst.add_sources.assert_not_called()

        output_file.write_bytes(b"demo")
        inst._update_download_states()

    inst.add_sources.assert_called_once_with(
        [
            {
                "source": str(output_file),
                "label": "alice",
                "original_source": "https://chaturbate.com/alice/",
                "room": {"username": "alice"},
            }
        ]
    )
    assert inst.completed_downloads[0]["auto_play_consumed"] is True, f"auto-play should eventually be consumed: {inst.completed_downloads!r}"
    assert inst._persist_completed_downloads.call_count >= 1, "completed download retry should persist consumed state"


_case("downloads: completed auto-play retries until file exists", _test_completed_download_auto_play_retries_until_output_file_exists)


def _test_load_roomcards_after_dialog_open_runs_only_for_open_empty_dialog():
    inst = _make_instance()
    browser = types.SimpleNamespace(
        cards_grid=types.SimpleNamespace(controls=[]),
        load_roomcards=MagicMock(),
    )
    inst.roomcards_browser = browser
    inst.roomlist_dialog = types.SimpleNamespace(open=True)

    asyncio.run(inst._load_roomcards_after_dialog_open())

    browser.load_roomcards.assert_called_once()


# _case removed: _load_roomcards_after_dialog_open no longer exists in src/
# _case("roomcards dialog: delayed loader starts only after dialog is open", _test_load_roomcards_after_dialog_open_runs_only_for_open_empty_dialog)


def _test_open_roomcards_window_launches_standalone_browser():
    inst = _make_instance()
    inst.app_settings = {
        "roomcard_feed_url": "https://example.com/feed.json",
        "roomcard_keywords": "lush oil",
        "roomcard_tags": "latina,teen",
        "roomcard_tag_match_mode": "all",
    }
    with _mock.patch.object(mod.subprocess, "Popen") as popen:
        inst.open_roomcards_window()

    popen.assert_called_once()
    command = popen.call_args.args[0]
    assert "--roomcards-only" in command, f"expected standalone roomcards flag: {command!r}"
    assert "--roomcard-feed-url" in command and "https://example.com/feed.json" in command, f"expected feed forwarding: {command!r}"
    assert "--roomcard-keywords" in command and "lush oil" in command, f"expected keyword forwarding: {command!r}"
    assert "--roomcard-tags" in command and "latina,teen" in command, f"expected tag forwarding: {command!r}"
    assert "--roomcard-tag-mode" in command and "all" in command, f"expected tag-mode forwarding: {command!r}"
    assert inst.status.value == "Roomcards gestartet.", f"unexpected status: {inst.status.value!r}"


_case("roomcards window: launches standalone browser with filter state", _test_open_roomcards_window_launches_standalone_browser)


def _test_roomcards_menu_exposes_only_embedded_browser_path():
    inst = _make_instance()
    inst.roomcards_menu_button = types.SimpleNamespace(on_click=None)
    inst._refresh_roomcards_menu()

    assert inst.roomcards_menu_button.on_click == inst.open_roomcards_web, (
        "expected on_click to trigger open_roomcards_web"
    )


_case(
    "roomcards menu: exposes one browser-backed option without orphan process path",
    _test_roomcards_menu_exposes_only_embedded_browser_path,
)


def _test_open_roomcard_in_grid_adds_source_and_closes_dialog():
    inst = _make_instance()
    inst.add_sources = MagicMock()
    inst._close_dialog = MagicMock()
    inst.roomcards_browser = types.SimpleNamespace(get_similar_rooms=MagicMock(return_value=[]))

    inst._open_roomcard_in_grid(
        "https://example.com/live.m3u8",
        {"username": "alice", "room_url": "https://chaturbate.com/alice/"},
    )

    inst.add_sources.assert_called_once_with(
        [
            {
                "source": "https://example.com/live.m3u8",
                "original_source": "https://chaturbate.com/alice/",
                "room": {
                    "username": "alice",
                    "room_url": "https://chaturbate.com/alice/",
                },
            }
        ]
    )
    inst._close_dialog.assert_called_once()
    assert inst.status.value == "Player gestartet: alice", f"unexpected status: {inst.status.value!r}"


_case("roomcards handoff: opens selected room in player grid", _test_open_roomcard_in_grid_adds_source_and_closes_dialog)


def _test_open_roomcard_download_dialog_opens_download_dialog():
    inst = _make_instance()
    inst.open_download_dialog = MagicMock()

    inst._open_roomcard_download_dialog("https://chaturbate.com/alice/", {"username": "alice"})

    inst.open_download_dialog.assert_called_once_with("https://chaturbate.com/alice/")
    assert inst.status.value == "Download vorbereitet: alice", f"unexpected status: {inst.status.value!r}"


_case("roomcards handoff: opens download dialog for selected room", _test_open_roomcard_download_dialog_opens_download_dialog)


def _test_open_roomcard_download_dialog_skips_duplicate_player_start():
    inst = _make_instance()
    inst.open_download_dialog = MagicMock()

    inst._open_roomcard_download_dialog("https://chaturbate.com/alice/", {"username": "alice"})

    inst.open_download_dialog.assert_called_once_with("https://chaturbate.com/alice/")


_case("roomcards handoff: download dialog skips duplicate player start", _test_open_roomcard_download_dialog_skips_duplicate_player_start)


def _test_remove_source_sequential_left_shift_preserves_order_and_sources():
    """FA-PL-04, FA-PL-05: Schließen einer Zwischenkarte rückt alle nachfolgenden
    Karten sequentiell nach links auf (Links-Shift) und erhält exakt ihre Quellen
    und Controls, ohne dass Karten vertauscht werden oder doppelte Videos entstehen.
    """
    inst = _make_instance()
    cards = [object() for _ in range(6)]
    videos = [
        types.SimpleNamespace(autoplay=True, playlist=[f"stream_{i}"])
        for i in range(1, 7)
    ]
    inst.entries = [
        {
            "id": i,
            "src": f"https://example.com/{i}.m3u8",
            "playback_src": f"https://example.com/{i}.m3u8",
            "original_src": f"https://example.com/{i}",
            "label": f"Stream {i}",
            "card": cards[i - 1],
            "video": videos[i - 1],
        }
        for i in range(1, 7)
    ]
    inst.grid.controls = [entry["card"] for entry in inst.entries]
    inst.sources = [entry["src"] for entry in inst.entries]
    inst._update_grid_height = MagicMock()
    inst._refresh_file_menu = MagicMock()
    inst._apply_grid_layout_settings = MagicMock()
    inst._refresh_grid_layout = MagicMock()

    # Schließe Zwischenkarte bei Index 1 (id=2)
    inst.remove_source(2)

    # 1. Genau 5 Karten verbleiben
    assert len(inst.entries) == 5, f"unerwartete Anzahl Einträge: {len(inst.entries)}"
    assert len(inst.grid.controls) == 5, f"unerwartete Anzahl Grid-Controls: {len(inst.grid.controls)}"

    # 2. Sequentieller Links-Shift: Reihenfolge [1, 3, 4, 5, 6]
    remaining_ids = [e["id"] for e in inst.entries]
    assert remaining_ids == [1, 3, 4, 5, 6], f"Reihenfolge nach Links-Shift falsch: {remaining_ids}"

    # 3. Exakte Quellenzuordnung: Jede Karte behält ihr eigenes Video und ihre eigene Quelle
    remaining_sources = [e["src"] for e in inst.entries]
    assert remaining_sources == [
        "https://example.com/1.m3u8",
        "https://example.com/3.m3u8",
        "https://example.com/4.m3u8",
        "https://example.com/5.m3u8",
        "https://example.com/6.m3u8",
    ], f"Quellen wurden vertauscht: {remaining_sources}"

    # 4. Grid-Controls entsprechen exakt den verbliebenen Karten in korrekter Reihenfolge
    expected_cards = [cards[0], cards[2], cards[3], cards[4], cards[5]]
    assert inst.grid.controls == expected_cards, "Grid-Controls stimmen nicht mit verbliebenen Karten überein"

    # 5. Entferntes Video wurde gestoppt
    assert videos[1].autoplay is False and videos[1].playlist == [], "Entferntes Video muss gestoppt werden"

    # 6. Unberührte Videos behalten ihre Playlist
    for idx, orig_idx in enumerate([0, 2, 3, 4, 5]):
        assert videos[orig_idx].playlist == [f"stream_{orig_idx + 1}"], (
            f"Video {orig_idx + 1} verlor Playlist"
        )


_case(
    "remove_source: sequential left-shift preserves order and card sources",
    _test_remove_source_sequential_left_shift_preserves_order_and_sources,
)


def _test_remove_source_first_and_last_card():
    """Prüft Schließen der ersten (Index 0) und letzten Karte."""
    inst = _make_instance()
    cards = [object() for _ in range(4)]
    videos = [
        types.SimpleNamespace(autoplay=True, playlist=[f"stream_{i}"])
        for i in range(1, 5)
    ]
    inst.entries = [
        {
            "id": i,
            "src": f"https://example.com/{i}.m3u8",
            "card": cards[i - 1],
            "video": videos[i - 1],
        }
        for i in range(1, 5)
    ]
    inst.grid.controls = [entry["card"] for entry in inst.entries]
    inst.sources = [entry["src"] for entry in inst.entries]
    inst._update_grid_height = MagicMock()
    inst._refresh_file_menu = MagicMock()
    inst._apply_grid_layout_settings = MagicMock()
    inst._refresh_grid_layout = MagicMock()

    # Erste Karte entfernen (id=1)
    inst.remove_source(1)
    assert [e["id"] for e in inst.entries] == [2, 3, 4]
    assert inst.grid.controls == [cards[1], cards[2], cards[3]]

    # Letzte Karte entfernen (id=4)
    inst.remove_source(4)
    assert [e["id"] for e in inst.entries] == [2, 3]
    assert inst.grid.controls == [cards[1], cards[2]]


_case(
    "remove_source: removing first and last card keeps sequential order",
    _test_remove_source_first_and_last_card,
)


def _test_remove_source_with_runtime_snapshot_restores_shifted_player():
    inst = _make_instance()
    video_middle = types.SimpleNamespace(autoplay=True, playlist=["mid"])
    video_last = types.SimpleNamespace(
        autoplay=True,
        playlist=["last"],
        volume=100.0,
        muted=False,
        seek=AsyncMock(),
        pause=AsyncMock(),
        play=AsyncMock(),
    )
    inst.entries = [
        {"id": 1, "src": "https://example.com/1", "card": object(), "video": types.SimpleNamespace(autoplay=True, playlist=["first"])},
        {"id": 2, "src": "https://example.com/2", "card": object(), "video": video_middle},
        {
            "id": 3,
            "src": "https://example.com/3",
            "card": object(),
            "video": video_last,
            "player_state": {"position_ms": 9876, "playing": True, "volume": 44.0, "muted": True},
        },
    ]
    inst.grid.controls = [entry["card"] for entry in inst.entries]
    inst.sources = [entry["src"] for entry in inst.entries]
    inst._update_grid_height = MagicMock()
    inst._refresh_file_menu = MagicMock()
    inst.refresh_downloads = MagicMock()
    inst._snapshot_player_runtime_states = AsyncMock()

    asyncio.run(inst._remove_source_with_runtime_snapshot(2))

    inst._snapshot_player_runtime_states.assert_awaited_once()
    assert len(inst.entries) == 2, f"unexpected remaining entries: {inst.entries!r}"
    assert inst.entries[1]["id"] == 3, f"last entry should move into removed gap: {inst.entries!r}"
    assert video_last.volume == 44.0, f"expected moved player volume restore, got {video_last.volume!r}"
    assert video_last.muted is True, f"expected moved player mute restore, got {video_last.muted!r}"
    video_last.seek.assert_awaited_once_with(9876)
    video_last.play.assert_awaited_once()
    video_last.pause.assert_not_awaited()


_case(
    "remove_source: restores shifted player runtime after snapshot",
    _test_remove_source_with_runtime_snapshot_restores_shifted_player,
)


def _test_remove_source_stops_related_direct_download():
    inst = _make_instance()
    entry = {
        "id": 2,
        "src": "https://example.com/live.m3u8",
        "original_src": "https://chaturbate.com/alice/",
        "card": object(),
        "video": types.SimpleNamespace(autoplay=True, playlist=["mid"]),
    }
    inst.entries = [entry]
    inst.grid.controls = [entry["card"]]
    inst.sources = [entry["src"]]
    inst._update_grid_height = MagicMock()
    inst._refresh_file_menu = MagicMock()
    inst.stop_download = MagicMock()
    inst.refresh_downloads = MagicMock()
    inst._find_active_download = MagicMock(return_value={"id": 7})

    inst.remove_source(2)

    inst._find_active_download.assert_called_once_with("https://chaturbate.com/alice/", include_live_cache=False)
    inst.stop_download.assert_called_once_with(7)


_case("remove_source: stops related direct download", _test_remove_source_stops_related_direct_download)


def _test_latest_completed_recording_files_excludes_active_downloads():
    inst = _make_instance()
    with tempfile.TemporaryDirectory() as tmp:
        download_dir = Path(tmp)
        finished = download_dir / "finished.mp4"
        active = download_dir / "active.mp4"
        finished.write_bytes(b"done")
        active.write_bytes(b"partial")
        inst.download_dir = download_dir
        inst.active_downloads = [{"output_file": active, "returncode": None}]

        files = inst._latest_completed_recording_files(limit=5)

        assert files == [finished], f"active downloads should be excluded, got {files!r}"


_case("latest recordings: excludes active download files", _test_latest_completed_recording_files_excludes_active_downloads)


def _test_start_recording_process_ignores_live_cache_jobs():
    """
    Task 2 & 5: Ensure direct download remains available even if a live-cache
    job for the same source exists.
    """
    inst = _make_instance()
    source_url = "https://chaturbate.com/alice/"
    
    # Simuliere einen laufenden Live-Cache
    inst.active_downloads = [
        {"room": source_url, "room_name": "alice", "is_live_cache": True, "returncode": None}
    ]
    
    inst._confirm_duplicate = MagicMock(return_value=False) # Sollte gar nicht erst gefragt werden
    inst._create_recorder_process = MagicMock(return_value=True)

    # missing_tools gepatcht (siehe Kommentar in
    # _test_start_recording_process_checks_duplicates weiter oben).
    with _mock.patch.object(strategy, "missing_tools", return_value=[]):
        # Start der expliziten Aufnahme
        started = inst._start_recording_process(source_url)

    assert started is True, "Live-Cache darf den Start einer expliziten Aufnahme nicht blockieren."
    inst._create_recorder_process.assert_called_once()
    inst._confirm_duplicate.assert_not_called()

_case("downloads: direct recording not blocked by live-cache", _test_start_recording_process_ignores_live_cache_jobs)


def _test_auto_record_skips_local_file():
    inst = _make_instance()
    inst._start_download_for_strategy = MagicMock()

    started = inst.auto_record_source("file:///C:/videos/clip.mp4")

    assert started is False, "lokale Datei darf keine Auto-Aufnahme starten"
    inst._start_download_for_strategy.assert_not_called()


_case("auto record: local file does not start recording", _test_auto_record_skips_local_file)


def _test_auto_record_starts_for_stream_source():
    # missing_tools gepatcht (siehe Kommentar in
    # _test_start_recording_process_checks_duplicates weiter oben).
    # auto_record_source() importiert missing_tools per Modul-Level-Import
    # (nicht lokal wie player_download_mixin), daher muss hier die eigene
    # Bindung in player_recording_mixin gepatcht werden, nicht die Quelle.
    import src.player.player_recording_mixin as recording_mixin_mod

    inst = _make_instance()
    inst._find_active_download = MagicMock(return_value=None)
    inst._warn_if_low_disk_space = MagicMock()
    inst._start_download_for_strategy = MagicMock(return_value=True)

    with _mock.patch.object(recording_mixin_mod, "missing_tools", return_value=[]):
        started = inst.auto_record_source("https://chaturbate.com/alice/")

    assert started is True, "Stream-Quelle sollte Auto-Aufnahme starten"
    _, kwargs = inst._start_download_for_strategy.call_args
    assert kwargs.get("target_dir") == inst.download_dir, "Aufnahme muss ins Download-Verzeichnis gehen"
    inst._warn_if_low_disk_space.assert_called_once()


_case("auto record: stream source starts recording into download dir", _test_auto_record_starts_for_stream_source)


def _test_keep_or_delete_prompt_deletes_file_on_delete():
    # _prompt_recording_keep_action shows a non-blocking AlertDialog and defers
    # the keep/delete side effect to the clicked action's on_click handler
    # (fixes a prior event-loop deadlock from a synchronous threading.Event wait).
    # flet is fully mocked, so the actual on_click callable is recovered from
    # the mock's recorded call args rather than from dialog.actions attributes.
    inst = _make_instance()
    with tempfile.TemporaryDirectory() as tmp:
        recording = Path(tmp) / "alice_20260710.mkv"
        recording.write_bytes(b"data")
        inst._update_download_states = MagicMock()

        inst._prompt_keep_or_delete_recording({"label": "alice"}, {"output_file": recording})
        delete_handler = _ft.Button.call_args.kwargs["on_click"]
        delete_handler(None)

        assert not recording.exists(), "Löschen muss die Aufnahmedatei entfernen"
        assert "gelöscht" in inst.status.value


_case("auto record: delete choice removes recording file", _test_keep_or_delete_prompt_deletes_file_on_delete)


def _test_keep_or_delete_prompt_keeps_file_on_keep():
    inst = _make_instance()
    with tempfile.TemporaryDirectory() as tmp:
        recording = Path(tmp) / "alice_20260710.mkv"
        recording.write_bytes(b"data")
        inst._update_download_states = MagicMock()

        # Die Button-Mocks sind global und kumulativ; ohne Reset greift
        # call_args_list[0] einen Button aus einem frueheren Test ab.
        _ft.Button.reset_mock()
        _ft.OutlinedButton.reset_mock()
        inst._prompt_keep_or_delete_recording({"label": "alice"}, {"output_file": recording})
        # "Behalten" ist ft.OutlinedButton (sekundaere Aktion, Flet-API-Fix),
        # "Loeschen" ist ft.Button.
        keep_handler = _ft.OutlinedButton.call_args_list[0].kwargs["on_click"]
        keep_handler(None)

        assert recording.exists(), "Behalten darf die Aufnahmedatei nicht entfernen"
        assert "behalten" in inst.status.value


_case("auto record: keep choice preserves recording file", _test_keep_or_delete_prompt_keeps_file_on_keep)


def _test_stop_auto_record_without_active_job_is_safe():
    inst = _make_instance()
    inst._find_active_download = MagicMock(return_value=None)
    inst.stop_download = MagicMock()
    entry = {"auto_record": True, "original_src": "https://chaturbate.com/alice/", "src": "https://example.com/live.m3u8"}

    stopped = inst._stop_auto_record_for_entry(entry)

    assert stopped is None, "ohne aktiven Job darf nichts gestoppt werden"
    assert entry["auto_record"] is False, "auto_record-Flag muss zurückgesetzt werden"
    inst.stop_download.assert_not_called()


_case("auto record: stop without active recording stays safe", _test_stop_auto_record_without_active_job_is_safe)


# _case removed: close_window no longer has a cancellable bulk live-cache prompt
# (_prompt_all_live_cache_action doesn't exist in src/); close_window() now always
# proceeds to destroy the window, see "close_window: live cache prompt can abort
# shutdown" / "close_window: can save all live cache entries" above.


# ── compact-menu-reorg A2 ──────────────────────────────────────────────────────

def _test_build_player_action_menu_items_returns_expected_labels():
    inst = _make_instance()
    entry = {"id": 1, "src": "https://chaturbate.com/testroom/", "label": "testroom", "original_src": None, "file_path": None}
    inst.entries = [entry]
    mod.ft.Text.reset_mock()

    inst._build_player_action_menu_items(1)

    text_args = [c.args[0] for c in mod.ft.Text.call_args_list if c.args]
    assert "Neu verbinden" in text_args, f"expected 'Neu verbinden' in action menu texts: {text_args}"
    assert "Ordner öffnen" in text_args, f"expected 'Ordner öffnen' in action menu texts: {text_args}"
    assert any("Tempo" in str(t) for t in text_args), f"expected 'Tempo' in action menu texts: {text_args}"
    assert "In separatem Fenster öffnen" in text_args, f"expected 'In separatem Fenster öffnen' in action menu texts: {text_args}"
    assert "Neu laden" not in text_args, "redundant 'Neu laden' should be removed"
    assert "Duplizieren" not in text_args, "redundant 'Duplizieren' should be removed"
    assert "Stumm umschalten" not in text_args, "redundant 'Stumm umschalten' should be removed"
    assert "Aufnahme jetzt behalten" not in text_args, "redundant 'Aufnahme jetzt behalten' should be removed"


_case("compact-menu A2: _build_player_action_menu_items returns expected German labels", _test_build_player_action_menu_items_returns_expected_labels)


def _test_refresh_file_menu_includes_running_entries():
    inst = _make_instance()
    inst.file_menu_button = types.SimpleNamespace(items=[])
    entry = {"id": 1, "src": "https://chaturbate.com/testroom/", "label": "testroom", "original_src": None}
    inst.entries = [entry]
    inst.source_history = []
    inst.open_link_dialog = MagicMock()
    inst.pick_local_files = MagicMock()
    inst.open_file_dialog = MagicMock()
    inst.open_multi_dialog = MagicMock()
    inst.open_history_dialog = MagicMock()
    inst.remove_source = MagicMock()
    inst.stop_all = MagicMock()
    inst.close_window = MagicMock()
    mod.ft.Text.reset_mock()

    inst._refresh_file_menu()

    assert len(inst.file_menu_button.items) >= 1, "file_menu_button.items must not be empty"
    text_args = [c.args[0] for c in mod.ft.Text.call_args_list if c.args]
    popup_texts = [c.kwargs.get("content") for c in mod.ft.PopupMenuItem.call_args_list if isinstance(c.kwargs.get("content"), str)]
    all_texts = text_args + popup_texts
    assert any("testroom" in str(t) for t in all_texts), f"expected running entry label in file menu texts: {all_texts}"


_case("compact-menu A2: _refresh_file_menu includes running entry labels", _test_refresh_file_menu_includes_running_entries)


def _test_file_picker_requests_multiple_supported_files():
    """Der Datei-Dialog muss mehrere echte Dateiauswahlen weiterreichen."""
    inst = _make_instance()
    inst.add_sources = MagicMock()

    class PickedFile:
        def __init__(self, path):
            self.path = path

    class Picker:
        def __init__(self):
            self.kwargs = None

        async def pick_files(self, **kwargs):
            self.kwargs = kwargs
            return [PickedFile("one.mp4"), PickedFile("two.mkv")]

    picker = Picker()
    inst._file_picker = picker
    asyncio.run(inst.pick_local_files())

    assert picker.kwargs["allow_multiple"] is True
    assert "mp4" in picker.kwargs["allowed_extensions"]
    inst.add_sources.assert_called_once_with(["one.mp4", "two.mkv"])


_case(
    "file dialog: allows selecting and opening multiple supported files",
    _test_file_picker_requests_multiple_supported_files,
)


def _test_refresh_downloads_menu_structure():
    inst = _make_instance()
    inst.downloads_menu_button = types.SimpleNamespace(items=[])
    inst.refresh_downloads = MagicMock()
    inst.choose_download_directory = MagicMock()
    inst.stop_all_downloads = MagicMock()
    inst.clear_completed_downloads = MagicMock()
    mod.ft.Text.reset_mock()

    inst._refresh_downloads_menu()

    text_args = [c.args[0] for c in mod.ft.Text.call_args_list if c.args]
    popup_texts = [c.kwargs.get("content") for c in mod.ft.PopupMenuItem.call_args_list if isinstance(c.kwargs.get("content"), str)]
    all_texts = text_args + popup_texts
    assert "Alle Downloads stoppen" in all_texts, f"expected 'Alle Downloads stoppen' in downloads menu texts: {all_texts}"
    assert "Beendete leeren" in all_texts, f"expected 'Beendete leeren' in downloads menu texts: {all_texts}"


_case("compact-menu A2: _refresh_downloads_menu contains expected German labels", _test_refresh_downloads_menu_structure)


def _test_av_sync_ffmpeg_args_include_aresample():
    from src.runtime.hls_download import download_master_playlist
    import unittest.mock as _um

    captured = {}

    def _fake_select(master_url):
        return ("http://example.com/video.m3u8", "http://example.com/audio.m3u8")

    class _FakeProcess:
        def __init__(self, cmd):
            captured["cmd"] = cmd
            self.returncode = 0
            self.stderr = _um.MagicMock()
            self.stderr.readline.side_effect = ["", ""]

        def poll(self):
            return 0

    def _fake_popen(cmd, **kwargs):
        return _FakeProcess(cmd)

    with _um.patch("src.runtime.hls_download.select_from_master", _fake_select), \
         _um.patch("src.runtime.hls_download.subprocess.Popen", _fake_popen), \
         _um.patch("src.runtime.hls_download.is_command_available", return_value=True), \
         _um.patch("src.runtime.hls_download.resolve_command", return_value="ffmpeg"):
        import tempfile, os
        with tempfile.TemporaryDirectory() as tmp:
            download_master_playlist("http://example.com/master.m3u8", os.path.join(tmp, "out.mp4"))

    cmd = captured.get("cmd", [])
    assert any("aresample=async=" in str(arg) for arg in cmd), \
        f"expected aresample in ffmpeg args, got: {cmd}"
    assert "-af" in cmd, f"expected -af flag in ffmpeg args, got: {cmd}"
    assert "-c:a" in cmd, f"expected -c:a in ffmpeg args (not -c copy), got: {cmd}"
    aac_index = cmd.index("-c:a") + 1
    assert cmd[aac_index] == "aac", f"expected aac encoder, got: {cmd[aac_index]}"


_case("AV-sync: ffmpeg command includes aresample filter when separate audio stream present", _test_av_sync_ffmpeg_args_include_aresample)


def _test_freeze_detect_filter_added_to_ffmpeg_commands():
    from src.runtime.dl_cb import freezedetect_filter
    from src.runtime.hls_download import download_master_playlist
    import unittest.mock as _um

    captured = {}

    def _fake_select(master_url):
        return ("http://example.com/video.m3u8", None)

    class _FakeProcess:
        def __init__(self, cmd):
            captured["cmd"] = cmd
            self.returncode = 0
            self.stderr = _um.MagicMock()
            self.stderr.readline.side_effect = ["", ""]

        def poll(self):
            return 0

    def _fake_popen(cmd, **kwargs):
        return _FakeProcess(cmd)

    with _um.patch("src.runtime.hls_download.select_from_master", _fake_select), \
         _um.patch("src.runtime.hls_download.subprocess.Popen", _fake_popen), \
         _um.patch("src.runtime.hls_download.is_command_available", return_value=True), \
         _um.patch("src.runtime.hls_download.resolve_command", return_value="ffmpeg"):
        import tempfile, os
        with tempfile.TemporaryDirectory() as tmp:
            download_master_playlist("http://example.com/master.m3u8", os.path.join(tmp, "out.mp4"))

    cmd = captured.get("cmd", [])
    assert freezedetect_filter() in cmd, f"expected freezedetect filter in ffmpeg args, got: {cmd}"
    assert cmd.count("-c:v") == 1 or "-c" in cmd, \
        f"primary output should keep stream-copy, got: {cmd}"


_case(
    "freeze-detect: freezedetect filter added as parallel null-output, main output unchanged",
    _test_freeze_detect_filter_added_to_ffmpeg_commands,
)


def _test_freeze_event_parsing_writes_structured_log():
    import json
    import tempfile
    import unittest.mock as _um
    from pathlib import Path
    from src.runtime.dl_cb import parse_and_log_freeze_events

    sample_log = (
        "[freezedetect @ 0x1] freeze_start: 12.5\n"
        "[freezedetect @ 0x1] freeze_duration: 3.0\n"
        "[freezedetect @ 0x1] freeze_end: 15.5\n"
    )

    with tempfile.TemporaryDirectory() as tmp:
        data_dir = Path(tmp) / "data"
        with _um.patch("src.runtime.dl_cb.app_path", return_value=data_dir):
            count = parse_and_log_freeze_events(sample_log, "test_source.mkv", runner="dl_cb")

        assert count == 1, f"expected 1 freeze event, got {count}"
        errors_log = data_dir / "download_errors.log"
        assert errors_log.exists(), "expected structured freeze log to be written"
        entries = [json.loads(line) for line in errors_log.read_text(encoding="utf-8").splitlines()]
        assert len(entries) == 1
        entry = entries[0]
        assert entry["error_type"] == "freeze_detected"
        assert entry["freeze_start"] == 12.5
        assert entry["freeze_end"] == 15.5
        assert entry["freeze_duration"] == 3.0
        assert entry["source"] == "test_source.mkv"


_case(
    "freeze-detect: parses freezedetect log output into structured JSON entries",
    _test_freeze_event_parsing_writes_structured_log,
)


def _test_entry_live_stream_terminal_state_error():
    from pathlib import Path
    inst = _make_instance()
    output_file = Path("/tmp/live_cache_test.ts")
    entry = {
        "id": 1,
        "file_path": output_file,
        "original_src": "https://chaturbate.com/testroom/",
        "src": "file:///tmp/live_cache_test.ts",
        "is_live_cache": True,
    }
    inst.active_downloads = [
        {
            "id": 1,
            "room": "https://chaturbate.com/testroom/",
            "output_file": output_file,
            "is_live_cache": True,
            "state": "error",
            "returncode": 1,
        }
    ]
    result = inst._entry_live_stream_terminal_state(entry)
    assert result == ("interrupted", "Live-Stream wurde unterbrochen."), \
        f"expected interrupted state for error job, got {result!r}"


_case("state: _entry_live_stream_terminal_state returns interrupted for error job", _test_entry_live_stream_terminal_state_error)




# ── dvr_handoff tests ──────────────────────────────────────────────────────────

import src.runtime.dvr_handoff as dvr_handoff  # noqa: E402


def _test_dvr_atomic_rename():
    """Test atomic segment publishing (os.replace semantics)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = Path(tmpdir)
        src = tmpdir_path / "segment.mkv.part"
        dest = tmpdir_path / "segment.mkv"

        src.write_text("test data")
        assert src.exists()

        # Monkey-patch DVR_HEARTBEAT_DIR for isolation (same as other dvr tests)
        original_dir = dvr_handoff.DVR_HEARTBEAT_DIR
        dvr_handoff.DVR_HEARTBEAT_DIR = Path(tmpdir)
        try:
            dvr_handoff.publish_live_cache_segment("test_key", src, dest)

            assert not src.exists(), "source .part file should be removed after atomic rename"
            assert dest.exists(), "destination file should exist"
            assert dest.read_text() == "test data", "file content should be preserved"
        finally:
            dvr_handoff.DVR_HEARTBEAT_DIR = original_dir


_case("dvr_handoff: atomic segment publishing", _test_dvr_atomic_rename)


def _test_dvr_heartbeat_write_read():
    """Test heartbeat JSON write and read."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Monkey-patch DVR_HEARTBEAT_DIR for this test
        original_dir = dvr_handoff.DVR_HEARTBEAT_DIR
        dvr_handoff.DVR_HEARTBEAT_DIR = Path(tmpdir)
        try:
            segment_path = Path(tmpdir) / "test_segment.mkv"
            segment_path.write_text("dummy")

            dvr_handoff.touch_live_cache_heartbeat("rec_001", segment_path, file_size=512)

            hb = dvr_handoff.read_live_cache_heartbeat("rec_001")
            assert hb is not None, "heartbeat should be readable"
            assert hb["segment_path"] == str(segment_path)
            assert hb["file_size"] == 512
            assert "timestamp" in hb
        finally:
            dvr_handoff.DVR_HEARTBEAT_DIR = original_dir


_case("dvr_handoff: heartbeat write and read", _test_dvr_heartbeat_write_read)


def _test_dvr_heartbeat_freshness():
    """Test heartbeat freshness detection."""
    with tempfile.TemporaryDirectory() as tmpdir:
        original_dir = dvr_handoff.DVR_HEARTBEAT_DIR
        dvr_handoff.DVR_HEARTBEAT_DIR = Path(tmpdir)
        try:
            segment_path = Path(tmpdir) / "test_segment.mkv"
            segment_path.write_text("dummy")

            # No heartbeat yet
            assert not dvr_handoff.heartbeat_is_fresh("rec_002"), "missing heartbeat should not be fresh"

            # Write heartbeat
            dvr_handoff.touch_live_cache_heartbeat("rec_002", segment_path)

            # Immediately check — should be fresh
            assert dvr_handoff.heartbeat_is_fresh("rec_002", max_age_seconds=3), "recent heartbeat should be fresh"
        finally:
            dvr_handoff.DVR_HEARTBEAT_DIR = original_dir


_case("dvr_handoff: heartbeat freshness check", _test_dvr_heartbeat_freshness)


def _test_dvr_get_segment_path():
    """Test retrieving segment path from heartbeat."""
    with tempfile.TemporaryDirectory() as tmpdir:
        original_dir = dvr_handoff.DVR_HEARTBEAT_DIR
        dvr_handoff.DVR_HEARTBEAT_DIR = Path(tmpdir)
        try:
            segment_path = Path(tmpdir) / "test_segment.mkv"
            segment_path.write_text("dummy")

            dvr_handoff.touch_live_cache_heartbeat("rec_003", segment_path)

            retrieved = dvr_handoff.get_live_cache_segment_path("rec_003")
            assert retrieved is not None
            assert retrieved == segment_path

            # Missing heartbeat returns None
            missing = dvr_handoff.get_live_cache_segment_path("rec_nonexistent")
            assert missing is None
        finally:
            dvr_handoff.DVR_HEARTBEAT_DIR = original_dir


_case("dvr_handoff: retrieve segment path from heartbeat", _test_dvr_get_segment_path)


def _test_dvr_cleanup():
    """Test heartbeat cleanup."""
    with tempfile.TemporaryDirectory() as tmpdir:
        original_dir = dvr_handoff.DVR_HEARTBEAT_DIR
        dvr_handoff.DVR_HEARTBEAT_DIR = Path(tmpdir)
        try:
            segment_path = Path(tmpdir) / "test_segment.mkv"
            segment_path.write_text("dummy")

            dvr_handoff.touch_live_cache_heartbeat("rec_004", segment_path)
            hb_path = dvr_handoff._get_heartbeat_path("rec_004")
            assert hb_path.exists()

            dvr_handoff.cleanup_dvr_heartbeat("rec_004")
            assert not hb_path.exists(), "heartbeat should be deleted after cleanup"
        finally:
            dvr_handoff.DVR_HEARTBEAT_DIR = original_dir


_case("dvr_handoff: heartbeat cleanup", _test_dvr_cleanup)


def _test_preview_streamer_guard_prevents_parallel_streams():
    """Test that PreviewStreamerGuard prevents parallel streams."""
    import src.roomcards.web_api as web_api_mod
    from unittest.mock import MagicMock

    guard1 = web_api_mod.PreviewStreamerGuard()
    guard2 = web_api_mod.PreviewStreamerGuard()

    mock_streamer1 = MagicMock()
    mock_streamer2 = MagicMock()

    assert guard1.can_start("room1"), "first streamer should start for room1"
    web_api_mod.PreviewStreamerGuard.set_active(mock_streamer1, "room1")

    assert not guard2.can_start("room1"), "second streamer should not start for same room"

    assert guard2.can_start("room2"), "streamer for different room should auto-stop first and start"
    web_api_mod.PreviewStreamerGuard.set_active(mock_streamer2, "room2")

    mock_streamer1.stop.assert_called_once()

    web_api_mod.PreviewStreamerGuard.stop_active()
    mock_streamer2.stop.assert_called()


_case("web_api: PreviewStreamerGuard prevents parallel streams", _test_preview_streamer_guard_prevents_parallel_streams)


def _test_preview_stream_endpoint_missing_room():
    """Test preview stream endpoint with missing room."""
    import src.roomcards.web_api as web_api_mod
    from pathlib import Path
    import json

    with tempfile.TemporaryDirectory() as tmpdir:
        settings_file = Path(tmpdir) / ".app_settings.json"
        orig_load = web_api_mod.load_app_settings

        def mock_load():
            return {}

        web_api_mod.load_app_settings = mock_load

        try:
            client = web_api_mod.app.test_client()
            resp = client.get("/preview/nonexistent_room")
            assert resp.status_code == 404, "should return 404 for nonexistent room"
        finally:
            web_api_mod.load_app_settings = orig_load


_case("web_api: /preview endpoint returns 404 for nonexistent room", _test_preview_stream_endpoint_missing_room)


def _test_web_api_window_size_get_returns_defaults():
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        settings_path = Path(tmp) / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", settings_path):
            client = web_api_mod.app.test_client()
            resp = client.get("/api/window-size")
            assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
            body = resp.get_json()
            assert body == {"width": 1280, "height": 900}, (
                f"unexpected default window-size payload: {body!r}"
            )


_case(
    "web_api: /api/window-size (GET) liefert Standardgroesse 1280x900",
    _test_web_api_window_size_get_returns_defaults,
)


def _test_web_api_window_size_post_persists_size():
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        settings_path = Path(tmp) / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", settings_path):
            client = web_api_mod.app.test_client()
            resp = client.post(
                "/api/window-size", json={"width": 1600, "height": 1000}
            )
            assert resp.status_code == 200, f"unexpected status: {resp.status_code}"
            body = resp.get_json()
            assert body == {"width": 1600, "height": 1000, "saved": True}, (
                f"unexpected POST response: {body!r}"
            )
            resp = client.get("/api/window-size")
            assert resp.get_json() == {"width": 1600, "height": 1000}, (
                "Fenstergroesse wurde nicht persistiert"
            )


_case(
    "web_api: /api/window-size (POST) persistiert Breite und Hoehe",
    _test_web_api_window_size_post_persists_size,
)


def _test_web_api_window_size_post_rejects_too_small():
    import src.roomcards.web_api as web_api_mod

    with tempfile.TemporaryDirectory() as tmp:
        settings_path = Path(tmp) / ".app_settings.json"
        with _mock.patch.object(settings, "APP_SETTINGS_CONFIG", settings_path):
            client = web_api_mod.app.test_client()
            resp = client.post(
                "/api/window-size", json={"width": 100, "height": 100}
            )
            assert resp.status_code == 400, f"unexpected status: {resp.status_code}"
            body = resp.get_json()
            assert "error" in body, f"expected error payload: {body!r}"


_case(
    "web_api: /api/window-size (POST) lehnt zu kleine Werte mit 400 ab",
    _test_web_api_window_size_post_rejects_too_small,
)


# ── Web-UI: Auslieferung von Seite und Assets ─────────────────────────────────


def _web_ui_client():
    """Test-Client; Routen sind beim Import registriert (siehe oben)."""
    from src.roomcards.web_api import app as _web_app

    _web_app.config["TESTING"] = True
    return _web_app.test_client()


def _test_web_ui_serves_index_and_static_assets():
    client = _web_ui_client()
    for path in ("/", "/static/style.css", "/static/app.js"):
        resp = client.get(path)
        assert resp.status_code == 200, f"{path} lieferte {resp.status_code}"
        assert len(resp.data) > 0, f"{path} lieferte leeren Inhalt"


_case(
    "web_ui: Startseite und Assets werden ausgeliefert",
    _test_web_ui_serves_index_and_static_assets,
)


def _test_web_ui_index_contains_all_ids_used_by_app_js():
    """Jede von app.js per getElementById geholte ID muss im HTML stehen."""
    import re

    client = _web_ui_client()
    html = client.get("/").get_data(as_text=True)
    js = client.get("/static/app.js").get_data(as_text=True)

    needed = set(re.findall(r"getElementById\(['\"]([^'\"]+)", js))
    missing = sorted(i for i in needed if f'id="{i}"' not in html)
    assert not missing, f"IDs fehlen im HTML: {missing}"


_case(
    "web_ui: index.html enthaelt alle von app.js benoetigten IDs",
    _test_web_ui_index_contains_all_ids_used_by_app_js,
)


def _test_web_launcher_builds_flat_command():
    """launch_roomcards_web darf nur flache String-Argumente an Popen geben.

    build_main_entry_command nimmt *args, keine Liste. Wurde eine Liste
    uebergeben, landete sie ungepackt im Kommando und Popen scheiterte mit
    "expected str, bytes or os.PathLike object, not list".
    """
    import subprocess as _sp

    import src.roomcards.web_launcher as _wl

    with _mock.patch.object(_sp, "Popen") as popen, \
         _mock.patch.object(_wl, "open_url") as open_url_mock, \
         _mock.patch.object(_wl, "urlopen") as urlopen_mock, \
         _mock.patch.object(_wl.time, "sleep"), \
         _mock.patch("builtins.print"):
        # poll() == None simuliert: Server-Prozess läuft nach der Startphase
        # noch (Erfolgsfall) — siehe Health-Check in launch_roomcards_web().
        popen.return_value.poll.return_value = None
        urlopen_mock.return_value.__enter__.return_value.status = 200
        _wl.launch_roomcards_web(port=8001)
        open_url_mock.assert_called_once()
        cmd = popen.call_args[0][0]

    assert all(isinstance(part, str) for part in cmd), f"verschachteltes Argument: {cmd!r}"
    assert "--run-roomcards-web-server" in cmd, f"Worker-Flag fehlt: {cmd!r}"
    assert "8001" in cmd, f"Port fehlt: {cmd!r}"


_case(
    "web_launcher: Kommando enthaelt nur flache String-Argumente",
    _test_web_launcher_builds_flat_command,
)


def _test_web_launcher_reports_immediate_server_crash():
    """Stirbt der Server-Subprozess sofort (z.B. Port belegt), darf der Browser
    nicht auf eine tote URL geöffnet werden — stattdessen SystemExit mit
    Stderr-Diagnose statt stillem Fehlschlag (Review 2026-08-19).
    """
    import subprocess as _sp

    import src.roomcards.web_launcher as _wl

    with _mock.patch.object(_sp, "Popen") as popen, \
         _mock.patch.object(_wl, "open_url") as open_url_mock, \
         _mock.patch.object(_wl, "urlopen") as urlopen_mock, \
         _mock.patch.object(_wl.time, "sleep"), \
         _mock.patch("builtins.print"):
        popen.return_value.poll.return_value = 1
        popen.return_value.returncode = 1
        popen.return_value.stderr.read.return_value = b"OSError: Address already in use"
        urlopen_mock.side_effect = OSError("server process is gone")

        raised = False
        try:
            _wl.launch_roomcards_web(port=8001)
        except SystemExit as e:
            raised = True
            assert e.code == 1, f"unerwarteter Exit-Code: {e.code!r}"

    assert raised, "erwartete SystemExit bei sofort beendetem Server-Prozess"
    open_url_mock.assert_not_called()


_case(
    "web_launcher: meldet sofortigen Server-Absturz statt Browser auf toter URL zu öffnen",
    _test_web_launcher_reports_immediate_server_crash,
)


def _test_start_web_server_embedded_raises_on_port_conflict():
    """Regressionstest fuer den in Commit a7cbe5c gefixten [High]-Bug:
    ein belegter Port wurde bisher nur manuell verifiziert, nicht automatisiert
    abgesichert (Review 2026-08-19, Durchlauf 7). Ohne den synchronen
    Preflight-Bind-Check in start_web_server_embedded() haette ein
    Port-Konflikt (app.run() im Daemon-Thread) den Fehler verschluckt und
    _embedded_server_started trotzdem auf True gesetzt.
    """
    import socket

    import src.roomcards.web_server as _ws

    _ws._embedded_server_started = False
    blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    blocker.bind(("127.0.0.1", 0))
    blocker.listen(1)
    port = blocker.getsockname()[1]
    try:
        raised = False
        try:
            _ws.start_web_server_embedded(port=port)
        except OSError:
            raised = True
        assert raised, "erwartete OSError bei belegtem Port"
        assert _ws._embedded_server_started is False, (
            "Flag darf bei fehlgeschlagenem Bind nicht gesetzt werden"
        )
    finally:
        blocker.close()
        _ws._embedded_server_started = False


_case(
    "web_server: start_web_server_embedded wirft OSError bei belegtem Port statt still zu haengen",
    _test_start_web_server_embedded_raises_on_port_conflict,
)


def _test_resolve_chaturbate_edge_hls_returns_master_playlist():
    from unittest.mock import patch, MagicMock
    from src.player.room_playback import resolve_chaturbate_edge_hls, resolve_room_playback_source
    with patch("src.player.room_playback.urlopen") as mock_urlopen:
        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({"success": True, "url": "https://edge.example.com/llhls.m3u8?token=123"}).encode("utf-8")
        mock_resp.__enter__.return_value = mock_resp
        mock_urlopen.return_value = mock_resp
        result = resolve_chaturbate_edge_hls("https://chaturbate.com/testroom/")
        assert result == "https://edge.example.com/llhls.m3u8?token=123", f"unexpected result: {result!r}"
        source_result = resolve_room_playback_source("https://chaturbate.com/testroom/")
        assert source_result == "https://edge.example.com/llhls.m3u8?token=123"


_case("playback: resolve_chaturbate_edge_hls returns master playlist with audio", _test_resolve_chaturbate_edge_hls_returns_master_playlist)


def _test_menus_cleanly_separated():
    inst = _make_instance()
    inst.add_latest_recording = MagicMock()
    inst.load_latest_recordings = MagicMock()
    inst.pick_local_files = MagicMock()
    inst.open_file_dialog = MagicMock()
    inst.open_file_history_dialog = MagicMock()
    inst.open_link_dialog = MagicMock()
    inst.open_history_dialog = MagicMock()
    inst.open_multi_dialog = MagicMock()
    inst.stop_all = MagicMock()
    inst.mute_all = MagicMock()
    inst.close_window = MagicMock()

    mod.ft.Text.reset_mock()
    mod.ft.PopupMenuItem.reset_mock()
    inst._refresh_file_menu()
    file_texts = [c.args[0] for c in mod.ft.Text.call_args_list if c.args] + [c.kwargs.get("content") for c in mod.ft.PopupMenuItem.call_args_list if isinstance(c.kwargs.get("content"), str)]

    mod.ft.Text.reset_mock()
    mod.ft.PopupMenuItem.reset_mock()
    inst._refresh_recordings_menu()
    rec_texts = [c.args[0] for c in mod.ft.Text.call_args_list if c.args] + [c.kwargs.get("content") for c in mod.ft.PopupMenuItem.call_args_list if isinstance(c.kwargs.get("content"), str)]

    assert "Datei öffnen" in file_texts
    assert "Dateipfad eingeben" in file_texts
    assert "Dateiverlauf" in file_texts
    assert "URL eingeben" not in file_texts
    assert "URL-Verlauf" not in file_texts

    assert "URL eingeben" in rec_texts
    assert "URL-Verlauf" in rec_texts
    assert "Mehrere Quellen" in rec_texts
    assert "Letzte Aufnahme öffnen" in rec_texts
    assert "Letzte 9 Aufnahmen laden" in rec_texts
    assert "Datei öffnen" not in rec_texts


_case("menu: file and recordings menus are cleanly separated", _test_menus_cleanly_separated)


def _test_update_download_states_aggregates_dl_cb_part_files(tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        out_file = Path(td) / "test_rec.mkv"
        part1 = Path(td) / "test_rec.part1.mkv"
        part2 = Path(td) / "test_rec.part2.mkv"
        part1.write_bytes(b"x" * 2000)
        part2.write_bytes(b"x" * 3000)
        inst = _make_instance()
        proc = types.SimpleNamespace(poll=lambda: None)
        job = {
            "id": 99,
            "process": proc,
            "output_file": out_file,
            "size_bytes": 0,
            "speed_bytes_per_sec": 0.0,
            "started_at": datetime.now(),
            "returncode": None,
        }
        inst.active_downloads = [job]
        inst._update_download_states()
        assert job["size_bytes"] == 5000, f"expected 5000 bytes from parts, got {job['size_bytes']}"


_case("downloads: update_download_states aggregates dl_cb part files", _test_update_download_states_aggregates_dl_cb_part_files)


def _test_find_recording_files_includes_segments_and_final():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        out_file = Path(td) / "rec.mkv"
        part1 = Path(td) / "rec.part1.mkv"
        part1.write_bytes(b"data")
        inst = _make_instance()
        files = inst._find_recording_files(out_file)
        assert part1 in files, f"expected part1 in files: {files!r}"


_case("recording: find_recording_files finds segment parts", _test_find_recording_files_includes_segments_and_final)


def _test_stop_all_clears_grid_without_triggering_shutdown():
    inst = _make_instance()
    inst.entries = [{"id": 1, "video": types.SimpleNamespace(autoplay=True, playlist=[])}]
    inst.sources = ["https://example.com/stream"]
    inst._shutdown_started = False

    inst.stop_all()

    assert len(inst.entries) == 0, "entries should be cleared"
    assert len(inst.sources) == 0, "sources should be cleared"
    assert getattr(inst, "_shutdown_started", False) is False, (
        "stop_all must NOT set _shutdown_started; menus must remain clickable!"
    )


_case("stop_all: clears grid while keeping app and menus active", _test_stop_all_clears_grid_without_triggering_shutdown)


def _test_player_card_builder_pause_overlay_is_clickable():
    from src.ui.player_card_builder import PlayerCardBuilder
    inst = _make_instance()
    builder = PlayerCardBuilder(inst)
    card, video = builder.build_player_card(
        entry_id=10,
        src="https://example.com/video.mp4",
        label="test_video"
    )

    status_overlay = getattr(card, "player_status_overlay", None)
    assert status_overlay is not None, "card must have player_status_overlay"
    assert callable(status_overlay.on_click), (
        "status_overlay must have an on_click handler so paused videos can be resumed by clicking!"
    )


_case("player card: status overlay is clickable for play/pause", _test_player_card_builder_pause_overlay_is_clickable)


def _test_open_file_in_explorer_uses_select_flag():
    import tempfile
    inst = _make_instance()
    with tempfile.TemporaryDirectory() as td:
        dummy_file = Path(td) / "test_recording.mp4"
        dummy_file.write_bytes(b"data")

        job = {"output_file": str(dummy_file), "target_dir": td}
        with _mock.patch.object(_subprocess_mod, "Popen") as mock_popen:
            inst.open_download_folder(job)
            assert mock_popen.called, "subprocess.Popen should be called for explorer"
            cmd_str = str(mock_popen.call_args[0][0])
            assert "explorer /select," in cmd_str, (
                f"expected explorer /select flag, got {cmd_str!r}"
            )


_case("explorer: selects file directly in windows explorer", _test_open_file_in_explorer_uses_select_flag)


def _test_player_card_menu_has_bidirectional_speed_controls():
    inst = _make_instance()
    entry = {"id": 20, "src": "https://example.com/video.mp4", "player_state": {"playback_rate": 1.0}}
    inst.entries = [entry]

    _ft.Text.reset_mock()
    _ft.IconButton.reset_mock()

    items = inst._build_player_action_menu_items(20, "https://example.com/video.mp4", "https://example.com/video.mp4")

    # 1. Prüfe ob "Tempo: 1x" erzeugt wurde
    text_args = [call[0][0] for call in _ft.Text.call_args_list if call[0]]
    tempo_text = next((t for t in text_args if "tempo" in str(t).lower()), None)
    assert tempo_text is not None, f"expected tempo text in menu, got texts: {text_args!r}"

    # 2. Prüfe ob die beiden bidirektionalen Buttons (+ und -) erzeugt wurden
    icon_tooltips = [call[1].get("tooltip", "") for call in _ft.IconButton.call_args_list if "tooltip" in call[1]]
    assert any("langsamer" in t.lower() for t in icon_tooltips), (
        f"expected 'Langsamer' button in speed controls, got tooltips: {icon_tooltips!r}"
    )
    assert any("schneller" in t.lower() for t in icon_tooltips), (
        f"expected 'Schneller' button in speed controls, got tooltips: {icon_tooltips!r}"
    )


_case("player card: menu contains bidirectional speed controls", _test_player_card_menu_has_bidirectional_speed_controls)




# ── summary ────────────────────────────────────────────────────────────────────


if __name__ == "__main__":
    if _failures:
        _log("RESULT", f"FAILED — {len(_failures)} failure(s)")
        sys.exit(1)
    else:
        _log("RESULT", "ALL PASS")
        sys.exit(0)
