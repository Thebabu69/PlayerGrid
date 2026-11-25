"""Tests für Tastatur-Shortcuts und Master-Lautstärke (FA-TK-03, FA-TK-04, FA-TK-05, FA-PL-25)."""

from __future__ import annotations

import types
from pathlib import Path
import flet as ft
import pytest

from src.player.player_grid import _build_dist2_selftest_instance
from src.runtime.settings import DEFAULT_APP_SETTINGS, normalize_app_settings


@pytest.fixture
def grid_app(tmp_path):
    """Erzeugt eine Testinstanz von PlayerGridFlet."""
    instance = _build_dist2_selftest_instance(download_dir=tmp_path)
    instance.download_summary = types.SimpleNamespace(value="")
    instance.download_metrics = types.SimpleNamespace(value="")
    instance.download_stats_text = types.SimpleNamespace(value="")
    instance.add_source_button = types.SimpleNamespace(items=[])
    instance.file_menu_button = types.SimpleNamespace(items=[])
    instance.recordings_menu_button = types.SimpleNamespace(items=[])
    instance._refresh_source_button = lambda: None
    instance.download_panel_body = types.SimpleNamespace(visible=True, height=0)
    instance.download_panel_collapsed = False
    instance.header_bar_height = 30
    instance.download_panel_toggle_button = types.SimpleNamespace(content=None)
    instance.download_footer_max_rows = 5
    instance.download_footer_min_height = 30
    instance.download_footer_base_height = 30
    instance.download_row_height = 20
    instance.download_panel_header_height = 20
    instance.download_panel = types.SimpleNamespace(height=0)
    instance.download_panel_total_height = 0
    instance.download_panel_expanded_height = 0
    instance.download_panel_expanded_count = 0
    instance.download_progress_bar = types.SimpleNamespace(value=0, visible=False)
    instance.tab_active_text = types.SimpleNamespace(value="")
    instance.tab_kept_text = types.SimpleNamespace(value="")
    instance.tab_deleted_text = types.SimpleNamespace(value="")
    instance.download_tab = "active"
    instance.download_list = types.SimpleNamespace(controls=[])
    return instance


def test_r_key_opens_web_ui(grid_app):
    """FA-TK-03: R öffnet die Web-UI (open_roomcards_web)."""
    called = []
    grid_app.open_roomcards_web = lambda *args: called.append("web")

    event = types.SimpleNamespace(key="r", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event)

    assert called == ["web"], f"Erwartet ['web'], erhalten: {called}"


def test_ctrl_w_closes_hovered_or_last_player(grid_app):
    """FA-TK-04: Strg+W schließt den gehoverten Player (oder den letzten bei keinem Hover) sicher."""
    removed = []
    grid_app.remove_source = lambda eid: removed.append(eid)
    grid_app.entries = [{"id": 1}, {"id": 2}, {"id": 3}]

    # 1. Mit Hover auf Entry 2
    grid_app._hovered_entry = grid_app.entries[1]
    event = types.SimpleNamespace(key="w", ctrl=True, shift=False, alt=False)
    grid_app._on_keyboard_event(event)
    assert removed == [2]

    # 2. Ohne Hover -> schließt den letzten (Entry 3)
    removed.clear()
    grid_app._hovered_entry = None
    grid_app._on_keyboard_event(event)
    assert removed == [3]


def test_m_key_hover_vs_global(grid_app):
    """FA-TK-05: M toggelt Hover-Player, M ohne Hover toggelt alle, Shift+M toggelt immer alle."""
    v1 = types.SimpleNamespace(volume=100.0, muted=True)
    v2 = types.SimpleNamespace(volume=100.0, muted=True)
    grid_app.entries = [
        {"id": 1, "video": v1, "player_state": {"muted": True, "volume": 100.0}},
        {"id": 2, "video": v2, "player_state": {"muted": True, "volume": 100.0}},
    ]

    # 1. M mit Hover auf Player 1 -> unmutet nur Player 1
    grid_app._hovered_entry = grid_app.entries[0]
    event_m = types.SimpleNamespace(key="m", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event_m)
    assert grid_app.entries[0]["player_state"]["muted"] is False
    assert grid_app.entries[1]["player_state"]["muted"] is True

    # 2. Shift+M (Umschalt+M) -> wirkt global auf alle
    event_shift_m = types.SimpleNamespace(key="m", ctrl=False, shift=True, alt=False)
    grid_app._on_keyboard_event(event_shift_m)
    # Da nicht alle gemutet waren, schaltet der globale Toggle alle auf stumm
    assert all(e["player_state"]["muted"] for e in grid_app.entries)


def test_space_key_hover_vs_global(grid_app):
    """FA-TK-05: Leertaste toggelt Hover-Player, Shift+Leertaste toggelt immer alle."""
    v1 = types.SimpleNamespace(play=lambda: None, pause=lambda: None)
    v2 = types.SimpleNamespace(play=lambda: None, pause=lambda: None)
    grid_app.entries = [
        {"id": 1, "video": v1, "player_state": {"playing": True, "volume": 100.0}},
        {"id": 2, "video": v2, "player_state": {"playing": True, "volume": 100.0}},
    ]

    # 1. Space mit Hover auf Player 1 -> pausiert nur Player 1
    grid_app._hovered_entry = grid_app.entries[0]
    event_space = types.SimpleNamespace(key=" ", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event_space)
    assert grid_app.entries[0]["player_state"]["playing"] is False
    assert grid_app.entries[1]["player_state"]["playing"] is True

    # 2. Shift+Space -> toggelt alle global
    event_shift_space = types.SimpleNamespace(key=" ", ctrl=False, shift=True, alt=False)
    grid_app._on_keyboard_event(event_shift_space)
    # Alle waren nicht pausiert -> alle werden pausiert
    assert all(not e["player_state"]["playing"] for e in grid_app.entries)


def test_master_volume_calculation_and_settings():
    """FA-PL-25: Master-Lautstärke skaliert individuelle Player-Lautstärke und wird normalisiert."""
    assert "master_volume" in DEFAULT_APP_SETTINGS
    normalized = normalize_app_settings({"master_volume": "75"})
    assert normalized["master_volume"] == 75.0

    normalized_clamped = normalize_app_settings({"master_volume": 150})
    assert normalized_clamped["master_volume"] == 100.0


def test_master_volume_edge_cases():
    """Grenzfälle für Master-Lautstärke: negative Werte, unzulässige Strings, None."""
    # Negative Werte werden auf 0.0 begrenzt
    assert normalize_app_settings({"master_volume": -25.0})["master_volume"] == 0.0
    # Ungültige Strings fallen auf Standardwert zurück
    assert normalize_app_settings({"master_volume": "ungueltig"})["master_volume"] == DEFAULT_APP_SETTINGS["master_volume"]
    # None fällt auf Standardwert zurück
    assert normalize_app_settings({"master_volume": None})["master_volume"] == DEFAULT_APP_SETTINGS["master_volume"]


def test_ctrl_o_opens_file_picker(grid_app):
    """Strg+O triggert die lokale Dateiauswahl (pick_local_files)."""
    called = []
    grid_app.pick_local_files = lambda: called.append("picker")
    event = types.SimpleNamespace(key="o", ctrl=True, shift=False, alt=False)
    grid_app._on_keyboard_event(event)
    assert called == ["picker"]


def test_ctrl_l_opens_url_dialog(grid_app):
    """Strg+L öffnet den URL-Eingabedialog (open_link_dialog)."""
    called = []
    grid_app.open_link_dialog = lambda: called.append("link")
    event = types.SimpleNamespace(key="l", ctrl=True, shift=False, alt=False)
    grid_app._on_keyboard_event(event)
    assert called == ["link"]


def test_ctrl_comma_opens_settings_dialog(grid_app):
    """Strg+, öffnet die Einstellungen (open_settings_dialog)."""
    called = []
    grid_app.open_settings_dialog = lambda: called.append("settings")
    event = types.SimpleNamespace(key=",", ctrl=True, shift=False, alt=False)
    grid_app._on_keyboard_event(event)
    assert called == ["settings"]


@pytest.mark.parametrize("num_key, expected_cols", [("1", 1), ("2", 2), ("4", 4), ("6", 6), ("8", 8)])
def test_numeric_keys_change_columns(grid_app, num_key, expected_cols):
    """Zifferntasten 1-8 ändern direkt das Spaltenlayout."""
    grid_app.cols = 3
    called = []
    grid_app.set_cols = lambda c: called.append(c)
    event = types.SimpleNamespace(key=num_key, ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event)
    assert called == [expected_cols]


def test_d_key_toggles_download_panel(grid_app):
    """Taste D schaltet das Download-Panel um."""
    called = []
    grid_app.toggle_download_panel = lambda: called.append("panel")
    event = types.SimpleNamespace(key="d", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event)
    assert called == ["panel"]


def test_player_grid_has_toggle_download_panel_in_mro():
    """GAP-TK-01: Verifiziert, dass toggle_download_panel in der MRO von PlayerGridFlet vorhanden ist."""
    from src.player.player_grid import PlayerGridFlet
    assert hasattr(PlayerGridFlet, "toggle_download_panel"), "PlayerGridFlet muss toggle_download_panel besitzen"
    assert callable(getattr(PlayerGridFlet, "toggle_download_panel"))


def test_d_key_executes_real_toggle_download_panel_without_attribute_error(grid_app):
    """GAP-TK-01 Regressions-Test: Taste D und d fuehren echtes toggle_download_panel ohne AttributeError aus."""
    grid_app._update_grid_height = lambda: None
    grid_app._save_app_settings = lambda **kwargs: None

    initial_state = grid_app.download_panel_collapsed
    assert initial_state is False

    # 1. Taste 'd' (Kleinbuchstabe)
    event_lower = types.SimpleNamespace(key="d", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event_lower)
    assert grid_app.download_panel_collapsed is True, "Panel muss nach 'd' eingeklappt sein"

    # 2. Taste 'D' (Grossbuchstabe)
    event_upper = types.SimpleNamespace(key="D", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event_upper)
    assert grid_app.download_panel_collapsed is False, "Panel muss nach 'D' wieder ausgeklappt sein"


@pytest.mark.parametrize("key_name", ["f", "F", "f11", "F11"])
def test_f_and_f11_toggle_fullscreen(grid_app, key_name):
    """Tasten F und F11 schalten den Vollbildmodus um."""
    called = []
    grid_app._toggle_window_fullscreen = lambda: called.append("fullscreen")
    event = types.SimpleNamespace(key=key_name, ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event)
    assert called == ["fullscreen"]


def test_escape_closes_active_dialog(grid_app):
    """Escape schließt einen aktiven Dialog."""
    called = []
    grid_app._active_dialog = types.SimpleNamespace(open=True)
    grid_app._close_dialog = lambda: called.append("closed")
    event = types.SimpleNamespace(key="escape", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event)
    assert called == ["closed"]


def test_escape_exits_fullscreen_via_native_window_full_screen(grid_app):
    """FA-TK-01: Escape beendet den Vollbildmodus, wenn window.full_screen aktiv ist."""
    called = []
    grid_app.page.window.full_screen = True
    grid_app._toggle_window_fullscreen = lambda: called.append("fullscreen_toggled")
    event = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event)
    assert called == ["fullscreen_toggled"], f"Erwartet ['fullscreen_toggled'], erhalten: {called}"


def test_escape_does_not_toggle_fullscreen_when_not_in_fullscreen(grid_app):
    """FA-TK-01: Escape tut nichts bzgl. Vollbild, wenn das Fenster nicht im Vollbild ist."""
    called = []
    grid_app.page.window.full_screen = False
    grid_app._toggle_window_fullscreen = lambda: called.append("fullscreen_toggled")
    event = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event)
    assert called == [], f"Erwartet [], erhalten: {called}"


def test_toggle_window_fullscreen_updates_native_flet_window(grid_app):
    """GAP-TK-02: _toggle_window_fullscreen setzt die native Flet-Eigenschaft full_screen."""
    grid_app.page.window = ft.Window()
    assert grid_app.page.window.full_screen is False

    # 1. Vollbild aktivieren
    grid_app._toggle_window_fullscreen()
    assert grid_app.page.window.full_screen is True
    assert grid_app.status.value == "Vollbildmodus aktiviert."

    # 2. Escape drücken -> muss Vollbild beenden
    event = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event)
    assert grid_app.page.window.full_screen is False
    assert grid_app.status.value == "Vollbildmodus beendet."


def test_escape_dialog_priority_over_fullscreen(grid_app):
    """FA-TK-01: Bei offenem Dialog schließt Escape nur den Dialog, nicht das Vollbild."""
    grid_app.page.window = ft.Window()
    grid_app.page.window.full_screen = True
    grid_app._active_dialog = types.SimpleNamespace(open=True)

    closed_dialog = []
    toggled_fs = []
    grid_app._close_dialog = lambda: closed_dialog.append("closed")
    grid_app._toggle_window_fullscreen = lambda: toggled_fs.append("toggled")

    event = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)
    grid_app._on_keyboard_event(event)

    assert closed_dialog == ["closed"], "Dialog muss geschlossen werden"
    assert toggled_fs == [], "Vollbild darf nicht umgeschaltet werden, wenn Dialog offen war"


def test_persist_runtime_settings_when_roomcards_browser_is_none(grid_app):
    """Prüft, dass _persist_runtime_settings kein AttributeError wirft wenn roomcards_browser None ist."""
    grid_app.player_only_mode = False
    grid_app.roomcards_browser = None
    grid_app._current_window_size = lambda: (1280, 900)
    grid_app.cols = 3
    grid_app.download_tab = "active"
    grid_app.download_panel_collapsed = False
    # Soll ohne AttributeError durchlaufen
    grid_app._persist_runtime_settings()


