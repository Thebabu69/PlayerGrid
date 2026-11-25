# tests/ui/test_nonblocking_ui_handlers.py
"""AST- und Laufzeit-Prüfung für non-blocking UI-Eventhandler (FA-QS-05).

Verifiziert, dass Event-Handler und Dialog-Methoden in src/ui/ den Flet-Hauptthread
niemals blockieren (kein ungeschuetztes .wait(), kein time.sleep(), kein synchrones
Subprozess- oder Netzwerk-Warten im UI-Loop).
"""

from __future__ import annotations

import ast
import inspect
import threading
import time
from pathlib import Path
from unittest.mock import MagicMock

import pytest

UI_DIR = Path(__file__).resolve().parent.parent.parent / "src" / "ui"


def _find_blocking_calls_in_ast(node: ast.AST) -> list[tuple[int, str]]:
    """Findet potenziell blockierende Aufrufe in einem AST-Knoten."""
    blocking = []
    for sub in ast.walk(node):
        if not isinstance(sub, ast.Call):
            continue
        func = sub.func
        # 1. Prüfe auf .wait() Aufrufe (z.B. Event.wait())
        if isinstance(func, ast.Attribute) and func.attr == "wait":
            # Ausnahme: async wait oder sichere Abfragen
            blocking.append((sub.lineno, ".wait()"))
        # 2. Prüfe auf time.sleep()
        elif isinstance(func, ast.Attribute) and func.attr == "sleep":
            if isinstance(func.value, ast.Name) and func.value.id == "time":
                blocking.append((sub.lineno, "time.sleep()"))
        # 3. Prüfe auf synchrone subprocess.run / check_call / check_output
        elif isinstance(func, ast.Attribute) and func.attr in {
            "run",
            "check_call",
            "check_output",
        }:
            if isinstance(func.value, ast.Name) and func.value.id == "subprocess":
                blocking.append((sub.lineno, f"subprocess.{func.attr}()"))
    return blocking


def test_ui_modules_ast_nonblocking_handlers():
    """Prüft statisch alle Python-Dateien in src/ui/ auf ungeschützte Blocker."""
    ui_files = list(UI_DIR.glob("*.py"))
    assert ui_files, "Keine UI-Dateien unter src/ui/ gefunden"

    violations = []

    for file_path in ui_files:
        tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))

        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue

            name = node.name
            is_handler = (
                name.startswith("_on_")
                or name.startswith("on_")
                or name in {"handler", "choose"}
                or "click" in name
                or "change" in name
            )

            # Prüfe nur Event-Handler oder Dialog-Funktionen
            if not is_handler:
                continue

            calls = _find_blocking_calls_in_ast(node)
            for lineno, call_type in calls:
                # Prüfe, ob es sich um die dokumentierte Ausnahme mit Thread-Check handelt
                source_lines = file_path.read_text(encoding="utf-8").splitlines()
                surrounding = "\n".join(
                    source_lines[max(0, lineno - 5) : min(len(source_lines), lineno + 2)]
                )
                if "threading.current_thread() is not threading.main_thread()" in surrounding:
                    continue

                violations.append(
                    f"{file_path.name}:{lineno} in Handler '{name}' ruft blockierendes {call_type} auf"
                )

    assert not violations, "Gefundene blockierende Aufrufe in UI-Handlern:\n" + "\n".join(
        violations
    )


def test_confirm_duplicate_does_not_block_main_thread():
    """Stellt sicher, dass _confirm_duplicate auf dem Hauptthread nie blockiert."""
    from src.ui.player_dialogs_mixin import PlayerDialogsMixin

    class DummyPlayer(PlayerDialogsMixin):
        def __init__(self):
            self.page = MagicMock()
            self.status = MagicMock()

        def _prompt_duplicate_download(self, room_name, on_choice):
            # Simuliere, dass der Dialog geöffnet wurde aber niemand klickt
            pass

    player = DummyPlayer()
    start_time = time.perf_counter()
    # Muss im Hauptthread sofort False zurückgeben, ohne 30s auf answered.wait zu warten
    res = player._confirm_duplicate("test_room")
    elapsed = time.perf_counter() - start_time

    assert res is False, "Muss auf Hauptthread False zurückgeben"
    assert (
        elapsed < 0.1
    ), f"Darf Hauptthread nicht blockieren (dauerte {elapsed:.3f} s statt < 0.1 s)"


def test_close_dialog_does_not_block_main_thread():
    """Stellt sicher, dass _prompt_close_with_active_recordings nicht blockiert."""
    from src.ui.player_dialogs_mixin import PlayerDialogsMixin

    class DummyPlayer(PlayerDialogsMixin):
        def __init__(self):
            self.page = MagicMock()
            self.status = MagicMock()
            self._close_dialog = MagicMock()
            self._show_dialog = MagicMock()

    player = DummyPlayer()
    start_time = time.perf_counter()
    player._prompt_close_with_active_recordings(
        [({"label": "test"}, {"output_file": Path("test.mkv")})]
    )
    elapsed = time.perf_counter() - start_time

    assert (
        elapsed < 0.1
    ), f"Dialog-Erstellung darf nicht blockieren (dauerte {elapsed:.3f} s statt < 0.1 s)"
    assert player._show_dialog.called
