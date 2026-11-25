"""Unit & Integration Tests for Phase 4 Avidemux-Style Trimmer in PlayerRecordingMixin.

Rules:
- Anti-Mock Pflicht: Reale Flet-Controls (ft.Container, ft.AlertDialog, ft.TextField, ft.Row, ft.Column),
  reale Datenpfade mit tmp_path und realer Dummy-Datei.
- Testet alle 5 Kernanforderungen aus der Spezifikation für das vertikale Großbild-Layout:
  1. Dialog-Initialisierung & Layout (Breite 980px, AlertDialog, 960px PiP-Player, Steuerungszeilen, Zeitleiste).
  2. Marke [A] und [B] Logik (In-Point & Out-Point anhand Playhead-Position).
  3. Dual-Schnittmodi (A-B Entfernen befüllt Schnittliste & calculate_remove_intervals Berechnungen).
  4. Undo-Stack (cut_history wächst bei neuen Schnitten, Undo stellt vorherigen Zustand exakt wieder her).
  5. Timeline-Farbkodierung (Rot für Ausschnitte/Entfernen, Grün für Behalten, Playhead-Nadel auf 960px).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import flet as ft
import pytest

from src.player.player_recording_mixin import PlayerRecordingMixin
from src.runtime.video_trim import calculate_remove_intervals


class DummyTrimHost(PlayerRecordingMixin):
    """Test-Host mit echten Flet-Controls und minimalem State."""

    def __init__(self, download_dir: Path) -> None:
        self.download_dir = download_dir
        self.status = ft.Text("")
        self.entries: list[dict[str, Any]] = []
        self.active_downloads: list[dict[str, Any]] = []
        self.completed_downloads: list[dict[str, Any]] = []
        self.shown_dialog: ft.AlertDialog | None = None
        self.page = type(
            "Page",
            (),
            {
                "update": lambda self: None,
                "dialog": None,
            },
        )()

    def _show_dialog(self, dlg: Any) -> None:
        self.shown_dialog = dlg
        self.page.dialog = dlg

    def _close_dialog(self) -> None:
        self.shown_dialog = None
        self.page.dialog = None

    def _find_entry(self, entry_id: int) -> dict[str, Any] | None:
        for entry in self.entries:
            if entry.get("id") == entry_id:
                return entry
        return None

    def _ensure_entry_player_state(self, entry: dict[str, Any]) -> dict[str, Any]:
        return entry.setdefault("_player_state", {})


@pytest.fixture
def dummy_video_file(tmp_path: Path) -> Path:
    """Erzeugt eine Test-Videodatei auf der Festplatte."""
    video_file = tmp_path / "test_recording.mp4"
    video_file.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom")
    return video_file


def test_dialog_initialization_and_layout(tmp_path: Path, dummy_video_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """1. Testet Dialog-Initialisierung & rein vertikales Großbild-Layout:

    - AlertDialog mit modal=True und Titel 'Avidemux-Style Video-Trimmer'.
    - Gesamtbreite des dialog_content ist exakt 980px.
    - Enthält ft.Column mit 9 Hauptelementen (Header, 960px PiP-Player, Transportzeile,
      Divider, Zeitleisten-Header, 960px Timeline-Bar, Avidemux A-B Zeile, Manuelle Zeilen, Status).
    """
    monkeypatch.setattr("src.runtime.video_trim.probe_duration", lambda _p: 120.0)

    host = DummyTrimHost(tmp_path)
    host.open_manual_trim_dialog(dummy_video_file)

    assert host.shown_dialog is not None
    dlg = host.shown_dialog
    assert isinstance(dlg, ft.AlertDialog)
    assert dlg.modal is True
    assert isinstance(dlg.title, ft.Text)
    assert "Avidemux" in dlg.title.value

    # Dialog Content Container
    content_container = dlg.content
    assert isinstance(content_container, ft.Container)
    assert content_container.width == 980

    main_col = content_container.content
    assert isinstance(main_col, ft.Column)
    assert len(main_col.controls) == 9

    # [0] Header Row (Quelle, Gesamtdauer)
    header_row = main_col.controls[0]
    assert isinstance(header_row, ft.Row)
    assert "Quelle" in header_row.controls[0].value

    # [1] PiP Video Container (960px)
    pip_container = main_col.controls[1]
    assert isinstance(pip_container, ft.Container)
    assert pip_container.width == 960
    assert getattr(pip_container.content, "__class__", None).__name__ == "Video"

    # [2] Transport Controls Row
    pip_controls = main_col.controls[2]
    assert isinstance(pip_controls, ft.Row)
    assert any(isinstance(c, ft.IconButton) and c.tooltip and "Play" in c.tooltip for c in pip_controls.controls)
    assert any(isinstance(c, ft.IconButton) and c.tooltip and "-5s" in c.tooltip for c in pip_controls.controls)
    assert any(isinstance(c, ft.IconButton) and c.tooltip and "+5s" in c.tooltip for c in pip_controls.controls)

    # [3] Divider
    assert isinstance(main_col.controls[3], ft.Divider)

    # [4] Zeitleisten-Header Row
    assert isinstance(main_col.controls[4], ft.Row)

    # [5] Timeline Bar (960px, Stack)
    timeline_bar = main_col.controls[5]
    assert isinstance(timeline_bar, ft.Container)
    assert timeline_bar.width == 960
    assert isinstance(timeline_bar.content, ft.Stack)

    # [6] Avidemux Control Row (A-B Buttons, Sofort-Clip, Entfernen, Undo)
    avidemux_row = main_col.controls[6]
    assert isinstance(avidemux_row, ft.Row)
    assert len(avidemux_row.controls) == 9

    # [7] Manuelle Zeiteingabe Section
    manual_section = main_col.controls[7]
    assert isinstance(manual_section, ft.Container)
    assert isinstance(manual_section.content, ft.Column)

    # [8] Trim Status Text
    status_txt = main_col.controls[8]
    assert isinstance(status_txt, ft.Text)
    assert "Gesamtdauer" in status_txt.value


def test_mark_a_and_b_playhead_logic(tmp_path: Path, dummy_video_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """2. Testet das Setzen von Marke A und Marke B anhand des Playheads im vertikalen Layout.

    - Marke A (In-Point) und Marke B (Out-Point) Buttons auslösen.
    - Textfelder für Start und Ende des aktiven Schnittintervalls müssen aktualisiert werden.
    """
    monkeypatch.setattr("src.runtime.video_trim.probe_duration", lambda _p: 300.0)

    host = DummyTrimHost(tmp_path)
    # Player entry mit aktueller Position 45 Sekunden (45000ms)
    entry = {"id": 1, "_player_state": {"position_ms": 45000}}
    host.entries.append(entry)

    host.open_manual_trim_dialog(dummy_video_file, entry_id=1)
    dlg = host.shown_dialog
    assert dlg is not None

    main_col = dlg.content.content
    avidemux_row = main_col.controls[6]
    mark_a_btn = avidemux_row.controls[0]
    mark_a_text = avidemux_row.controls[1]
    mark_b_btn = avidemux_row.controls[3]
    mark_b_text = avidemux_row.controls[4]

    # Vor dem Klick: initial
    assert "A:" in mark_a_text.value

    # Klick auf [A]
    mark_a_btn.on_click(None)
    assert mark_a_text.value == "A: 00:45"

    # Aktualisiere Player Position auf 110s
    entry["_player_state"]["position_ms"] = 110000
    # Klick auf [B]
    mark_b_btn.on_click(None)
    assert mark_b_text.value == "B: 01:50"

    # Prüfe, dass die Werte auch in den TextFields des aktuellen Intervalls gelandet sind
    manual_section = main_col.controls[7]
    interval_container = manual_section.content.controls[1]
    first_row = interval_container.controls[0]
    start_tf = first_row.controls[0]
    end_tf = first_row.controls[2]

    assert start_tf.value == "00:45"
    assert end_tf.value == "01:50"


def test_dual_cut_modes_and_interval_calculation(tmp_path: Path, dummy_video_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """3. Testet Dual-Schnittmodi:

    - 'A-B Entfernen' (remove_ab_btn) setzt Modus auf 'remove', sichert Snapshot,
      fügt neue Zeile für den nächsten Schnittpunkt an und leert A/B.
    - calculate_remove_intervals verhält sich für 'keep' und 'remove' mathematisch korrekt.
    """
    monkeypatch.setattr("src.runtime.video_trim.probe_duration", lambda _p: 200.0)

    host = DummyTrimHost(tmp_path)
    entry = {"id": 2, "_player_state": {"position_ms": 20000}}
    host.entries.append(entry)

    host.open_manual_trim_dialog(dummy_video_file, entry_id=2)
    dlg = host.shown_dialog
    assert dlg is not None

    main_col = dlg.content.content
    avidemux_row = main_col.controls[6]
    mark_a_btn = avidemux_row.controls[0]
    mark_b_btn = avidemux_row.controls[3]
    remove_ab_btn = avidemux_row.controls[7]

    manual_section = main_col.controls[7]
    manual_header = manual_section.content.controls[0]
    mode_radio = manual_header.controls[0].controls[1]
    interval_container = manual_section.content.controls[1]

    # Initial: Modus ist "keep", genau 1 Zeile
    assert mode_radio.value == "keep"
    assert len(interval_container.controls) == 1

    # Playhead auf 20s setzen für Marke A
    mark_a_btn.on_click(None)
    # Playhead auf 50s setzen für Marke B
    entry["_player_state"]["position_ms"] = 50000
    mark_b_btn.on_click(None)

    # Klick auf "A-B Löschen / Entfernen"
    remove_ab_btn.on_click(None)

    # Nach dem Klick muss der Modus auf "remove" gewechselt haben
    assert mode_radio.value == "remove"
    # Und es existieren nun 2 Zeilen (die vorherige mit 20-50s und die neue vorbereitete)
    assert len(interval_container.controls) == 2
    first_row_start = interval_container.controls[0].controls[0].value
    first_row_end = interval_container.controls[0].controls[2].value
    assert first_row_start == "00:20"
    assert first_row_end == "00:50"

    # Teste calculate_remove_intervals für Modus "remove"
    # Wenn [20, 50] entfernt wird, muss das Intervall [(20.0, 50.0)] als remove_intervals zurückgegeben werden
    remove_res = calculate_remove_intervals(200.0, [(20.0, 50.0)], mode="remove")
    assert remove_res == [(20.0, 50.0)]

    # Teste calculate_remove_intervals für Modus "keep"
    # Wenn [20, 50] behalten werden soll bei Gesamtlänge 200s, müssen [0, 20] und [50, 200] entfernt werden
    keep_res = calculate_remove_intervals(200.0, [(20.0, 50.0)], mode="keep")
    assert keep_res == [(0.0, 20.0), (50.0, 200.0)]


def test_undo_stack_restores_previous_state(tmp_path: Path, dummy_video_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """4. Testet den Undo-Stack:

    - Undo-Button ist anfangs deaktiviert (len(cut_history) <= 1).
    - Nach Hinzufügen / Entfernen von Schnittpunkten wird Undo aktiv.
    - Klick auf Undo stellt exakt den vorherigen Modus und die vorherigen Intervalle wieder her.
    """
    monkeypatch.setattr("src.runtime.video_trim.probe_duration", lambda _p: 180.0)

    host = DummyTrimHost(tmp_path)
    entry = {"id": 3, "_player_state": {"position_ms": 10000}}
    host.entries.append(entry)

    host.open_manual_trim_dialog(dummy_video_file, entry_id=3)
    dlg = host.shown_dialog
    assert dlg is not None

    main_col = dlg.content.content
    avidemux_row = main_col.controls[6]
    mark_a_btn = avidemux_row.controls[0]
    mark_b_btn = avidemux_row.controls[3]
    remove_ab_btn = avidemux_row.controls[7]
    undo_btn = avidemux_row.controls[8]

    manual_section = main_col.controls[7]
    manual_header = manual_section.content.controls[0]
    mode_radio = manual_header.controls[0].controls[1]
    interval_container = manual_section.content.controls[1]

    # Initial: Undo deaktiviert
    assert undo_btn.disabled is True
    assert mode_radio.value == "keep"
    assert len(interval_container.controls) == 1

    # Schritt 1: A auf 10s, B auf 40s setzen
    mark_a_btn.on_click(None)
    entry["_player_state"]["position_ms"] = 40000
    mark_b_btn.on_click(None)

    # Schnitt 1 entfernen hinzufügen
    remove_ab_btn.on_click(None)

    assert mode_radio.value == "remove"
    assert len(interval_container.controls) == 2
    assert undo_btn.disabled is False

    # Schritt 2: Klick auf Undo -> Stellt den Zustand vor "A-B Entfernen" wieder her
    undo_btn.on_click(None)

    assert mode_radio.value == "keep"
    assert len(interval_container.controls) == 1
    # Undo ist nun wieder an der Basis (Initialzustand)
    assert undo_btn.disabled is True


def test_timeline_color_coding_visualization(tmp_path: Path, dummy_video_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """5. Testet die Timeline-Farbkodierung:

    - Im 'remove' Modus: Hintergrund ist dunkelgrün (#065F46), Segmente sind rot (#E11D48).
    - Im 'keep' Modus: Hintergrund ist graublau (#334155), Segmente sind grün (#10B981).
    - Playhead-Nadel (#FFFFFF) wird auf der 960px Timeline gezeichnet, wenn der Playhead > 0 ist.
    """
    monkeypatch.setattr("src.runtime.video_trim.probe_duration", lambda _p: 100.0)

    host = DummyTrimHost(tmp_path)
    entry = {"id": 4, "_player_state": {"position_ms": 30000}}
    host.entries.append(entry)

    host.open_manual_trim_dialog(dummy_video_file, entry_id=4)
    dlg = host.shown_dialog
    assert dlg is not None

    main_col = dlg.content.content
    pip_container = main_col.controls[1]
    pip_video = pip_container.content
    timeline_bar = main_col.controls[5]
    assert isinstance(timeline_bar, ft.Container)
    assert timeline_bar.width == 960

    manual_section = main_col.controls[7]
    mode_radio = manual_section.content.controls[0].controls[0].controls[1]

    # Initial Modus ist 'keep'
    # Stack-Controls in timeline_bar
    stack = timeline_bar.content
    assert isinstance(stack, ft.Stack)
    assert len(stack.controls) >= 2  # Hintergrund + Segment

    # Basis Hintergrund für 'keep'
    base_bg_keep = stack.controls[0]
    assert base_bg_keep.bgcolor == "#334155"

    # Segment im Modus 'keep' ist grün (#10B981)
    seg_keep = stack.controls[1]
    assert seg_keep.bgcolor == "#10B981"

    # Umschalten auf 'remove'
    mode_radio.value = "remove"
    mode_radio.on_change(None)

    stack_remove = timeline_bar.content
    # Basis Hintergrund für 'remove' ist dunkelgrün (#065F46)
    base_bg_remove = stack_remove.controls[0]
    assert base_bg_remove.bgcolor == "#065F46"

    # Segment im Modus 'remove' ist rot (#E11D48)
    seg_remove = stack_remove.controls[1]
    assert seg_remove.bgcolor == "#E11D48"

    # Playhead-Nadel testen: Wir simulieren PiP-Position 25s
    pos_event = type("PosEvent", (), {"position": 25000})()
    pip_video.on_position_change(pos_event)

    # Der Stack enthält jetzt: [base_bg, seg_ctrl, playhead_pin]
    stack_with_pin = timeline_bar.content
    assert len(stack_with_pin.controls) == 3
    playhead_pin = stack_with_pin.controls[2]
    assert playhead_pin.bgcolor == "#FFFFFF"
    assert playhead_pin.width == 2
    # Bei 25s von 100s auf 960px Timeline: left = 0.25 * 960.0 = 240.0px
    assert playhead_pin.left == 240.0
