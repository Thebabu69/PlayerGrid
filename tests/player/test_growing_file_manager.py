"""Tests für den GrowingFileManager."""

from pathlib import Path
from unittest.mock import MagicMock
import pytest

from src.player.growing_file_manager import GrowingFileManager
from tests.player.test_stream_lifecycle import DummyPlayerApp


class DummyHost:
    def __init__(self):
        self.entries = []
        self.active_downloads = []
        self._growing_prefetch_cache = {}
        self._growing_prefetch_sizes = {}
        self.GROWING_REFRESH_INTERVAL_SECONDS = 5.0
        self.GROWING_EOF_TOLERANCE_MS = 1500


def test_part_number_and_next_part():
    mgr = GrowingFileManager(DummyHost())
    p1 = Path("test.part1.mp4")
    assert mgr.part_number(p1) == 1

    p_norm = Path("test.mp4")
    assert mgr.part_number(p_norm) is None


def test_take_prefetched_growing_file():
    host = DummyHost()
    mgr = GrowingFileManager(host)
    out_path = Path("C:/videos/rec.mp4")
    target_part = Path("C:/videos/rec.part1.mp4")
    
    host._growing_prefetch_cache[str(out_path)] = target_part
    assert mgr.take_prefetched_growing_file(out_path) == target_part
    # Nach take sollte der Cache leer sein
    assert mgr.take_prefetched_growing_file(out_path) is None


def test_has_entry_near_part_eof_false():
    host = DummyHost()
    mgr = GrowingFileManager(host)
    # Keine Einträge
    assert not mgr.has_entry_near_part_eof()

    # Eintrag weit weg vom Dateiende
    host.entries = [{
        "file_path": Path("test.part1.mp4"),
        "player_state": {"position_ms": 1000, "duration_ms": 60000}
    }]
    assert not mgr.has_entry_near_part_eof()


def test_has_entry_near_part_eof_true():
    host = DummyHost()
    mgr = GrowingFileManager(host)
    # Eintrag innerhalb der Toleranz (EOF_TOLERANCE_MS * 2 = 3000ms)
    host.entries = [{
        "file_path": Path("test.part1.mp4"),
        "player_state": {"position_ms": 58000, "duration_ms": 60000}
    }]
    assert mgr.has_entry_near_part_eof()


def test_resolve_growing_file_for_output(tmp_path):
    host = DummyHost()
    mgr = GrowingFileManager(host)

    out_file = tmp_path / "recording.mp4"
    # Wenn Datei nicht existiert -> None
    assert mgr.resolve_growing_file_for_output(out_file) is None

    # Wenn Datei existiert mit Inhalt -> Pfad
    out_file.write_bytes(b"dummy")
    assert mgr.resolve_growing_file_for_output(out_file) == out_file


def test_resolve_growing_file_for_output_part_fallbacks(tmp_path):
    host = DummyHost()
    mgr = GrowingFileManager(host)

    out_file = tmp_path / "stream_rec.mp4"
    part_file = tmp_path / "stream_rec.mp4.part"
    part1_file = tmp_path / "stream_rec.part1.mp4"

    # 1. Nur .part existiert
    part_file.write_bytes(b"stream part data")
    assert mgr.resolve_growing_file_for_output(out_file) == part_file

    # 2. .part1 existiert ebenfalls -> wird bevorzugt
    part1_file.write_bytes(b"stream part1 data")
    assert mgr.resolve_growing_file_for_output(out_file) == part1_file


def test_source_switch_does_not_mark_playing_before_play_confirmation(tmp_path):
    app = DummyPlayerApp()
    part = tmp_path / "capture.part1.mkv"
    part.write_bytes(b"x" * (9 * 1024 * 1024))
    video = MagicMock(playlist=["remote"])
    entry = {
        "id": 1,
        "src": "https://example.com/live.m3u8",
        "file_path": None,
        "video": video,
        "active_download_id": 7,
        "player_state": {"playing": True, "user_paused": False},
    }
    app.entries = [entry]
    app.active_downloads = [{"id": 7, "output_file": tmp_path / "capture.mkv"}]
    app.page.run_task = MagicMock()

    GrowingFileManager(app).refresh_growing_file_players()

    assert entry["player_state"]["playing"] is False

