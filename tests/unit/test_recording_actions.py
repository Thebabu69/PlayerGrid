"""Unit-Tests für Phase 2: Non-blocking Unlink (H1) und mpv Safe-Stop vor Dateilöschung/Rename (H2)."""

import asyncio
from pathlib import Path
import tempfile
import subprocess
import threading
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import flet as ft

from src.player.player_state_mixin import PlayerStateMixin
from src.player.player_recording_mixin import PlayerRecordingMixin
from src.player.player_download_mixin import PlayerDownloadMixin
from src.ui.player_render_mixin import PlayerRenderMixin


class DummyPlayerHost(
    PlayerRenderMixin,
    PlayerStateMixin,
    PlayerRecordingMixin,
    PlayerDownloadMixin,
):
    """Kombinierter Test-Host mit den Mixins aus Phase 2."""

    def __init__(self):
        self.page = type("Page", (), {"update": lambda self: None, "run_task": None})()
        self.entries = []
        self.status = ft.Text()
        self.active_downloads = []
        self.completed_downloads = []
        self._download_state_lock = threading.RLock()
        self.download_tab = "active"
        self._shutdown_started = False
        self._active_dialog = None
        self._termination_threads = []

    def _close_dialog(self):
        self._active_dialog = None

    def refresh_downloads(self, *args, **kwargs):
        pass

    def _persist_completed_downloads(self):
        pass


def test_keep_auto_recording_updates_visible_card_feedback():
    """Der Klick muss die Kartenaktion sichtbar als bestätigt markieren."""
    host = DummyPlayerHost()
    keep_button = ft.IconButton(
        icon=ft.Icons.SAVE_ALT,
        tooltip="Aufnahme am Ende behalten (läuft weiter)",
        visible=True,
    )
    download_button = ft.IconButton(visible=False)
    card = type(
        "Card",
        (),
        {
            "player_record_toggle_button": keep_button,
            "player_download_button": download_button,
        },
    )()
    entry = {
        "id": 1,
        "label": "Live-Raum",
        "auto_record": True,
        "active_download_id": 7,
        "card": card,
    }
    host.entries = [entry]
    host.active_downloads = [{"id": 7, "returncode": None}]

    host.keep_auto_recording_now(1)

    assert entry["auto_keep_confirmed"] is True
    assert keep_button.visible is True
    assert keep_button.icon == ft.Icons.CHECK
    assert keep_button.tooltip == "Aufnahme wird am Ende behalten"
    assert download_button.visible is False


def test_low_disk_warning_does_not_block_auto_recording(tmp_path):
    """Unter 5 GiB warnt die Aufnahme, startet den nachfolgenden Pfad aber weiter."""
    host = DummyPlayerHost()
    host.download_dir = tmp_path
    host.page = MagicMock()
    host._find_active_download = MagicMock(return_value=None)
    host._start_download_for_strategy = MagicMock(return_value=True)
    free_bytes = host.LOW_DISK_SPACE_THRESHOLD_BYTES - 1
    usage = type("DiskUsage", (), {"free": free_bytes})()

    with patch(
        "src.player.player_recording_mixin.is_live_recordable_source",
        return_value=True,
    ), patch(
        "src.player.player_recording_mixin.get_download_strategy",
        return_value=MagicMock(runner="dl_cb"),
    ), patch(
        "src.player.player_recording_mixin.missing_tools",
        return_value=[],
    ), patch(
        "shutil.disk_usage",
        return_value=usage,
    ):
        started = host.auto_record_source("https://example.test/live.m3u8")

    assert started is True
    assert "Achtung: Wenig Speicherplatz" in host.status.value
    assert "Aufnahme startet trotzdem." in host.status.value
    start_args, start_kwargs = host._start_download_for_strategy.call_args
    assert start_args[0] == "https://example.test/live.m3u8"
    assert start_args[1].runner == "dl_cb"
    assert start_kwargs["target_dir"] == tmp_path
    host.page.update.assert_called_once()


# ── Tests für Paket 2.2: Dateipfad-Matching & mpv Safe-Stop ──────────────────


def test_entry_matches_file():
    host = DummyPlayerHost()
    target = Path("C:/videos/test_recording.mp4")

    # Match über file_path als Path
    entry1 = {"id": 1, "file_path": target}
    assert host._entry_matches_file(entry1, target)

    # Match über file_path als String
    entry2 = {"id": 2, "file_path": str(target)}
    assert host._entry_matches_file(entry2, target)

    # Match über src als file:// URI
    entry3 = {"id": 3, "src": target.as_uri()}
    assert host._entry_matches_file(entry3, target)

    # Match über playback_src
    entry4 = {"id": 4, "playback_src": str(target)}
    assert host._entry_matches_file(entry4, target)

    # Match über original_src
    entry5 = {"id": 5, "original_src": str(target)}
    assert host._entry_matches_file(entry5, target)

    # Kein Match bei anderer Datei oder Remote-URL
    other = Path("C:/videos/other.mp4")
    entry_diff = {"id": 6, "file_path": other, "src": "https://example.com/live.m3u8"}
    assert not host._entry_matches_file(entry_diff, target)


def test_stop_players_for_file_async():
    async def run():
        host = DummyPlayerHost()
        target = Path("C:/videos/active_stream.mp4")

        mock_video = MagicMock()
        mock_video.playlist = ["something"]
        mock_video.autoplay = True
        mock_video.pause = AsyncMock()

        entry = {
            "id": 1,
            "file_path": target,
            "video": mock_video,
        }
        host.entries = [entry]

        stopped = await host._stop_players_for_file_async(target)
        assert len(stopped) == 1
        assert stopped[0]["id"] == 1
        # Playlist muss geleert sein (gibt Windows OS Filehandle frei)
        assert mock_video.playlist == []
        assert mock_video.autoplay is False
        # Player-Zustand muss auf pausiert/gestoppt stehen
        player_state = host._ensure_entry_player_state(entry)
        assert player_state["playing"] is False
        assert player_state["user_paused"] is True

    asyncio.run(run())


def test_stop_players_for_file_sync():
    host = DummyPlayerHost()
    target = Path("C:/videos/active_stream.mp4")

    mock_video = MagicMock()
    mock_video.playlist = ["something"]
    mock_video.autoplay = True

    entry = {
        "id": 1,
        "file_path": target,
        "video": mock_video,
    }
    host.entries = [entry]

    stopped = host._stop_players_for_file_sync(target)
    assert len(stopped) == 1
    assert mock_video.playlist == []
    assert mock_video.autoplay is False
    player_state = host._ensure_entry_player_state(entry)
    assert player_state["playing"] is False
    assert player_state["user_paused"] is True


# ── Tests für Paket 2.1: Non-blocking Unlink mit Retries ─────────────────────


def test_unlink_path_with_retries_async_success():
    async def run():
        host = DummyPlayerHost()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "file_to_delete.mp4"
            p.write_bytes(b"data")
            assert p.exists()

            await host._unlink_path_with_retries_async(p)
            assert not p.exists()

    asyncio.run(run())


def test_unlink_path_with_retries_async_retry_success():
    async def run():
        host = DummyPlayerHost()
        mock_path = MagicMock(spec=Path)
        mock_path.name = "locked_file.mp4"

        # Simuliere 2 Fehlversuche (PermissionError) und dann Erfolg
        calls = 0

        def mock_unlink(missing_ok=True):
            nonlocal calls
            calls += 1
            if calls < 3:
                raise PermissionError("[WinError 32] Der Prozess kann nicht auf die Datei zugreifen")

        mock_path.unlink.side_effect = mock_unlink
        mock_path.exists.side_effect = lambda: False if calls >= 3 else True

        await host._unlink_path_with_retries_async(mock_path, timeout_seconds=1.0)
        assert calls == 3

    asyncio.run(run())


def test_unlink_path_with_retries_async_timeout_raises():
    async def run():
        host = DummyPlayerHost()
        mock_path = MagicMock(spec=Path)
        mock_path.name = "permanently_locked.mp4"
        mock_path.unlink.side_effect = PermissionError("[WinError 32] Datei gesperrt")
        mock_path.exists.return_value = True

        with pytest.raises(RuntimeError) as exc_info:
            await host._unlink_path_with_retries_async(mock_path, timeout_seconds=0.2)
        assert "permanently_locked.mp4 konnte nicht entfernt werden" in str(exc_info.value)

    asyncio.run(run())


# ── Tests für Paket 2.1 & 2.2: _finish_recording_keep_action ─────────────────


def test_finish_recording_keep_action_async_rename_with_player_stop():
    async def run():
        host = DummyPlayerHost()
        with tempfile.TemporaryDirectory() as tmp:
            part_file = Path(tmp) / "stream.part1.mp4"
            final_file = Path(tmp) / "stream.mp4"
            part_file.write_bytes(b"content")

            mock_video = MagicMock()
            mock_video.playlist = ["stream.part1.mp4"]
            mock_video.pause = AsyncMock()
            host.entries = [{"id": 1, "file_path": part_file, "video": mock_video}]

            await host._finish_recording_keep_action_async("keep", final_file, related_parts=[part_file])

            # mpv-Player wurde vor Rename gestoppt
            assert mock_video.playlist == []
            # Datei wurde erfolgreich von part1 auf stream.mp4 umbenannt
            assert not part_file.exists()
            assert final_file.exists()
            assert "behalten" in host.status.value

    asyncio.run(run())


def test_finish_recording_keep_action_async_rename_failure_reports_status():
    async def run():
        host = DummyPlayerHost()
        with tempfile.TemporaryDirectory() as tmp:
            part_file = Path(tmp) / "stream.part1.mp4"
            final_file = Path(tmp) / "stream.mp4"
            part_file.write_bytes(b"content")

            # Mock rename to raise OSError
            mock_part = MagicMock(spec=Path)
            mock_part.exists.return_value = True
            mock_part.name = part_file.name
            mock_part.rename.side_effect = PermissionError("[WinError 32] Zugriff verweigert")

            await host._finish_recording_keep_action_async("keep", final_file, related_parts=[mock_part])

            # Statusmeldung muss den Fehler auf Deutsch melden und nicht verschlucken
            assert "Konnte Teilaufnahme nicht umbenennen" in host.status.value

    asyncio.run(run())


def test_finish_recording_keep_action_async_delete_with_player_stop():
    async def run():
        host = DummyPlayerHost()
        with tempfile.TemporaryDirectory() as tmp:
            final_file = Path(tmp) / "stream.mp4"
            part_file = Path(tmp) / "stream.part1.mp4"
            final_file.write_bytes(b"final")
            part_file.write_bytes(b"part")

            mock_video = MagicMock()
            mock_video.playlist = ["stream.mp4"]
            mock_video.pause = AsyncMock()
            host.entries = [{"id": 1, "file_path": final_file, "video": mock_video}]

            await host._finish_recording_keep_action_async("delete", final_file, related_parts=[part_file])

            # mpv-Player wurde vor Löschung gestoppt
            assert mock_video.playlist == []
            assert not final_file.exists()
            assert not part_file.exists()
            assert "gelöscht" in host.status.value

    asyncio.run(run())


# ── Tests für Paket 2.1 & 2.2: _handle_download_prompt_response ──────────────


def test_handle_download_prompt_response_async_delete_stops_player():
    async def run():
        host = DummyPlayerHost()
        with tempfile.TemporaryDirectory() as tmp:
            dl_file = Path(tmp) / "downloaded.mp4"
            dl_file.write_bytes(b"data")

            mock_video = MagicMock()
            mock_video.playlist = ["downloaded.mp4"]
            mock_video.pause = AsyncMock()
            host.entries = [{"id": 1, "file_path": dl_file, "video": mock_video}]

            job = {"id": 10, "output_file": dl_file, "room_name": "TestRoom"}
            host.completed_downloads = [job]

            await host._handle_download_prompt_response_async(download_id=10, kept=False)

            # mpv-Player wurde vor Löschung gestoppt
            assert mock_video.playlist == []
            assert not dl_file.exists()
            assert "TestRoom: Als gelöscht markiert." in host.status.value
            assert job["kept"] is False

    asyncio.run(run())


def test_handle_download_prompt_response_async_keep_preserves_file():
    async def run():
        host = DummyPlayerHost()
        with tempfile.TemporaryDirectory() as tmp:
            dl_file = Path(tmp) / "downloaded.mp4"
            dl_file.write_bytes(b"data")

            job = {"id": 11, "output_file": dl_file, "room_name": "TestRoom"}
            host.completed_downloads = [job]

            await host._handle_download_prompt_response_async(download_id=11, kept=True)

            assert dl_file.exists()
            assert "TestRoom: Als behalten markiert." in host.status.value
            assert job["kept"] is True

    asyncio.run(run())


def test_finish_recording_keep_action_sync_paths():
    host = DummyPlayerHost()
    with tempfile.TemporaryDirectory() as tmp:
        part_file = Path(tmp) / "stream.part1.mp4"
        final_file = Path(tmp) / "stream.mp4"
        part_file.write_bytes(b"content")

        mock_video = MagicMock()
        mock_video.playlist = ["stream.part1.mp4"]
        host.entries = [{"id": 1, "file_path": part_file, "video": mock_video}]

        # Sync rename
        host._finish_recording_keep_action_sync("keep", final_file, related_parts=[part_file])
        assert mock_video.playlist == []
        assert not part_file.exists()
        assert final_file.exists()
        assert "behalten" in host.status.value

        # Sync delete
        host._finish_recording_keep_action_sync("delete", final_file)
        assert not final_file.exists()
        assert "gelöscht" in host.status.value


def test_handle_download_prompt_response_sync_paths():
    host = DummyPlayerHost()
    with tempfile.TemporaryDirectory() as tmp:
        dl_file = Path(tmp) / "downloaded.mp4"
        dl_file.write_bytes(b"data")

        mock_video = MagicMock()
        mock_video.playlist = ["downloaded.mp4"]
        host.entries = [{"id": 1, "file_path": dl_file, "video": mock_video}]

        job = {"id": 20, "output_file": str(dl_file), "room_name": "SyncRoom"}
        host.completed_downloads = [job]

        # Sync delete mit String-Pfad im Job
        host._handle_download_prompt_response_sync(download_id=20, kept=False)
        assert mock_video.playlist == []
        assert not dl_file.exists()
        assert "SyncRoom: Als gelöscht markiert." in host.status.value
        assert job["kept"] is False


def test_dispatchers_fallback_to_sync_when_no_loop():
    host = DummyPlayerHost()
    with tempfile.TemporaryDirectory() as tmp:
        rec_file = Path(tmp) / "rec.mp4"
        rec_file.write_bytes(b"rec")

        # Ohne Eventloop muss _finish_recording_keep_action synchron laufen
        host._finish_recording_keep_action("delete", rec_file)
        assert not rec_file.exists()
        assert "gelöscht" in host.status.value

        dl_file = Path(tmp) / "dl.mp4"
        dl_file.write_bytes(b"dl")
        job = {"id": 30, "output_file": dl_file, "room_name": "NoLoopRoom"}
        host.completed_downloads = [job]

        host._handle_download_prompt_response(download_id=30, kept=False)
        assert not dl_file.exists()
        assert "NoLoopRoom: Als gelöscht markiert." in host.status.value


def test_entry_matches_file_edge_cases():
    host = DummyPlayerHost()
    target = Path("C:/videos/my test recording.mp4")

    # Match über 2-Slash URI (file://C:/...)
    entry1 = {"id": 1, "src": "file://C:/videos/my test recording.mp4"}
    assert host._entry_matches_file(entry1, target)

    # Match über URL-kodierte URI (file:///C:/videos/my%20test%20recording.mp4)
    entry2 = {"id": 2, "src": "file:///C:/videos/my%20test%20recording.mp4"}
    assert host._entry_matches_file(entry2, target)

    # Match über flet_video Playlist VideoMedia Ressource
    mock_media = MagicMock()
    mock_media.resource = str(target)
    mock_video = MagicMock()
    mock_video.playlist = [mock_media]
    entry3 = {"id": 3, "video": mock_video}
    assert host._entry_matches_file(entry3, target)


def test_rename_path_with_retries_async_retry_success():
    async def run():
        host = DummyPlayerHost()
        mock_src = MagicMock(spec=Path)
        mock_src.name = "part1.mp4"
        mock_target = MagicMock(spec=Path)
        mock_target.name = "final.mp4"

        calls = 0

        def mock_rename(target):
            nonlocal calls
            calls += 1
            if calls < 3:
                raise PermissionError("[WinError 32] Der Prozess kann nicht auf die Datei zugreifen")

        mock_src.rename.side_effect = mock_rename

        await host._rename_path_with_retries_async(mock_src, mock_target, timeout_seconds=1.0)
        assert calls == 3

    asyncio.run(run())


def test_rename_path_with_retries_async_timeout_raises():
    async def run():
        host = DummyPlayerHost()
        mock_src = MagicMock(spec=Path)
        mock_src.name = "locked_part.mp4"
        mock_target = MagicMock(spec=Path)
        mock_target.name = "final.mp4"
        mock_src.rename.side_effect = PermissionError("[WinError 32] Datei dauerhaft gesperrt")

        with pytest.raises(RuntimeError) as exc_info:
            await host._rename_path_with_retries_async(mock_src, mock_target, timeout_seconds=0.2)
        assert "locked_part.mp4 konnte nicht umbenannt werden" in str(exc_info.value)

    asyncio.run(run())


def test_rename_path_with_retries_sync():
    host = DummyPlayerHost()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "src.mp4"
        target = Path(tmp) / "target.mp4"
        src.write_bytes(b"content")

        host._rename_path_with_retries(src, target)
        assert not src.exists()
        assert target.exists()


def test_finish_recording_keep_action_finds_parts_when_related_parts_omitted():
    host = DummyPlayerHost()
    with tempfile.TemporaryDirectory() as tmp:
        final_file = Path(tmp) / "stream.mp4"
        part_file = Path(tmp) / "stream.part1.mp4"
        part_file.write_bytes(b"part data")

        # Kein related_parts übergeben (wie bei _keep_or_delete_pending_recording)
        host._finish_recording_keep_action_sync("keep", final_file, related_parts=None)

        # Teilaufnahme muss automatisch über _find_recording_files gefunden und umbenannt worden sein
        assert not part_file.exists()
        assert final_file.exists()
        assert "Aufnahme behalten: stream.mp4" in host.status.value


def test_finish_recording_keep_action_keeps_nonexistent_reports_not_found():
    host = DummyPlayerHost()
    non_existent = Path("C:/does_not_exist_abc_999.mp4")
    host._finish_recording_keep_action_sync("keep", non_existent)
    assert "Aufnahme nicht gefunden: does_not_exist_abc_999.mp4" in host.status.value


def test_finish_recording_keep_action_updates_entry_references_and_cancels_monitor():
    async def run():
        host = DummyPlayerHost()
        with tempfile.TemporaryDirectory() as tmp:
            final_file = Path(tmp) / "stream.mp4"
            part_file = Path(tmp) / "stream.part1.mp4"
            part_file.write_bytes(b"data")

            mock_video = MagicMock()
            mock_video.playlist = ["stream.part1.mp4"]
            mock_video.pause = AsyncMock()

            mock_task = MagicMock()
            mock_task.done.return_value = False

            entry = {
                "id": 1,
                "file_path": part_file,
                "src": part_file.as_uri(),
                "video": mock_video,
                "_growing_monitor_task": mock_task,
            }
            host.entries = [entry]

            # 1. Behalten & Umbenennen
            await host._finish_recording_keep_action_async("keep", final_file, related_parts=[part_file])

            # Monitor muss gecancelt worden sein
            assert mock_task.cancel.called
            # entry Referenz muss auf final_file aktualisiert worden sein
            assert entry["file_path"] == final_file
            assert entry["src"] == final_file.as_uri()

            # 2. Löschen
            await host._finish_recording_keep_action_async("delete", final_file)
            assert entry["file_path"] is None

    asyncio.run(run())


def test_dispatchers_call_page_run_task_even_without_local_eventloop():
    host = DummyPlayerHost()
    host.page.run_task = MagicMock()
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "test.mp4"
        f.write_bytes(b"data")

        # Auch ohne laufenden Eventloop im aufrufenden Thread muss page.run_task bevorzugt werden
        host._finish_recording_keep_action("delete", f)
        assert host.page.run_task.called

        host.page.run_task.reset_mock()
        job = {"id": 99, "output_file": f, "room_name": "TestRoom"}
        host.completed_downloads = [job]
        host._handle_download_prompt_response(download_id=99, kept=False)
        assert host.page.run_task.called


def test_pending_recording_close_waits_for_async_file_action():
    async def run():
        host = DummyPlayerHost()
        with tempfile.TemporaryDirectory() as tmp:
            output_file = Path(tmp) / "pending.mp4"
            output_file.write_bytes(b"recording")
            entry = {"id": 1, "auto_record": True}
            job = {"id": 1, "output_file": output_file}
            events = []

            async def finish_action(action, path, related_parts=None):
                events.append("file_action_started")
                await asyncio.sleep(0)
                events.append("file_action_finished")

            async def finish_close():
                events.append("window_closed")

            host._stop_auto_record_for_entry = MagicMock(return_value=job)
            host._finish_recording_keep_action_async = finish_action
            host._finish_closing_window = finish_close

            await host._process_pending_recordings_and_close(
                [(entry, job)], "keep"
            )

            assert events == [
                "file_action_started",
                "file_action_finished",
                "window_closed",
            ]

    asyncio.run(run())


def test_handle_download_prompt_response_deletes_associated_part_files():
    async def run():
        host = DummyPlayerHost()
        with tempfile.TemporaryDirectory() as tmp:
            dl_file = Path(tmp) / "download.mp4"
            part_file = Path(tmp) / "download.mp4.part"
            dl_file.write_bytes(b"final")
            part_file.write_bytes(b"part")

            job = {"id": 55, "output_file": dl_file, "room_name": "DLRoom"}
            host.completed_downloads = [job]

            await host._handle_download_prompt_response_async(download_id=55, kept=False)

            assert not dl_file.exists()
            assert not part_file.exists()
            assert "DLRoom: Als gelöscht markiert." in host.status.value

    asyncio.run(run())


# ── Tests für Paket 3.3: 4K-Downscale Koordination (Befund M2) ───────────────


def test_trigger_4k_downscale_stops_player_and_converts(monkeypatch):
    """_trigger_4k_downscale_if_needed stoppt Kacheln vor Konvertierung ohne time.sleep."""
    host = DummyPlayerHost()
    stopped_files = []
    host._stop_players_for_file_sync = lambda p: stopped_files.append(p)

    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tf:
        tf.write(b"0" * 6_000_000)  # > 5 MB
        p = Path(tf.name)

    try:
        converted_files = []
        monkeypatch.setattr(
            "src.runtime.video_converter.convert_4k_to_2k",
            lambda path: converted_files.append(path),
        )

        done_event = threading.Event()
        original_thread = threading.Thread

        def _track_thread(*args, **kwargs):
            t = original_thread(*args, **kwargs)
            target = kwargs.get("target")
            if target:
                def _wrapped():
                    try:
                        target()
                    finally:
                        done_event.set()
                kwargs["target"] = _wrapped
                return original_thread(*args, **kwargs)
            return t

        monkeypatch.setattr(threading, "Thread", _track_thread)

        host._trigger_4k_downscale_if_needed(p)
        assert done_event.wait(timeout=2.0)
        assert p in stopped_files
        assert p in converted_files
    finally:
        p.unlink(missing_ok=True)


def test_trigger_4k_downscale_logs_exception_on_failure(monkeypatch):
    """Fehler bei 4K-Downscale werden via append_runtime_log protokolliert statt stumm verschluckt."""
    host = DummyPlayerHost()
    host._stop_players_for_file_sync = lambda p: None

    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tf:
        tf.write(b"0" * 6_000_000)
        p = Path(tf.name)

    try:
        monkeypatch.setattr(
            "src.runtime.video_converter.convert_4k_to_2k",
            MagicMock(side_effect=RuntimeError("NVENC Out of Memory")),
        )
        logs = []
        monkeypatch.setattr(
            "src.runtime.core.append_runtime_log",
            lambda name, event, **fields: logs.append((name, event, fields)),
        )

        done_event = threading.Event()
        original_thread = threading.Thread

        def _track_thread(*args, **kwargs):
            t = original_thread(*args, **kwargs)
            target = kwargs.get("target")
            if target:
                def _wrapped():
                    try:
                        target()
                    finally:
                        done_event.set()
                kwargs["target"] = _wrapped
                return original_thread(*args, **kwargs)
            return t

        monkeypatch.setattr(threading, "Thread", _track_thread)

        host._trigger_4k_downscale_if_needed(p)
        assert done_event.wait(timeout=2.0)

        assert len(logs) == 1
        name, event, fields = logs[0]
        assert name == "system_resilience"
        assert event == "convert_4k_downscale_failed"
        assert "NVENC Out of Memory" in str(fields.get("error"))
    finally:
        p.unlink(missing_ok=True)


def test_convert_4k_to_2k_logs_on_process_failure(monkeypatch):
    """convert_4k_to_2k fängt Fehler in run_supervised_process ab und loggt strukturiert."""
    from src.runtime.video_converter import convert_4k_to_2k

    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tf:
        tf.write(b"video_bytes")
        p = Path(tf.name)

    try:
        monkeypatch.setattr(
            "src.runtime.video_converter.probe_video_metadata",
            lambda path: {"width": 3840, "height": 2160},
        )
        monkeypatch.setattr(
            "src.runtime.video_converter.run_supervised_process",
            MagicMock(side_effect=subprocess.CalledProcessError(1, ["ffmpeg"], output="", stderr="GPU crash")),
        )
        logs = []
        monkeypatch.setattr(
            "src.runtime.video_converter.append_runtime_log",
            lambda name, event, **fields: logs.append((name, event, fields)),
        )

        res = convert_4k_to_2k(p)
        assert res == p
        assert len(logs) == 1
        assert logs[0][0] == "system_resilience"
        assert logs[0][1] == "convert_4k_downscale_failed"
    finally:
        p.unlink(missing_ok=True)


def test_convert_4k_to_2k_rollback_on_rename_failure(monkeypatch):
    """Wenn die Ersetzung der Zieldatei fehlschlägt, wird das 4k-Backup zurückgerollt."""
    from src.runtime.video_converter import convert_4k_to_2k

    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tf:
        tf.write(b"original_4k_content")
        p = Path(tf.name)

    temp_created = p.with_name(f"{p.stem}_tmp{p.suffix}")
    try:
        monkeypatch.setattr(
            "src.runtime.video_converter.probe_video_metadata",
            lambda path: {"width": 3840, "height": 2160},
        )

        monkeypatch.setattr(
            "src.runtime.video_converter.is_nvenc_available",
            lambda: False,
        )

        def _mock_run(cmd, **kwargs):
            if "-i" in cmd:
                Path(cmd[-1]).write_bytes(b"temp_2k_content")
            return subprocess.CompletedProcess(cmd, 0, stdout="")

        monkeypatch.setattr(
            "src.runtime.video_converter.run_supervised_process",
            _mock_run,
        )

        original_rename = Path.rename

        def _mock_rename(self, target):
            # Erste Umbenennung (input -> backup) funktioniert
            if str(target).endswith(".4k_bak"):
                return original_rename(self, target)
            # Rollback-Umbenennung (backup -> input) funktioniert ebenfalls
            if str(self).endswith(".4k_bak"):
                return original_rename(self, target)
            # Zweite Umbenennung (temp_target -> input) schlägt fehl (z.B. Dateisperre)
            raise PermissionError("Access is denied on destination file")

        monkeypatch.setattr(Path, "rename", _mock_rename)

        logs = []
        monkeypatch.setattr(
            "src.runtime.video_converter.append_runtime_log",
            lambda name, event, **fields: logs.append((name, event, fields)),
        )

        res = convert_4k_to_2k(p)
        # Ursprüngliche Datei muss durch Rollback wieder da sein!
        assert p.exists()
        assert p.read_bytes() == b"original_4k_content"
        # Fehler muss geloggt worden sein
        assert any(l[1] == "convert_4k_downscale_failed" for l in logs)
    finally:
        p.unlink(missing_ok=True)
        p.with_name(f"{p.stem}_2k_tmp{p.suffix}").unlink(missing_ok=True)
        p.with_suffix(".4k_bak").unlink(missing_ok=True)


def test_safe_video_stop_calls_update_and_stop():
    """K-1: _safe_video_stop muss nach playlist=[] auch video.update() und video.stop() aufrufen."""
    async def run():
        host = DummyPlayerHost()
        call_order = []

        mock_video = MagicMock()
        mock_video.playlist = ["stream.mp4"]
        mock_video.update.side_effect = lambda: call_order.append("update")

        async def _pause():
            call_order.append("pause")

        async def _stop():
            call_order.append("stop")

        mock_video.pause = _pause
        mock_video.stop = _stop

        await host._safe_video_stop(mock_video)

        assert mock_video.playlist == []
        assert "update" in call_order
        assert "pause" in call_order
        assert "stop" in call_order
        assert call_order.index("update") < call_order.index("pause")

    asyncio.run(run())


def test_stop_players_for_file_sync_calls_video_update():
    """K-1: _stop_players_for_file_sync muss nach playlist=[] auch video.update() flushen."""
    host = DummyPlayerHost()
    target = Path("C:/videos/locked_stream.mp4")

    mock_video = MagicMock()
    mock_video.playlist = ["locked_stream.mp4"]
    mock_video.autoplay = True
    host.entries = [{"id": 1, "file_path": target, "video": mock_video}]

    stopped = host._stop_players_for_file_sync(target)
    assert len(stopped) == 1
    assert mock_video.playlist == []
    assert mock_video.update.called
