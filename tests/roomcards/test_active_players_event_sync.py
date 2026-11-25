from __future__ import annotations

import json
import os
import unittest.mock as mock
from pathlib import Path

import psutil
import pytest

from src.runtime import settings
from src.roomcards import web_api


def test_write_and_read_active_players(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    active_file = tmp_path / ".active_players.json"
    monkeypatch.setattr(settings, "ACTIVE_PLAYERS_FILE", active_file)

    # 1. Initial write
    settings.write_active_players(["Alice", "Bob", "ALICE"])
    assert active_file.exists()

    payload = json.loads(active_file.read_text(encoding="utf-8"))
    assert payload["app_pid"] == os.getpid()
    assert payload["active_player_keys"] == ["alice", "bob"]

    # 2. Read back
    keys = settings.read_active_players()
    assert keys == ["alice", "bob"]

    # 3. Dead PID returns empty list (Crash protection)
    dead_pid = 9999999
    while psutil.pid_exists(dead_pid):
        dead_pid += 1

    payload["app_pid"] = dead_pid
    active_file.write_text(json.dumps(payload), encoding="utf-8")
    assert settings.read_active_players() == []


def test_web_api_active_players_with_event_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    active_file = tmp_path / ".active_players.json"
    monkeypatch.setattr(settings, "ACTIVE_PLAYERS_FILE", active_file)

    class DummyClient:
        def __init__(self, feed_url=None):
            pass

        def fetch_rooms(self, **kwargs):
            return [
                {"username": "StreamerOne", "img": "https://img.test/1.jpg"},
                {"username": "StreamerTwo", "img": "https://img.test/2.jpg"},
            ]

    monkeypatch.setattr(web_api, "RoomlistClient", DummyClient)
    settings.write_active_players(["streamerone"])

    client = web_api.app.test_client()
    resp = client.get("/api/rooms?tab=all")
    assert resp.status_code == 200
    rooms = resp.get_json()["rooms"]
    assert [r["username"] for r in rooms] == ["StreamerTwo"]

    # Activity tab only contains active room
    act_resp = client.get("/api/rooms?tab=activity")
    assert act_resp.status_code == 200
    act_rooms = act_resp.get_json()["rooms"]
    assert len(act_rooms) == 1
    assert act_rooms[0]["username"] == "StreamerOne"


def test_read_active_players_missing_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Fehlt .active_players.json, wird sicher eine leere Liste zurückgegeben."""
    active_file = tmp_path / "nicht_existent.json"
    monkeypatch.setattr(settings, "ACTIVE_PLAYERS_FILE", active_file)
    assert settings.read_active_players() == []


@pytest.mark.parametrize("corrupt_content", [
    "{kaputtes json",
    "",
    "null",
    "[1, 2, 3]",
    json.dumps({"app_pid": "invalid_pid", "active_player_keys": "not_a_list"}),
])
def test_read_active_players_corrupted_payload_resilience(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, corrupt_content: str):
    """Ungültiger oder korrumpierter Inhalt wirft keine Exception sondern liefert []."""
    active_file = tmp_path / ".active_players.json"
    active_file.write_text(corrupt_content, encoding="utf-8")
    monkeypatch.setattr(settings, "ACTIVE_PLAYERS_FILE", active_file)
    assert settings.read_active_players() == []


def test_write_active_players_none_or_empty(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """None oder leere Liste schreibt ein valides JSON mit leerer Schlüsselliste."""
    active_file = tmp_path / ".active_players.json"
    monkeypatch.setattr(settings, "ACTIVE_PLAYERS_FILE", active_file)

    settings.write_active_players(None)
    assert settings.read_active_players() == []

    settings.write_active_players([])
    assert settings.read_active_players() == []

