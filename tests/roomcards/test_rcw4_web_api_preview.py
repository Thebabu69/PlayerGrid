"""
Tests für RCW4 Punkt 10: Preview/JPEG-Streamer Web-API Endpoints.
"""
import json
import queue
import threading
from unittest.mock import Mock, patch, MagicMock
from src.roomcards.web_api import app, PreviewStreamerGuard, write_inbox_request


def test_mp4_preview_chunk_queue_waits_instead_of_dropping_chunks():
    """Ein voller MP4-Puffer muss backpressuren, damit kein Fragment verloren geht."""
    from src.roomcards.web_api import _enqueue_mp4_preview_chunk

    chunks = queue.Queue(maxsize=1)
    stream_closed = threading.Event()
    chunks.put(b"initialization")
    enqueue_done = threading.Event()
    enqueue_started = threading.Event()

    def enqueue_next_chunk():
        enqueue_started.set()
        _enqueue_mp4_preview_chunk(chunks, b"media-fragment", stream_closed)
        enqueue_done.set()

    producer = threading.Thread(target=enqueue_next_chunk, daemon=True)
    producer.start()
    assert enqueue_started.wait(timeout=1.0), "Producer should start"

    try:
        assert not enqueue_done.is_set(), "ein voller Puffer darf kein MP4-Fragment verwerfen"
        assert chunks.get_nowait() == b"initialization"
        assert chunks.get(timeout=1.0) == b"media-fragment"
        producer.join(timeout=1.0)
        assert enqueue_done.is_set(), "Producer soll nach freiem Puffer fortfahren"
    finally:
        stream_closed.set()
        producer.join(timeout=1.0)


@patch('src.roomcards.web_api.load_app_settings')
@patch('src.roomcards.web_api.RoomlistClient')
def test_preview_stream_endpoint_invalid_room(mock_client, mock_settings):
    """Preview-Endpoint: Ungültige Room-ID wird abgelehnt."""
    client = app.test_client()
    response = client.get('/preview/')
    # 404 wegen leerer Room-ID
    assert response.status_code == 404



@patch('src.roomcards.web_api.load_app_settings')
@patch('src.roomcards.web_api.RoomlistClient')
def test_preview_stream_room_not_favorite_allowed(mock_client_class, mock_settings):
    """Preview-Endpoint: Room muss nicht in Favoriten sein, um anzuvorschauen."""
    mock_settings.return_value = {"roomcard_favorites": []}
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client
    mock_client.fetch_rooms.return_value = []

    client = app.test_client()
    response = client.get('/preview/unknown_room')

    assert response.status_code == 404
    data = json.loads(response.data)
    assert "Room nicht gefunden" in data.get("error", "")


@patch('src.roomcards.web_api.load_app_settings')
@patch('src.roomcards.web_api.RoomlistClient')
def test_preview_stream_room_not_found(mock_client_class, mock_settings):
    """Preview-Endpoint: Room in Favoriten aber nicht im Feed wird abgelehnt."""
    mock_settings.return_value = {"roomcard_favorites": ["room1"]}
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client
    mock_client.fetch_rooms.return_value = []

    client = app.test_client()
    response = client.get('/preview/room1')

    assert response.status_code == 404
    data = json.loads(response.data)
    assert "Room nicht gefunden" in data.get("error", "")


@patch('src.roomcards.web_api.load_app_settings')
@patch('src.roomcards.web_api.RoomlistClient')
def test_preview_stream_no_playback_url(mock_client_class, mock_settings):
    """Preview-Endpoint: Room ohne Stream-URL wird abgelehnt."""
    mock_settings.return_value = {"roomcard_favorites": ["room1"]}
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client
    mock_client.fetch_rooms.return_value = [
        {
            "username": "room1",
            "playback_source": None,
            "room_url": None
        }
    ]

    client = app.test_client()
    response = client.get('/preview/room1')

    assert response.status_code == 400
    data = json.loads(response.data)
    assert "Stream-URL nicht aufgelöst" in data.get("error", "")


@patch('src.roomcards.web_api.load_app_settings')
@patch('src.roomcards.web_api.RoomlistClient')
@patch('src.roomcards.web_api.JpegStreamer')
def test_preview_stream_negative_case_slow_stream(mock_streamer_class, mock_client_class, mock_settings):
    """Negativfall: Preview-Stream ist langsam oder liefert keine Frames."""
    mock_settings.return_value = {"roomcard_favorites": ["room1"]}
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client
    mock_client.fetch_rooms.return_value = [
        {
            "username": "room1",
            "playback_source": "https://example.com/stream",
            "room_url": "https://example.com/room1"
        }
    ]

    # Mock JpegStreamer: startet aber liefert keine Frames
    mock_streamer = MagicMock()
    mock_streamer.start.return_value = None
    mock_streamer_class.return_value = mock_streamer

    client = app.test_client()
    # Die Response sollte ein MJPEG-Stream sein, der nach timeout-Zyklen schließt
    response = client.get('/preview/room1')

    # Endpoint sollte 200 OK zurückgeben und den Stream starten
    # (der Stream wird nach max_timeout_cycles beendet)
    assert response.status_code == 200
    assert b"multipart/x-mixed-replace" in response.content_type.encode() or \
           "multipart/x-mixed-replace" in response.headers.get('Content-Type', '')


@patch('src.roomcards.web_api.load_app_settings')
@patch('src.roomcards.web_api.RoomlistClient')
def test_preview_stream_guard_blocks_parallel(mock_client_class, mock_settings):
    """Guard-Logik: Nur ein Preview-Stream gleichzeitig, zweiter wird blockiert."""
    # Dies ist ein Integrationtest: Der erste Client verbindet sich,
    # dann sollte ein zweiter für die gleiche Room blockiert sein.

    # Reset guard state first
    PreviewStreamerGuard.stop_active()

    mock_settings.return_value = {"roomcard_favorites": ["room1"]}
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client
    mock_client.fetch_rooms.return_value = [
        {
            "username": "room1",
            "playback_source": "https://example.com/stream",
        }
    ]

    with patch('src.roomcards.web_api.JpegStreamer') as mock_streamer_class:
        mock_streamer = MagicMock()
        mock_streamer.start.return_value = None
        mock_streamer_class.return_value = mock_streamer

        client = app.test_client()

        # Erster Request sollte funktionieren
        response1 = client.get('/preview/room1')
        assert response1.status_code == 200

        # Zweiter Streamer für anderen Room startet
        mock_streamer2 = MagicMock()
        mock_streamer2.start.return_value = None
        PreviewStreamerGuard.set_active(mock_streamer2, "room2")

        # Der erste Streamer wurde automatisch gestoppt
        mock_streamer.stop.assert_called()

        # Altes Request-Ende ruft release(streamer1) auf -> darf streamer2 NICHT beenden
        PreviewStreamerGuard.release(mock_streamer)
        mock_streamer2.stop.assert_not_called()

        # Erst release von streamer2 beendet streamer2
        PreviewStreamerGuard.release(mock_streamer2)
        mock_streamer2.stop.assert_called()


@patch('src.roomcards.web_api.load_app_settings')
@patch('src.roomcards.web_api.RoomlistClient')
@patch('src.roomcards.web_api.Mp4CopyStreamer')
def test_preview_video_stream_endpoint(mock_copy_class, mock_client_class, mock_settings):
    """fMP4-Video-Preview liefert video/mp4 Content-Type."""
    PreviewStreamerGuard.stop_active()
    mock_settings.return_value = {}
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client
    mock_client.fetch_rooms.return_value = [
        {"username": "room1", "playback_source": "https://example.com/stream.m3u8"}
    ]

    mock_copy = MagicMock()
    mock_copy.start.return_value = None
    mock_copy_class.return_value = mock_copy

    client = app.test_client()
    response = client.get('/preview-video/room1')
    assert response.status_code == 200
    assert "video/mp4" in response.headers.get("Content-Type", "")
    PreviewStreamerGuard.stop_active()


def test_preview_tab_serves_native_video_preview_page():
    response = app.test_client().get("/preview-tab/room1")

    assert response.status_code == 200
    assert response.mimetype == "text/html"
    page = response.get_data(as_text=True)
    assert '<video src="/preview-video/room1?quality=max"' in page
    assert 'aria-label="Live-Vorschau für room1"' in page
    assert "/preview/room1?quality=max" not in page


def test_preview_target_uses_cached_room_before_external_fetch(monkeypatch):
    """Room-Vorschau nutzt die bereits geladene Roomlist statt erneut die API abzufragen."""
    from src.roomcards import web_api
    from src.roomcards import preview_stream

    room = {
        "username": "room1",
        "playback_source": "https://example.com/master.m3u8",
    }
    monkeypatch.setattr(web_api, "_roomlist_cache", {("feed",): [room]})
    monkeypatch.setattr(
        web_api,
        "RoomlistClient",
        Mock(side_effect=AssertionError("Roomlist API darf nicht erneut abgefragt werden")),
    )
    monkeypatch.setattr(
        preview_stream,
        "_default_fetch_hls",
        lambda _url, timeout=8: (
            "#EXTM3U\n"
            "#EXT-X-STREAM-INF:BANDWIDTH=500000,RESOLUTION=640x480\nlow.m3u8\n"
            "#EXT-X-STREAM-INF:BANDWIDTH=1000000,RESOLUTION=1280x720\nhigh.m3u8\n"
        ),
    )

    resolved = web_api._resolve_preview_target("room1", target_height=480)

    assert resolved == "https://example.com/low.m3u8"


def test_preview_variant_fetch_uses_short_timeout():
    """Die Preview-Qualitätsauflösung begrenzt den blockierenden Playlist-Fetch."""
    from src.roomcards.preview_stream import pick_preview_variant

    with patch(
        "src.roomcards.preview_stream._default_fetch_hls",
        return_value=(
            "#EXTM3U\n"
            "#EXT-X-STREAM-INF:BANDWIDTH=500000,RESOLUTION=640x480\nlow.m3u8\n"
        ),
    ) as fetch:
        resolved = pick_preview_variant(
            "https://example.com/master.m3u8",
            target_height=480,
            timeout=1.5,
        )

    assert resolved == "https://example.com/low.m3u8"
    fetch.assert_called_once_with("https://example.com/master.m3u8", timeout=1.5)


@patch('src.roomcards.web_api.load_app_settings')
@patch('src.roomcards.web_api.RoomlistClient')
@patch('src.roomcards.web_api.JpegStreamer')
def test_preview_stream_custom_fps(mock_streamer_class, mock_client_class, mock_settings):
    """Prüft, dass der fps Query-Parameter an JpegStreamer übergeben wird."""
    PreviewStreamerGuard.stop_active()
    mock_settings.return_value = {"roomcard_preview_fps": 3.0}
    mock_client = MagicMock()
    mock_client_class.return_value = mock_client
    mock_client.fetch_rooms.return_value = [
        {"username": "room1", "playback_source": "https://example.com/stream.m3u8"}
    ]

    mock_streamer = MagicMock()
    mock_streamer.start.return_value = None
    mock_streamer_class.return_value = mock_streamer

    client = app.test_client()
    response = client.get('/preview/room1?fps=5')
    assert response.status_code == 200

    mock_streamer_class.assert_called_once()
    _, kwargs = mock_streamer_class.call_args
    assert kwargs.get("fps") == 5.0
    PreviewStreamerGuard.stop_active()


def test_write_inbox_request_creates_file(tmp_path, monkeypatch):
    """write_inbox_request() schreibt atomically eine Inbox-Datei."""
    from src.roomcards import web_api

    # web_api.py bindet ROOMCARDS_INBOX_FILE per direktem Import, daher muss
    # hier web_api gepatcht werden statt des settings-Moduls
    inbox_file = tmp_path / "test_inbox.json"
    monkeypatch.setattr(web_api, "ROOMCARDS_INBOX_FILE", inbox_file)

    payload = {"action": "open", "room": {"username": "test"}}
    write_inbox_request(payload)

    assert inbox_file.exists()
    with open(inbox_file) as f:
        data = json.load(f)
    assert data["action"] == "open"
    assert data["room"]["username"] == "test"
    assert "timestamp" in data


def test_open_room_endpoint_falls_back_to_inbox_when_no_callback(tmp_path, monkeypatch):
    """POST /api/open-room ohne registrierte Callbacks (Standalone-Prozess, z.B.
    'In eigenem Fenster oeffnen' mit --roomcards-web) schreibt die Anfrage in
    die Inbox-Datei, statt sie zu verwerfen."""
    from src.roomcards import web_api

    inbox_file = tmp_path / "test_inbox.json"
    monkeypatch.setattr(web_api, "ROOMCARDS_INBOX_FILE", inbox_file)
    monkeypatch.setattr(web_api, "_on_open_room", None)
    monkeypatch.setattr(web_api, "_on_download_room", None)

    client = web_api.app.test_client()
    room = {"username": "demo", "playback_source": "https://example.com/live.m3u8"}
    resp = client.post("/api/open-room", json={"room": room, "action": "open"})

    assert resp.status_code == 200
    assert inbox_file.exists()
    data = json.loads(inbox_file.read_text(encoding="utf-8"))
    assert data["action"] == "open"
    assert data["source"] == "https://example.com/live.m3u8"
    assert data["room"]["username"] == "demo"


def test_load_pending_roomcards_web_request_reads_and_clears_inbox(tmp_path, monkeypatch):
    """load_pending_roomcards_web_request() liest die Inbox-Datei genau einmal
    und loescht sie danach (Konsumenten-Seite des Standalone-Handoffs)."""
    from src.runtime import settings

    inbox_file = tmp_path / "test_inbox.json"
    monkeypatch.setattr(settings, "ROOMCARDS_INBOX_FILE", inbox_file)

    assert settings.load_pending_roomcards_web_request() is None

    inbox_file.write_text(
        json.dumps({"action": "download", "source": "https://example.com/x.m3u8", "room": {"username": "demo"}}),
        encoding="utf-8",
    )
    payload = settings.load_pending_roomcards_web_request()
    assert payload["action"] == "download"
    assert payload["source"] == "https://example.com/x.m3u8"
    assert not inbox_file.exists()
    assert settings.load_pending_roomcards_web_request() is None
