#!/usr/bin/env python3
"""Browser-gesteuerte Regressionstests fuer die Roomcards-Web-UI
(src/roomcards/web_api.py + src/roomcards/web/).

Anders als tests/verify_player_grid.py, das Flet komplett wegmockt und nur
Python-Logik isoliert prueft: dieses Skript rendert das ECHTE HTML/JS in
einem echten (headless) Browser via Playwright und klickt echte Buttons.
Genau diese Ebene hat gefehlt - mehrere Bugs am 2026-08-19 (Roomcards-Web-UI
haengt komplett, Tags/Suche filtern nicht, Bilder fehlen, Tab-Wechsel zeigt
keine neuen Daten) wurden ausschliesslich hierueber gefunden, keiner davon
von den 240 Tests in verify_player_grid.py, weil dort Flet/Flask/das DOM nie
wirklich existieren.

Chaturbate-Netzwerkzugriff wird bewusst NICHT benoetigt: RoomlistClient und
der Heartbeat werden mit Fake-Daten monkeygepatcht (Vorlage fuer die
Rooms-Form: siehe web_api.py::get_rooms() / roomlist_client.py). Das prueft
die eigene App-Logik (Rendering, Filterung, Fehlerbehandlung), nicht ob
Chaturbate gerade online ist.

Run with:  python tests/verify_web_ui.py
Voraussetzung einmalig:  python -m playwright install chromium
"""

from __future__ import annotations

import datetime
import base64
import socket
import sys
import threading
import time
import traceback
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print(
        "[FEHLER] playwright ist nicht installiert. "
        "pip install -r requirements.txt && python -m playwright install chromium",
        file=sys.stderr,
    )
    sys.exit(1)


def _log(tag: str, msg: str) -> str:
    ts = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
    line = f"[{ts}] [{tag}] {msg}"
    print(line)
    return line


_failures: list[str] = []


def _case(label: str, fn):
    try:
        fn()
        _log("PASS", label)
    except AssertionError as e:
        _failures.append(f"{label}: {e}")
        _log("FAIL", f"{label}: {e}")
    except Exception:
        tb = traceback.format_exc()
        _failures.append(f"{label}: {tb}")
        _log("ERROR", f"{label}:\n{tb}")


_log("START", "verify_web_ui: browser-gesteuerte Roomcards-Web-UI-Checks")

# ── Server-Setup: echte Flask-App, gefaketes RoomlistClient/Heartbeat ──────────
# (kein Chaturbate-Netzwerkzugriff noetig)

import src.roomcards.web_api as web_api  # noqa: E402
import src.roomcards.web_server as web_server  # noqa: E402

ONE_PX_PNG = (
    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAA"
    "C0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def _make_room(username: str, tags: list[str] | None = None, num_users: int = 10) -> dict:
    return {
        "username": username,
        "img": ONE_PX_PNG,
        "num_users": num_users,
        "tags": tags or [],
        "current_show": "public",
        "subject": f"{username}'s room",
        "playback_source": f"https://example.com/{username}.m3u8",
        "room_url": f"https://chaturbate.com/{username}/",
    }


class _FakeRoomlistClient:
    """Ersetzt RoomlistClient. rooms_provider liefert die volle, ungefilterte
    Liste - die Tag-/Match-Mode-Filterung laeuft ueber den echten Code in
    roomlist_client.filter_rooms_by_hashtags(), nicht hier nochmal neu."""

    rooms_provider = staticmethod(lambda: [])
    calls = 0
    delay_seconds = 0
    delay_by_tab = {}

    def __init__(self, feed_url=None):
        self.feed_url = feed_url

    def fetch_rooms(self, keywords="", tags=None, limit=90, tag_match_mode=None):
        _FakeRoomlistClient.calls += 1
        delay = _FakeRoomlistClient.delay_seconds
        try:
            from flask import has_request_context, request
            if has_request_context():
                delay = _FakeRoomlistClient.delay_by_tab.get(
                    request.args.get("tab", "all"),
                    delay,
                )
        except ImportError:
            pass
        if delay:
            time.sleep(delay)
        from src.roomcards.roomlist_client import filter_rooms_by_hashtags

        rooms = list(_FakeRoomlistClient.rooms_provider())
        if keywords:
            kw = keywords.strip().lower()
            rooms = [r for r in rooms if kw in str(r.get("subject", "")).lower() or kw in r.get("username", "").lower()]
        if tags:
            rooms = filter_rooms_by_hashtags(rooms, tags, tag_match_mode=tag_match_mode)
        return rooms


web_api.RoomlistClient = _FakeRoomlistClient
_web_settings = {"roomcard_favorites": []}


def _load_web_settings():
    return dict(_web_settings)


def _save_web_settings(values):
    _web_settings.clear()
    _web_settings.update(values)
    return dict(_web_settings)


web_api.load_app_settings = _load_web_settings
web_api.save_app_settings = _save_web_settings
web_api.read_main_app_heartbeat = lambda: None  # Default: nichts laeuft


def _mock_read_active_players():
    hb = web_api.read_main_app_heartbeat() if callable(web_api.read_main_app_heartbeat) else None
    if isinstance(hb, dict) and isinstance(hb.get("active_player_keys"), list):
        return list(hb.get("active_player_keys"))
    return []


web_api.read_active_players = _mock_read_active_players

_callback_calls: list[tuple[str, str, dict]] = []
web_api.set_callbacks(
    on_open_room=lambda source, room: _callback_calls.append(("open", source, room)),
    on_download_room=lambda source, room: _callback_calls.append(("download", source, room)),
)

app = web_api.app
web_server._register_index_route(app)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


PORT = _free_port()


def _run_server():
    app.run(host="127.0.0.1", port=PORT, debug=False, use_reloader=False, threaded=True)


_server_thread = threading.Thread(target=_run_server, daemon=True)
_server_thread.start()
for _ in range(50):
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.2):
            break
    except OSError:
        time.sleep(0.1)
else:
    _log("ERROR", f"Server auf Port {PORT} kam nicht hoch")
    sys.exit(1)

BASE_URL = f"http://127.0.0.1:{PORT}"

_playwright_ctx = sync_playwright().start()
# Kein hartcodierter Pfad: nutzt den von "playwright install chromium"
# installierten Browser, egal auf welcher Plattform/welchem Pfad das liegt.
# PLAYWRIGHT_EXECUTABLE_PATH als Escape-Hatch fuer Umgebungen mit
# abweichendem/vorinstalliertem Browser (z.B. CI-Container), ohne dass dieser
# Pfad hier fest verdrahtet werden muesste.
import os  # noqa: E402

_executable_path = os.environ.get("PLAYWRIGHT_EXECUTABLE_PATH") or None
_browser = _playwright_ctx.chromium.launch(executable_path=_executable_path)


def _new_page():
    page = _browser.new_page(viewport={"width": 1400, "height": 900})
    errors = []

    def _on_console(msg):
        if msg.type != "error":
            return
        # favicon.ico wird von dieser Flask-App nirgends registriert - der
        # Browser fragt es trotzdem automatisch an. Chromes "Failed to load
        # resource"-Konsolenmeldung enthaelt die URL nicht (msg.text traegt
        # nur den generischen Text), daher hier breiter gefasst: in diesem
        # komplett kontrollierten Test-Setup (Fake-Backend, keine externen
        # Requests) ist Favicon der einzig erwartete 404 - jeder andere 404
        # wuerde ohnehin eine der eigentlichen Assertions unten zum Scheitern
        # bringen (fehlendes Element/Skript), nicht nur hier auffallen.
        if "404" in msg.text:
            return
        errors.append(f"[{msg.type}] {msg.text}")

    page.on("console", _on_console)
    page.on("pageerror", lambda exc: errors.append(f"[pageerror] {exc}"))
    return page, errors


def _reset_state():
    """Zwischen Testfaellen: Callbacks, Rooms-Provider und Heartbeat zuruecksetzen."""
    _callback_calls.clear()
    _FakeRoomlistClient.rooms_provider = staticmethod(lambda: [])
    _FakeRoomlistClient.calls = 0
    _FakeRoomlistClient.delay_seconds = 0
    _FakeRoomlistClient.delay_by_tab = {}
    web_api._roomlist_cache.clear()
    _web_settings.clear()
    _web_settings.update({"roomcard_favorites": []})
    web_api.read_main_app_heartbeat = lambda: None
    web_api._probe_max_room_height = lambda room_url: None


def _click_requires_request(page, selector: str, url_fragment: str, label: str):
    """Beweist, dass ein sichtbarer Button einen echten Request auslöst."""
    with page.expect_request(
        lambda request: url_fragment in request.url,
        timeout=3000,
    ):
        page.locator(selector).first.click()
    page.wait_for_timeout(100)


# ── Testfaelle ──────────────────────────────────────────────────────────────


def _test_page_loads_without_errors():
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(
        lambda: [_make_room("alice"), _make_room("bob")]
    )
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(800)
        assert page.locator(".roomcard").count() == 2, (
            f"erwartet 2 Karten, gerendert: {page.locator('.roomcard').count()}"
        )
        assert not errors, f"Konsolen-/Seitenfehler beim Laden: {errors!r}"
    finally:
        page.close()


_case("web-ui: Seite laedt ohne Konsolen-/Page-Errors, Karten rendern", _test_page_loads_without_errors)


def _test_compact_toolbar_matches_mockup_without_hiding_filters():
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(lambda: [_make_room("alice")])
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        assert page.locator("#apply-filters").is_visible()
        assert page.locator("#sort-select").is_visible()
        assert page.locator("#sort-dir-btn").is_visible()
        assert page.locator("#tabs").evaluate(
            "(tabs) => tabs.contains(document.querySelector('.sort-field-group'))"
        )
        assert page.locator("#sort-select").evaluate(
            "(select) => select.closest('label').innerText.trim() === ''"
        )
        assert "Sortierung" not in page.locator(".sort-field-group").inner_text()
        tabs_box = page.locator("#tabs").bounding_box()
        sort_box = page.locator(".sort-field-group").bounding_box()
        assert tabs_box and sort_box
        assert sort_box["x"] + sort_box["width"] <= tabs_box["x"] + tabs_box["width"] + 1
        assert sort_box["x"] > page.locator(".tab-btn").last.bounding_box()["x"]
        assert page.locator(".search-row").evaluate(
            "(row) => row.scrollWidth <= row.clientWidth"
        )
        refresh_images = page.locator("#refresh-images-btn")
        assert refresh_images.is_visible()
        assert refresh_images.evaluate("button => button.closest('details') === null")
        assert page.locator(".advanced-filters summary").is_visible()
        assert page.locator("#tag-mode").is_hidden()
        assert page.locator("#region-select").is_visible()
        assert page.locator('label[for="region-select"]').inner_text().startswith(
            "Region / Ethnie"
        )
        assert refresh_images.evaluate(
            "(button) => getComputedStyle(button).color"
        ) == "rgb(248, 250, 252)"

        page.locator(".advanced-filters summary").click()
        assert page.locator("#tag-mode").is_visible()
        assert page.locator("#tag-mode option[value='exclude']").count() == 1
        assert "Diese Tags ausschließen" in page.locator("#tag-mode").inner_text()
        assert page.locator('label[for="tag-mode"]').inner_text().startswith(
            "Tag-Modus"
        )
        assert page.locator("#refresh-interval").is_visible()
        assert page.locator("#fetch-limit").is_visible()
        assert page.locator(".roomcard-actions").is_visible()
        card_width = page.locator(".roomcard").first.evaluate(
            "(card) => card.getBoundingClientRect().width"
        )
        assert card_width >= 286, (
            f"Roomcard-Mindestbreite muss 286px betragen, war: {card_width}"
        )
        assert page.locator("body").evaluate(
            "(body) => getComputedStyle(body).backgroundColor"
        ) == "rgb(11, 17, 32)"

        page.locator(".advanced-filters summary").click()
        page.set_viewport_size({"width": 800, "height": 900})
        toolbar_layout = page.locator(".search-row").evaluate(
            """row => {
                const controls = [...row.children]
                    .filter(child => child.id !== 'status')
                    .filter(child => {
                        const rect = child.getBoundingClientRect();
                        return rect.width > 0 && rect.height > 0;
                    })
                    .map(child => {
                        const rect = child.getBoundingClientRect();
                        return { top: Math.round(rect.top), width: Math.round(rect.width) };
                    });
                return {
                    rowCount: new Set(controls.map(control => control.top)).size,
                    minControlWidth: Math.min(...controls.map(control => control.width)),
                    documentFits: document.documentElement.scrollWidth <= window.innerWidth
                };
            }"""
        )
        assert toolbar_layout["rowCount"] >= 2, (
            f"Toolbar brach nicht um: {toolbar_layout!r}"
        )
        assert toolbar_layout["minControlWidth"] >= 100, (
            f"Toolbar-Controls wurden zu stark gestaucht: {toolbar_layout!r}"
        )
        assert toolbar_layout["documentFits"], (
            f"Toolbar erzeugt horizontalen Seitenüberlauf: {toolbar_layout!r}"
        )
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: vergrößertes Roomcard-Layout und weiterhin erreichbare Zusatzfilter",
    _test_compact_toolbar_matches_mockup_without_hiding_filters,
)


def _test_responsive_roomcard_keeps_record_button_visible():
    """Prüft die konkrete responsive Kachel-Endansicht bei schmalem Viewport."""
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(lambda: [_make_room("alice")])
    page, errors = _new_page()
    try:
        page.set_viewport_size({"width": 800, "height": 900})
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(500)

        card = page.locator(".roomcard").first
        card_box = card.bounding_box()
        assert card_box and card_box["width"] >= 286, (
            f"Roomcard-Mindestbreite muss 286px betragen, war: {card_box!r}"
        )

        record_button = card.locator(".btn-action-rec")
        assert record_button.is_visible()
        assert "Aufnahme" in record_button.inner_text()
        button_box = record_button.bounding_box()
        assert button_box and button_box["x"] >= 0 and (
            button_box["x"] + button_box["width"] <= 800
        ), f"Aufnahmebutton muss im 800px-Viewport sichtbar bleiben: {button_box!r}"

        page.locator(".advanced-filters summary").click()
        filter_box = page.locator(".advanced-filters .extra-filter-group").bounding_box()
        assert filter_box and filter_box["x"] >= 0 and (
            filter_box["x"] + filter_box["width"] <= 800
        ), f"Weitere Filter muessen im Viewport bleiben: {filter_box!r}"
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: Responsive Roomcard ab 286px mit sichtbarem Aufnahmebutton",
    _test_responsive_roomcard_keeps_record_button_visible,
)


def _test_thumbnail_uses_real_img_field_not_placeholder():
    """Regressionstest fuer den 'Bild nicht verfuegbar'-Bug: das Thumbnail
    muss room['img'] nutzen (das echte API-Feld), nicht room['image']/
    room['thumbnail'] (existieren im echten Response nicht -> immer
    Platzhalter)."""
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(lambda: [_make_room("alice")])
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(800)
        src = page.locator(".roomcard-thumbnail").first.get_attribute("src")
        assert src and "placeholder.svg" not in src, (
            f"Thumbnail zeigt Platzhalter statt room['img']: {src!r}"
        )
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: Thumbnail nutzt room['img'], faellt nicht auf placeholder.svg zurueck",
    _test_thumbnail_uses_real_img_field_not_placeholder,
)


def _test_thumbnail_refresh_preserves_cdn_host_and_resolves_relative_images():
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(
        lambda: [
            {**_make_room("alice"), "img": "/riv/alice.jpg?old=1"},
            {
                **_make_room("bob"),
                "img": "https://cdn.example.test/rooms/bob.jpg?old=1",
            },
        ]
    )
    page, errors = _new_page()
    try:
        page.route(
            "https://roomimg.stream.highwebmedia.com/**",
            lambda route: route.fulfill(
                status=200,
                content_type="image/png",
                body=base64.b64decode(ONE_PX_PNG.split(",", 1)[1]),
            ),
        )
        page.route(
            "https://cdn.example.test/**",
            lambda route: route.fulfill(
                status=200,
                content_type="image/png",
                body=base64.b64decode(ONE_PX_PNG.split(",", 1)[1]),
            ),
        )
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        alice = page.locator(".roomcard").filter(has_text="alice")
        bob = page.locator(".roomcard").filter(has_text="bob")
        alice_src = alice.locator(".roomcard-thumbnail").get_attribute("src")
        bob_src = bob.locator(".roomcard-thumbnail").get_attribute("src")
        assert alice_src.startswith(
            "https://roomimg.stream.highwebmedia.com/riv/alice.jpg"
        ), f"Relativer CDN-Pfad wurde nicht aufgelöst: {alice_src!r}"
        assert bob_src.startswith(
            "https://cdn.example.test/rooms/bob.jpg"
        ), f"Absolute CDN-URL wurde verändert: {bob_src!r}"

        page.locator("#refresh-images-btn").click()
        refreshed_alice = alice.locator(".roomcard-thumbnail").get_attribute("src")
        refreshed_bob = bob.locator(".roomcard-thumbnail").get_attribute("src")
        assert refreshed_alice.startswith(
            "https://roomimg.stream.highwebmedia.com/riv/alice.jpg?"
        ), f"Refresh verlor Host oder Bildpfad: {refreshed_alice!r}"
        assert refreshed_bob.startswith(
            "https://cdn.example.test/rooms/bob.jpg?"
        ), f"Refresh verlor externen Host oder Pfad: {refreshed_bob!r}"
        assert "t=" in refreshed_alice and "t=" in refreshed_bob
        assert "localhost:8001" not in refreshed_alice + refreshed_bob
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: Bild-Refresh erhält CDN-Hosts und löst relative /riv/-Pfade auf",
    _test_thumbnail_refresh_preserves_cdn_host_and_resolves_relative_images,
)


def _test_auto_refresh_reloads_rooms_and_cache_busts_thumbnail():
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(
        lambda: [{**_make_room("alice"), "img": "/riv/alice-auto.jpg"}]
    )
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.locator(".advanced-filters summary").click()
        calls_before = _FakeRoomlistClient.calls
        page.select_option("#refresh-interval", "5")
        page.wait_for_timeout(700)
        src_before = page.locator(".roomcard-thumbnail").first.get_attribute("src")
        assert src_before and "t=" not in src_before

        page.wait_for_timeout(5500)
        src_after = page.locator(".roomcard-thumbnail").first.get_attribute("src")
        assert _FakeRoomlistClient.calls > calls_before, (
            "Automatische Aktualisierung hat keine Raumdaten neu geladen"
        )
        assert src_after and "t=" in src_after, (
            f"Automatische Aktualisierung hat das Thumbnail nicht cache-busted: {src_after!r}"
        )
        assert src_after != src_before
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        try:
            page.select_option("#refresh-interval", "0")
        except Exception:
            pass
        page.close()


_case(
    "web-ui: Auto-Refresh lädt Räume neu und setzt Thumbnail-Zeitstempel",
    _test_auto_refresh_reloads_rooms_and_cache_busts_thumbnail,
)


def _test_active_player_marker_is_visible_on_matching_roomcard():
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(
        lambda: [_make_room("alice"), _make_room("bob")]
    )
    web_api.read_main_app_heartbeat = lambda: {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "active_player_keys": ["alice"],
    }
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(800)
        page.click('[data-tab="activity"]')
        page.wait_for_timeout(500)
        alice = page.locator(".roomcard").filter(has_text="alice")
        assert alice.get_attribute("data-active-player") == "true"
        assert alice.locator(".roomcard-active-player-badge").inner_text() == "IM PLAYER"

        page.click('[data-tab="all"]')
        page.wait_for_timeout(500)
        bob = page.locator(".roomcard").filter(has_text="bob")
        assert bob.get_attribute("data-active-player") is None
        assert bob.locator(".roomcard-active-player-badge").count() == 0
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: aktiver Player-Room wird auf der passenden Karte sichtbar markiert",
    _test_active_player_marker_is_visible_on_matching_roomcard,
)


def _test_activity_tab_updates_on_player_start_and_end():
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(
        lambda: [_make_room("alice"), _make_room("bob")]
    )
    active_state = {"keys": []}
    web_api.read_main_app_heartbeat = lambda: {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "active_player_keys": list(active_state["keys"]),
    }
    page, errors = _new_page()
    activity_requests = []
    page.on(
        "request",
        lambda request: activity_requests.append(request.url)
        if "/api/rooms?" in request.url and "tab=activity" in request.url
        else None,
    )
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.click('[data-tab="activity"]')
        page.wait_for_function(
            "() => document.querySelector('.empty-state') !== null",
            timeout=3000,
        )
        page.wait_for_timeout(1800)
        assert len(activity_requests) == 1, (
            "Der Aktivitäts-Tab wurde ohne Statusänderung unnötig neu geladen: "
            f"{activity_requests!r}"
        )

        active_state["keys"] = ["alice"]
        alice_card = page.locator(".roomcard").filter(has_text="alice")
        alice_card.wait_for(timeout=3000)
        assert len(activity_requests) == 2, (
            f"Player-Start löste nicht genau einen Aktivitäts-Reload aus: {activity_requests!r}"
        )
        assert alice_card.get_attribute("data-active-player") == "true"

        active_state["keys"] = []
        alice_card.wait_for(
            state="detached",
            timeout=3000,
        )
        page.wait_for_function(
            "() => document.querySelector('.empty-state') !== null",
            timeout=3000,
        )
        assert len(activity_requests) == 3, (
            f"Player-Ende löste nicht genau einen Aktivitäts-Reload aus: {activity_requests!r}"
        )
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: Im-Grid-Tab aktualisiert Start und Ende zeitnah ohne Leer-Reload",
    _test_activity_tab_updates_on_player_start_and_end,
)


def _test_activity_tab_reconciles_state_changed_during_initial_load():
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(
        lambda: [_make_room("alice"), _make_room("bob")]
    )
    active_state = {"keys": []}
    web_api.read_main_app_heartbeat = lambda: {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "active_player_keys": list(active_state["keys"]),
    }

    activity_snapshot_started = threading.Event()
    allow_activity_snapshot = threading.Event()
    rooms_response_ready = threading.Event()
    release_rooms_response = threading.Event()
    initial_activity_rooms = []
    original_activity_view = web_api.app.view_functions["get_activity_state"]
    original_rooms_view = web_api.app.view_functions["get_rooms"]

    def delayed_activity_snapshot():
        if not activity_snapshot_started.is_set():
            activity_snapshot_started.set()
            if not allow_activity_snapshot.wait(timeout=5):
                raise TimeoutError("Aktivitäts-Snapshot im Test nicht freigegeben")
        return original_activity_view()

    def delayed_activity_rooms():
        response = original_rooms_view()
        if (
            web_api.request.args.get("tab") == "activity"
            and not rooms_response_ready.is_set()
        ):
            initial_activity_rooms.append(response.get_json())
            rooms_response_ready.set()
            if not release_rooms_response.wait(timeout=5):
                raise TimeoutError("Room-Antwort im Test nicht freigegeben")
        return response

    web_api.app.view_functions["get_activity_state"] = delayed_activity_snapshot
    web_api.app.view_functions["get_rooms"] = delayed_activity_rooms

    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.click('[data-tab="activity"]')
        assert rooms_response_ready.wait(timeout=3), (
            "Die initiale Room-Antwort wurde nicht bis zum UI-Rendern verzögert"
        )

        active_state["keys"] = ["alice"]
        release_rooms_response.set()
        assert activity_snapshot_started.wait(timeout=3), (
            "Der Aktivitäts-Snapshot wurde nach dem initialen Rendern nicht gestartet"
        )
        with page.expect_response(
            lambda response: "/api/activity-state" in response.url,
            timeout=3000,
        ) as activity_response_info:
            allow_activity_snapshot.set()
        activity_response = activity_response_info.value
        assert activity_response.json()["active_player_keys"] == ["alice"]
        assert initial_activity_rooms[0]["rooms"] == [], (
            "Die initiale Room-Antwort muss den vor dem Start gelesenen leeren Zustand enthalten"
        )
        alice_card = page.locator(".roomcard").filter(has_text="alice")
        alice_card.wait_for(timeout=3000)
        assert alice_card.get_attribute("data-active-player") == "true"
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        allow_activity_snapshot.set()
        release_rooms_response.set()
        web_api.app.view_functions["get_activity_state"] = original_activity_view
        web_api.app.view_functions["get_rooms"] = original_rooms_view
        page.close()


_case(
    "web-ui: Aktivitätsänderung während des initialen Tab-Ladens geht nicht verloren",
    _test_activity_tab_reconciles_state_changed_during_initial_load,
)


def _test_empty_tab_shows_real_empty_state_not_stale_cards():
    """Regressionstest fuer den Stale-Ergebnisse-Bug: ein Tab-Wechsel mit 0
    echten Treffern muss den echten Leerzustand zeigen, nicht stillschweigend
    die vorherigen Karten stehen lassen (sah wie ein kaputter Tab-Button aus)."""
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(
        lambda: [_make_room("alice"), _make_room("bob")]
    )
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(800)
        assert page.locator(".roomcard").count() == 2

        # "Derzeit abgespielt" ohne Heartbeat -> 0 Treffer (kein Room aktiv)
        page.click("button.tab-btn[data-tab='activity']")
        page.wait_for_timeout(800)
        assert page.locator(".roomcard").count() == 0, (
            "alte Karten haetten nach Tab-Wechsel zu 0 Treffern verschwinden muessen"
        )
        assert page.locator(".empty-state").count() > 0, "echter Leerzustand fehlt"
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: Tab-Wechsel zu 0 Treffern zeigt echten Leerzustand statt alter Karten",
    _test_empty_tab_shows_real_empty_state_not_stale_cards,
)


def _test_all_tabs_update_without_repeating_slow_external_fetch():
    """Akzeptanztest für den realen Nutzerfehler: alle vier Tabs werden
    nacheinander geklickt, während der externe Roomlist-Abruf langsam ist.
    Nach dem initialen Abruf darf kein Tab erneut auf den API-Timeout warten."""
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(
        lambda: [_make_room("alice"), _make_room("bob")]
    )
    _FakeRoomlistClient.delay_seconds = 1.2
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(200)
        assert page.locator(".roomcard").count() == 2
        assert _FakeRoomlistClient.calls == 1

        for tab in ("activity", "favorites_live", "favorites_offline"):
            started = time.monotonic()
            page.click(f"button.tab-btn[data-tab='{tab}']")
            page.wait_for_timeout(250)
            elapsed = time.monotonic() - started
            assert elapsed < 1.0, f"Tab {tab} wartet erneut auf den externen Abruf"
            assert page.locator(".empty-state").count() == 1

        assert _FakeRoomlistClient.calls == 1, (
            "Zusatz-Tabs dürfen den langsamen Roomlist-Abruf nicht wiederholen"
        )
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: alle Zusatz-Tabs reagieren trotz langsamer API ohne neuen Abruf",
    _test_all_tabs_update_without_repeating_slow_external_fetch,
)


def _test_last_tab_wins_when_room_responses_arrive_out_of_order():
    """Absichtlich vertauschte Tab-Antworten dürfen keinen alten Tab anzeigen."""
    _reset_state()
    rooms_by_tab = {
        "all": [_make_room("all-room")],
        "activity": [_make_room("activity-room")],
        "favorites_live": [_make_room("live-room")],
        "favorites_offline": [_make_room("offline-room")],
    }
    response_delays = {
        "activity": 0.45,
        "favorites_live": 0.05,
        "favorites_offline": 0.15,
    }
    request_tabs = []
    page, errors = _new_page()

    try:
        _FakeRoomlistClient.rooms_provider = staticmethod(
            lambda: rooms_by_tab.get("all", [])
        )
        original_get_rooms = web_api.app.view_functions["get_rooms"]

        def delayed_rooms():
            from flask import request
            tab = request.args.get("tab", "all")
            request_tabs.append(tab)
            time.sleep(response_delays.get(tab, 0))
            response = original_get_rooms()
            payload = response.get_json()
            payload["rooms"] = rooms_by_tab.get(tab, payload["rooms"])
            return web_api.jsonify(payload)

        # The real Flask endpoint remains responsible for request parsing and
        # response creation; only its already-tested room payload is varied.
        web_api.app.view_functions["get_rooms"] = delayed_rooms
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(300)
        assert page.locator(".roomcard").filter(has_text="all-room").count() == 1

        page.click("button.tab-btn[data-tab='activity']")
        page.click("button.tab-btn[data-tab='favorites_live']")
        page.click("button.tab-btn[data-tab='favorites_offline']")
        page.wait_for_timeout(900)

        assert request_tabs[-1] == "favorites_offline"
        assert page.locator(".roomcard").filter(has_text="offline-room").count() == 1
        assert page.locator(".roomcard").filter(has_text="activity-room").count() == 0
        assert page.locator(".roomcard").filter(has_text="live-room").count() == 0
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        web_api.app.view_functions["get_rooms"] = original_get_rooms
        page.close()


_case(
    "web-ui: letzte Tab-Aktion gewinnt bei vertauschten Roomlist-Antworten",
    _test_last_tab_wins_when_room_responses_arrive_out_of_order,
)


def _test_favorite_button_persists_and_updates_favorites_tab():
    """Prueft den kompletten Favoritenvertrag über echten Browserklick."""
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(
        lambda: [_make_room("alice"), _make_room("bob")]
    )
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        alice = page.locator(".roomcard").filter(has_text="alice")
        alice.locator(".btn-favorite").click()
        page.wait_for_timeout(300)
        assert _web_settings["roomcard_favorites"] == ["alice"]
        assert "active" in (alice.locator(".btn-favorite").get_attribute("class") or "")

        page.click("button.tab-btn[data-tab='favorites_live']")
        page.wait_for_timeout(300)
        assert page.locator(".roomcard").count() == 1
        assert page.locator(".roomcard").filter(has_text="alice").count() == 1
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: Favoritenbutton persistiert sichtbar und filtert Favoriten-Tab",
    _test_favorite_button_persists_and_updates_favorites_tab,
)


def _test_similar_rooms_click_shows_real_related_cards():
    """Prueft Ähnliche-Rooms über echten Kartenklick und sichtbaren DOM-Zustand."""
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(
        lambda: [
            _make_room("alice", tags=["latina", "new"]),
            _make_room("carol", tags=["latina", "public"]),
            _make_room("bob", tags=["asian"]),
        ]
    )
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.locator(".roomcard").filter(has_text="alice").locator(
            ".btn-similar"
        ).click()
        page.wait_for_timeout(300)
        assert page.locator("#similar-back-btn").is_visible()
        assert page.locator(".roomcard").filter(has_text="carol").count() == 1
        assert page.locator(".roomcard").filter(has_text="alice").count() == 0
        assert page.locator(".roomcard").count() == 2
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: Ähnliche-Rooms zeigt nach Klick nur reale verwandte Karten",
    _test_similar_rooms_click_shows_real_related_cards,
)


def _test_multi_tag_filter_narrows_results_in_browser():
    """Regressionstest fuer den Multi-Tag-Bug: mehrere Tag-Chips gleichzeitig
    muessen die Ergebnisse browserseitig sichtbar einschraenken (nicht nur auf
    Python-Ebene bewiesen - hier komplett durch UI-Klick + echten Request)."""
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(
        lambda: [
            _make_room("alice", tags=["latina", "new"]),
            _make_room("bob", tags=["asian"]),
            _make_room("carol", tags=["latina"]),
        ]
    )
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(800)
        assert page.locator(".roomcard").count() == 3

        page.click(".tag-chip:has-text('#latina')")
        page.wait_for_timeout(800)
        names = page.locator(".roomcard h3, .roomcard-info strong").all_inner_texts()
        assert page.locator(".roomcard").count() == 2, (
            f"erwartet 2 Karten (alice, carol) nach #latina-Filter, "
            f"bekam {page.locator('.roomcard').count()}: {names!r}"
        )
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: Tag-Chip filtert Karten im Browser tatsaechlich (nicht nur auf Python-Ebene)",
    _test_multi_tag_filter_narrows_results_in_browser,
)


def _test_play_button_blocks_duplicate_already_playing_room():
    """Regressionstest fuer den Duplikat-Schutz: Play auf einem laut
    Heartbeat bereits laufenden Room zeigt das 'Laeuft bereits'-Overlay und
    loest KEINEN Handoff-Callback aus."""
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(
        lambda: [_make_room("alice"), _make_room("bob")]
    )
    web_api.read_main_app_heartbeat = lambda: {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "active_player_keys": ["alice"],
    }
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(800)
        page.click('[data-tab="activity"]')
        page.wait_for_timeout(500)

        alice_card = page.locator(".roomcard").filter(has_text="alice")
        alice_card.locator(".btn-play").click()
        page.wait_for_timeout(500)
        assert alice_card.locator(".roomcard-already-active-overlay").count() > 0, (
            "Overlay 'Laeuft bereits' fehlt fuer bereits aktiven Room"
        )
        assert _callback_calls == [], (
            f"Handoff-Callback haette fuer bereits aktiven Room nicht feuern duerfen: {_callback_calls!r}"
        )

        page.click('[data-tab="all"]')
        page.wait_for_timeout(500)
        bob_card = page.locator(".roomcard").filter(has_text="bob")
        bob_card.locator(".btn-play").click()
        page.wait_for_timeout(500)
        assert len(_callback_calls) == 1 and _callback_calls[0][2].get("username") == "bob", (
            f"bob (nicht aktiv) haette normal geoeffnet werden muessen: {_callback_calls!r}"
        )
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: Play-Button blockiert einen bereits laufenden Room (Overlay, kein Callback)",
    _test_play_button_blocks_duplicate_already_playing_room,
)


def _test_no_separate_download_button_only_play():
    """Regressionstest fuer die Button-Konsolidierung: pro Karte genau ein
    Play-Button, kein separater Download-Button mehr."""
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(lambda: [_make_room("alice")])
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(800)
        assert page.locator(".btn-play").count() == 1
        assert page.locator(".btn-download").count() == 0, (
            "btn-download sollte nicht mehr im DOM sein (durch Play ersetzt)"
        )
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: genau ein Play-Button pro Karte, kein separater Download-Button",
    _test_no_separate_download_button_only_play,
)


def _test_download_dir_bar_removed_from_dom():
    """Regressionstest: die redundante Downloadverzeichnis-Anzeige/-Aenderung
    im Header darf nicht wieder auftauchen (entfernt, da handleDownload() nie
    einen Pfad mitschickt - siehe app.js-Kommentar)."""
    _reset_state()
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(500)
        assert page.locator(".download-dir-bar").count() == 0
        assert page.locator("#change-download-dir-btn").count() == 0
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: Downloadverzeichnis-Leiste bleibt aus dem DOM entfernt",
    _test_download_dir_bar_removed_from_dom,
)


def _test_preview_only_loads_on_hover_not_on_page_load():
    """Regressionstest fuer den urspruenglichen Hang-Bug: das Vorschaubild
    (MJPEG-Stream) darf beim Laden der Seite NICHT automatisch angefordert
    werden, nur bei echtem Hover - sonst blockiert eine einzige offene
    Preview-Verbindung (bei einem sichtbaren Favoriten) den kompletten
    Single-Thread-Dev-Server fuer jeden anderen Request."""
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(lambda: [_make_room("alice")])
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(800)
        preview_src_before = page.locator(".roomcard-preview").first.get_attribute("src")
        assert not preview_src_before, (
            f"Preview-src darf vor Hover nicht gesetzt sein, war: {preview_src_before!r}"
        )

        # dispatch_event statt hover(): die eigene mouseenter-Reaktion legt
        # die Preview sichtbar UEBER das gehoverte Element - Playwrights
        # hover() verlangt aber durchgehende Stabilitaet/Sichtbarkeit des
        # Ziels waehrend der ganzen Aktion und haengt sich an genau dieser
        # (fuer echte Nutzer voellig normalen) Ueberlappung auf. Ein
        # synthetisches mouseenter-Event prueft denselben Listener ohne
        # Playwrights Actionability-Checks im Weg zu haben.
        page.locator(".roomcard-thumbnail").first.dispatch_event("mouseenter")
        page.wait_for_timeout(500)
        preview_src_after = page.locator(".roomcard-preview").first.get_attribute("src")
        assert preview_src_after and "/preview" in preview_src_after, (
            f"Preview-src sollte nach Hover gesetzt sein, war: {preview_src_after!r}"
        )
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: Preview laedt erst bei Hover, nicht beim Seitenaufbau",
    _test_preview_only_loads_on_hover_not_on_page_load,
)


def _test_preview_hover_churn_cleans_up_and_restarts_without_reload():
    """Preview-Cleanup muss kurze Hover-Bewegungen abbrechen und danach ohne
    Seiten-Reload erneut starten koennen."""
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(lambda: [_make_room("alice")])
    page, errors = _new_page()
    preview_requests = []

    def fulfill_preview(route):
        preview_requests.append(route.request.url)
        route.fulfill(status=200, content_type="video/mp4", body=b"")

    page.route("**/preview-video/**", fulfill_preview)
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        thumbnail = page.locator(".roomcard-thumbnail").first
        preview = page.locator(".roomcard-preview").first

        thumbnail.dispatch_event("mouseenter")
        page.wait_for_timeout(100)
        thumbnail.dispatch_event("mouseleave")
        page.wait_for_timeout(450)
        assert preview.get_attribute("src") in (None, ""), (
            "Ein abgebrochener Hover darf keine Preview-Quelle hinterlassen"
        )
        assert preview_requests == [], (
            f"Kurzer Hover haette keine Preview-Anfrage senden duerfen: {preview_requests!r}"
        )

        thumbnail.dispatch_event("mouseenter")
        page.wait_for_timeout(500)
        assert preview.get_attribute("src") and "/preview-video/alice" in preview.get_attribute("src")
        assert len(preview_requests) == 1, (
            f"Preview sollte nach stabilem Hover genau einmal starten: {preview_requests!r}"
        )

        thumbnail.dispatch_event("mouseleave")
        page.wait_for_timeout(100)
        assert preview.get_attribute("src") in (None, ""), (
            "mouseleave muss die laufende Preview-Quelle entfernen"
        )

        thumbnail.dispatch_event("mouseenter")
        page.wait_for_timeout(500)
        assert preview.get_attribute("src") and "/preview-video/alice" in preview.get_attribute("src")
        assert len(preview_requests) == 2, (
            "Preview muss ohne Seiten-Reload erneut gestartet werden koennen"
        )
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: Hover-Churn bereinigt Preview und startet sie ohne Reload neu",
    _test_preview_hover_churn_cleans_up_and_restarts_without_reload,
)


def _test_preview_button_opens_native_video_page_in_new_tab():
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(lambda: [_make_room("alice")])
    page, errors = _new_page()
    page.context.route(
        "**/preview-video/**",
        lambda route: route.fulfill(
            status=200,
            content_type="video/mp4",
            body=b"",
        ),
    )
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        alice = page.locator(".roomcard").filter(has_text="alice")
        with page.expect_popup() as popup_info:
            alice.locator(".btn-preview-tab").click()

        popup = popup_info.value
        popup.wait_for_load_state("domcontentloaded")
        preview = popup.locator("video")
        preview.wait_for()
        assert "/preview-video/alice?quality=max" in preview.get_attribute("src")
        assert popup.title() == "Live-Vorschau: alice"
        assert preview.get_attribute("autoplay") is not None
        assert preview.get_attribute("muted") is not None
        assert preview.get_attribute("controls") is not None
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: Vorschau-Button öffnet native Video-Vorschau in neuem Tab",
    _test_preview_button_opens_native_video_page_in_new_tab,
)


def _test_every_interactive_roomcards_control_has_effect():
    """Prueft den allgemeinen UI-Vertrag: sichtbare Controls müssen beim
    echten Klick eine beobachtbare Request-, Callback- oder DOM-Wirkung haben.

    Der Test ist absichtlich stärker als eine Existenzprüfung. Wird ein
    Event-Handler entfernt, läuft der jeweilige expect_request-Block aus und
    der gesamte Test wird rot.
    """
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(
        lambda: [
            _make_room("alice", tags=["latina", "new"]),
            _make_room("carol", tags=["latina"]),
            _make_room("bob", tags=["asian"]),
        ]
    )
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(500)
        assert page.locator("#apply-filters").is_visible()
        assert page.locator(".tab-btn").count() == 4
        assert page.locator(".tag-chip").count() > 0
        assert page.locator(".roomcard").count() == 3

        page.locator("#keywords").fill("alice")
        _click_requires_request(page, "#apply-filters", "/api/rooms?", "Filter anwenden")

        _click_requires_request(
            page, "button.tab-btn[data-tab='activity']", "/api/rooms?", "Tab wechseln"
        )

        page.click("button.tab-btn[data-tab='all']")
        page.wait_for_timeout(300)
        _click_requires_request(page, ".tag-chip", "/api/settings", "Tag speichern")

        alice = page.locator(".roomcard").filter(has_text="alice")
        with page.expect_request(
            lambda request: "/api/favorites" in request.url,
            timeout=3000,
        ):
            alice.locator(".btn-favorite").click()
        page.wait_for_timeout(300)
        assert "active" in (alice.locator(".btn-favorite").get_attribute("class") or "")

        with page.expect_request(
            lambda request: "/api/open-room" in request.url,
            timeout=3000,
        ):
            alice.locator(".btn-play").click()
        page.wait_for_timeout(300)
        assert _callback_calls and _callback_calls[-1][0] == "open"

        alice.locator(".btn-similar").click()
        page.wait_for_timeout(200)
        assert page.locator("#similar-back-btn").is_visible()
        assert (
            page.locator(".roomcard").count() >= 1
            or page.locator(".empty-state").is_visible()
        ), "Ähnliche-Rooms-Klick hat weder Karten noch einen Leerzustand gerendert"
        page.locator("#similar-back-btn").click()
        page.wait_for_timeout(300)
        assert page.locator("#similar-back-btn").is_hidden()
    finally:
        page.close()


_case(
    "web-ui: jeder sichtbare interaktive Control hat Request-, Callback- oder DOM-Wirkung",
    _test_every_interactive_roomcards_control_has_effect,
)


def _test_open_room_keeps_search_result_until_explicit_reload():
    """Ein Start darf die aktuelle Suche nicht durch einen Burst-Refresh leeren."""
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(
        lambda: [_make_room("alice"), _make_room("bob")]
    )
    page, errors = _new_page()
    room_requests = []
    page.on(
        "request",
        lambda request: room_requests.append(request)
        if "/api/rooms?" in request.url
        else None,
    )
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_timeout(500)
        room_requests.clear()

        with page.expect_request(
            lambda request: "/api/open-room" in request.url,
            timeout=3000,
        ):
            page.locator(".roomcard").first.locator(".btn-play").click()

        page.wait_for_timeout(1000)
        assert not room_requests, (
            "Der Live-Start darf bis zum nächsten Tabwechsel oder expliziten "
            f"Reload keinen Roomlist-Refresh auslösen: {len(room_requests)}"
        )
        assert page.locator(".roomcard").count() == 2
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()


_case(
    "web-ui: gestarteter Room bleibt bis Tabwechsel/Reload in der Suche",
    _test_open_room_keeps_search_result_until_explicit_reload,
)


def _test_low_resolution_room_shows_error_without_opening_player():
    _reset_state()
    _FakeRoomlistClient.rooms_provider = staticmethod(
        lambda: [_make_room("lowresolution")]
    )
    web_api._probe_max_room_height = lambda _room_url: 720
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        card = page.locator(".roomcard").filter(has_text="lowresolution")
        with page.expect_response(
            lambda response: "/api/open-room" in response.url,
            timeout=3000,
        ) as response_info:
            card.locator(".btn-play").click()
        assert response_info.value.json()["status"] == "resolution_not_supported"
        overlay = card.locator(".roomcard-resolution-error-overlay")
        overlay.wait_for(state="visible", timeout=3000)
        assert overlay.inner_text() == "Nur in 720p verfügbar"
        assert "nicht gestartet" in page.locator("#status").inner_text()
        assert not _callback_calls
        assert not errors, f"Konsolen-/Seitenfehler: {errors!r}"
    finally:
        page.close()
        _reset_state()


_case(
    "web-ui: 720p-Room zeigt Fehlermeldung und startet keinen Player",
    _test_low_resolution_room_shows_error_without_opening_player,
)


def _test_fetch_limit_persistence_and_scroll():
    """Prüft, ob fetch_limit gespeichert wird und Scrollen weitere Räume nachlädt."""
    _reset_state()
    # 120 Fake-Rooms bereitstellen, damit Seite 1 (Limit 90) voll wird und Seite 2 nachgeladen werden kann
    _FakeRoomlistClient.rooms_provider = staticmethod(
        lambda: [_make_room(f"user_{i}") for i in range(120)]
    )
    page, errors = _new_page()
    try:
        page.goto(BASE_URL, wait_until="networkidle", timeout=15000)
        page.wait_for_selector(".roomcard", timeout=5000)
        page.locator(".advanced-filters summary").click()

        # Auswahl auf 180 ändern und prüfen, dass limit=180 angefragt und Settings persistiert werden
        with page.expect_request(
            lambda r: "/api/settings" in r.url and r.method == "POST",
            timeout=3000,
        ):
            with page.expect_request(
                lambda r: "/api/rooms" in r.url and "limit=180" in r.url,
                timeout=4000,
            ):
                page.select_option("#fetch-limit", "180")
        page.wait_for_timeout(500)

        # Auswahl auf '0' (alle) ändern und prüfen, dass beim Scrollen Seite 2 geladen wird
        page.select_option("#fetch-limit", "0")
        page.wait_for_timeout(500)

        # Beim Scrollen im main-scroll-container muss Seite 2 angefragt werden
        with page.expect_request(
            lambda r: "/api/rooms" in r.url and "page=2" in r.url,
            timeout=4000,
        ):
            page.evaluate(
                '() => { const el = document.getElementById("main-scroll-container"); el.scrollTop = el.scrollHeight; }'
            )
        page.wait_for_timeout(500)
    finally:
        # Limit wieder auf Standard 90 zurücksetzen
        try:
            page.select_option("#fetch-limit", "90")
            page.wait_for_timeout(400)
        except Exception:
            pass
        page.close()


_case(
    "web-ui: fetch_limit wird persistiert und Scrollen lädt Folgeseite nach",
    _test_fetch_limit_persistence_and_scroll,
)


# ── summary ────────────────────────────────────────────────────────────────────

_browser.close()
_playwright_ctx.stop()

if _failures:
    _log("RESULT", f"FAILED — {len(_failures)} failure(s)")
    sys.exit(1)
else:
    _log("RESULT", "ALL PASS")
    sys.exit(0)
