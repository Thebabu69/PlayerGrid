"""Flask-Web-API und Endpunkte für die Roomcards-Oberfläche."""

import json
import queue
import threading
import time
from html import escape
from pathlib import Path
from urllib.parse import quote, urlparse
import socket
import ipaddress
from typing import Any

from flask import Flask, jsonify, request, Response

from src.roomcards.roomlist_client import (
    RoomlistClient,
    ParsedRoomlistURL,
    RoomlistFilters,
    fetch_roomlist_page,
)
from src.roomcards.roomcards_state import (
    ROOMCARD_TAG_OPTIONS,
    ROOMCARD_FULL_TAG_CATALOG,
)
from src.roomcards.preview_stream import (
    JpegStreamer,
    Mp4CopyStreamer,
    pick_preview_variant,
)
from src.runtime.settings import (
    ROOMCARDS_INBOX_FILE,
    DEFAULT_DOWNLOAD_DIR,
    load_download_dir,
    save_download_dir,
    load_app_settings,
    save_app_settings,
    read_main_app_heartbeat,
    read_active_players,
)

ROOMCARD_TAB_VALUES = {"all", "activity", "favorites_live", "favorites_offline"}
PREVIEW_VARIANT_FETCH_TIMEOUT_SECONDS = 1.5
DOWNLOAD_PATH_MAX_LENGTH = 4096
WINDOW_SIZE_LIMITS = {
    "width": (800, 7680),
    "height": (600, 4320),
}

app = Flask(__name__)

_MUTATING_API_PATHS = {
    "/api/open-room",
    "/api/favorites",
    "/api/settings",
    "/api/download-dir",
    "/api/window-size",
}


def _is_loopback_request() -> bool:
    """Prüft die lokale Trust-Grenze für zustandsändernde API-Aufrufe."""
    remote_addr = request.remote_addr
    if not remote_addr:
        return bool(app.testing)
    try:
        if not ipaddress.ip_address(remote_addr).is_loopback:
            return False
    except ValueError:
        return False

    host = request.host.split(":", 1)[0].strip("[]").lower()
    if host not in {"localhost", "127.0.0.1", "::1"}:
        return False
    origin = request.headers.get("Origin")
    if origin:
        parsed_origin = urlparse(origin)
        if (
            parsed_origin.scheme not in {"http", "https"}
            or parsed_origin.hostname not in {"localhost", "127.0.0.1", "::1"}
        ):
            return False
    return True


@app.before_request
def _enforce_local_api_boundary():
    """Lehnt fremde Clients für mutierende Roomcards-API-Endpunkte ab."""
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.path in _MUTATING_API_PATHS:
        if not _is_loopback_request():
            return jsonify({"error": "Nur lokale API-Aufrufe sind zulässig"}), 403
    return None


def _request_json_object() -> tuple[dict[str, Any] | None, tuple[Response, int] | None]:
    """Liest den Request-Body als JSON-Objekt oder liefert einen 400-Fehler."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, (jsonify({"error": "JSON-Objekt erwartet"}), 400)
    return data, None


def _enqueue_mp4_preview_chunk(
    chunk_queue: queue.Queue[bytes],
    chunk_bytes: bytes,
    stream_closed: threading.Event,
) -> None:
    """Wartet bei vollem Puffer, statt MP4-Datenblöcke zu verwerfen."""
    while not stream_closed.is_set():
        try:
            chunk_queue.put(chunk_bytes, timeout=0.2)
            return
        except queue.Full:
            continue

# Embedded-Modus: Callback-Bridge zum Flet-Player (statt Inbox-Handoff).
_on_open_room = None
_on_download_room = None
_roomlist_cache: dict[tuple, list[dict]] = {}
_roomlist_cache_lock = threading.RLock()
ROOMLIST_CACHE_MAX_ENTRIES = 8
_pending_open_rooms: dict[str, float] = {}
_pending_open_rooms_lock = threading.Lock()
PENDING_OPEN_ROOM_TTL_SECONDS = 30


def set_callbacks(on_open_room=None, on_download_room=None) -> None:
    """Verdrahtet Web-UI-Aktionen direkt mit dem Flet-Player im Embedded-Modus.

    Input:
        on_open_room (Callable[[str, dict], None] | None): Callback für das Öffnen eines Raums im Player.
        on_download_room (Callable[[str, dict], None] | None): Callback für das Starten eines Raum-Downloads.

    Was passiert:
        1. Prüfung / Validierung: Nimmt die Callbacks entgegen.
        2. Kernverarbeitung / Logik / Seiteneffekte: Speichert die Callbacks in den modulweiten Variablen _on_open_room und _on_download_room.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Ohne Callbacks fällt open_room() auf den dateibasierten Inbox-Handoff (Standalone-Modus) zurück.

    Output:
        None: Keine Rückgabe.
    """
    global _on_open_room, _on_download_room
    _on_open_room = on_open_room
    _on_download_room = on_download_room


def _reserve_open_room(room_key: str) -> bool:
    """Reserviert einen Room bis Heartbeat oder Timeout den Handoff bestätigt.

    Input:
        room_key (str): Normalisierter Raum- bzw. Modellname.

    Was passiert:
        1. Prüfung / Validierung: Bereinigt veraltete Reservierungen, deren Alter PENDING_OPEN_ROOM_TTL_SECONDS überschreitet.
        2. Kernverarbeitung / Logik / Seiteneffekte: Prüft unter Lock (_pending_open_rooms_lock), ob der Raum bereits reserviert ist.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Trägt den aktuellen Zeitstempel ein und gibt True zurück, oder False bei bestehender Reservierung (Duplikatschutz).

    Output:
        bool: True, wenn die Reservierung erfolgreich war; andernfalls False.
    """
    now = time.monotonic()
    with _pending_open_rooms_lock:
        for key, started in list(_pending_open_rooms.items()):
            if now - started >= PENDING_OPEN_ROOM_TTL_SECONDS:
                _pending_open_rooms.pop(key, None)
        if room_key in _pending_open_rooms:
            return False
        _pending_open_rooms[room_key] = now
        return True


def _release_open_room(room_key: str) -> None:
    """Gibt eine fehlgeschlagene oder abgebrochene Open-Reservierung wieder frei.

    Input:
        room_key (str): Normalisierter Raumschlüssel.

    Was passiert:
        1. Prüfung / Validierung: Fordert den Lock _pending_open_rooms_lock an.
        2. Kernverarbeitung / Logik / Seiteneffekte: Entfernt den Raumschlüssel aus _pending_open_rooms.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt die Ressourcenbindung frei.

    Output:
        None: Keine Rückgabe.
    """
    with _pending_open_rooms_lock:
        _pending_open_rooms.pop(room_key, None)


# Preview-Streamer: Guard gegen parallele Streams (max. ein Streamer gleichzeitig)
# RLock, da can_start() innerhalb seines eigenen Lock-Blocks stop_active() aufruft.
_preview_streamer_lock = threading.RLock()
_active_preview_streamer = None
_active_preview_room = None


class PreviewStreamerGuard:
    """Verwaltet den aktiven JPEG- oder MP4-Preview-Streamer mit Guard gegen parallele Instanzen.

    Aufgabe:
        Stellt sicher, dass zu jedem Zeitpunkt maximal ein Preview-Streamer aktiv läuft,
        und beendet vorherige Streamer bei Raumwechseln zuverlässig.

    Attribute:
        streamer (Any): Lokale Referenz auf einen Streamer.
        room_id (str | None): Raum-ID des verwalteten Streamers.
    """

    def __init__(self) -> None:
        """Initialisiert den Guard ohne aktiven Streamer.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Setzt interne Zustandsattribute zurück.
            2. Kernverarbeitung / Logik / Seiteneffekte: Initialisiert self.streamer und self.room_id mit None.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Instanz ist initialisiert.

        Output:
            None: Keine Rückgabe.
        """
        self.streamer = None
        self.room_id = None

    def can_start(self, room_id: str) -> bool:
        """Prüft, ob ein neuer Streamer für die angegebene Raum-ID gestartet werden darf.

        Input:
            room_id (str): ID des gewünschten Vorschauraums.

        Was passiert:
            1. Prüfung / Validierung: Akquiriert den reentranten Lock _preview_streamer_lock.
            2. Kernverarbeitung / Logik / Seiteneffekte: Liefert True bei keinem aktiven Streamer; liefert False, falls genau dieser Raum bereits aktiv läuft.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Stoppt bei einem Raumwechsel den alten Streamer via stop_active() und liefert True.

        Output:
            bool: True, wenn der Streamer gestartet werden darf; andernfalls False.
        """
        with _preview_streamer_lock:
            if _active_preview_streamer is None:
                return True
            if _active_preview_room == room_id:
                return False
            self.stop_active()
            return True

    @staticmethod
    def stop_active(streamer=None) -> None:
        """Stoppt den aktuell aktiven Streamer threadsicher.

        Input:
            streamer (Any | None): Optional die konkrete Streamer-Instanz, die beendet werden soll.

        Was passiert:
            1. Prüfung / Validierung: Prüft unter Lock, ob streamer dem global aktiven Streamer entspricht (falls übergeben).
            2. Kernverarbeitung / Logik / Seiteneffekte: Ruft stop() auf dem aktiven Streamer auf und fängt Ausnahmen ab.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Setzt _active_preview_streamer und _active_preview_room auf None zurück.

        Output:
            None: Keine Rückgabe.
        """
        global _active_preview_streamer, _active_preview_room
        with _preview_streamer_lock:
            if streamer is not None and streamer is not _active_preview_streamer:
                return
            if _active_preview_streamer is not None:
                try:
                    _active_preview_streamer.stop()
                except Exception:
                    pass
            _active_preview_streamer = None
            _active_preview_room = None

    @staticmethod
    def release(streamer) -> None:
        """Beendet den eigenen Streamer eines endenden Client-Requests.

        Input:
            streamer (Any): Der freizugebende Streamer.

        Was passiert:
            1. Prüfung / Validierung: Ruft streamer.stop() auf.
            2. Kernverarbeitung / Logik / Seiteneffekte: Prüft unter _preview_streamer_lock, ob die globale Referenz noch auf diese Instanz zeigt.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Setzt die globale Referenz nur dann auf None zurück, wenn kein neuerer Streamer aktiv wurde.

        Output:
            None: Keine Rückgabe.
        """
        global _active_preview_streamer, _active_preview_room
        try:
            streamer.stop()
        except Exception:
            pass
        with _preview_streamer_lock:
            if streamer is _active_preview_streamer:
                _active_preview_streamer = None
                _active_preview_room = None

    @staticmethod
    def set_active(streamer, room_id: str) -> None:
        """Registriert einen neuen aktiven Streamer und beendet einen eventuell ersetzten Vorgänger.

        Input:
            streamer (Any): Der neu gestartete Streamer.
            room_id (str): Raum-ID des neuen Streamers.

        Was passiert:
            1. Prüfung / Validierung: Akquiriert _preview_streamer_lock.
            2. Kernverarbeitung / Logik / Seiteneffekte: Beendet den bisherigen Streamer via stop(), falls vorhanden und ungleich dem neuen Streamer.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Setzt _active_preview_streamer und _active_preview_room auf die neuen Werte.

        Output:
            None: Keine Rückgabe.
        """
        global _active_preview_streamer, _active_preview_room
        with _preview_streamer_lock:
            previous = _active_preview_streamer
            if previous is not None and previous is not streamer:
                try:
                    previous.stop()
                except Exception:
                    pass
            _active_preview_streamer = streamer
            _active_preview_room = room_id


# Security: allowed hostnames (allow subdomains)
_ALLOWED_FEED_HOSTS = {"chaturbate.com", "trusted.example.com"}


def _is_whitelisted_hostname(hostname: str) -> bool:
    """Prüft, ob der Hostname in der Liste der erlaubten Feed-Quellen (Chaturbate etc.) enthalten ist.

    Input:
        hostname (str): Zu überprüfender Hostname.

    Was passiert:
        1. Prüfung / Validierung: Prüft auf nicht-leeren String; konvertiert in Kleinbuchstaben.
        2. Kernverarbeitung / Logik / Seiteneffekte: Prüft, ob der Hostname mit einer Domain aus _ALLOWED_FEED_HOSTS übereinstimmt oder eine Subdomain davon ist.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert True bei Übereinstimmung, andernfalls False.

    Output:
        bool: True bei erlaubtem Hostnamen; andernfalls False.
    """
    if not hostname:
        return False
    h = hostname.lower()
    for allowed in _ALLOWED_FEED_HOSTS:
        if h == allowed or h.endswith("." + allowed):
            return True
    return False


def _is_safe_remote_host(hostname: str) -> bool:
    """Löst den Hostnamen auf und blockiert Anfragen auf private IP-Bereiche oder Loopback-Adressen.

    Input:
        hostname (str): Der aufzulösende Hostname.

    Was passiert:
        1. Prüfung / Validierung: Löst den Hostnamen über socket.getaddrinfo() auf. Schlägt die Auflösung fehl, wird vorsichtshalber False zurückgegeben.
        2. Kernverarbeitung / Logik / Seiteneffekte: Iteriert über alle aufgelösten IP-Adressen und prüft mit ipaddress.ip_address(), ob eine Adresse privat (is_private) oder loopback (is_loopback) ist.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert False, sobald eine unsichere IP gefunden wird; andernfalls True (SSRF-Schutz).

    Output:
        bool: True, wenn alle aufgelösten IP-Adressen sicher/öffentlich sind; andernfalls False.
    """
    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror:
        # If resolution fails, be conservative and reject
        return False
    for info in infos:
        sockaddr = info[4]
        if not sockaddr:
            continue
        ip_str = sockaddr[0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            # Skip invalid addresses
            continue
        if ip.is_private or ip.is_loopback:
            return False
    return True


def _validate_feed_url(feed_url: str | None) -> None:
    """Validiert die Feed-URL auf Schema (http/https), Hostnamen und blockiert unzulässige Netzwerkziele.

    Input:
        feed_url (str | None): Die zu prüfende Feed-URL oder None.

    Was passiert:
        1. Prüfung / Validierung: Bricht sofort ab, falls keine Feed-URL übergeben wurde. Prüft das URL-Schema auf 'http' oder 'https'.
        2. Kernverarbeitung / Logik / Seiteneffekte: Prüft, ob ein Hostname vorhanden ist. Akzeptiert gewhitelistete Hostnamen sofort; führt andernfalls eine Remote-Host-Sicherheitsprüfung via _is_safe_remote_host() durch.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Wirft ValueError, falls das Schema unzulässig ist, der Hostname fehlt oder auf private/lokale Adressen auflöst.

    Output:
        None: Keine Rückgabe bei gültiger URL.
    """
    if not feed_url:
        return
    parsed = urlparse(feed_url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("feed_url muss http oder https verwenden")
    hostname = parsed.hostname
    if hostname is None:
        raise ValueError("feed_url enthaelt keinen Hostnamen")
    if _is_whitelisted_hostname(hostname):
        return
    if not _is_safe_remote_host(hostname):
        raise ValueError("feed_url loest auf eine private oder lokale Adresse auf")



_inbox_write_lock = threading.Lock()


def write_inbox_request(payload: dict):
    """Schreibt atomar eine JSON-Inbox-Datei für die Übergabe von Raum-Aktionen an den laufenden Player.

    Input:
        payload (dict): Wörterbuch mit der auszuführenden Aktion ('open' oder 'download'), Raumdaten und URL.

    Was passiert:
        1. Prüfung / Validierung: Ergänzt das Payload um einen aktuellen Zeitstempel (timestamp) und stellt sicher, dass das Zielverzeichnis existiert.
        2. Kernverarbeitung / Logik / Seiteneffekte: Schreibt unter einem Dateisperren-Lock (_inbox_write_lock) eine temporäre Datei mit eindeutigem Namen und ersetzt ROOMCARDS_INBOX_FILE atomar via replace().
        3. Abschluss / Rückgabe / Fehlerbehandlung: Löscht im finally-Block eventuell verbliebene temporäre Dateien.

    Output:
        None: Keine Rückgabe.
    """
    payload = dict(payload)
    payload.setdefault("timestamp", time.time())
    ROOMCARDS_INBOX_FILE.parent.mkdir(parents=True, exist_ok=True)
    with _inbox_write_lock:
        tmp = ROOMCARDS_INBOX_FILE.with_suffix(
            f".tmp.{threading.get_ident()}.{time.monotonic_ns()}"
        )
        try:
            with tmp.open("w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False)
                f.flush()
            tmp.replace(ROOMCARDS_INBOX_FILE)
        finally:
            try:
                tmp.unlink()
            except OSError:
                pass


def _room_key(room: dict) -> str:
    """Extrahiert den normalisierten kleingeschriebenen Benutzernamen aus einem Raum-Objekt.

    Input:
        room (dict): Raum-Wörterbuch mit Schlüssel 'username'.

    Was passiert:
        1. Prüfung / Validierung: Liest den Wert von 'username' aus dem Raum-Wörterbuch.
        2. Kernverarbeitung / Logik / Seiteneffekte: Entfernt führende und nachgestellte Whitespaces und wandelt in Kleinbuchstaben um.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt den bereinigten Schlüsselstring zurück.

    Output:
        str: Der normalisierte Benutzername als Schlüssel.
    """
    return str(room.get("username") or "").strip().lower()


def _room_is_live(room: dict) -> bool:
    """Ermittelt, ob ein Raum laut aktuellen Statusfeldern derzeit live sendet.

    Input:
        room (dict): Raum-Wörterbuch mit Feldern 'current_show' und 'label'.

    Was passiert:
        1. Prüfung / Validierung: Liest 'current_show' und 'label' aus und normalisiert sie auf Kleinbuchstaben.
        2. Kernverarbeitung / Logik / Seiteneffekte: Prüft, ob 'current_show' nicht 'offline' oder 'interrupted' ist und 'label' nicht 'offline' ist.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert das boolesche Live-Ergebnis zurück.

    Output:
        bool: True, wenn der Raum aktuell aktiv sendet; andernfalls False.
    """
    current_show = str(room.get("current_show") or "").strip().lower()
    label = str(room.get("label") or "").strip().lower()
    return current_show not in {"offline", "interrupted"} and label not in {"offline"}


def _build_favorite_placeholder_room(username: str, thumbnail_url: str | None = None) -> dict:
    """Erstellt ein Platzhalter-Raumobjekt für einen offline oder nicht auffindbaren Favoriten.

    Input:
        username (str): Benutzername des Favoriten-Modells.
        thumbnail_url (str | None): Optionales gespeichertes Vorschaubild.

    Was passiert:
        1. Prüfung / Validierung: Nimmt den Benutzernamen und die optionale Thumbnail-URL entgegen.
        2. Kernverarbeitung / Logik / Seiteneffekte: Liest bei fehlender Thumbnail-URL gespeicherte Thumbnails aus den App-Settings aus. Erzeugt ein vollständiges Raum-Wörterbuch mit Status 'offline' und Hinweistext.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Markiert das Wörterbuch mit '_favorite_missing': True und gibt es zurück.

    Output:
        dict: Wörterbuch mit Offline-Platzhalterdaten für den Favoriten.
    """
    thumb = thumbnail_url
    if not thumb:
        settings = load_app_settings()
        thumb = (settings.get("roomcard_favorite_thumbnails") or {}).get(username.lower())

    room_data: dict[str, Any] = {
        "username": username,
        "subject": "Stream aktuell nicht verfügbar.",
        "location": "",
        "country": "",
        "num_users": 0,
        "tags": [],
        "current_show": "offline",
        "label": "offline",
        "_favorite_missing": True,
    }
    if thumb:
        room_data["img"] = thumb
        room_data["image"] = thumb
        room_data["thumbnail"] = thumb
    return room_data


def _build_activity_placeholder_room(username: str) -> dict:
    """Erstellt ein Platzhalter-Raumobjekt für eine im Player aktive Wiedergabe, die nicht im aktuellen Feed vorkommt.

    Input:
        username (str): Benutzername des aktiven Spielers.

    Was passiert:
        1. Prüfung / Validierung: Nimmt den Benutzernamen entgegen.
        2. Kernverarbeitung / Logik / Seiteneffekte: Sucht nach gespeicherten Thumbnails aus den Favoriten und baut ein Raum-Dictionary mit Status 'public', Label 'active' und Hinweistext auf.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Markiert das Dictionary mit '_activity_missing': True und liefert es zurück.

    Output:
        dict: Wörterbuch mit Platzhalterdaten für den aktiven Raum.
    """
    settings = load_app_settings()
    thumb = (settings.get("roomcard_favorite_thumbnails") or {}).get(username.lower())

    room_data: dict[str, Any] = {
        "username": username,
        "subject": "Aktivitaet laeuft, Roomcard ist aktuell nicht im Feed sichtbar.",
        "location": "",
        "country": "",
        "num_users": 0,
        "tags": [],
        "current_show": "public",
        "label": "active",
        "_activity_missing": True,
    }
    if thumb:
        room_data["img"] = thumb
        room_data["image"] = thumb
        room_data["thumbnail"] = thumb
    return room_data


def _lookup_favorite_room(username: str, feed_url: str | None) -> dict | None:
    """Sucht einen Favoriten, der im aktuellen Feed nicht auftaucht, per gezielter Keyword-Suche nach.

    Input:
        username (str): Benutzername des gesuchten Favoriten.
        feed_url (str | None): Aktuelle Feed-URL (wird nur beim Standard-Feed ausgeführt).

    Was passiert:
        1. Prüfung / Validierung: Bricht sofort ab und liefert None, wenn eine benutzerdefinierte feed_url aktiv ist.
        2. Kernverarbeitung / Logik / Seiteneffekte: Sendet eine Roomlist-Anfrage mit 'keywords=username' an die API über fetch_roomlist_page().
        3. Abschluss / Rückgabe / Fehlerbehandlung: Sucht den Raum mit passendem _room_key() in den Ergebnissen und gibt ihn zurück, oder None bei Fehlern oder Nichtauffinden.

    Output:
        dict | None: Gefundenes Raum-Wörterbuch oder None.
    """
    if feed_url:
        return None
    parsed = ParsedRoomlistURL(
        source_url="https://chaturbate.com/female-cams/",
        filters=RoomlistFilters(genders=["f"], keywords=username),
        page=1,
    )
    try:
        payload = fetch_roomlist_page(parsed, limit=30)
    except Exception:
        return None
    rooms = payload.get("rooms", [])
    if not isinstance(rooms, list):
        return None
    for room in rooms:
        if _room_key(room) == username:
            return room
    return None


def _rooms_for_keys(rooms: list, room_keys: list, missing_builder) -> list:
    """Ordnet eine Liste von Raumschlüsseln den passenden Raum-Objekten zu oder erzeugt Platzhalter.

    Input:
        rooms (list): Liste von vorhandenen Raum-Wörterbüchern.
        room_keys (list): Liste gesuchter Raumschlüssel in gewünschter Reihenfolge.
        missing_builder (Callable[[str], dict] | None): Generatorfunktion für fehlende Räume.

    Was passiert:
        1. Prüfung / Validierung: Indexiert die vorhandenen Räume nach normalisiertem Raumschlüssel.
        2. Kernverarbeitung / Logik / Seiteneffekte: Durchläuft die gewünschten Schlüssel und übernimmt vorhandene Räume oder ruft missing_builder auf.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert die geordnete Liste aufgelöster Raum-Wörterbücher zurück.

    Output:
        list: Liste der zugeordneten Raum-Objekte bzw. Platzhalter.
    """
    rooms_by_key = {_room_key(r): r for r in rooms if _room_key(r)}
    resolved = []
    for rk in room_keys:
        room = rooms_by_key.get(rk)
        if room is not None:
            resolved.append(room)
        elif missing_builder is not None:
            resolved.append(missing_builder(rk))
    return resolved


def _active_player_room_keys() -> set:
    """Liest die aktuell im PlayerGrid geladenen Raumschlüssel zur Duplikaterkennung aus.

    Input:
        Keine.

    Was passiert:
        1. Prüfung / Validierung: Prüft, ob read_active_players() oder read_main_app_heartbeat() verfügbar ist.
        2. Kernverarbeitung / Logik / Seiteneffekte: Liest aktive Raum-Identifier aus dem Shared-State bzw. Heartbeat aus.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Normalisiert die Schlüssel auf Kleinbuchstaben und gibt sie als Set zurück, oder ein leeres Set bei Fehlern.

    Output:
        set: Set der aktiven Raumschlüssel als Strings.
    """
    reader = globals().get("read_active_players")
    if callable(reader):
        try:
            keys = reader()
            if keys and isinstance(keys, (set, list, tuple)):
                return {str(k).strip().lower() for k in keys if str(k).strip()}
        except Exception:
            pass

    hb_fn = globals().get("read_main_app_heartbeat")
    if callable(hb_fn):
        try:
            payload = hb_fn()
            if isinstance(payload, dict):
                raw_keys = payload.get("active_player_keys")
                if isinstance(raw_keys, list):
                    return {str(k).strip().lower() for k in raw_keys if str(k).strip()}
        except Exception:
            pass

    return set()


def _filter_rooms_by_tab(rooms: list, tab: str, feed_url: str | None = None) -> list:
    """Filtert Räume nach Reitern wie 'all', 'activity' (laufend) oder 'favorites'.

    Input:
        rooms (list): Liste abgerufener Raum-Wörterbücher.
        tab (str): Gewählter Reiter ('all', 'activity', 'favorites_live', 'favorites_offline').
        feed_url (str | None): Optionale Quell-URL.

    Was passiert:
        1. Prüfung / Validierung: Liest aktive Spielerschlüssel via _active_player_room_keys() aus.
        2. Kernverarbeitung / Logik / Seiteneffekte: Reicht bei 'activity' laufende Räume weiter; filtert bei Favoriten-Tabs nach Favoriten-Status und Live-Zustand (_room_is_live).
        3. Abschluss / Rückgabe / Fehlerbehandlung: Im Standard-Tab 'all' werden aktuell laufende Player aus der Suche ausgeblendet.

    Output:
        list: Gefilterte Liste von Räumen für den aktiven Tab.
    """
    active_keys = _active_player_room_keys()
    if tab == "activity":
        ordered = [rk for rk in active_keys]

        def _resolve_activity_room(username: str) -> dict:
            """Erzeugt für fehlende Aktivität einen lokalen Platzhalter."""
            return _build_activity_placeholder_room(username)

        return _rooms_for_keys(rooms, ordered, _resolve_activity_room)
    if tab in ("favorites_live", "favorites_offline"):
        settings = load_app_settings()
        favorite_keys = list(settings.get("roomcard_favorites", []))

        def _missing_favorite(username: str) -> dict:
            """Erzeugt lokal einen Platzhalter, ohne den externen Feed erneut abzufragen.

            Favoriten-Tabs sind Projektionen der zuletzt erfolgreichen Roomlist.
            Ein zusätzlicher Keyword-Fetch pro fehlendem Favoriten würde den
            Tab-Wechsel bei einem langsamen Feed unnötig serialisieren.
            """
            return _build_favorite_placeholder_room(username)

        favorite_rooms = _rooms_for_keys(rooms, favorite_keys, _missing_favorite)
        if tab == "favorites_live":
            return [r for r in favorite_rooms if _room_is_live(r)]
        return [r for r in favorite_rooms if not _room_is_live(r)]
    # Aktive Player aus den allgemeinen Suchergebnissen / 'all'-Tab ausblenden
    return [r for r in rooms if _room_key(r) not in active_keys]


@app.route("/api/config")
def get_config():
    """Liefert die Basiskonfiguration und Tag-Kataloge für das Web-Frontend aus.

    Input:
        Keine (HTTP-GET-Request).

    Was passiert:
        1. Prüfung / Validierung: Verarbeitet die GET-Anfrage an '/api/config'.
        2. Kernverarbeitung / Logik / Seiteneffekte: Bündelt Standard-Feed-URL, API-Basisadresse, vordefinierte Tags und den vollständigen Tag-Katalog.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt die Konfigurationsdaten als JSON-Response zurück.

    Output:
        Response: Flask-JSON-Response mit Konfigurationsparametern und Tag-Listen.
    """
    return jsonify({
        "roomcard_feed_url": None,
        "api_base": request.host_url.rstrip("/"),
        "predefined_tags": ROOMCARD_TAG_OPTIONS,
        "all_tags": ROOMCARD_FULL_TAG_CATALOG,
    })


@app.route("/api/activity-state", methods=["GET"])
def get_activity_state():
    """Liefert den aktuellen Player-Aktivitätsstand ohne Roomlist-Abruf."""
    return jsonify({
        "active_player_keys": sorted(_active_player_room_keys()),
        "timestamp": time.time(),
    })


@app.route("/api/rooms", methods=["GET"])
def get_rooms():
    """Ruft Live-Räume von der Chaturbate-API oder einem benutzerdefinierten Feed ab und filtert sie.

    Input:
        Keine (liest URL-Query-Parameter: feed_url, keywords, tags, tag_match_mode, page, limit, quality, region, tab).

    Was passiert:
        1. Prüfung / Validierung: Validiert feed_url via _validate_feed_url() gegen SSRF-Angriffe; normalisiert Standardwerte für Paging und Tab.
        2. Kernverarbeitung / Logik / Seiteneffekte: Nutzt einen In-Memory-Cache (_roomlist_cache) für Sekundär-Tabs; fragt andernfalls RoomlistClient.fetch_rooms() an. Wendet Tab-Filterung (_filter_rooms_by_tab) an und markiert aktive Player.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Ermittelt das 'has_more'-Flag und liefert das JSON-Ergebnis zurück; fängt Validierungs- und Abruffehler mit entsprechenden HTTP-Statuscodes ab.

    Output:
        Response: Flask-JSON-Response mit Raumliste, Paging-Infos und Gesamtanzahl.
    """
    feed_url = request.args.get("feed_url")
    keywords = request.args.get("keywords", "")
    tags = request.args.get("tags", "")
    tag_match_mode = request.args.get("tag_match_mode")
    page = request.args.get("page", default=1, type=int)
    limit = request.args.get("limit", default=60, type=int)
    quality = request.args.get("quality", default="all")
    region = request.args.get("region", default="")
    tab = request.args.get("tab", default="all")
    if tab not in ROOMCARD_TAB_VALUES:
        tab = "all"

    # Validate/sanitize feed_url to avoid SSRF/IP leaks
    try:
        _validate_feed_url(feed_url)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    # Der Tab "Derzeit abgespielt" (activity) soll alle im PlayerGrid aktiven
    # Rooms unabhängig von gesetzten Tags/Keywords anzeigen.
    if tab == "activity":
        fetch_keywords = ""
        fetch_tags = []
        fetch_tag_mode = ""
    else:
        fetch_keywords = keywords
        fetch_tags = tags.split(",") if tags else []
        fetch_tag_mode = tag_match_mode or ""

    cache_key = (
        feed_url or "",
        fetch_keywords,
        ",".join(fetch_tags),
        fetch_tag_mode,
        page,
        limit,
        quality,
        region,
    )
    try:
        # Tabs are projections of the same roomlist. Re-fetching the external
        # API for every click made the UI appear frozen behind its 20s timeout.
        # Refresh the base list on "all"; other tabs reuse the last successful
        # base response and only apply their local projection.
        rooms = None
        if tab != "all":
            with _roomlist_cache_lock:
                cached_rooms = _roomlist_cache.get(cache_key)
                if cached_rooms is None and _roomlist_cache:
                    cached_rooms = next(reversed(_roomlist_cache.values()))
            if cached_rooms is not None:
                rooms = [dict(room) for room in cached_rooms]
            else:
                # Sekundär-Tabs sind reine lokale Projektionen. Ein leerer
                # Cache darf keinen langsamen externen Feed-Abruf auslösen.
                rooms = []
        if rooms is None:
            client = RoomlistClient(feed_url=feed_url)
            try:
                rooms = client.fetch_rooms(
                    keywords=fetch_keywords,
                    tags=fetch_tags,
                    page=page,
                    limit=limit,
                    tag_match_mode=fetch_tag_mode,
                    quality=quality,
                    region=region,
                )
            except TypeError:
                try:
                    rooms = client.fetch_rooms(
                        keywords=fetch_keywords,
                        tags=fetch_tags,
                        page=page,
                        limit=limit,
                        tag_match_mode=fetch_tag_mode,
                        quality=quality,
                    )
                except TypeError:
                    rooms = client.fetch_rooms(
                        keywords=fetch_keywords,
                        tags=fetch_tags,
                        limit=limit,
                        tag_match_mode=fetch_tag_mode,
                    )
            with _roomlist_cache_lock:
                _roomlist_cache.pop(cache_key, None)
                _roomlist_cache[cache_key] = [dict(room) for room in rooms]
                while len(_roomlist_cache) > ROOMLIST_CACHE_MAX_ENTRIES:
                    _roomlist_cache.pop(next(iter(_roomlist_cache)), None)
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    raw_rooms_count = len(rooms)
    rooms = _filter_rooms_by_tab(rooms, tab, feed_url)
    active_player_keys = _active_player_room_keys()
    for room in rooms:
        room["_active_player"] = _room_key(room) in active_player_keys

    if tab != "all":
        has_more = False
    else:
        client_has_more = getattr(client, "last_has_more", None)
        if client_has_more is not None:
            has_more = bool(client_has_more)
        else:
            has_more = (raw_rooms_count >= limit) if limit > 0 else False

    return jsonify({
        "rooms": rooms,
        "page": page,
        "limit": limit,
        "has_more": has_more,
        "total_count": len(rooms),
        "tab": tab,
    })


@app.route("/api/favorites", methods=["GET"])
def get_favorites():
    """Liefert die Liste aller persistierten Favoriten-Raumschlüssel.

    Input:
        Keine (HTTP-GET-Request).

    Was passiert:
        1. Prüfung / Validierung: Liest die Einstellungen über load_app_settings().
        2. Kernverarbeitung / Logik / Seiteneffekte: Extrahiert die Liste 'roomcard_favorites'.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das Ergebnis als JSON-Response zurück.

    Output:
        Response: Flask-JSON-Response mit dem Schlüssel 'favorites' und der Liste von Modellnamen.
    """
    settings = load_app_settings()
    return jsonify({"favorites": settings.get("roomcard_favorites", [])})


@app.route("/api/favorites", methods=["POST"])
def update_favorite():
    """Fügt einen Raumschlüssel zu den Favoriten hinzu oder entfernt ihn.

    Input:
        Keine (liest JSON-Body mit 'username', optional 'favorite' und optional 'thumbnail_url').

    Was passiert:
        1. Prüfung / Validierung: Prüft, ob 'username' im JSON-Body übergeben wurde; liefert HTTP 400 bei Fehlen.
        2. Kernverarbeitung / Logik / Seiteneffekte: Lädt die App-Settings, fügt den normalisierten Benutzernamen hinzu oder entfernt ihn, speichert bei Vorhandensein die Thumbnail-URL in 'roomcard_favorite_thumbnails' und speichert via save_app_settings().
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt die aktualisierte Favoritenliste als JSON zurück.

    Output:
        Response: Flask-JSON-Response mit den aktualisierten Favoriten.
    """
    data, error = _request_json_object()
    if error:
        return error
    assert data is not None
    username = str(data.get("username") or "").strip().lower()
    if not username:
        return jsonify({"error": "Fehlender Benutzername"}), 400
    favorite = bool(data.get("favorite", True))
    thumbnail_url = str(data.get("thumbnail_url") or "").strip()

    current = load_app_settings()
    favorites = list(current.get("roomcard_favorites", []))
    thumbnails = dict(current.get("roomcard_favorite_thumbnails", {}))

    if favorite:
        if username not in favorites:
            favorites.append(username)
        if thumbnail_url:
            thumbnails[username] = thumbnail_url
    else:
        favorites = [f for f in favorites if f != username]
        thumbnails.pop(username, None)

    current["roomcard_favorites"] = favorites
    current["roomcard_favorite_thumbnails"] = thumbnails
    saved = save_app_settings(current)
    return jsonify({"favorites": saved.get("roomcard_favorites", [])})


@app.route("/api/open-room", methods=["POST"])
def open_room():
    """Öffnet einen Raum im PlayerGrid oder startet einen Stream-Download.

    Input:
        Keine (liest JSON-Body mit 'room' und optional 'action' ['open'|'download']).

    Was passiert:
        1. Prüfung / Validierung: Prüft, ob 'room' übergeben wurde; fängt doppeltes Öffnen über _active_player_room_keys() und _reserve_open_room() ab. Prüft via _probe_max_room_height() auf Mindestauflösung von 1080p/2K.
        2. Kernverarbeitung / Logik / Seiteneffekte: Führt im Embedded-Modus direkt die Callbacks _on_open_room bzw. _on_download_room aus; schreibt im Standalone-Modus atomar einen Inbox-Request via write_inbox_request().
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt 'status': 'ok' oder Fehlermeldungen bei ungültigen Eingaben/Auflösungen zurück; gibt im Fehlerfall Reservierungen frei.

    Output:
        Response: Flask-JSON-Response mit Status 'ok', 'already_active' oder 'resolution_not_supported'.
    """
    data, error = _request_json_object()
    if error:
        return error
    assert data is not None
    room = data.get("room")
    action = data.get("action", "open")  # 'open' or 'download'
    if room is None:
        return jsonify({"error": "Fehlender Room"}), 400

    # Duplikat-Schutz (gewuenscht vom Nutzer 2026-08-19): verhindert, dass
    # derselbe Room per Play-Button zweimal im Grid landet. Nutzt denselben
    # Heartbeat-Mechanismus wie der "Derzeit abgespielt"-Tab plus kurzer
    # In-Process-Guard gegen zwei schnelle Klicks vor dem naechsten Heartbeat.
    room_key: str | None = None
    if action == "open":
        room_key = _room_key(room)
        if room_key and room_key in _active_player_room_keys():
            return jsonify({"status": "already_active", "username": room_key})
        if room_key and not _reserve_open_room(room_key):
            return jsonify({"status": "already_active", "username": room_key})

        # Prüfe, ob mindestens 1080p oder 2K (1440p) verfügbar ist
        room_url = room.get("room_url") or (f"https://chaturbate.com/{room_key}/" if room_key else "")
        max_height = _probe_max_room_height(room_url)
        if max_height is not None and max_height < 1080:
            if room_key:
                _release_open_room(room_key)
            return jsonify({
                "status": "resolution_not_supported",
                "max_height": max_height,
                "username": room_key
            })

    if action == "download":
        source = room.get("download_source") or room.get("room_url")
    else:
        source = room.get("playback_source") or room.get("room_url")

    try:
        if action == "download" and _on_download_room is not None:
            _on_download_room(source, room)
        elif action == "open" and _on_open_room is not None:
            _on_open_room(source, room)
        else:
            # Kein In-Process-Callback verfuegbar (Web-UI laeuft in einem
            # eigenstaendigen Prozess, z.B. ueber "In eigenem Fenster oeffnen") —
            # der laufende Player konsumiert diese Datei per Poll-Zyklus
            # (_consume_pending_roomcards_web_request in player_download_mixin.py).
            write_inbox_request({"action": action, "room": room, "source": source})
    except Exception:
        if action == "open" and room_key:
            _release_open_room(room_key)
        raise
    return jsonify({"status": "ok"})


@app.route("/api/settings", methods=["GET"])
def get_settings():
    """Liefert die persistierten Filter- und Aktualisierungseinstellungen der Roomcards-Weboberfläche.

    Input:
        Keine (liest optionale Query-Parameter 'all' oder 'include_fetch_limit').

    Was passiert:
        1. Prüfung / Validierung: Lädt die aktuellen Einstellungen via load_app_settings().
        2. Kernverarbeitung / Logik / Seiteneffekte: Extrahiert Keywords, Tags, Tag-Modus, Refresh-Intervall und optional das Abruflimit.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Serialisiert die Einstellungen als JSON-Response.

    Output:
        Response: Flask-JSON-Response mit den konfigurierten Filterwerten.
    """
    settings = load_app_settings()
    res = {
        "roomcard_web_keywords": settings.get("roomcard_web_keywords", ""),
        "roomcard_web_tags": settings.get("roomcard_web_tags", []),
        "roomcard_web_tag_mode": settings.get("roomcard_web_tag_mode", "any"),
        "roomcard_refresh_interval_seconds": settings.get("roomcard_refresh_interval_seconds", 15),
    }
    if request.args.get("all") or request.args.get("include_fetch_limit"):
        res["roomcard_fetch_limit"] = settings.get("roomcard_fetch_limit", 90)
    return jsonify(res)


@app.route("/api/settings", methods=["POST"])
def update_settings():
    """Aktualisiert und speichert Filter- und Konfigurationswerte der Roomcards-Weboberfläche.

    Input:
        Keine (liest JSON-Body mit Konfigurationsfeldern wie Keywords, Tags, Tag-Modus etc.).

    Was passiert:
        1. Prüfung / Validierung: Liest JSON-Felder aus dem Request-Body aus und lädt bestehende Einstellungen.
        2. Kernverarbeitung / Logik / Seiteneffekte: Aktualisiert geänderte Werte und speichert die Konfiguration dauerhaft via save_app_settings().
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das aktualisierte Einstellungs-Wörterbuch als JSON-Antwort zurück.

    Output:
        Response: Flask-JSON-Response mit den neu gespeicherten Einstellungen.
    """
    data, error = _request_json_object()
    if error:
        return error
    assert data is not None
    current = load_app_settings()
    if "roomcard_web_keywords" in data:
        current["roomcard_web_keywords"] = data.get("roomcard_web_keywords")
    if "roomcard_web_tags" in data:
        current["roomcard_web_tags"] = data.get("roomcard_web_tags")
    if "roomcard_web_tag_mode" in data:
        current["roomcard_web_tag_mode"] = data.get("roomcard_web_tag_mode")
    if "roomcard_refresh_interval_seconds" in data:
        current["roomcard_refresh_interval_seconds"] = data.get("roomcard_refresh_interval_seconds")
    if "roomcard_fetch_limit" in data:
        current["roomcard_fetch_limit"] = data.get("roomcard_fetch_limit")
    saved = save_app_settings(current)
    res = {
        "roomcard_web_keywords": saved.get("roomcard_web_keywords", ""),
        "roomcard_web_tags": saved.get("roomcard_web_tags", []),
        "roomcard_web_tag_mode": saved.get("roomcard_web_tag_mode", "any"),
        "roomcard_refresh_interval_seconds": saved.get("roomcard_refresh_interval_seconds", 15),
    }
    if "roomcard_fetch_limit" in data:
        res["roomcard_fetch_limit"] = saved.get("roomcard_fetch_limit", 90)
    return jsonify(res)


@app.route("/api/download-dir", methods=["GET"])
def get_download_dir():
    """Liefert den Anzeigenamen des konfigurierten Download-Verzeichnisses und dessen Konfigurationsstatus.

    Input:
        Keine (HTTP-GET-Request).

    Was passiert:
        1. Prüfung / Validierung: Ermittelt das aktuelle Download-Verzeichnis über load_download_dir().
        2. Kernverarbeitung / Logik / Seiteneffekte: Vergleicht das Verzeichnis mit DEFAULT_DOWNLOAD_DIR und erzeugt einen datenschutzfreundlichen Anzeigenamen aus den letzten beiden Pfadsegmenten.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert 'basename' und boolesches 'configured' als JSON-Antwort zurück.

    Output:
        Response: Flask-JSON-Response mit 'basename' und 'configured'.
    """
    download_dir = load_download_dir()
    try:
        configured = download_dir.resolve() != DEFAULT_DOWNLOAD_DIR.resolve()
    except OSError:
        configured = download_dir != DEFAULT_DOWNLOAD_DIR
    parent_name = download_dir.parent.name
    display_name = f"{parent_name}/{download_dir.name}" if parent_name else download_dir.name
    return jsonify({"basename": display_name, "configured": bool(configured)})


@app.route("/api/download-dir", methods=["POST"])
def set_download_dir():
    """Setzt das Download-Verzeichnis anhand eines vom Benutzer angegebenen Pfads.

    Input:
        Keine (liest JSON-Body mit Feld 'path').

    Was passiert:
        1. Prüfung / Validierung: Prüft, ob 'path' vorhanden ist; löst Tilde und relative Pfade über expanduser() und resolve() auf.
        2. Kernverarbeitung / Logik / Seiteneffekte: Legt das Verzeichnis bei Bedarf mit mkdir(parents=True) an und speichert es via save_download_dir().
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt bei Erfolg den Basisnamen zurück; fängt OS-Fehler bei ungültigen Rechten ab und liefert HTTP 400.

    Output:
        Response: Flask-JSON-Response mit 'basename' und 'configured': True.
    """
    data, error = _request_json_object()
    if error:
        return error
    assert data is not None
    raw_path = str(data.get("path") or "").strip()
    if not raw_path:
        return jsonify({"error": "Fehlender Pfad"}), 400
    if "\x00" in raw_path or len(raw_path) > DOWNLOAD_PATH_MAX_LENGTH:
        return jsonify({"error": "Ungültiger Pfad"}), 400
    try:
        chosen = Path(raw_path).expanduser()
        if not chosen.is_absolute():
            return jsonify({"error": "Download-Pfad muss absolut sein"}), 400
        chosen = chosen.resolve()
        if chosen == Path(chosen.anchor):
            return jsonify({"error": "Dateisystemwurzel ist kein gültiges Download-Verzeichnis"}), 400
        chosen.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return jsonify({"error": f"Verzeichnis konnte nicht angelegt werden: {exc}"}), 400
    download_dir = save_download_dir(chosen)
    return jsonify({"basename": download_dir.name, "configured": True})


def _probe_max_room_height(room_url: str) -> int | None:
    """Ermittelt die maximale verfügbare Video-Höhe (z. B. 1440, 1080, 720) über die HLS-Master-Playlist.

    Input:
        room_url (str): Raum-URL auf Chaturbate.

    Was passiert:
        1. Prüfung / Validierung: Prüft, ob room_url vorhanden ist; liefert sonst None.
        2. Kernverarbeitung / Logik / Seiteneffekte: Löst über resolve_chaturbate_edge_hls() die HLS-Master-Playlist auf und ruft diese mit _default_fetch_hls() ab. Parst Varianten mit parse_hls_variants() und ermittelt die maximale vertikale Pixelauflösung.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert die maximale Höhe in Pixeln zurück oder None, falls keine Varianten verfügbar sind oder Fehler auftraten.

    Output:
        int | None: Maximale vertikale Auflösung in Pixeln oder None bei Fehlern.
    """
    if not room_url:
        return None
    try:
        from src.player.room_playback import resolve_chaturbate_edge_hls
        from src.roomcards.preview_stream import parse_hls_variants, _default_fetch_hls
        master_url = resolve_chaturbate_edge_hls(room_url)
        if not master_url:
            return None
        text = _default_fetch_hls(master_url)
        variants = parse_hls_variants(text, master_url)
        heights = [h for h, _ in variants if h > 0]
        return max(heights) if heights else None
    except Exception:
        return None


def _resolve_preview_target(room_id: str, target_height: int = 480) -> str:
    """Löst die Stream-URL für eine Roomcard-Vorschau auf.

    Input:
        room_id (str): Raumname oder Benutzername.
        target_height (int): Gewünschte Zielhöhe in Pixeln (Standard: 480).

    Was passiert:
        1. Prüfung / Validierung: Sucht zuerst in der bereits geladenen Roomlist und fragt nur bei einem Cache-Miss RoomlistClient ab; wirft LookupError, wenn der Raum nicht gefunden wird.
        2. Kernverarbeitung / Logik / Seiteneffekte: Ermittelt die HLS-Wiedergabequelle (playback_source oder per resolve_room_playback_source()); wirft ValueError bei fehlender Quelle.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Wählt über pick_preview_variant() mit kurzem Netzwerk-Timeout die passende Qualitätsvariante aus und gibt die resultierende URL zurück.

    Output:
        str: Die aufgelöste HLS-Stream-URL der Vorschauvariante.
    """
    target_room = None
    with _roomlist_cache_lock:
        for cached_rooms in reversed(tuple(_roomlist_cache.values())):
            target_room = next(
                (dict(room) for room in cached_rooms if _room_key(room) == room_id),
                None,
            )
            if target_room is not None:
                break

    if target_room is None:
        client = RoomlistClient(feed_url=None)
        rooms = client.fetch_rooms(keywords=room_id, limit=10)
        for room in rooms:
            if _room_key(room) == room_id:
                target_room = room
                break

    if target_room is None:
        raise LookupError("Room nicht gefunden")

    username = _room_key(target_room) or room_id
    playback_src = target_room.get("playback_source")
    raw_room_url = target_room.get("room_url")
    fallback_room_url = raw_room_url or (f"https://chaturbate.com/{username}/" if username else None)

    resolved_url = playback_src
    if not resolved_url or not str(resolved_url).lower().endswith(".m3u8"):
        target_url = fallback_room_url or playback_src
        if target_url:
            try:
                from src.player.room_playback import resolve_room_playback_source
                resolved_url = resolve_room_playback_source(target_url)
            except Exception:
                resolved_url = raw_room_url or playback_src
        else:
            resolved_url = raw_room_url or playback_src

    if not resolved_url:
        raise ValueError("Stream-URL nicht aufgelöst")

    return pick_preview_variant(
        resolved_url,
        target_height=target_height,
        timeout=PREVIEW_VARIANT_FETCH_TIMEOUT_SECONDS,
    )


@app.route("/preview/<room_id>")
def preview_stream(room_id: str):
    """MJPEG-Stream-Endpunkt für Roomcard-Vorschauen bei Mausberührung (Hover).

    Input:
        room_id (str): ID des gewünschten Vorschauraums aus dem URL-Pfad.

    Was passiert:
        1. Prüfung / Validierung: Bereinigt die Raum-ID und parst Qualitäts- sowie FPS-Parameter; löst die Stream-URL via _resolve_preview_target() auf.
        2. Kernverarbeitung / Logik / Seiteneffekte: Registriert den neuen JpegStreamer über PreviewStreamerGuard.set_active(), startet ihn und generiert in generate_mjpeg() periodisch Multipart-JPEG-Frames (boundary=frame).
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt eine Streaming-Response zurück; gibt im finally-Block den Streamer über PreviewStreamerGuard.release() frei.

    Output:
        Response: Flask-Response mit Content-Type 'multipart/x-mixed-replace; boundary=frame'.
    """
    room_id = str(room_id).strip().lower()
    if not room_id:
        return jsonify({"error": "Ungültige Room-ID"}), 400

    try:
        height_param = request.args.get("height", type=int)
        quality_param = (request.args.get("quality") or "").strip().lower()
        if quality_param in ("max", "high", "hd", "native") or height_param == 0 or (height_param is not None and height_param >= 1080):
            target_height = 0
        elif height_param is not None and height_param > 0:
            target_height = height_param
        else:
            target_height = 480

        try:
            resolved_url = _resolve_preview_target(room_id, target_height=target_height)
        except LookupError:
            return jsonify({"error": "Room nicht gefunden"}), 404
        except ValueError:
            return jsonify({"error": "Stream-URL nicht aufgelöst"}), 400

        import queue
        import time
        fps_param = request.args.get("fps", type=float)
        settings = load_app_settings()
        default_fps = float(settings.get("roomcard_preview_fps", 15.0))
        target_fps = fps_param if (fps_param is not None and fps_param > 0) else default_fps
        target_fps = max(1.0, min(30.0, target_fps))

        frame_queue = queue.Queue(maxsize=int(target_fps * 10))

        def on_frame(jpeg_bytes: bytes) -> None:
            """Puffert eingehende JPEG-Frames in der Übertragungs-Queue.

            Input:
                jpeg_bytes (bytes): Rohdaten des encodierten JPEG-Bildes.

            Was passiert:
                1. Prüfung / Validierung: Prüft, ob frame_queue voll ist.
                2. Kernverarbeitung / Logik / Seiteneffekte: Verwirft bei voller Queue das älteste Bild nicht-blockierend und fügt das neue Bild an.
                3. Abschluss / Rückgabe / Fehlerbehandlung: Hält den Puffer auf aktuellem Stand.

            Output:
                None: Keine Rückgabe.
            """
            if frame_queue.full():
                try:
                    frame_queue.get_nowait()
                except queue.Empty:
                    pass
            frame_queue.put(jpeg_bytes)

        streamer = JpegStreamer(resolved_url, on_frame=on_frame, fps=target_fps)
        PreviewStreamerGuard.set_active(streamer, room_id)
        streamer.start()

        def generate_mjpeg():
            """Generiert den Multipart-MJPEG-HTTP-Byte-Stream für die Vorschauanzeige im Browser.

            Input:
                Keine.

            Was passiert:
                1. Prüfung / Validierung: Berechnet das Frame-Intervall anhand von target_fps.
                2. Kernverarbeitung / Logik / Seiteneffekte: Liest kontinuierlich JPEG-Bilder aus der Queue, drosselt auf die Zielbildrate und yielded Multipart-Frame-Header samt Bildbytes.
                3. Abschluss / Rückgabe / Fehlerbehandlung: Bricht bei 10 Sekunden Inaktivität ab und gibt im finally-Block den Streamer via PreviewStreamerGuard.release() frei.

            Output:
                Iterator[bytes]: Datenstrom von Multipart-JPEG-Bytes.
            """
            try:
                frame_interval = 1.0 / target_fps
                next_frame_time = time.time()
                timeout_count = 0
                max_timeout_cycles = int(10 / 0.2)  # ~10 Sekunden ohne frames = Stop

                while True:
                    try:
                        jpeg_data = frame_queue.get(timeout=0.2)
                        timeout_count = 0
                    except queue.Empty:
                        timeout_count += 1
                        if timeout_count > max_timeout_cycles:
                            break
                        continue

                    now = time.time()
                    sleep_time = next_frame_time - now
                    if sleep_time > 0:
                        time.sleep(sleep_time)

                    yield b"--frame\r\n"
                    yield b"Content-Type: image/jpeg\r\n"
                    yield b"Content-Length: " + str(len(jpeg_data)).encode() + b"\r\n\r\n"
                    yield jpeg_data
                    yield b"\r\n"

                    # Aktualisiere Zielzeit für den nächsten Frame
                    next_frame_time = max(time.time(), next_frame_time) + frame_interval
            finally:
                PreviewStreamerGuard.release(streamer)

        return Response(
            generate_mjpeg(),
            mimetype="multipart/x-mixed-replace; boundary=frame"
        )

    except Exception as e:
        return jsonify({"error": f"Preview-Stream fehlgeschlagen: {e}"}), 500


@app.route("/preview-tab/<room_id>")
def preview_tab(room_id: str):
    """Zeigt die Live-Vorschau in einem nativen Video-Element."""
    room_id = str(room_id).strip().lower()
    if not room_id:
        return jsonify({"error": "Ungültige Room-ID"}), 400

    video_src = escape(
        f"/preview-video/{quote(room_id, safe='')}?quality=max",
        quote=True,
    )
    title = escape(room_id)
    page = f"""<!doctype html>
<html lang="de">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Live-Vorschau: {title}</title>
  <style>
    html, body {{ width: 100%; height: 100%; margin: 0; background: #000; }}
    video {{ display: block; width: 100%; height: 100%; object-fit: contain; }}
  </style>
</head>
<body>
  <video src="{video_src}" id="preview-video" autoplay muted controls playsinline preload="auto" aria-label="Live-Vorschau für {title}"></video>
  <p id="preview-status" role="status" aria-live="polite" style="position:fixed;left:12px;bottom:12px;margin:0;padding:6px 9px;color:#fff;background:rgba(0,0,0,.7);font:14px sans-serif;">Vorschau wird gestartet...</p>
  <script>
    (() => {{
      const video = document.getElementById('preview-video');
      const status = document.getElementById('preview-status');
      let retryCount = 0;
      const setStatus = (text, isError = false) => {{
        status.textContent = text;
        status.style.color = isError ? '#fca5a5' : '#fff';
      }};
      const start = () => {{
        video.load();
        const playPromise = video.play();
        if (playPromise && typeof playPromise.catch === 'function') {{
          playPromise.catch(() => setStatus('Vorschau konnte nicht automatisch gestartet werden. Bitte Wiedergabe anklicken.', true));
        }}
      }};
      video.addEventListener('loadedmetadata', () => setStatus('Vorschau wird geladen...'));
      video.addEventListener('canplay', () => setStatus('Vorschau bereit'));
      video.addEventListener('playing', () => setStatus('Vorschau läuft'));
      video.addEventListener('error', () => {{
        if (retryCount < 1) {{
          retryCount += 1;
          setStatus('Vorschau wird erneut versucht...');
          window.setTimeout(start, 250);
        }} else {{
          setStatus('Vorschau konnte nicht geladen werden.', true);
        }}
      }});
      start();
    }})();
  </script>
</body>
</html>"""
    return Response(
        page,
        mimetype="text/html",
        headers={"Cache-Control": "no-store"},
    )


@app.route("/preview-video/<room_id>")
def preview_video_stream(room_id: str):
    """fMP4-Video-Stream-Endpunkt (H.264 Direct-Copy ohne Re-Encoding) für Video-Vorschau.

    Input:
        room_id (str): ID des gewünschten Vorschauraums aus dem URL-Pfad.

    Was passiert:
        1. Prüfung / Validierung: Prüft room_id, wertet Parameter für Höhe und Qualität aus und löst die Stream-URL via _resolve_preview_target() auf.
        2. Kernverarbeitung / Logik / Seiteneffekte: Startet einen Mp4CopyStreamer, registriert ihn beim PreviewStreamerGuard und streamt über generate_mp4() fortlaufende fMP4-Videochunks.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert eine Streaming-Response mit MIME-Type 'video/mp4' zurück und gibt den Streamer im finally-Block zuverlässig frei.

    Output:
        Response: Flask-Response mit Content-Type 'video/mp4'.
    """
    room_id = str(room_id).strip().lower()
    if not room_id:
        return jsonify({"error": "Ungültige Room-ID"}), 400

    try:
        height_param = request.args.get("height", type=int)
        quality_param = (request.args.get("quality") or "").strip().lower()
        if quality_param in ("max", "high", "hd", "native") or height_param == 0 or (height_param is not None and height_param >= 1080):
            target_height = 0  # 0 bedeutet höchste/maximale Auflösung
        elif height_param is not None and height_param > 0:
            target_height = height_param
        else:
            # Wenn direkt ohne URL-Parameter aufgerufen (z.B. neuer Tab), Standard auf max/HD setzen
            target_height = 0

        try:
            resolved_url = _resolve_preview_target(room_id, target_height=target_height)
        except LookupError:
            return jsonify({"error": "Room nicht gefunden"}), 404
        except ValueError:
            return jsonify({"error": "Stream-URL nicht aufgelöst"}), 400

        chunk_queue = queue.Queue(maxsize=50)
        stream_closed = threading.Event()

        def on_chunk(chunk_bytes: bytes) -> None:
            """Sammelt fragmentierte MP4-Videochunks verlustfrei in der FIFO-Warteschlange.

            Input:
                chunk_bytes (bytes): Fragmentierter MP4-Datenblock von ffmpeg.

            Was passiert:
                1. Prüfung / Validierung: Wartet, falls chunk_queue voll ist, bis Platz verfügbar wird.
                2. Kernverarbeitung / Logik / Seiteneffekte: Übergibt die Bytes in Reihenfolge, ohne MP4-Fragmente zu verwerfen.
                3. Abschluss / Rückgabe / Fehlerbehandlung: Beendet das Warten, wenn der Client den Stream geschlossen hat.

            Output:
                None: Keine Rückgabe.
            """
            _enqueue_mp4_preview_chunk(chunk_queue, chunk_bytes, stream_closed)

        streamer = Mp4CopyStreamer(resolved_url, on_frame=on_chunk)
        PreviewStreamerGuard.set_active(streamer, room_id)
        streamer.start()

        def generate_mp4():
            """Generiert den fortlaufenden fragmentierten MP4-Bytestream für den HTTP-Client.

            Input:
                Keine.

            Was passiert:
                1. Prüfung / Validierung: Überwacht Chunks in chunk_queue mit einem kurzen Timeout von 200 ms.
                2. Kernverarbeitung / Logik / Seiteneffekte: Yielded jeden empfangenen MP4-Chunk direkt an den HTTP-Client.
                3. Abschluss / Rückgabe / Fehlerbehandlung: Beendet die Übertragung nach ca. 10 Sekunden Inaktivität und gibt im finally-Block den Streamer über PreviewStreamerGuard.release() frei.

            Output:
                Iterator[bytes]: Fortlaufender Datenstrom von Video-Chunks.
            """
            try:
                timeout_count = 0
                max_timeout = 50  # ~10s
                while True:
                    try:
                        chunk = chunk_queue.get(timeout=0.2)
                        timeout_count = 0
                    except queue.Empty:
                        timeout_count += 1
                        if timeout_count > max_timeout:
                            break
                        continue
                    yield chunk
            finally:
                stream_closed.set()
                PreviewStreamerGuard.release(streamer)

        return Response(
            generate_mp4(),
            mimetype="video/mp4"
        )

    except Exception as e:
        return jsonify({"error": f"Video-Preview fehlgeschlagen: {e}"}), 500


@app.route("/api/window-size", methods=["GET"])
def get_window_size():
    """Liefert die gespeicherten Fensterdimensionen für die Roomcards-Web-Ansicht.

    Input:
        Keine (HTTP-GET-Request).

    Was passiert:
        1. Prüfung / Validierung: Liest die Einstellungen über load_app_settings().
        2. Kernverarbeitung / Logik / Seiteneffekte: Extrahiert 'roomcard_window_width' (Standard 1280) und 'roomcard_window_height' (Standard 900).
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt die Dimensionen als JSON-Objekt zurück.

    Output:
        Response: Flask-JSON-Response mit den Schlüsseln 'width' und 'height'.
    """
    settings = load_app_settings()
    return jsonify({
        "width": settings.get("roomcard_window_width", 1280),
        "height": settings.get("roomcard_window_height", 900),
    })


@app.route("/api/window-size", methods=["POST"])
def set_window_size():
    """Speichert die neuen Fensterdimensionen der Roomcards-Ansicht nach Validierung.

    Input:
        Keine (liest JSON-Body mit 'width' und/oder 'height').

    Was passiert:
        1. Prüfung / Validierung: Validiert Breite (mindestens 800px) und Höhe (mindestens 600px); liefert HTTP 400 bei Unterschreitung.
        2. Kernverarbeitung / Logik / Seiteneffekte: Lädt die Einstellungen, aktualisiert Fensterbreite und -höhe und sichert sie via save_app_settings().
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt die gespeicherten Abmessungen und 'saved': True als JSON-Response zurück.

    Output:
        Response: Flask-JSON-Response mit 'width', 'height' und 'saved'.
    """
    try:
        data, error = _request_json_object()
        if error:
            return error
        assert data is not None
        if "width" not in data and "height" not in data:
            return jsonify({"error": "Breite oder Höhe erforderlich"}), 400

        dimensions = {}
        for field, (minimum, maximum) in WINDOW_SIZE_LIMITS.items():
            value = data.get(field)
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, int):
                return jsonify({"error": f"Ungültige {field}"}), 400
            if not minimum <= value <= maximum:
                return jsonify({
                    "error": f"{field.capitalize()} muss zwischen {minimum}px und {maximum}px liegen"
                }), 400
            dimensions[field] = value
        
        settings = load_app_settings()
        if "width" in dimensions:
            settings["roomcard_window_width"] = dimensions["width"]
        if "height" in dimensions:
            settings["roomcard_window_height"] = dimensions["height"]
        
        save_app_settings(settings)
        return jsonify({
            "width": settings.get("roomcard_window_width", 1280),
            "height": settings.get("roomcard_window_height", 900),
            "saved": True,
        })
    except (ValueError, TypeError) as e:
        return jsonify({"error": f"Ungueltige Eingabe: {e}"}), 400
    except Exception as e:
        return jsonify({"error": f"Fenstergroesse speichern fehlgeschlagen: {e}"}), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8765, debug=False, threaded=True)
