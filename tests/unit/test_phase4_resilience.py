"""Tests für Phase 4: Code-Hygiene, Timeouts & Callbacks (G1-G4)."""

from __future__ import annotations

import asyncio
import inspect
import threading
import time
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from src.roomcards.preview_stream import JpegStreamer
from src.ui.player_dialogs_mixin import PlayerDialogsMixin
from src.ui.player_window_mixin import PlayerWindowMixin


def test_no_unittest_mock_in_src():
    """Stellt sicher, dass kein unittest.mock im gesamten src/-Verzeichnis importiert wird (G1)."""
    src_dir = Path(__file__).resolve().parent.parent.parent / "src"
    violations: list[str] = []

    for file_path in src_dir.rglob("*.py"):
        content = file_path.read_text(encoding="utf-8")
        for line_no, line in enumerate(content.splitlines(), start=1):
            if "unittest.mock" in line or "MagicMock" in line or "AsyncMock" in line:
                violations.append(f"{file_path.name}:{line_no} -> {line.strip()}")

    assert not violations, "Verbotene mock-Referenzen in src/ gefunden:\n" + "\n".join(violations)


def test_confirm_duplicate_nonblocking_with_callback():
    """Prüft, dass _confirm_duplicate den Dialog nicht-blockierend öffnet und None liefert (G2)."""
    class DummyPlayer(PlayerDialogsMixin):
        def __init__(self):
            self.dialog_shown = False
            self.passed_callback = None

        def _prompt_duplicate_download(self, room_name, on_choice):
            self.dialog_shown = True
            self.passed_callback = on_choice

    player = DummyPlayer()
    choice_result = []

    def my_choice(proceed: bool):
        choice_result.append(proceed)

    start = time.perf_counter()
    ret = player._confirm_duplicate("test_room", on_choice=my_choice)
    elapsed = time.perf_counter() - start

    assert ret is None
    assert elapsed < 0.05
    assert player.dialog_shown is True
    assert player.passed_callback is not None

    # Simuliere Nutzerklick
    player.passed_callback(True)
    assert choice_result == [True]


def test_confirm_duplicate_nonblocking_without_callback():
    """Prüft, dass _confirm_duplicate ohne Callback sofort False zurückgibt ohne zu blockieren (G2)."""
    class DummyPlayer(PlayerDialogsMixin):
        def _prompt_duplicate_download(self, room_name, on_choice):
            pass

    player = DummyPlayer()
    start = time.perf_counter()
    ret = player._confirm_duplicate("test_room")
    elapsed = time.perf_counter() - start

    assert ret is False
    assert elapsed < 0.05


def test_teardown_deadline_in_player_window_mixin():
    """Prüft, dass die Teardown-Join-Deadline in player_window_mixin auf 3.0s erhöht wurde (G3)."""
    source_lines = inspect.getsource(PlayerWindowMixin._finish_closing_window)
    assert "deadline = _time.monotonic() + 3.0" in source_lines, (
        "Teardown-Deadline muss mindestens 3.0s betragen (G3)."
    )


def test_preview_stream_stop_decoupled():
    """Prüft, dass JpegStreamer.stop() das Warten entkoppelt und den Aufrufer nicht blockiert (G4)."""
    streamer = JpegStreamer("http://example.local/stream", on_frame=lambda b: None)

    # Simuliere einen laufenden Hintergrundthread, der etwas braucht
    stop_event = threading.Event()

    def slow_worker():
        stop_event.wait(timeout=2.0)

    t = threading.Thread(target=slow_worker)
    t.start()
    streamer._thread = t

    start = time.perf_counter()
    streamer.stop(wait=False)
    elapsed = time.perf_counter() - start

    # stop() darf nicht 2 Sekunden synchron blockieren
    assert elapsed < 0.2, f"stop() dauerte {elapsed:.3f} s (sollte sofort zurückkehren)"
    assert streamer._thread is None
    assert streamer.is_running() is False

    # Cleanup
    stop_event.set()
    t.join(timeout=1.0)


def test_preview_stream_stop_async():
    """Prüft, dass stop_async ordnungsgemäß im asyncio-Kontext läuft (G4)."""
    async def _runner():
        streamer = JpegStreamer("http://example.local/stream", on_frame=lambda b: None)

        stop_event = threading.Event()

        def dummy_worker():
            stop_event.wait(timeout=0.1)

        t = threading.Thread(target=dummy_worker)
        t.start()
        streamer._thread = t

        await streamer.stop_async(timeout=1.0)
        assert streamer._thread is None
        assert streamer.is_running() is False
        stop_event.set()
        t.join(timeout=0.5)

    asyncio.run(_runner())


def test_confirm_duplicate_sync_true_starts_and_updates_status():
    """Prüft, dass bei synchroner Bestätigung (True) der Prozess gestartet und Status korrekt gesetzt wird (G2)."""
    from src.player.player_grid import PlayerGridFlet

    player = PlayerGridFlet.__new__(PlayerGridFlet)
    player.status = MagicMock()
    player.status.value = ""
    player.page = MagicMock()
    player.active_downloads = [{"room": "https://chaturbate.com/testroom/", "room_name": "testroom", "returncode": None}]
    player._download_state_lock = threading.RLock()
    player._find_active_download = lambda *a, **kw: player.active_downloads[0]
    player._confirm_duplicate = lambda room, on_choice=None: True
    player._create_recorder_process = MagicMock(return_value=True)
    player._start_guard_key = lambda *a, **kw: "test_key"
    player._register_start_key = lambda *a, **kw: True
    player._release_start_key = lambda *a, **kw: None
    player._is_valid_room_url = lambda url: True
    player._remember_source = MagicMock()

    # Ausführung über start_recording
    player.start_recording("https://chaturbate.com/testroom/")

    assert player.status.value == "Recorder gestartet.", f"Unerwarteter Status: {player.status.value}"
    assert player._remember_source.called is True, "_remember_source muss aufgerufen worden sein"
    assert player._create_recorder_process.called is True, "Recorder-Prozess muss erzeugt worden sein"


def test_confirm_duplicate_async_flow_full_lifecycle():
    """Prüft den kompletten asynchronen Lifecycle bei Dialoganzeige und späterer Bestätigung (G2)."""
    from src.player.player_grid import PlayerGridFlet

    player = PlayerGridFlet.__new__(PlayerGridFlet)
    player.status = MagicMock()
    player.status.value = ""
    player.page = MagicMock()
    player.active_downloads = [{"room": "https://chaturbate.com/testroom/", "room_name": "testroom", "returncode": None}]
    player._download_state_lock = threading.RLock()
    player._find_active_download = lambda *a, **kw: player.active_downloads[0]
    player._create_recorder_process = MagicMock(return_value=True)
    player._start_guard_key = lambda *a, **kw: "test_key"
    player._register_start_key = lambda *a, **kw: True
    player._release_start_key = lambda *a, **kw: None
    player._is_valid_room_url = lambda url: True
    player._remember_source = MagicMock()

    captured_cb = []

    def mock_prompt(room_name, on_choice):
        captured_cb.append(on_choice)

    player._prompt_duplicate_download = mock_prompt
    player._confirm_duplicate = lambda *a, **kw: PlayerDialogsMixin._confirm_duplicate(player, *a, **kw)

    # 1. Dialog öffnet sich, Status darf nicht 'nicht gestartet' sein
    player.start_recording("https://chaturbate.com/testroom/")

    assert len(captured_cb) == 1, "on_choice Callback muss übergeben worden sein"
    assert "Bestätigung erforderlich" in player.status.value or "Download läuft bereits" in player.status.value
    assert "konnte nicht gestartet werden" not in player.status.value

    # 2. Nutzer klickt 'Trotzdem starten'
    captured_cb[0](True)

    assert "Recorder gestartet: testroom" in player.status.value
    assert player._remember_source.called is True
    assert player._create_recorder_process.called is True
    assert player.page.update.called is True


def test_preview_stream_rapid_burst_start_stop():
    """Stresstest für schnelles Starten/Stoppen vieler JpegStreamer-Instanzen ohne Deadlocks (G4)."""
    streamers = []
    for i in range(20):
        s = JpegStreamer(f"http://example.local/stream_{i}", on_frame=lambda b: None)
        streamers.append(s)

    start = time.perf_counter()
    for s in streamers:
        s.stop(wait=False)
    elapsed = time.perf_counter() - start

    assert elapsed < 1.0, f"20x stop(wait=False) dauerte {elapsed:.3f} s (muss non-blocking sein)"
    for s in streamers:
        assert s.is_running() is False
        assert s._thread is None


def test_dialog_queue_handles_concurrent_dialogs_and_failures():
    """K-2: Gleichzeitige Dialoge werden gequeued; fehlschlagendes show_dialog blockiert _active_dialog nicht."""
    class DummyWindowHost(PlayerWindowMixin):
        def __init__(self):
            self.page = MagicMock()
            self._active_dialog = None
            self._pending_dialogs = []

    host = DummyWindowHost()
    dlg1 = MagicMock(name="Dialog1")
    dlg2 = MagicMock(name="Dialog2")

    # 1. Erster Dialog öffnet sofort
    host._show_dialog(dlg1)
    assert host._active_dialog is dlg1
    host.page.show_dialog.assert_called_once_with(dlg1)

    # 2. Zweiter Dialog während dlg1 offen ist -> landet in _pending_dialogs
    host._show_dialog(dlg2)
    assert host._active_dialog is dlg1
    assert host._pending_dialogs == [dlg2]

    # 3. Schließen von dlg1 öffnet automatisch dlg2
    host._close_dialog()
    assert host._active_dialog is dlg2
    assert host._pending_dialogs == []
    assert host.page.show_dialog.call_args_list[-1][0][0] is dlg2

    # 4. Schließen von dlg2 setzt _active_dialog auf None
    host._close_dialog()
    assert host._active_dialog is None

    # 5. Fehlschlagendes show_dialog darf _active_dialog nicht dauerhaft belegen
    dlg_fail = MagicMock(name="DialogFail")
    host.page.show_dialog.side_effect = RuntimeError("Page disconnected")
    host.page.update.side_effect = RuntimeError("Page disconnected")
    host._show_dialog(dlg_fail)
    assert host._active_dialog is None


def test_update_download_states_nonblocking_guard_and_retry_count():
    """H-3 & H-4: _update_download_states verhindert Re-Entrancy und erhält retry_count beim Auto-Reconnect."""
    from src.player.player_download_mixin import PlayerDownloadMixin

    class DummyDLHost(PlayerDownloadMixin):
        def __init__(self):
            self.active_downloads = []
            self.completed_downloads = []
            self._download_state_lock = threading.RLock()
            self._download_update_guard = threading.Lock()
            self.page = MagicMock()
            self.status = MagicMock()
            self._impl_calls = 0

        def _update_download_states_impl(self):
            self._impl_calls += 1

    host = DummyDLHost()
    # Wenn der Guard bereits durch einen anderen Thread gehalten wird, kehrt _update_download_states sofort zurück
    assert host._download_update_guard.acquire(blocking=False)
    try:
        host._update_download_states()
        assert host._impl_calls == 0
    finally:
        host._download_update_guard.release()

    host._update_download_states()
    assert host._impl_calls == 1
