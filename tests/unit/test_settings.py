"""Unit-Tests für kollisionsfreie atomare Settings-Speicherung (Paket 3.2)."""

from __future__ import annotations

import concurrent.futures
import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest

import src.runtime.settings as settings_mod
from src.runtime.settings import (
    _atomic_write_json,
    load_app_settings,
    save_app_settings,
    load_completed_download_history,
    save_completed_download_history,
    load_pending_download_queue,
    save_pending_download_queue,
)


def test_atomic_write_json_creates_valid_file(tmp_path: Path):
    """_atomic_write_json erzeugt eine gültige JSON-Datei ohne temporäre Reste."""
    target_file = tmp_path / "test_config.json"
    data = {"key": "value", "count": 42}
    _atomic_write_json(target_file, data)

    assert target_file.exists()
    loaded = json.loads(target_file.read_text(encoding="utf-8"))
    assert loaded == data

    # Sicherstellen, dass keine .tmp Dateien verbleiben
    tmp_files = list(tmp_path.glob("*.tmp*"))
    assert len(tmp_files) == 0


def test_atomic_write_json_handles_replace_failure(tmp_path: Path):
    """Bei einem Fehler in os.replace wird die Datei direkt geschrieben und tmp aufgeräumt."""
    target_file = tmp_path / "fallback_config.json"
    data = {"status": "ok"}

    with patch("os.replace", side_effect=OSError("Access denied during replace")):
        _atomic_write_json(target_file, data)

    assert target_file.exists()
    loaded = json.loads(target_file.read_text(encoding="utf-8"))
    assert loaded == data
    tmp_files = list(tmp_path.glob("*.tmp*"))
    assert len(tmp_files) == 0


def test_save_app_settings_atomic(tmp_path: Path, monkeypatch):
    """save_app_settings nutzt kollisionsfreie atomare Speicherung."""
    test_config = tmp_path / ".app_settings.json"
    monkeypatch.setattr(settings_mod, "APP_SETTINGS_CONFIG", test_config)

    res = save_app_settings({"window_width": 1800, "cols": 4})
    assert res["window_width"] == 1800
    assert res["cols"] == 4
    assert test_config.exists()

    loaded = load_app_settings()
    assert loaded["window_width"] == 1800
    assert loaded["cols"] == 4


def test_save_completed_download_history_atomic(tmp_path: Path, monkeypatch):
    """save_completed_download_history nutzt kollisionsfreie atomare Speicherung."""
    test_history = tmp_path / ".download_history.json"
    monkeypatch.setattr(settings_mod, "DOWNLOAD_HISTORY_CONFIG", test_history)

    entries = [
        {
            "id": 1,
            "room": "test_room",
            "room_name": "Test Room",
            "source_type": "chaturbate",
            "state": "completed",
            "started_at": "2026-10-15T12:00:00",
            "ended_at": "2026-10-15T12:30:00",
        }
    ]
    saved = save_completed_download_history(entries)
    assert len(saved) == 1
    assert test_history.exists()

    loaded = load_completed_download_history()
    assert len(loaded) == 1
    assert loaded[0]["room"] == "test_room"


def test_save_pending_download_queue_atomic(tmp_path: Path, monkeypatch):
    """save_pending_download_queue nutzt kollisionsfreie atomare Speicherung."""
    test_queue = tmp_path / ".pending_download_queue.json"
    monkeypatch.setattr(settings_mod, "PENDING_DOWNLOAD_QUEUE_CONFIG", test_queue)

    entries = [
        {
            "source": "https://chaturbate.com/testroom/",
            "target_dir": str(tmp_path),
        }
    ]
    saved = save_pending_download_queue(entries)
    assert len(saved) == 1
    assert test_queue.exists()

    loaded = load_pending_download_queue()
    assert len(loaded) == 1
    assert loaded[0]["source"] == "https://chaturbate.com/testroom/"


def test_concurrent_settings_writes_no_corruption(tmp_path: Path, monkeypatch):
    """Mehrere parallele Threads schreiben ohne Kollision oder Dateibeschädigung."""
    test_config = tmp_path / ".app_settings.json"
    monkeypatch.setattr(settings_mod, "APP_SETTINGS_CONFIG", test_config)

    def _worker(thread_idx: int):
        for i in range(15):
            save_app_settings({"cols": (thread_idx % 8) + 1, "window_width": 1000 + i})

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        futures = [executor.submit(_worker, idx) for idx in range(5)]
        for fut in concurrent.futures.as_completed(futures):
            fut.result()

    # Nach allen Schreibvorgängen muss die Datei gültiges JSON sein
    loaded = load_app_settings()
    assert isinstance(loaded, dict)
    assert 1 <= loaded["cols"] <= 8
    # Keine verwaisten tmp-Dateien
    assert len(list(tmp_path.glob("*.tmp*"))) == 0


def test_write_active_players_atomic(tmp_path: Path, monkeypatch):
    """write_active_players schreibt aktivierte Player atomar via _atomic_write_json."""
    test_active = tmp_path / ".active_players.json"
    monkeypatch.setattr(settings_mod, "ACTIVE_PLAYERS_FILE", test_active)

    settings_mod.write_active_players(["player1", "PLAYER2", " "])
    assert test_active.exists()

    content = json.loads(test_active.read_text(encoding="utf-8"))
    assert content["active_player_keys"] == ["player1", "player2"]
    assert content["app_pid"] == os.getpid()
    assert len(list(tmp_path.glob("*.tmp*"))) == 0


def test_save_session_sources_thread_safe(tmp_path: Path, monkeypatch):
    """save_session_sources speichert Sitzungsquellen sicher ab."""
    test_config = tmp_path / ".app_settings.json"
    monkeypatch.setattr(settings_mod, "APP_SETTINGS_CONFIG", test_config)

    settings_mod.save_session_sources(["https://example.com/stream1", "https://example.com/stream2"])
    loaded = settings_mod.load_last_session_sources()
    assert loaded == ["https://example.com/stream1", "https://example.com/stream2"]
