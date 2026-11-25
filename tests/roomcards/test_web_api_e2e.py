import json
from pathlib import Path

import pytest

# Ensure repository root on sys.path
import sys
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.runtime import settings


class DummyClientMany:
    def __init__(self, feed_url=None):
        self.feed_url = feed_url

    def fetch_rooms(self, keywords=None, tags=None, limit=90, tag_match_mode=None):
        # Return exactly `limit` rooms to simulate pagination support
        return [{"id": f"r{i}", "tags": tags or []} for i in range(int(limit))]


class DummyClientCaptureTags:
    last_tags = None

    def __init__(self, feed_url=None):
        self.feed_url = feed_url

    def fetch_rooms(self, keywords=None, tags=None, limit=90, tag_match_mode=None):
        DummyClientCaptureTags.last_tags = list(tags or [])
        return [{"id": "x"}]


@pytest.fixture(autouse=True)
def isolate_data_dir(tmp_path, monkeypatch):
    # Alle Path-Konstanten in settings.py umbiegen (nicht nur einzelne Namen),
    # u.a. APP_SETTINGS_CONFIG — sonst lesen/schreiben load_download_dir() und
    # aehnliche Funktionen die echte data/.app_settings.json. Generischer Sweep
    # statt einzelner Namen, siehe verify_player_grid.py::_redirect_settings_paths()
    # fuer denselben Ansatz.
    monkeypatch.setattr(settings, "DATA_DIR", tmp_path)
    for name in dir(settings):
        value = getattr(settings, name, None)
        if isinstance(value, Path) and name != "DATA_DIR":
            monkeypatch.setattr(settings, name, tmp_path / value.name)

    # web_api.py importiert einzelne Konstanten by value — eigene Kopien noetig.
    try:
        from src.roomcards import web_api

        for name in ("DOWNLOAD_DIR_CONFIG", "DEFAULT_DOWNLOAD_DIR", "ROOMCARDS_INBOX_FILE"):
            if hasattr(web_api, name):
                monkeypatch.setattr(web_api, name, getattr(settings, name))
    except Exception:
        pass
    yield


def test_pagination_limit_respected(monkeypatch):
    from src.roomcards import web_api

    monkeypatch.setattr(web_api, "RoomlistClient", DummyClientMany)
    client = web_api.app.test_client()
    resp = client.get("/api/rooms?limit=10")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["total_count"] == 10
    assert len(data["rooms"]) == 10


def test_tag_filter_passed_to_client(monkeypatch):
    from src.roomcards import web_api

    monkeypatch.setattr(web_api, "RoomlistClient", DummyClientCaptureTags)
    client = web_api.app.test_client()
    resp = client.get("/api/rooms?tags=tag1,tag2")
    assert resp.status_code == 200
    assert DummyClientCaptureTags.last_tags == ["tag1", "tag2"]


def test_download_post_writes_inbox(monkeypatch, tmp_path):
    from src.roomcards import web_api

    # Ensure the inbox file path used by web_api points into tmp_path
    monkeypatch.setattr(web_api, "ROOMCARDS_INBOX_FILE", tmp_path / ".inbox.json")
    client = web_api.app.test_client()
    payload = {"room": {"id": "room123"}, "action": "download"}
    resp = client.post("/api/open-room", json=payload)
    assert resp.status_code == 200
    # Verify inbox file exists and contains the posted data
    inbox = tmp_path / ".inbox.json"
    assert inbox.exists()
    data = json.loads(inbox.read_text(encoding="utf-8"))
    assert data.get("action") == "download"
    assert data.get("room", {}).get("id") == "room123"
