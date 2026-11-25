import os
import json
import socket
from pathlib import Path

import pytest


# Ensure repository root is on sys.path so 'src' package can be imported
import sys
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Import modules lazily inside tests to avoid import-time issues when pytest adjusts
# sys.path in constrained environments.


class DummyClient:
    def __init__(self, feed_url=None):
        self.feed_url = feed_url

    def fetch_rooms(self, keywords=None, tags=None, limit=90, tag_match_mode=None):
        return [{"id": "x", "source": self.feed_url or "default"}]


@pytest.fixture(autouse=True)
def isolate_download_config(tmp_path, monkeypatch):
    # Alle Path-Konstanten in settings.py (nicht nur DOWNLOAD_DIR_CONFIG) auf ein
    # temporaeres Verzeichnis umbiegen — u.a. APP_SETTINGS_CONFIG, ohne das
    # load_download_dir()/save_download_dir() die echte data/.app_settings.json
    # lesen/schreiben wuerden. Generischer Sweep statt einzelner Namen, damit
    # neue Path-Konstanten automatisch erfasst werden (siehe verify_player_grid.py
    # ::_redirect_settings_paths() fuer denselben Ansatz).
    from pathlib import Path
    from src.runtime import settings

    tmp_data = tmp_path / "data"
    tmp_data.mkdir()
    monkeypatch.setattr(settings, "DATA_DIR", tmp_data)
    for name in dir(settings):
        value = getattr(settings, name, None)
        if isinstance(value, Path) and name != "DATA_DIR":
            monkeypatch.setattr(settings, name, tmp_data / value.name)

    # web_api.py importiert einzelne Konstanten by value — eigene Kopien noetig.
    try:
        from src.roomcards import web_api

        for name in ("DOWNLOAD_DIR_CONFIG", "DEFAULT_DOWNLOAD_DIR", "ROOMCARDS_INBOX_FILE"):
            if hasattr(web_api, name):
                monkeypatch.setattr(web_api, name, getattr(settings, name))
    except Exception:
        # web_api may not be imported yet in some tests; that's fine
        pass
    yield


def test_feed_url_rejects_loopback(monkeypatch):
    from src.roomcards import web_api
    monkeypatch.setattr(web_api, "RoomlistClient", DummyClient)
    # Use an IP loopback URL
    client = web_api.app.test_client()
    resp = client.get("/api/rooms?feed_url=http://127.0.0.1/test")
    assert resp.status_code == 400
    data = resp.get_json()
    assert "private" in data.get("error", "").lower() or "lokale" in data.get("error", "").lower()


def test_feed_url_allows_whitelisted_host(monkeypatch):
    from src.roomcards import web_api
    monkeypatch.setattr(web_api, "RoomlistClient", DummyClient)
    client = web_api.app.test_client()
    resp = client.get("/api/rooms?feed_url=https://sub.chaturbate.com/feed.json")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "rooms" in data
    assert data["rooms"][0]["source"] == "https://sub.chaturbate.com/feed.json"


def test_mutating_api_rejects_foreign_host_and_origin():
    from src.roomcards import web_api

    client = web_api.app.test_client()
    response = client.post(
        "/api/favorites",
        json={"username": "alice"},
        headers={"Host": "example.test", "Origin": "https://example.test"},
    )

    assert response.status_code == 403
    assert "lokale" in response.get_json()["error"].lower()


def test_mutating_api_rejects_non_object_json():
    from src.roomcards import web_api

    client = web_api.app.test_client()
    response = client.post(
        "/api/window-size",
        data='["1280", "900"]',
        content_type="application/json",
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "JSON-Objekt erwartet"


@pytest.mark.parametrize(
    ("path", "payload"),
    [
        ("/api/download-dir", {"path": "relative/downloads"}),
        ("/api/download-dir", {"path": ""}),
        ("/api/window-size", {"width": 799, "height": 600}),
        ("/api/window-size", {"width": 800, "height": 599}),
        ("/api/window-size", {"width": 7681, "height": 600}),
        ("/api/window-size", {"width": 800, "height": 4321}),
        ("/api/window-size", {}),
        ("/api/window-size", {"width": True}),
        ("/api/window-size", {"width": 800.5}),
    ],
)
def test_mutating_api_rejects_invalid_path_and_dimensions(path, payload):
    from src.roomcards import web_api

    client = web_api.app.test_client()
    response = client.post(path, json=payload)

    assert response.status_code == 400
    assert response.get_json().get("error")


@pytest.mark.parametrize("path", ["/api/download-dir", "/api/window-size"])
def test_path_and_window_mutations_reject_foreign_origin(path, tmp_path):
    from src.roomcards import web_api

    payload = {"path": str(tmp_path)} if path.endswith("download-dir") else {"width": 1280}
    client = web_api.app.test_client()
    response = client.post(
        path,
        json=payload,
        headers={"Host": "example.test", "Origin": "https://example.test"},
    )

    assert response.status_code == 403
    assert "lokale" in response.get_json()["error"].lower()


def test_download_dir_accepts_absolute_non_root_path(tmp_path):
    from src.roomcards import web_api

    client = web_api.app.test_client()
    target = tmp_path / "downloads"
    response = client.post("/api/download-dir", json={"path": str(target)})

    assert response.status_code == 200
    assert target.is_dir()


def test_config_reports_actual_request_origin():
    from src.roomcards import web_api

    client = web_api.app.test_client()
    response = client.get("/api/config", base_url="http://127.0.0.1:9123")

    assert response.status_code == 200
    assert response.get_json()["api_base"] == "http://127.0.0.1:9123"


def test_room_tabs_reuse_last_successful_roomlist(monkeypatch):
    from src.roomcards import web_api

    calls = []

    class CountingClient:
        def __init__(self, feed_url=None):
            pass

        def fetch_rooms(self, **kwargs):
            calls.append(kwargs)
            return [
                {
                    "username": "alice",
                    "current_show": "public",
                    "num_users": 12,
                }
            ]

    monkeypatch.setattr(web_api, "RoomlistClient", CountingClient)
    web_api._roomlist_cache.clear()
    client = web_api.app.test_client()

    all_response = client.get("/api/rooms?keywords=tab-cache-regression&tab=all")
    activity_response = client.get(
        "/api/rooms?keywords=tab-cache-regression&tab=activity"
    )

    assert all_response.status_code == 200
    assert activity_response.status_code == 200
    assert len(calls) == 1
    assert activity_response.get_json()["rooms"] == []


@pytest.mark.parametrize("tab", ["favorites_live", "favorites_offline"])
@pytest.mark.parametrize("cache_present", [True, False])
def test_favorite_tabs_use_local_cache_without_external_fetch(
    monkeypatch, tab, cache_present
):
    """Favoriten-Tabs dürfen weder Feed noch Einzelraum-Lookup nachladen."""
    from src.roomcards import web_api

    favorites = ["alice", "offline-favorite", "missing-favorite"]
    monkeypatch.setattr(
        web_api,
        "load_app_settings",
        lambda: {"roomcard_favorites": favorites},
    )
    monkeypatch.setattr(web_api, "read_active_players", lambda: [])

    class UnexpectedRoomlistFetch:
        def __init__(self, feed_url=None):
            raise AssertionError("Favoriten-Tab darf RoomlistClient nicht starten")

    monkeypatch.setattr(web_api, "RoomlistClient", UnexpectedRoomlistFetch)
    monkeypatch.setattr(
        web_api,
        "fetch_roomlist_page",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("Favoriten-Tab darf keinen Einzelraum-Lookup auslösen")
        ),
    )

    cached_rooms = [
        {"username": "alice", "current_show": "public", "num_users": 42},
        {"username": "offline-favorite", "current_show": "offline", "num_users": 0},
    ]
    monkeypatch.setattr(
        web_api,
        "_roomlist_cache",
        {("cached",): cached_rooms} if cache_present else {},
    )

    response = web_api.app.test_client().get(f"/api/rooms?tab={tab}&limit=90")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["tab"] == tab
    assert "rooms" in payload

    rooms_by_key = {
        str(room.get("username", "")).lower(): room for room in payload["rooms"]
    }
    if cache_present:
        if tab == "favorites_live":
            assert set(rooms_by_key) == {"alice"}
            assert rooms_by_key["alice"]["current_show"] == "public"
        else:
            assert set(rooms_by_key) == {"offline-favorite", "missing-favorite"}
            assert rooms_by_key["offline-favorite"]["current_show"] == "offline"
            assert rooms_by_key["missing-favorite"]["_favorite_missing"] is True
    elif tab == "favorites_live":
        assert payload["rooms"] == []
    else:
        assert set(rooms_by_key) == set(favorites)
        assert all(room["_favorite_missing"] is True for room in payload["rooms"])


def test_rooms_mark_active_player_without_mutating_room_payload(monkeypatch):
    from src.roomcards import web_api

    class ActiveClient:
        def __init__(self, feed_url=None):
            pass

        def fetch_rooms(self, **kwargs):
            return [
                {"username": "Alice", "img": "https://img.test/alice.jpg"},
                {"username": "Bob", "img": "https://img.test/bob.jpg"},
            ]

    monkeypatch.setattr(web_api, "RoomlistClient", ActiveClient)
    monkeypatch.setattr(web_api, "read_active_players", lambda: ["alice"])

    response = web_api.app.test_client().get("/api/rooms?tab=all")
    assert response.status_code == 200
    rooms = response.get_json()["rooms"]
    assert [(room["username"], room["_active_player"]) for room in rooms] == [
        ("Bob", False),
    ]
    assert rooms[0]["img"].endswith("bob.jpg")


def test_roomcard_settings_preserve_favorites_and_other_settings(monkeypatch):
    from src.roomcards import web_api
    from src.runtime import settings

    settings.save_app_settings(
        {
            "roomcard_favorites": ["alice"],
            "roomcard_web_keywords": "old",
            "download_dir": str(settings.DATA_DIR / "downloads"),
        }
    )

    response = web_api.app.test_client().post(
        "/api/settings",
        json={
            "roomcard_web_keywords": "new",
            "roomcard_web_tags": ["music"],
            "roomcard_web_tag_mode": "all",
        },
    )
    assert response.status_code == 200
    saved = settings.load_app_settings()
    assert saved["roomcard_favorites"] == ["alice"]
    assert saved["roomcard_web_keywords"] == "new"
    assert saved["roomcard_web_tags"] == ["music"]
    assert saved["roomcard_web_tag_mode"] == "all"
    assert saved["download_dir"] == str((settings.DATA_DIR / "downloads").resolve())


def test_favorite_update_normalizes_case_and_preserves_filter_settings():
    from src.roomcards import web_api
    from src.runtime import settings

    settings.save_app_settings(
        {"roomcard_web_keywords": "preserve", "roomcard_favorites": []}
    )
    response = web_api.app.test_client().post(
        "/api/favorites", json={"username": "Alice", "favorite": True}
    )
    assert response.status_code == 200
    assert response.get_json()["favorites"] == ["alice"]
    saved = settings.load_app_settings()
    assert saved["roomcard_favorites"] == ["alice"]
    assert saved["roomcard_web_keywords"] == "preserve"


def test_open_room_blocks_rapid_duplicate_before_heartbeat(monkeypatch):
    from src.roomcards import web_api

    calls = []
    web_api.set_callbacks(
        on_open_room=lambda source, room: calls.append((source, room))
    )
    monkeypatch.setattr(web_api, "read_active_players", lambda: [])
    try:
        client = web_api.app.test_client()
        payload = {
            "action": "open",
            "room": {
                "username": "rapid-room",
                "room_url": "https://chaturbate.com/rapid-room/",
            },
        }
        first = client.post("/api/open-room", json=payload)
        second = client.post("/api/open-room", json=payload)
        assert first.get_json() == {"status": "ok"}
        assert second.get_json() == {
            "status": "already_active",
            "username": "rapid-room",
        }
        assert len(calls) == 1
    finally:
        web_api._release_open_room("rapid-room")
        web_api.set_callbacks(on_open_room=None, on_download_room=None)


def test_download_dir_exposes_basename_not_path(monkeypatch, tmp_path):
    from src.roomcards import web_api
    from src.runtime import settings
    # download_dir wird seit der Migration (save_download_dir()) in
    # app_settings.json gespeichert, nicht mehr in DOWNLOAD_DIR_CONFIG
    # (.download_dir.txt, veraltet — siehe web_api.py::get_download_dir()).
    custom = tmp_path / "my_downloads"
    custom.mkdir()
    settings.save_download_dir(custom)
    client = web_api.app.test_client()
    resp = client.get("/api/download-dir")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "basename" in data
    # Zwei Pfadsegmente (Eltern-Ordner + Ordner), nicht nur der reine
    # Basename - der sah wie ein generischer Browser-Downloadordner aus statt
    # dem App-eigenen (gemeldet vom Nutzer 2026-08-19). Weiterhin kein voller
    # absoluter Pfad.
    assert data["basename"] == f"{custom.parent.name}/{custom.name}"
    # Ensure we don't leak absolute path characters
    assert ":" not in data["basename"]
    assert "\\" not in data["basename"]
    assert data["configured"] is True


def test_download_dir_reports_unconfigured(tmp_path):
    from src.roomcards import web_api
    # Kein download_dir in app_settings.json gesetzt (Fixture isoliert bereits
    # eine leere app_settings.json) -> load_download_dir() faellt auf
    # DEFAULT_DOWNLOAD_DIR zurueck, "configured" muss False sein.
    client = web_api.app.test_client()
    resp = client.get("/api/download-dir")
    assert resp.status_code == 200
    data = resp.get_json()
    assert "basename" in data
    assert isinstance(data["configured"], bool)
    assert data["configured"] is False


def test_preview_stream_requires_room_in_favorites(monkeypatch, tmp_path):
    """Preview-Stream erlaubt nur Rooms in den Favoriten."""
    from src.roomcards import web_api
    from src.runtime import settings

    # Room nicht in Favoriten — Favoriten-Liste sollte leer sein
    client = web_api.app.test_client()
    resp = client.get("/preview/unknown_room")
    assert resp.status_code == 404
    data = resp.get_json()
    assert "error" in data


def test_preview_stream_guard_stops_previous_streamer(monkeypatch, tmp_path):
    """Guard-Logik: Nur ein Streamer gleichzeitig. Neuer Request beendet den alten."""
    from src.roomcards import web_api
    from src.runtime import settings

    # Richte Favoriten ein
    app_settings = {"roomcard_favorites": ["room1", "room2"]}
    def mock_load_app_settings():
        return app_settings

    # Mocke RoomlistClient, um Rooms zu liefern
    class MockRoom:
        def __init__(self, username, playback_source):
            self.data = {
                "username": username,
                "playback_source": playback_source,
                "room_url": f"https://example.com/{username}",
            }
        def __getitem__(self, key):
            return self.data.get(key)
        def get(self, key, default=None):
            return self.data.get(key, default)

    def mock_fetch_rooms(keywords=None, limit=10):
        if keywords == "room1":
            return [MockRoom("room1", "http://example.com/stream1.m3u8")]
        if keywords == "room2":
            return [MockRoom("room2", "http://example.com/stream2.m3u8")]
        return []

    monkeypatch.setattr(web_api, "load_app_settings", mock_load_app_settings)
    monkeypatch.setattr(web_api.RoomlistClient, "fetch_rooms", mock_fetch_rooms)

    # Mocke JpegStreamer, um echte ffmpeg-Aufrufe zu vermeiden
    streamer_instances = []

    class MockJpegStreamer:
        def __init__(self, url, on_frame, fps=1.0):
            self.url = url
            self.on_frame = on_frame
            self.fps = fps
            self.running = False
            streamer_instances.append(self)

        def start(self):
            self.running = True

        def stop(self):
            self.running = False

        def is_running(self):
            return self.running

    monkeypatch.setattr(web_api, "JpegStreamer", MockJpegStreamer)

    # Starte zwei Streams
    client = web_api.app.test_client()

    # Hinweis: Die eigentliche Stream-Antwort wird durch die generate_mjpeg()
    # Funktion blockiert, daher testen wir hier nur die Guard-Logik-Struktur.
    # Ein vollständiger Test würde einen Thread/Timeout brauchen.
    assert len(streamer_instances) == 0

    # Checke PreviewStreamerGuard Logik direkt
    from src.roomcards.web_api import PreviewStreamerGuard
    guard1 = PreviewStreamerGuard()
    assert guard1.can_start("room1") is True
    PreviewStreamerGuard.set_active(MockJpegStreamer("url1", lambda f: None), "room1")

    guard2 = PreviewStreamerGuard()
    assert guard2.can_start("room1") is False  # Gleiche Room-ID

    # Stoppe aktiven Streamer
    PreviewStreamerGuard.stop_active()

    guard3 = PreviewStreamerGuard()
    assert guard3.can_start("room1") is True  # Nach Stop sollte es wieder gehen


def test_preview_streamer_guard_logic():
    """Teste die PreviewStreamerGuard Klasse direkt."""
    from src.roomcards.web_api import PreviewStreamerGuard

    class DummyStreamer:
        def __init__(self):
            self.stopped = False

        def stop(self):
            self.stopped = True

    # Starte einen Streamer
    guard1 = PreviewStreamerGuard()
    assert guard1.can_start("room1") is True

    streamer1 = DummyStreamer()
    PreviewStreamerGuard.set_active(streamer1, "room1")

    # Versuche, einen Streamer für die gleiche Room-ID zu starten
    guard2 = PreviewStreamerGuard()
    assert guard2.can_start("room1") is False

    # Versuche, einen Streamer für eine andere Room-ID zu starten
    guard3 = PreviewStreamerGuard()
    assert guard3.can_start("room2") is True  # should stop room1 internally
    assert streamer1.stopped is True

    # Nach Stop sollte es wieder gehen
    PreviewStreamerGuard.stop_active()
    guard4 = PreviewStreamerGuard()
    assert guard4.can_start("room1") is True
