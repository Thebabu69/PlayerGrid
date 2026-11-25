"""Adversarial Unit Tests for Phase 1 Resilience (Freeze & Lag Blocker).

Tests cover:
1. Permanente Download-Fehler & Backoff-Logik (player_download_mixin.py)
   - Testet, dass bei einem permanenten Fehler im Log ("Es werden nur 1080p und 2K unterstützt",
     "Requested format is not available") sofort state == "error" gesetzt wird und KEIN Reconnect stattfindet.
   - Testet, dass bei temporärem Fehler (returncode != 0) der Job in state == "reconnecting" übergeht,
     retry_after gesetzt wird (>= now + 5s) und nicht sofort in der gleichen Sekunde ein Subprozess neu gestartet wird.
   - Testet, dass nach Ablauf von retry_after der Reconnect ausgeführt und retry_count inkrementiert wird.
2. Kachel-Schließen im Grid (player_window_mixin.py)
   - Testet _remove_entry_from_layout (Kachel schließen):
     Situation mit 3 Einträgen in self.entries:
     - Eintrag 1: hat card gesetzt (echtes ft.Container)
     - Eintrag 2: card ist None (simuliert Reconnect oder Initialisierung)
     - Eintrag 3: hat card gesetzt (echtes ft.Container)
     Wenn Eintrag 1 geschlossen wird, darf Eintrag 3 NICHT verloren gehen und Eintrag 2 muss in self.entries erhalten bleiben.
"""

from datetime import datetime, timedelta
from pathlib import Path
import types
from unittest.mock import MagicMock
import flet as ft
import pytest

from src.player.player_download_mixin import PlayerDownloadMixin
from src.ui.player_window_mixin import PlayerWindowMixin


class DummyDownloadHost(PlayerDownloadMixin):
    """Host mit echten Flet-Controls für Download-Resilience-Tests."""

    def __init__(self, tmp_path: Path):
        self.page = type("Page", (), {"update": lambda self: None})()
        self.status = ft.Text()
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
        self.download_dir = tmp_path / "downloads"
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.live_recording_badge = None
        self.network_status_badge = None
        self.download_list = ft.Column()
        self.download_stats_text = ft.Text()
        self.app_settings = {"download_prompt_on_complete": False}
        self._visible_download_jobs = lambda jobs: jobs
        self._refresh_player_detail_controls = lambda: None
        self._refresh_growing_file_players = lambda: None
        self._refresh_entry_stream_statuses = lambda: None
        self._save_app_settings = lambda **kw: None
        self._persist_completed_downloads = lambda: None
        self._retry_pending_auto_play_downloads = lambda: False
        self.start_download_called = 0
        self.last_started_source = None

    def _download_log_path(self, job):
        return job.get("log_path")

    def _start_download_for_strategy(self, source, strategy, target_dir=None, output_file=None):
        self.start_download_called += 1
        self.last_started_source = source
        new_job = {
            "source": source,
            "original_source": source,
            "room": source,
            "target_dir": target_dir,
            "output_file": output_file,
            "state": "running",
            "process": None,
            "retry_count": 0,
        }
        self.active_downloads.append(new_job)
        return True


class DummyWindowHost(PlayerWindowMixin):
    """Host mit echten Flet-Controls für Window- und Grid-Tests."""

    def __init__(self):
        page = types.SimpleNamespace(
            width=1400,
            height=900,
            window_width=1400,
            window_height=900,
            window=types.SimpleNamespace(full_screen=False, fullscreen=False),
            update=lambda: None,
        )
        self.page = page
        self.status = ft.Text()
        self.entries = []
        self.sources = []
        self.grid = ft.GridView()
        self.grid_scroll = ft.Container(content=self.grid)
        self.layout_mode = "grid"
        self.grid_columns = 2
        self.grid_rows = 2
        self.cols = 2
        self.player_only_mode = False
        self.download_panel_total_height = 0
        self.header_bar_height = 36
        self.page_layout = ft.Container()
        self.file_menu = None
        self._player_card_builders = {}

    def _update_download_panel_height(self):
        pass

    def _refresh_download_panel_toggle_button(self):
        pass

    def _refresh_file_menu(self):
        pass

    def _sync_active_players_file(self):
        pass


# ============================================================================
# 1. Download Reconnect & Permanent Error Tests
# ============================================================================

def test_permanent_error_in_log_immediately_errors_without_reconnect(tmp_path: Path):
    """Prüft, dass bei 'Es werden nur 1080p und 2K unterstützt' sofort state=='error' gesetzt und KEIN Reconnect versucht wird."""
    host = DummyDownloadHost(tmp_path)
    log_dir = tmp_path / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "test_download.log"
    log_file.write_text("ERROR: Es werden nur 1080p und 2K unterstützt\n", encoding="utf-8")

    fake_proc = MagicMock()
    fake_proc.poll.return_value = 1  # Beendet mit Fehlercode

    job = {
        "id": "job-permanent-1",
        "source": "https://chaturbate.com/room1",
        "original_source": "https://chaturbate.com/room1",
        "room": "room1",
        "state": "running",
        "process": fake_proc,
        "log_path": log_file,
        "output_file": tmp_path / "downloads" / "room1.mp4",
        "started_at": datetime.now(),
        "retry_count": 0,
    }
    host.active_downloads.append(job)

    host._update_download_states_impl()

    assert job["state"] == "error", f"Erwartet 'error', erhalten: {job.get('state')}"
    assert host.start_download_called == 0, "Es darf kein Reconnect-Subprozess gestartet werden bei permanentem Fehler"
    assert "retry_after" not in job or job["retry_after"] is None
    assert job in host.completed_downloads


def test_requested_format_not_available_is_permanent_error(tmp_path: Path):
    """Prüft, dass 'Requested format is not available' sofort als permanenter Fehler erkannt wird."""
    host = DummyDownloadHost(tmp_path)
    log_dir = tmp_path / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "test_format_error.log"
    log_file.write_text("yt-dlp error: Requested format is not available\n", encoding="utf-8")

    fake_proc = MagicMock()
    fake_proc.poll.return_value = 1

    job = {
        "id": "job-permanent-2",
        "source": "https://chaturbate.com/room2",
        "original_source": "https://chaturbate.com/room2",
        "room": "room2",
        "state": "running",
        "process": fake_proc,
        "log_path": log_file,
        "output_file": tmp_path / "downloads" / "room2.mp4",
        "started_at": datetime.now(),
        "retry_count": 0,
    }
    host.active_downloads.append(job)

    host._update_download_states_impl()

    assert job["state"] == "error"
    assert host.start_download_called == 0
    assert job in host.completed_downloads


def test_temporary_error_enters_reconnecting_with_backoff(tmp_path: Path):
    """Prüft, dass temporärer Fehler (returncode != 0) den Job in state=='reconnecting' versetzt und retry_after >= now + 5s setzt."""
    host = DummyDownloadHost(tmp_path)
    log_dir = tmp_path / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "test_temporary.log"
    log_file.write_text("Network connection timeout\n", encoding="utf-8")

    fake_proc = MagicMock()
    fake_proc.poll.return_value = 2  # Vorübergehender Verbindungsabbruch

    now_before = datetime.now()
    job = {
        "id": "job-temp-1",
        "source": "https://chaturbate.com/room_temp",
        "original_source": "https://chaturbate.com/room_temp",
        "room": "room_temp",
        "state": "running",
        "process": fake_proc,
        "log_path": log_file,
        "output_file": tmp_path / "downloads" / "room_temp.mp4",
        "started_at": now_before,
        "retry_count": 0,
    }
    host.active_downloads.append(job)

    host._update_download_states_impl()

    assert job["state"] == "reconnecting"
    assert job["speed_bytes_per_sec"] == 0.0
    assert "retry_after" in job
    assert job["retry_after"] >= now_before + timedelta(seconds=5)
    # Anti-Freeze-Beweis: KEIN sofortiger Subprozess-Start im selben Frame!
    assert host.start_download_called == 0
    assert job in host.active_downloads
    assert job not in host.completed_downloads
    assert "Auto-Reconnect 1/5" in host.status.value


def test_reconnecting_job_waits_until_retry_after(tmp_path: Path):
    """Prüft, dass der Job während der Wartezeit (now < retry_after) im reconnecting-Status verbleibt."""
    host = DummyDownloadHost(tmp_path)
    fake_proc = MagicMock()
    fake_proc.poll.return_value = 2

    future_retry = datetime.now() + timedelta(seconds=20)
    job = {
        "id": "job-temp-2",
        "source": "https://chaturbate.com/room_temp2",
        "original_source": "https://chaturbate.com/room_temp2",
        "room": "room_temp2",
        "state": "reconnecting",
        "process": fake_proc,
        "returncode": 2,
        "retry_count": 0,
        "retry_after": future_retry,
        "output_file": tmp_path / "downloads" / "room_temp2.mp4",
        "started_at": datetime.now(),
    }
    host.active_downloads.append(job)

    host._update_download_states_impl()

    assert job["state"] == "reconnecting"
    assert host.start_download_called == 0
    assert job in host.active_downloads
    assert job not in host.completed_downloads


def test_reconnect_executed_after_retry_after_expires(tmp_path: Path):
    """Prüft, dass nach Ablauf von retry_after der Reconnect ausgeführt und retry_count inkrementiert wird."""
    host = DummyDownloadHost(tmp_path)
    fake_proc = MagicMock()
    fake_proc.poll.return_value = 2

    past_retry = datetime.now() - timedelta(seconds=1)
    job = {
        "id": "job-temp-3",
        "source": "https://chaturbate.com/room_temp3",
        "original_source": "https://chaturbate.com/room_temp3",
        "room": "room_temp3",
        "state": "reconnecting",
        "process": fake_proc,
        "returncode": 2,
        "retry_count": 1,
        "retry_after": past_retry,
        "output_file": tmp_path / "downloads" / "room_temp3.mp4",
        "started_at": datetime.now() - timedelta(minutes=5),
    }
    host.active_downloads.append(job)

    host._update_download_states_impl()

    assert host.start_download_called == 1
    assert host.last_started_source == "https://chaturbate.com/room_temp3"
    assert len(host.active_downloads) == 1
    new_job = host.active_downloads[0]
    assert new_job["retry_count"] == 2
    assert "Auto-Reconnect 2/5" in host.status.value


# ============================================================================
# 2. Tile Closing & Grid State Tests
# ============================================================================

def test_remove_source_entry_with_none_card_middle():
    """Prüft _remove_entry_from_layout, wenn ein Eintrag in der Mitte card=None hat.
    
    Situation mit 3 Einträgen:
    - Eintrag 1: card = echtes ft.Container-Control
    - Eintrag 2: card = None (simuliert Reconnect oder Initialisierung)
    - Eintrag 3: card = echtes ft.Container-Control
    
    Wenn Eintrag 1 geschlossen wird:
    - Eintrag 3 darf NICHT verloren gehen (weder aus self.entries noch aus self.grid.controls).
    - Eintrag 2 muss in self.entries erhalten bleiben (mit card=None).
    - Eintrag 1 wird sauber entfernt.
    """
    host = DummyWindowHost()

    card1 = ft.Container(content=ft.Text("Tile 1"), key="card-1")
    card3 = ft.Container(content=ft.Text("Tile 3"), key="card-3")

    entry1 = {
        "id": "e-1",
        "src": "https://stream.test/1",
        "card": card1,
        "video": MagicMock(),
    }
    entry2 = {
        "id": "e-2",
        "src": "https://stream.test/2",
        "card": None,
        "video": MagicMock(),
    }
    entry3 = {
        "id": "e-3",
        "src": "https://stream.test/3",
        "card": card3,
        "video": MagicMock(),
    }

    host.entries = [entry1, entry2, entry3]
    host.sources = ["https://stream.test/1", "https://stream.test/2", "https://stream.test/3"]
    # Reale Flet-Controls im Grid (card1 an Position 0, card3 an Position 1)
    host.grid.controls = [card1, card3]

    # Act: Schließe Eintrag 1
    host._remove_entry_from_layout("e-1")

    # Assertions:
    # 1. Eintrag 1 muss restlos entfernt sein
    entry_ids = [e["id"] for e in host.entries]
    assert "e-1" not in entry_ids
    assert "https://stream.test/1" not in host.sources

    # 2. Eintrag 2 muss in self.entries erhalten bleiben und card=None haben
    assert len(host.entries) == 2
    assert host.entries[0]["id"] == "e-2"
    assert host.entries[0]["card"] is None
    assert host.entries[0]["src"] == "https://stream.test/2"

    # 3. Eintrag 3 darf keinesfalls verloren gehen!
    assert host.entries[1]["id"] == "e-3"
    assert host.entries[1]["card"] is card3
    assert host.entries[1]["src"] == "https://stream.test/3"

    # 4. Grid controls muss exakt card3 behalten und darf card3 nicht entfernt haben!
    assert card1 not in host.grid.controls
    assert card3 in host.grid.controls
    assert len(host.grid.controls) == 1
    assert host.grid.controls[0] is card3


def test_remove_source_entry_when_closing_none_card_entry():
    """Prüft, dass das Schließen eines Eintrags mit card=None andere Controls im Grid nicht stört."""
    host = DummyWindowHost()

    card1 = ft.Container(content=ft.Text("Tile 1"), key="card-1")
    card3 = ft.Container(content=ft.Text("Tile 3"), key="card-3")

    entry1 = {
        "id": "e-1",
        "src": "https://stream.test/1",
        "card": card1,
        "video": MagicMock(),
    }
    entry2 = {
        "id": "e-2",
        "src": "https://stream.test/2",
        "card": None,
        "video": MagicMock(),
    }
    entry3 = {
        "id": "e-3",
        "src": "https://stream.test/3",
        "card": card3,
        "video": MagicMock(),
    }

    host.entries = [entry1, entry2, entry3]
    host.sources = ["https://stream.test/1", "https://stream.test/2", "https://stream.test/3"]
    host.grid.controls = [card1, card3]

    # Act: Schließe Eintrag 2 (der keine Karte hat)
    host._remove_entry_from_layout("e-2")

    # Assertions:
    assert len(host.entries) == 2
    assert host.entries[0]["id"] == "e-1"
    assert host.entries[1]["id"] == "e-3"
    # Weder card1 noch card3 dürfen aus dem Grid entfernt werden
    assert host.grid.controls == [card1, card3]
