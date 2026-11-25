"""Tests für die Dateilängen- und Fortschrittsbalken-Abhängigkeiten in PlayerGrid.

Prüft alle Quellen der Dauerermittlung (probe_duration, get_duration, Coercion),
die zentrale State-Verwaltung sowie alle abhängigen UI- und Schnitt-Funktionen.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft
import pytest

from src.player.player_state_mixin import PlayerStateMixin
from src.runtime.video_trim import _keep_intervals, probe_duration
from src.ui.player_render_mixin import PlayerRenderMixin


class DummyPlayerHost(PlayerStateMixin, PlayerRenderMixin):
    """Test-Host zur Isolierung der Mixin-Methoden."""

    def __init__(self):
        self.page = MagicMock(spec=ft.Page)
        self.entries: list[dict[str, Any]] = []
        self.sources: list[str] = []
        self.app_settings: dict[str, Any] = {}
        self.player_only_mode = False
        self._hovered_entry = None


# ============================================================================
# 1. Tests für Dauer- und Positions-Coercion (_coerce_position_ms)
# ============================================================================

def test_coerce_position_ms_handles_various_types():
    host = DummyPlayerHost()

    # None & ungültige Werte
    assert host._coerce_position_ms(None) == 0
    assert host._coerce_position_ms("") == 0
    assert host._coerce_position_ms("invalid") == 0

    # Numerische Typen (int & float)
    assert host._coerce_position_ms(5000) == 5000
    assert host._coerce_position_ms(1234.56) == 1234
    assert host._coerce_position_ms(-100) == 0

    # String-Zahlen
    assert host._coerce_position_ms("60000") == 60000
    assert host._coerce_position_ms("1500.8") == 1500

    # Zeitstrings (MM:SS und HH:MM:SS)
    assert host._coerce_position_ms("01:30") == 90000  # 90 Sek = 90.000 ms
    assert host._coerce_position_ms("01:02:03") == 3723000  # 3600 + 120 + 3 = 3723s

    # Dictionaries & JSON-Objekte
    assert host._coerce_position_ms({"position_ms": 4200}) == 4200
    assert host._coerce_position_ms({"duration": 180000}) == 180000
    assert host._coerce_position_ms('{"position_ms": 7500}') == 7500

    # timedelta-Objekte
    assert host._coerce_position_ms(timedelta(seconds=12.5)) == 12500

    # Objekte mit in_milliseconds oder milliseconds
    class DurationObj:
        def in_milliseconds(self):
            return 8888

    assert host._coerce_position_ms(DurationObj()) == 8888


# ============================================================================
# 2. Tests für FFprobe-Dauerermittlung (probe_duration)
# ============================================================================

def test_probe_duration_with_valid_and_fallback_output(tmp_path: Path):
    test_video = tmp_path / "sample.mp4"
    test_video.write_bytes(b"dummy video content")

    # Fall 1: Standard Format-Dauer vorhanden
    with patch("src.runtime.video_trim._run") as mock_run:
        mock_run.return_value = MagicMock(stdout="125.50\n")
        dur = probe_duration(test_video)
        assert dur == 125.50

    # Fall 2: Format-Dauer ist N/A, aber Stream-Dauer liefert Wert
    with patch("src.runtime.video_trim._run") as mock_run:
        mock_run.return_value = MagicMock(stdout="N/A\n3600.00\n")
        dur = probe_duration(test_video)
        assert dur == 3600.00

    # Fall 3: Datei existiert nicht -> sicherer Rückgabewert 0.0
    non_existent = tmp_path / "missing.mp4"
    assert probe_duration(non_existent) == 0.0


# ============================================================================
# 3. Tests für Video-Trimming-Abhängigkeit von der Dateilänge (_keep_intervals)
# ============================================================================

def test_video_trim_keep_intervals_bounded_by_file_duration():
    # Bei 100 Sekunden Gesamtlänge und Entfernen von Sekunde 20-30 sowie 60-80:
    duration = 100.0
    remove_intervals = [(20.0, 30.0), (60.0, 80.0)]
    keep = _keep_intervals(duration, remove_intervals)

    # Erwartete Segmente bis exakt zur Dateidauer (100.0s)
    assert keep == [
        (0.0, 20.0),
        (30.0, 60.0),
        (80.0, 100.0),
    ]

    # Wenn Schnittbereiche über die Dateidauer hinausgehen, wird an duration gekappt:
    remove_exceeding = [(80.0, 150.0)]
    keep_clipped = _keep_intervals(duration, remove_exceeding)
    assert keep_clipped == [(0.0, 80.0)]


# ============================================================================
# 4. Tests für Fortschrittsberechnungen im UI (_update_player_card_progress_ui)
# ============================================================================

def test_progress_ui_calculation_for_local_file_with_duration():
    host = DummyPlayerHost()

    card = MagicMock()
    slider = MagicMock(spec=ft.Slider)
    time_text = MagicMock(spec=ft.Text)
    play_pause_btn = MagicMock(spec=ft.IconButton)

    card.player_progress_slider = slider
    card.player_time_text = time_text
    card.player_play_pause_button = play_pause_btn

    # Position: 30 Sek (30.000 ms), Gesamtdauer: 120 Sek (120.000 ms) = 25% Fortschritt
    entry = {
        "id": 1,
        "card": card,
        "file_path": Path("test.mp4"),
        "player_state": {
            "position_ms": 30000,
            "duration_ms": 120000,
            "is_seeking": False,
            "playing": True,
        },
    }

    host._update_player_card_progress_ui(entry)

    # 1. Slider: exakt 25.0%
    assert slider.value == 25.0

    # 2. Zeit-Label: Format "MM:SS / MM:SS"
    assert time_text.value == "00:30 / 02:00"


def test_progress_ui_calculation_for_live_stream_without_duration():
    host = DummyPlayerHost()

    card = MagicMock()
    slider = MagicMock(spec=ft.Slider)
    time_text = MagicMock(spec=ft.Text)

    card.player_progress_slider = slider
    card.player_time_text = time_text
    card.player_play_pause_button = MagicMock()

    # Live-Stream bei 25 Sek (25.000 ms), keine feste Gesamtdauer (dur_ms = 0)
    entry = {
        "id": 2,
        "card": card,
        "src": "https://example.com/live/master.m3u8",
        "player_state": {
            "position_ms": 25000,
            "duration_ms": 0,
            "is_seeking": False,
            "playing": True,
        },
    }

    host._update_player_card_progress_ui(entry)

    # 1. Slider bleibt bei Live-Streams auf 0.0
    assert slider.value == 0.0

    # 2. Zeit-Label zeigt LIVE-Format
    assert time_text.value == "LIVE (00:25)"


# ============================================================================
# 5. Tests für Spulposition-Berechnung (_on_progress_slider_seek)
# ============================================================================

def test_progress_slider_seek_calculates_target_timestamp_from_duration():
    host = DummyPlayerHost()

    video_mock = MagicMock()
    video_mock.seek = AsyncMock()

    entry = {
        "id": 1,
        "video": video_mock,
        "card": MagicMock(),
        "player_state": {
            "position_ms": 10000,
            "duration_ms": 600000,  # 10 Minuten = 600.000 ms
            "is_seeking": False,
        },
    }
    host.entries.append(entry)

    # Nutzer spult auf 50.0% des Sliders:
    host._on_progress_slider_seek(1, 50.0)

    # Erwartete Zielposition: 50% von 600.000 ms = 300.000 ms (5 Minuten)
    assert entry["player_state"]["position_ms"] == 300000
    assert entry["player_state"]["is_seeking"] is True
    host.page.run_task.assert_called_once()
    assert (
        host.page.run_task.call_args.args[-1]
        == entry["player_state"]["seek_started_at"]
    )


@pytest.mark.anyio
async def test_video_seek_clears_seeking_flag_when_video_seek_fails():
    host = DummyPlayerHost()
    video_mock = MagicMock()
    video_mock.seek = AsyncMock(side_effect=RuntimeError("seek bridge failed"))
    player_state = {"is_seeking": True}

    await host._do_video_seek(video_mock, 300000, player_state)

    assert player_state["is_seeking"] is False


@pytest.mark.anyio
async def test_latest_video_seek_stays_active_until_newest_seek_completes():
    host = DummyPlayerHost()
    player_state = {"is_seeking": True, "seek_started_at": 100.0}
    seek_a_started = asyncio.Event()
    seek_b_started = asyncio.Event()
    finish_seek_a = asyncio.Event()
    finish_seek_b = asyncio.Event()

    async def seek_a_blocked(_):
        seek_a_started.set()
        await finish_seek_a.wait()

    async def seek_b_blocked(_):
        seek_b_started.set()
        await finish_seek_b.wait()

    video_a = MagicMock()
    video_a.seek = AsyncMock(side_effect=seek_a_blocked)
    video_b = MagicMock()
    video_b.seek = AsyncMock(side_effect=seek_b_blocked)

    tasks: list[asyncio.Task] = []
    try:
        seek_a = asyncio.create_task(
            host._do_video_seek(video_a, 1000, player_state, seek_started_at=100.0)
        )
        tasks.append(seek_a)
        await asyncio.wait_for(seek_a_started.wait(), timeout=1)

        newer_seek_token = 200.0
        player_state["is_seeking"] = True
        player_state["seek_started_at"] = newer_seek_token
        seek_b = asyncio.create_task(
            host._do_video_seek(
                video_b, 2000, player_state, seek_started_at=newer_seek_token
            )
        )
        tasks.append(seek_b)
        await asyncio.wait_for(seek_b_started.wait(), timeout=1)

        finish_seek_a.set()
        await seek_a

        assert (
            player_state["is_seeking"],
            player_state.get("seek_started_at"),
        ) == (True, newer_seek_token)

        finish_seek_b.set()
        await seek_b

        assert player_state["is_seeking"] is False
        assert "seek_started_at" not in player_state
    finally:
        finish_seek_a.set()
        finish_seek_b.set()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)


def test_progress_slider_seek_clears_flag_when_seek_value_is_cancelled():
    host = DummyPlayerHost()
    entry = {
        "id": 1,
        "player_state": {"is_seeking": True},
    }
    host.entries.append(entry)

    host._on_progress_slider_seek(1, None)

    assert entry["player_state"]["is_seeking"] is False


# ============================================================================
# 6. Tests für Dauerschutz im Snapshot-Loop (_snapshot_single_entry_state)
# ============================================================================

@pytest.mark.anyio
async def test_snapshot_loop_preserves_duration_when_query_returns_zero():
    host = DummyPlayerHost()

    video_mock = MagicMock()
    # Video get_duration liefert 0 / None (z. B. während des Bufferns)
    video_mock.get_current_position = AsyncMock(return_value=15000)
    video_mock.get_position = AsyncMock(return_value=15000)
    video_mock.get_duration = AsyncMock(return_value=0)
    video_mock.is_playing = AsyncMock(return_value=True)

    entry = {
        "id": 1,
        "video": video_mock,
        "player_state": {
            "position_ms": 10000,
            "duration_ms": 180000,  # Bereits bekannte Dauer: 3 Minuten
            "playing": True,
        },
    }

    await host._snapshot_single_entry_state(entry)

    # Dauer darf NICHT mit 0 überschrieben werden
    assert entry["player_state"]["duration_ms"] == 180000
    # Position wird normal fortgeführt
    assert entry["player_state"]["position_ms"] == 15000


@pytest.mark.anyio
async def test_snapshot_loop_expands_duration_for_growing_recording_file():
    host = DummyPlayerHost()

    video_mock = MagicMock()
    # Neues get_duration liefert 5 Minuten (300.000 ms), vorher waren es 3 Minuten (180.000 ms)
    video_mock.get_current_position = AsyncMock(return_value=175000)
    video_mock.get_position = AsyncMock(return_value=175000)
    video_mock.get_duration = AsyncMock(return_value=300000)
    video_mock.is_playing = AsyncMock(return_value=True)

    entry = {
        "id": 1,
        "video": video_mock,
        "file_path": Path("recording_session.part1.mkv"),
        "player_state": {
            "position_ms": 170000,
            "duration_ms": 180000,  # Vorherige Dauer: 3 Minuten
            "playing": True,
        },
    }

    await host._snapshot_single_entry_state(entry)

    # Bei wachsender Aufnahme (.part1.mkv) muss die Dauer dynamisch erweitert werden:
    assert entry["player_state"]["duration_ms"] == 300000
    assert entry["player_state"]["position_ms"] == 175000
