"""Adversarial Stress Tests & Oracles for GAP-TK-01 and GAP-TK-02.

Prüft Tastenkombinationen, Vollbild-Zustandsmaschine, Dialog-Priorität,
Spalten-Wiederherstellung und Randfälle unter extremen Bedingungen.
"""

from __future__ import annotations

import random
import types
from pathlib import Path
import flet as ft
import pytest

from src.player.player_grid import _build_dist2_selftest_instance


@pytest.fixture
def adversarial_grid(tmp_path: Path):
    """Erzeugt eine Testinstanz von PlayerGridFlet für adversarielle Stresstests."""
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
    instance.cols = 3
    instance.cols_dropdown = types.SimpleNamespace(value="3")
    instance.grid = types.SimpleNamespace(runs_count=3, controls=[])
    instance._update_grid_height = lambda: None
    instance._save_app_settings = lambda **kwargs: None
    instance.page.window = ft.Window()
    instance.page.window.full_screen = False
    instance.page.window.fullscreen = False
    instance.entries = []
    # Stubs für Dialoge
    instance.link_input = types.SimpleNamespace(value="")
    instance.link_dialog = ft.AlertDialog(title=ft.Text("URL"))
    instance.pick_local_files = lambda *args: None
    return instance


def _create_mock_entry(entry_id: int, is_fs: bool = False) -> dict:
    """Hilfsfunktion zum Erstellen eines Mock-Player-Entries mit Card und Button."""
    icon_ctrl = ft.Icon(ft.Icons.FULLSCREEN_EXIT if is_fs else ft.Icons.FULLSCREEN)
    text_ctrl = ft.Text("Vollbild")
    btn = ft.Container(
        content=ft.Row(controls=[icon_ctrl, text_ctrl]),
    )
    card = ft.Container()
    card.player_fullscreen_button = btn
    return {
        "id": entry_id,
        "card": card,
        "player_state": {"muted": False, "playing": True, "volume": 100.0},
        "label": f"Quelle {entry_id}",
    }


# ==============================================================================
# Group 1: Rapid Alternating Presses & State Oscillation
# ==============================================================================

def test_rapid_alternating_d_key_toggles(adversarial_grid):
    """Adversariell: 60 schnelle abwechselnde Tastendrücke ('d' / 'D') dürfen nicht desynchronisieren."""
    initial = adversarial_grid.download_panel_collapsed
    expected = initial

    for i in range(60):
        key = "d" if i % 2 == 0 else "D"
        event = types.SimpleNamespace(key=key, ctrl=False, shift=(key == "D"), alt=False)
        adversarial_grid._on_keyboard_event(event)
        expected = not expected
        assert adversarial_grid.download_panel_collapsed is expected, (
            f"Schritt {i}: download_panel_collapsed sollte {expected} sein nach Taste '{key}'"
        )


def test_rapid_alternating_fullscreen_keys(adversarial_grid):
    """Adversariell: 60 abwechselnde Tastendrücke von F und F11 schalten Vollbild zuverlässig um."""
    window = adversarial_grid.page.window
    assert window.full_screen is False

    keys = ["f", "F11", "F", "f11"]
    for i in range(60):
        key = keys[i % len(keys)]
        event = types.SimpleNamespace(key=key, ctrl=False, shift=False, alt=False)
        adversarial_grid._on_keyboard_event(event)
        expected_fs = (i % 2 == 0)
        assert window.full_screen is expected_fs, f"Schritt {i}: full_screen sollte {expected_fs} sein nach '{key}'"
        assert window.fullscreen is expected_fs, f"Schritt {i}: fullscreen sollte synchron {expected_fs} sein"
        if expected_fs:
            assert adversarial_grid.status.value == "Vollbildmodus aktiviert."
        else:
            assert adversarial_grid.status.value == "Vollbildmodus beendet."


def test_rapid_interleaved_f_and_escape(adversarial_grid):
    """Adversariell: 40 Zyklen von F (Aktivieren) gefolgt von ESCAPE (Beenden)."""
    window = adversarial_grid.page.window

    for cycle in range(40):
        # 1. F druecken -> Vollbild an
        event_f = types.SimpleNamespace(key="f", ctrl=False, shift=False, alt=False)
        adversarial_grid._on_keyboard_event(event_f)
        assert window.full_screen is True, f"Zyklus {cycle}: Vollbild muss nach 'f' an sein"

        # 2. ESCAPE druecken -> Vollbild aus
        event_esc = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)
        adversarial_grid._on_keyboard_event(event_esc)
        assert window.full_screen is False, f"Zyklus {cycle}: Vollbild muss nach 'ESCAPE' aus sein"


def test_idempotent_redundant_escape_presses(adversarial_grid):
    """Adversariell: Mehrmaliges Drücken von ESCAPE ohne aktives Vollbild bleibt wirkungslos."""
    window = adversarial_grid.page.window
    window.full_screen = False
    adversarial_grid.status.value = "Status Unveraendert"

    for _ in range(30):
        event = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)
        adversarial_grid._on_keyboard_event(event)
        assert window.full_screen is False
        assert adversarial_grid.status.value == "Status Unveraendert"


def test_escape_burst_in_fullscreen(adversarial_grid):
    """Adversariell: Ein Burst von 20 ESCAPE-Drücken im Vollbild beendet es beim ersten und ignoriert den Rest."""
    window = adversarial_grid.page.window
    window.full_screen = True

    event = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)
    # Erster Druck beendet Vollbild
    adversarial_grid._on_keyboard_event(event)
    assert window.full_screen is False
    assert adversarial_grid.status.value == "Vollbildmodus beendet."

    # Naechste 19 Druecke duerfen nichts mehr aendern
    for i in range(19):
        adversarial_grid.status.value = "Bleibt So"
        adversarial_grid._on_keyboard_event(event)
        assert window.full_screen is False
        assert adversarial_grid.status.value == "Bleibt So"


# ==============================================================================
# Group 2: Empty Entries & Malformed Entries Robustness
# ==============================================================================

def test_all_shortcuts_with_empty_entries(adversarial_grid):
    """Adversariell: Alle Tastenkombinationen müssen mit leerer entries-Liste fehlerfrei durchlaufen."""
    adversarial_grid.entries = []
    shortcuts = [
        types.SimpleNamespace(key="d", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="D", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="f", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="F", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="f11", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="F11", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="escape", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="m", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="m", ctrl=False, shift=True, alt=False),
        types.SimpleNamespace(key=" ", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="SPACE", ctrl=False, shift=True, alt=False),
        types.SimpleNamespace(key="1", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="8", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="w", ctrl=True, shift=False, alt=False),
        types.SimpleNamespace(key="o", ctrl=True, shift=False, alt=False),
        types.SimpleNamespace(key="l", ctrl=True, shift=False, alt=False),
        types.SimpleNamespace(key=",", ctrl=True, shift=False, alt=False),
        types.SimpleNamespace(key="r", ctrl=False, shift=False, alt=False),
    ]

    for event in shortcuts:
        try:
            adversarial_grid._on_keyboard_event(event)
        except Exception as exc:
            pytest.fail(f"Shortcut key={event.key} ctrl={getattr(event, 'ctrl', False)} warf {type(exc).__name__}: {exc}")


def test_malformed_entries_handling(adversarial_grid):
    """Adversariell: Vollbild- und Shortcut-Logik stürzt bei unvollständigen Entry-Objekten nicht ab."""
    adversarial_grid.entries = [
        {},  # Leeres Dict
        {"id": 1, "card": None},
        {"id": 2, "card": types.SimpleNamespace()},  # Card ohne player_fullscreen_button
        {"id": 3, "card": types.SimpleNamespace(player_fullscreen_button=None)},
        {"id": 4, "card": types.SimpleNamespace(player_fullscreen_button=types.SimpleNamespace(content=None))},
        {"id": 5, "card": types.SimpleNamespace(player_fullscreen_button=types.SimpleNamespace(content=types.SimpleNamespace(controls=[])))},
    ]

    # Vollbild aktivieren und deaktivieren
    adversarial_grid._toggle_window_fullscreen()
    assert adversarial_grid.page.window.full_screen is True
    adversarial_grid._toggle_window_fullscreen()
    assert adversarial_grid.page.window.full_screen is False


# ==============================================================================
# Group 3: Active Dialog Trapping & Isolation
# ==============================================================================

def test_active_dialog_blocks_all_shortcuts_except_escape(adversarial_grid):
    """Adversariell: Ein aktiver Dialog blockiert alle Tastaturaktionen außer ESCAPE."""
    adversarial_grid.download_panel_collapsed = False
    adversarial_grid.cols = 3
    adversarial_grid.page.window.full_screen = False

    dialog = ft.AlertDialog(title=ft.Text("Test Dialog"), open=True)
    adversarial_grid._active_dialog = dialog

    called_actions = []
    adversarial_grid.toggle_download_panel = lambda: called_actions.append("download_panel")
    adversarial_grid._toggle_window_fullscreen = lambda: called_actions.append("fullscreen")
    adversarial_grid.set_cols = lambda c: called_actions.append(f"cols_{c}")
    adversarial_grid.open_roomcards_web = lambda: called_actions.append("roomcards")

    # Tastendrücke, die geblockt werden müssen
    blocked_keys = [
        types.SimpleNamespace(key="d", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="D", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="f", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="F", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="f11", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="1", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="4", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="r", ctrl=False, shift=False, alt=False),
        types.SimpleNamespace(key="o", ctrl=True, shift=False, alt=False),
        types.SimpleNamespace(key="l", ctrl=True, shift=False, alt=False),
        types.SimpleNamespace(key="w", ctrl=True, shift=False, alt=False),
    ]

    for ev in blocked_keys:
        adversarial_grid._on_keyboard_event(ev)
        assert called_actions == [], f"Aktion wurde trotz aktivem Dialog ausgeführt bei '{ev.key}': {called_actions}"

    assert adversarial_grid._active_dialog is dialog
    assert adversarial_grid.page.window.full_screen is False


def test_escape_closes_dialog_without_exiting_fullscreen_first(adversarial_grid):
    """Adversariell: Wenn Vollbild aktiv UND ein Dialog offen ist, schließt 1. ESCAPE nur Dialog, 2. ESCAPE Vollbild."""
    window = adversarial_grid.page.window
    window.full_screen = True
    window.fullscreen = True

    dialog = ft.AlertDialog(title=ft.Text("Offener Dialog"), open=True)
    adversarial_grid._active_dialog = dialog

    closed_dialogs = []
    adversarial_grid._close_dialog = lambda: (
        closed_dialogs.append("closed"),
        setattr(adversarial_grid, "_active_dialog", None),
    )

    esc_event = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)

    # 1. ESCAPE: Schließt nur den Dialog
    adversarial_grid._on_keyboard_event(esc_event)
    assert closed_dialogs == ["closed"]
    assert adversarial_grid._active_dialog is None
    assert window.full_screen is True, "Vollbild muss nach erstem ESCAPE noch an sein!"

    # 2. ESCAPE: Beendet jetzt das Vollbild
    adversarial_grid._on_keyboard_event(esc_event)
    assert window.full_screen is False, "Vollbild muss nach zweitem ESCAPE beendet sein!"
    assert adversarial_grid.status.value == "Vollbildmodus beendet."


# ==============================================================================
# Group 4: Asymmetric Fullscreen Entry/Exit & Card Button Sync
# ==============================================================================

def test_fullscreen_entry_via_card_button_and_exit_via_escape(adversarial_grid):
    """Adversariell: Eintritt via Card-Button (eid=10), Austritt via ESCAPE -> Spalten & Icons verifiziert."""
    entry = _create_mock_entry(entry_id=10)
    adversarial_grid.entries = [entry]
    adversarial_grid.cols = 4

    # 1. Eintritt via Card-Button
    adversarial_grid._toggle_window_fullscreen(entry_id=10)
    assert adversarial_grid.page.window.full_screen is True
    assert adversarial_grid.cols == 1, "Spaltenanzahl muss bei Karten-Vollbild auf 1 reduziert werden"
    assert getattr(adversarial_grid, "_pre_fullscreen_cols", None) == 4
    # Card-Icon muss FULLSCREEN_EXIT zeigen
    icon_ctrl = entry["card"].player_fullscreen_button.content.controls[0]
    assert icon_ctrl.icon == ft.Icons.FULLSCREEN_EXIT

    # 2. Austritt via ESCAPE Tastatur-Shortcut
    esc_event = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)
    adversarial_grid._on_keyboard_event(esc_event)
    assert adversarial_grid.page.window.full_screen is False
    assert adversarial_grid.cols == 4, "Spaltenanzahl muss auf _pre_fullscreen_cols (4) zurueckgestellt werden"
    assert not hasattr(adversarial_grid, "_pre_fullscreen_cols"), "_pre_fullscreen_cols muss aufgeraeumt sein"
    # Card-Icon muss wieder FULLSCREEN zeigen
    assert icon_ctrl.icon == ft.Icons.FULLSCREEN


def test_fullscreen_entry_via_f_key_and_exit_via_card_button(adversarial_grid):
    """Adversariell: Eintritt via F-Taste (Fenster-Vollbild), Austritt via Card-Button."""
    entry = _create_mock_entry(entry_id=20)
    adversarial_grid.entries = [entry]
    adversarial_grid.cols = 3

    # 1. Eintritt via F
    f_event = types.SimpleNamespace(key="F", ctrl=False, shift=False, alt=False)
    adversarial_grid._on_keyboard_event(f_event)
    assert adversarial_grid.page.window.full_screen is True
    # Fenster-Vollbild aendert Spaltenanzahl NICHT
    assert adversarial_grid.cols == 3
    assert not hasattr(adversarial_grid, "_pre_fullscreen_cols")
    icon_ctrl = entry["card"].player_fullscreen_button.content.controls[0]
    assert icon_ctrl.icon == ft.Icons.FULLSCREEN_EXIT

    # 2. Austritt via Card-Button (eid=20)
    adversarial_grid._toggle_window_fullscreen(entry_id=20)
    assert adversarial_grid.page.window.full_screen is False
    assert adversarial_grid.cols == 3
    assert icon_ctrl.icon == ft.Icons.FULLSCREEN


def test_consecutive_multi_card_fullscreen_cycles(adversarial_grid):
    """Adversariell: Mehrere Karten abwechselnd im Vollbild oeffnen und per ESCAPE schliessen."""
    entry1 = _create_mock_entry(entry_id=1)
    entry2 = _create_mock_entry(entry_id=2)
    adversarial_grid.entries = [entry1, entry2]
    adversarial_grid.cols = 2

    esc_event = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)

    # Zyklus Karte 1
    adversarial_grid._toggle_window_fullscreen(entry_id=1)
    assert adversarial_grid.cols == 1
    adversarial_grid._on_keyboard_event(esc_event)
    assert adversarial_grid.cols == 2
    assert not hasattr(adversarial_grid, "_pre_fullscreen_cols")

    # Zyklus Karte 2
    adversarial_grid._toggle_window_fullscreen(entry_id=2)
    assert adversarial_grid.cols == 1
    adversarial_grid._on_keyboard_event(esc_event)
    assert adversarial_grid.cols == 2
    assert not hasattr(adversarial_grid, "_pre_fullscreen_cols")


# ==============================================================================
# Group 5: Column Count Restoration Invariants (_pre_fullscreen_cols)
# ==============================================================================

@pytest.mark.parametrize("initial_cols", [1, 2, 3, 4, 5, 6, 7, 8])
def test_pre_fullscreen_cols_restoration_across_all_column_values(adversarial_grid, initial_cols):
    """Adversariell: Für alle Spaltenwerte 1..8 wird der Zustand nach Vollbild-Exit exakt wiederhergestellt."""
    adversarial_grid.cols = initial_cols
    entry = _create_mock_entry(entry_id=99)
    adversarial_grid.entries = [entry]

    # Eintritt in Vollbild via Karte
    adversarial_grid._toggle_window_fullscreen(entry_id=99)
    assert adversarial_grid.cols == 1
    assert getattr(adversarial_grid, "_pre_fullscreen_cols", None) == initial_cols

    # Austritt via ESCAPE
    esc_event = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)
    adversarial_grid._on_keyboard_event(esc_event)
    assert adversarial_grid.cols == initial_cols
    assert not hasattr(adversarial_grid, "_pre_fullscreen_cols")


def test_repeated_card_fullscreen_toggle_loop(adversarial_grid):
    """Adversariell: 20-faches Wiederholen von Vollbild an/aus via ESCAPE führt zu keinem Spalten-Drift."""
    adversarial_grid.cols = 5
    entry = _create_mock_entry(entry_id=42)
    adversarial_grid.entries = [entry]
    esc_event = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)

    for i in range(20):
        adversarial_grid._toggle_window_fullscreen(entry_id=42)
        assert adversarial_grid.cols == 1
        adversarial_grid._on_keyboard_event(esc_event)
        assert adversarial_grid.cols == 5, f"Spaltenanzahl driftete in Iteration {i}"
        assert not hasattr(adversarial_grid, "_pre_fullscreen_cols")


# ==============================================================================
# Group 6: Event Object Fuzzing & Independent State Machine Oracle
# ==============================================================================

def test_event_object_fuzzing(adversarial_grid):
    """Adversariell: Fuzzing von KeyboardEvent mit extremen, leeren oder Modifikator-Feldern."""
    weird_events = [
        types.SimpleNamespace(key=""),
        types.SimpleNamespace(key=None),
        types.SimpleNamespace(key="UNKNOWN_SUPER_KEY"),
        types.SimpleNamespace(key="d", ctrl=True),  # Strg+D darf Download-Panel NICHT toggeln
        types.SimpleNamespace(key="f", ctrl=True),  # Strg+F darf Vollbild NICHT toggeln
        types.SimpleNamespace(key="ESCAPE", ctrl=True),  # Strg+Escape
    ]

    initial_panel = adversarial_grid.download_panel_collapsed
    initial_fs = adversarial_grid.page.window.full_screen

    for idx, ev in enumerate(weird_events):
        try:
            adversarial_grid._on_keyboard_event(ev)
        except Exception as exc:
            pytest.fail(f"Event #{idx} {ev} warf unhandled {type(exc).__name__}: {exc}")

    # Panel und Fullscreen dürfen sich durch ungültige/modifizierte Keys nicht verändert haben
    assert adversarial_grid.download_panel_collapsed is initial_panel
    assert adversarial_grid.page.window.full_screen is initial_fs


def test_alt_modifier_bleed_through_behavior(adversarial_grid):
    """Verifiziert, dass Alt-Tastenkombinationen wie Alt+D ignorieren und das Download-Panel NICHT toggeln."""
    initial_panel = adversarial_grid.download_panel_collapsed
    alt_d_event = types.SimpleNamespace(key="d", ctrl=False, shift=False, alt=True)
    adversarial_grid._on_keyboard_event(alt_d_event)
    assert adversarial_grid.download_panel_collapsed is initial_panel


def test_state_machine_oracle_random_walk(adversarial_grid):
    """Adversarieller Orakel-Test: 200 deterministisch pseudozufällige Aktionen werden mit Orakel abgeglichen."""
    rng = random.Random(42)

    entry = _create_mock_entry(entry_id=1)
    adversarial_grid.entries = [entry]

    # Oracle State
    oracle_fs = False
    oracle_panel_collapsed = False
    oracle_cols = 3
    oracle_dialog = False
    oracle_pre_cols: int | None = None

    adversarial_grid.cols = oracle_cols
    adversarial_grid.download_panel_collapsed = oracle_panel_collapsed
    adversarial_grid.page.window.full_screen = oracle_fs

    actions = [
        "d", "D", "f", "F", "f11", "F11", "esc",
        "open_dialog", "card_fs", "num_cols", "bogus",
    ]

    for step in range(200):
        action = rng.choice(actions)

        if action in ("d", "D"):
            # Wenn Dialog offen: geblockt
            if not oracle_dialog:
                oracle_panel_collapsed = not oracle_panel_collapsed
            ev = types.SimpleNamespace(key=action, ctrl=False, shift=(action == "D"), alt=False)
            adversarial_grid._on_keyboard_event(ev)

        elif action in ("f", "F", "f11", "F11"):
            if not oracle_dialog:
                if oracle_fs:
                    # Vollbild beenden
                    oracle_fs = False
                    if oracle_pre_cols is not None:
                        oracle_cols = oracle_pre_cols
                        oracle_pre_cols = None
                else:
                    # Vollbild starten via Key (pre_cols wird hier nicht gesetzt)
                    oracle_fs = True
            ev = types.SimpleNamespace(key=action, ctrl=False, shift=False, alt=False)
            adversarial_grid._on_keyboard_event(ev)

        elif action == "esc":
            if oracle_dialog:
                # Schließt Dialog (wird durch _on_keyboard_event ausgeführt)
                oracle_dialog = False
            elif oracle_fs:
                # Schließt Vollbild
                oracle_fs = False
                if oracle_pre_cols is not None:
                    oracle_cols = oracle_pre_cols
                    oracle_pre_cols = None
            ev = types.SimpleNamespace(key="ESCAPE", ctrl=False, shift=False, alt=False)
            adversarial_grid._on_keyboard_event(ev)

        elif action == "open_dialog":
            if not oracle_dialog:
                oracle_dialog = True
                dlg = ft.AlertDialog(title=ft.Text(f"Dialog {step}"), open=True)
                adversarial_grid._show_dialog(dlg)

        elif action == "card_fs":
            # Card-Button Click
            if oracle_fs:
                oracle_fs = False
                if oracle_pre_cols is not None:
                    oracle_cols = oracle_pre_cols
                    oracle_pre_cols = None
            else:
                oracle_fs = True
                oracle_pre_cols = oracle_cols
                oracle_cols = 1
            adversarial_grid._toggle_window_fullscreen(entry_id=1)

        elif action == "num_cols":
            target = rng.choice([1, 2, 4, 6])
            if not oracle_dialog:
                oracle_cols = target
            ev = types.SimpleNamespace(key=str(target), ctrl=False, shift=False, alt=False)
            adversarial_grid._on_keyboard_event(ev)

        elif action == "bogus":
            ev = types.SimpleNamespace(key="XYZ", ctrl=False, shift=False, alt=False)
            adversarial_grid._on_keyboard_event(ev)

        # Orakel-Asserts nach jedem Schritt
        assert adversarial_grid.page.window.full_screen == oracle_fs, (
            f"Schritt {step} ({action}): full_screen mismatch (actual={adversarial_grid.page.window.full_screen}, oracle={oracle_fs})"
        )
        assert adversarial_grid.download_panel_collapsed == oracle_panel_collapsed, (
            f"Schritt {step} ({action}): panel_collapsed mismatch"
        )
        assert adversarial_grid.cols == oracle_cols, (
            f"Schritt {step} ({action}): cols mismatch (actual={adversarial_grid.cols}, oracle={oracle_cols})"
        )
        assert (adversarial_grid._active_dialog is not None) == oracle_dialog, (
            f"Schritt {step} ({action}): active_dialog mismatch"
        )
