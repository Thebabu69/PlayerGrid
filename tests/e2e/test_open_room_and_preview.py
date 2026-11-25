import pytest

pytest.importorskip('playwright', reason="Playwright not installed; skipping E2E tests")

import os
import socket
import threading
import time
from playwright.sync_api import sync_playwright

from src.roomcards import web_api
from src.roomcards import web_server


def find_free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port


def wait_for_server(port, timeout=5.0):
    import urllib.error
    import urllib.request
    url = f'http://127.0.0.1:{port}/'
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=0.5) as resp:
                if 200 <= resp.status < 500:
                    return True
        except urllib.error.URLError:
            time.sleep(0.1)
    return False


ONE_PX_PNG = (
    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAA"
    "C0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


class _StubRoomlistClient:
    """Mock-freier Stub-Client fuer den echten Roomcards-Web-Server."""

    rooms_data = [
        {
            "username": "PreviewUser",
            "img": ONE_PX_PNG,
            "subject": "Preview subject",
            "location": "",
            "country": "",
            "num_users": 15,
            "tags": ["featured", "live"],
            "current_show": "public",
            "label": "live",
            "playback_source": "https://example.com/previewuser.m3u8",
            "room_url": "https://chaturbate.com/previewuser/",
        }
    ]

    def __init__(self, feed_url=None):
        self.feed_url = feed_url

    def fetch_rooms(self, keywords="", tags=None, limit=90, tag_match_mode=None, **kwargs):
        rooms = list(self.rooms_data)
        if keywords:
            kw = keywords.strip().lower()
            rooms = [r for r in rooms if kw in str(r.get("subject", "")).lower() or kw in r.get("username", "").lower()]
        return rooms


def test_open_room_and_preview_flow():
    opened_rooms = []
    downloaded_rooms = []

    original_client = web_api.RoomlistClient
    original_probe = getattr(web_api, "_probe_max_room_height", None)
    web_api.RoomlistClient = _StubRoomlistClient
    web_api._probe_max_room_height = lambda room_url: None  # No external HLS probing
    web_api._roomlist_cache.clear()

    # Reset web settings so no preset tags filter out PreviewUser
    original_load = web_api.load_app_settings
    original_save = web_api.save_app_settings
    test_settings = {"roomcard_favorites": [], "roomcard_web_tags": []}
    web_api.load_app_settings = lambda: dict(test_settings)
    web_api.save_app_settings = lambda val: (test_settings.clear(), test_settings.update(val), dict(test_settings))[2]

    # Ensure web server starts on a fresh port and register callbacks via start_web_server_embedded
    web_server._embedded_server_started = False
    port = find_free_port()

    thread = web_server.start_web_server_embedded(
        port=port,
        host="127.0.0.1",
        on_open_room=lambda source, room: opened_rooms.append((source, room)),
        on_download_room=lambda source, room: downloaded_rooms.append((source, room)),
    )
    if not wait_for_server(port, timeout=5.0):
        pytest.skip(f"Embedded web server didn't start on port {port}")

    try:
        with sync_playwright() as p:
            executable_path = os.environ.get("PLAYWRIGHT_EXECUTABLE_PATH") or None
            try:
                browser = p.chromium.launch(headless=True, executable_path=executable_path)
            except Exception as e:
                pytest.skip(f"Playwright browser executable not available: {e}")

            page = browser.new_page(viewport={"width": 1400, "height": 900})
            page.goto(f"http://127.0.0.1:{port}/", wait_until="networkidle", timeout=15000)
            page.wait_for_selector("#app", timeout=10000)

            # Wait for room card to appear
            card = page.wait_for_selector(".roomcard", timeout=10000)
            assert card is not None, "Roomcard wurde nicht gerendert"

            content = page.content()
            assert "PreviewUser" in content

            # Verify that roomcard contains action buttons
            play_btn = card.query_selector(".btn-play")
            assert play_btn is not None, "Play-Button (.btn-play) fehlt in Roomcard"

            # Click Play-Button and wait for API response
            with page.expect_request(lambda r: "/api/open-room" in r.url, timeout=5000):
                play_btn.click()

            page.wait_for_timeout(300)
            assert len(opened_rooms) == 1
            assert opened_rooms[0][1].get("username") == "PreviewUser"

            # Verify Hover triggers preview video source update
            thumb = card.query_selector(".roomcard-thumbnail")
            assert thumb is not None
            thumb.dispatch_event("mouseenter")
            page.wait_for_timeout(600)

            preview_el = card.query_selector(".roomcard-preview")
            assert preview_el is not None
            preview_src = preview_el.get_attribute("src") or ""
            assert "previewuser" in preview_src.lower() or "preview" in preview_src.lower()

            browser.close()
    finally:
        web_api.RoomlistClient = original_client
        if original_probe is not None:
            web_api._probe_max_room_height = original_probe
        web_api.load_app_settings = original_load
        web_api.save_app_settings = original_save
        web_api._roomlist_cache.clear()
