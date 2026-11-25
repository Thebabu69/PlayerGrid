from __future__ import annotations

import re
import asyncio
from dataclasses import dataclass
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from .core import STRIPCHAT_ROOM_URL_RE, XHAMSTER_LIVE_ROOM_URL_RE, is_command_available

ROOM_URL_RE = re.compile(r"^https?://(www\.)?chaturbate\.com/[^/]+/?$")
DIRECT_MEDIA_SUFFIXES = (".mp4", ".mkv", ".ts", ".webm", ".mp3", ".aac", ".m4a")
SOURCE_TYPE_LABELS = {
    "chaturbate_room": "Site-URL",
    "stripchat_room": "Stripchat-Live",
    "xhamster_live_room": "xHamster-Live",
    "direct_media": "Direkt",
    "hls_master": "HLS-Master",
    "hls_media": "HLS-Media",
    "hls_playlist": "HLS-Playlist",
    "http_url": "Site-URL",
    "local_file": "Datei",
    "unsupported": "Unbekannt",
    "video_dl_host": "Video-Anbieter",
}


@dataclass(frozen=True)
class DownloadStrategy:
    """Beschreibt Runner, Quellentyp und benötigte Werkzeuge eines Downloads.

    Attribute:
        kind (str): Interner Klassifikationsschlüssel des Quellentyps (z. B. 'hls_master', 'chaturbate_room').
        runner (str | None): Ausführender Download-Runner ('video_dl', 'dl_cb' oder None).
        required_tools (tuple[str, ...]): Namen externer CLI-Tools (z. B. 'yt-dlp', 'ffmpeg').
        requirement_hints (tuple[str, ...]): Zusätzliche Hinweise zu Voraussetzungen und Headern.
    """

    kind: str
    runner: str | None
    required_tools: tuple[str, ...]
    requirement_hints: tuple[str, ...] = ()


def load_playlist_text(url: str, timeout: int = 15) -> str:
    """Lädt den Text einer M3U8-Playlist mit konfigurierbarem Timeout herunter.

    Input:
        url (str): M3U8-URL der herunterzuladenden Playlist.
        timeout (int): Verbindungs- und Lese-Timeout in Sekunden (Standard: 15).

    Was passiert:
        1. Importieren des Standard-User-Agents und Aufbau eines `Request`-Objekts mit entsprechenden Headern.
        2. Öffnen der Netzwerkverbindung via `urlopen` innerhalb des Timeout-Fensters.
        3. Auslesen des Zeichensatzes aus den Headern (Fallback auf 'utf-8').
        4. Dekodieren des Antwort-Bytestreams in einen String mit Fehlertoleranz ('replace').

    Output:
        str: Textinhalt der M3U8-Playlist.
    """
    from src.runtime.settings import DEFAULT_USER_AGENT
    request = Request(url, headers={"User-Agent": DEFAULT_USER_AGENT})
    with urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


_load_playlist_text = load_playlist_text


def classify_url(url: str) -> str:
    """Klassifiziert eine Quellen-URL anhand von Host, Schema und Playlist-Inhalt für die Download-Strategie.

    Input:
        url (str): Zu klassifizierende Quell-URL.

    Was passiert:
        1. Regex-Abgleich auf unterstützte Live-Room-URLs (Chaturbate, Stripchat, xHamster).
        2. Parsen von URL-Schema und Pfad; Erkennung lokaler Dateien ('file') oder nicht-HTTP-Schemas ('unsupported').
        3. Prüfung auf M3U8-Endung: Herunterladen der Playlist via `_load_playlist_text` zur Unterscheidung von 'hls_master' (`#EXT-X-STREAM-INF`) und 'hls_media'.
        4. Prüfung auf bekannte direkte Medienendungen ('direct_media') oder Fallback auf 'http_url'.

    Output:
        str: Interner Klassifikationsbezeichner (z. B. 'chaturbate_room', 'hls_master', 'direct_media').
    """
    if ROOM_URL_RE.match(url):
        return "chaturbate_room"
    if STRIPCHAT_ROOM_URL_RE.match(url):
        return "stripchat_room"
    if XHAMSTER_LIVE_ROOM_URL_RE.match(url):
        return "xhamster_live_room"

    parsed = urlparse(url)
    if parsed.scheme == "file":
        return "local_file"
    if parsed.scheme not in {"http", "https"}:
        return "unsupported"

    path = parsed.path.lower()
    if path.endswith(".m3u8"):
        try:
            text = _load_playlist_text(url)
        except (OSError, ValueError):
            return "hls_playlist"
        if "#EXT-X-STREAM-INF" in text:
            return "hls_master"
        return "hls_media"

    if path.endswith(DIRECT_MEDIA_SUFFIXES):
        return "direct_media"

    return "http_url"


def classify_display_source(url: str, resolved_url: str | None = None) -> str:
    """Bestimmt den Quellentyp für die UI-Anzeige, optional unter Berücksichtigung der aufgelösten Stream-URL.

    Input:
        url (str): Ursprüngliche Quell-URL.
        resolved_url (str | None): Optional aufgelöste Ziel-URL (z. B. nach Redirects oder Master-Resolution).

    Was passiert:
        1. Schneller Regex-Abgleich auf bekannte Live-Plattformen (Chaturbate, Stripchat, xHamster).
        2. Schema-Prüfung auf Dateisystem- oder Nicht-HTTP-Pfade.
        3. Bei M3U8-Dateien: Differenzierung zwischen 'hls_master' und 'hls_media' über `resolved_url` ohne Netzwerkabruf, oder Fallback auf `classify_url`.
        4. Erkennung direkter Mediendateien oder allgemeiner HTTP-URLs.

    Output:
        str: Klassifikationsbezeichner für die Benutzeroberfläche.
    """
    if ROOM_URL_RE.match(url):
        return "chaturbate_room"
    if STRIPCHAT_ROOM_URL_RE.match(url):
        return "stripchat_room"
    if XHAMSTER_LIVE_ROOM_URL_RE.match(url):
        return "xhamster_live_room"

    parsed = urlparse(url)
    if parsed.scheme == "file":
        return "local_file"
    if parsed.scheme not in {"http", "https"}:
        return "unsupported"

    path = parsed.path.lower()
    if path.endswith(".m3u8"):
        if resolved_url is not None:
            return "hls_master" if resolved_url != url else "hls_media"
        return classify_url(url)
    if path.endswith(DIRECT_MEDIA_SUFFIXES):
        return "direct_media"
    return "http_url"


LIVE_RECORDABLE_KINDS = {
    "chaturbate_room",
    "stripchat_room",
    "xhamster_live_room",
    "hls_master",
    "hls_media",
    "hls_playlist",
    "http_url",
}


def is_live_recordable_source(url: str, resolved_url: str | None = None) -> bool:
    """Prüft, ob die gegebene Quelle ein aufzeichenbarer Live-Stream ist.

    Input:
        url (str): Quell-URL des Mediums.
        resolved_url (str | None): Optional bereits aufgelöste Ziel-URL.

    Was passiert:
        1. Bestimmung des Quellen-Klassifikationsschlüssels über `classify_display_source`.
        2. Abgleich des Typs mit der Menge `LIVE_RECORDABLE_KINDS`.
        3. Rückgabe von True bei Übereinstimmung, andernfalls False.

    Output:
        bool: True, wenn die Quelle als Live-Stream aufgenommen werden kann, sonst False.
    """
    return classify_display_source(url, resolved_url=resolved_url) in LIVE_RECORDABLE_KINDS


def source_type_label(kind: str) -> str:
    """Liefert die lesbare deutsche Bezeichnung für eine Stream- oder Quellenkategorie.

    Input:
        kind (str): Interner Klassifikationsschlüssel (z. B. 'chaturbate_room', 'direct_media').

    Was passiert:
        1. Nachschlagen des Schlüssels im Mapping `SOURCE_TYPE_LABELS`.
        2. Rückgabe des Labels oder 'Unbekannt' als Fallback.

    Output:
        str: Deutsche Anzeigebezeichnung der Quellenkategorie.
    """
    return SOURCE_TYPE_LABELS.get(kind, "Unbekannt")


def describe_source_type(url: str, resolved_url: str | None = None) -> tuple[str, str]:
    """Liefert ein Tupel aus internem Typkürzel und lesbarer deutscher Bezeichnung für eine URL.

    Input:
        url (str): Quell-URL des Mediums.
        resolved_url (str | None): Optional bereits aufgelöste Ziel-URL.

    Was passiert:
        1. Klassifizierung der URL mittels `classify_display_source`.
        2. Übersetzung des Typs in die deutsche Benennung über `source_type_label`.
        3. Rückgabe beider Werte als 2-Tupel.

    Output:
        tuple[str, str]: Paar bestehend aus (interner_typ, deutsches_label).
    """
    kind = classify_display_source(url, resolved_url=resolved_url)
    return kind, source_type_label(kind)


def get_download_strategy(url: str) -> DownloadStrategy:
    """Ermittelt die passende Download-Strategie samt benötigter Tools für eine Quell-URL.

    Input:
        url (str): Zu untersuchende Medien- oder Stream-URL.

    Was passiert:
        1. Klassifizierung der URL über `classify_url`.
        2. Zuweisung des spezifischen Runners: 'dl_cb' für Chaturbate/Stripchat/xHamster (erfordert yt-dlp und ffmpeg).
        3. Zuweisung von 'video_dl' für 'hls_master' oder bei Registrierung in `get_host_adapter`.
        4. Zuweisung von Fallbacks für allgemeine Medien, lokale Dateien oder nicht unterstützte URLs.
        5. Erstellung und Rückgabe der unveränderlichen `DownloadStrategy`-Instanz.

    Output:
        DownloadStrategy: Strategieobjekt mit Runner, Toolanforderungen und Hinweisen.
    """
    kind = classify_url(url)
    if kind == "chaturbate_room":
        return DownloadStrategy(
            kind=kind,
            runner="dl_cb",
            required_tools=("yt-dlp", "ffmpeg"),
            requirement_hints=(
                "Referer-Header werden fuer Chaturbate automatisch gesetzt.",
            ),
        )
    if kind == "stripchat_room":
        return DownloadStrategy(
            kind=kind,
            runner="dl_cb",
            required_tools=("yt-dlp", "ffmpeg"),
            requirement_hints=(
                "Die Room-Seite wird zur aktuellen HLS-Playlist aufgelöst.",
            ),
        )
    if kind == "xhamster_live_room":
        return DownloadStrategy(
            kind=kind,
            runner="dl_cb",
            required_tools=("yt-dlp", "ffmpeg"),
            requirement_hints=(
                "Die Room-Seite wird zur aktuellen HLS-Playlist aufgelöst.",
            ),
        )
    if kind == "hls_master":
        return DownloadStrategy(
            kind=kind,
            runner="video_dl",
            required_tools=(),
            requirement_hints=(
                "Chunk-basierter HLS-Download mit Resume-Unterstützung.",
            ),
        )
    if kind in {"hls_media", "hls_playlist", "direct_media", "http_url"}:
        from .video_dl.extractor import get_host_adapter

        if get_host_adapter(url) is not None:
            return DownloadStrategy(
                kind="video_dl_host",
                runner="video_dl",
                required_tools=(),
                requirement_hints=(
                    "Provider-spezifischer Download ueber video_dl-HostAdapter.",
                ),
            )
        return DownloadStrategy(
            kind=kind,
            runner="dl_cb",
            required_tools=("yt-dlp", "ffmpeg"),
            requirement_hints=(
                "Je nach Quelle koennen Header oder Cookies erforderlich sein.",
            ),
        )
    if kind == "local_file":
        return DownloadStrategy(kind=kind, runner=None, required_tools=())
    return DownloadStrategy(
        kind=kind,
        runner=None,
        required_tools=(),
        requirement_hints=(
            "Quelle konnte keiner bekannten Download-Strategie zugeordnet werden.",
        ),
    )


async def get_download_strategy_async(url: str) -> DownloadStrategy:
    """Asynchrone Variante von get_download_strategy, die Netzwerk-I/O in einem Thread-Pool ausführt.

    Input:
        url (str): Zu analysierende Quell-URL.

    Was passiert:
        1. Abrufen der aktuellen Ereignisschleife (`asyncio.get_event_loop`).
        2. Auslagerung des blockierenden Aufrufs `get_download_strategy` in den Standard-Executor.
        3. Asynchrones Warten auf das Ergebnis und Rückgabe der Strategie.

    Output:
        DownloadStrategy: Ermitteltes DownloadStrategy-Objekt.
    """
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, get_download_strategy, url)


def missing_tools(strategy: DownloadStrategy) -> list[str]:
    """Ermittelt alle für die gewählte Strategie erforderlichen Tools, die derzeit im System fehlen.

    Input:
        strategy (DownloadStrategy): Zu überprüfende Download-Strategie.

    Was passiert:
        1. Iteration über alle in `strategy.required_tools` deklarierten Befehlsnamen.
        2. Überprüfung der Systemverfügbarkeit jedes Tools mittels `is_command_available`.
        3. Zusammenstellung und Rückgabe einer Liste aller nicht auffindbaren Tools.

    Output:
        list[str]: Liste fehlender CLI-Werkzeugnamen.
    """
    return [tool for tool in strategy.required_tools if not is_command_available(tool)]


def format_strategy_report(strategy: DownloadStrategy, missing: list[str]) -> str:
    """Formatiert einen zusammenfassenden einzeiligen Statusbericht über Strategie, Tools und Voraussetzungen.

    Input:
        strategy (DownloadStrategy): Ausgewertete Download-Strategie.
        missing (list[str]): Liste der auf dem System fehlenden CLI-Tools.

    Was passiert:
        1. Aufbau von Basis-Informationsblöcken mit Typ-Label und Strategiename.
        2. Ergänzung erforderlicher Tools und Liste fehlender Werkzeuge, falls vorhanden.
        3. Anhängen etwaiger Hinweistexte aus `strategy.requirement_hints`.
        4. Verbindung aller Segmente mit Trennzeichen ' | '.

    Output:
        str: Formatierter, lesbarer Statusbericht für UI oder Logging.
    """
    parts = [
        f"Typ: {source_type_label(strategy.kind)}",
        f"Downloadstrategie: {strategy.kind}",
    ]
    if strategy.required_tools:
        parts.append(f"Tools: {', '.join(strategy.required_tools)}")
    if missing:
        parts.append(f"Fehlt: {', '.join(missing)}")
    if strategy.requirement_hints:
        parts.extend(strategy.requirement_hints)
    return " | ".join(parts)
