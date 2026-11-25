"""HLS Stream Resolver für PlayerGrid.

Kapselt das Abrufen von Master-Playlists (.m3u8), das Parsen von STREAM-INF-Varianten,
die Filterung nach Mindestauflösung (z. B. 1080p) und die Auswahl der besten Bandbreite.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any
from urllib.parse import urljoin, urlparse

if TYPE_CHECKING:
    from src.player.player_grid import PlayerGridFlet

logger = logging.getLogger(__name__)


class HlsStreamResolver:
    """Löst HLS-Master-Playlists in die optimale Varianten-Stream-URL auf."""

    def __init__(self, host: PlayerGridFlet | Any = None) -> None:
        """Initialisiert den HlsStreamResolver mit einer optionalen Host-Instanz."""
        self.host = host

    def resolve_playback_source(self, src: str) -> str:
        """Löst Playlists oder Spezialquellen bei Bedarf in direkt abspielbare Stream-URIs auf.

        Input:
            src (str): Quell-URL oder Pfad.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob es sich um eine HTTP/HTTPS-URL mit .m3u8-Endung handelt.
            2. Kernverarbeitung / Logik: Ruft bei HLS-Quellen resolve_hls_master_playlist zur Variantenwahl auf.
            3. Abschluss / Rückgabe: Gibt die aufgelöste URL oder die unveränderte Quelle zurück.

        Output:
            str: Abspielbare Medien-URL.
        """
        if not src.startswith("http://") and not src.startswith("https://"):
            return src
        if not urlparse(src).path.lower().endswith(".m3u8"):
            return src
        return self.resolve_hls_master_playlist(src)

    def resolve_hls_master_playlist(self, src: str) -> str:
        """Ermittelt bei HLS-Master-Playlists die bestmögliche Stream-Varianten-URL.

        Input:
            src (str): URL der HLS-Master-Playlist.

        Was passiert:
            1. Prüfung / Validierung: Lädt die Playlist herunter und prüft auf separate Audio-Streams.
            2. Kernverarbeitung / Logik: Parst STREAM-INF-Einträge, filtert nach minimaler Höhe (1080p)
               und wählt die Variante mit der höchsten Bandbreite aus.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt die beste Varianten-URL zurück oder wirft RuntimeError,
               falls keine qualifizierten Streams vorliegen.

        Output:
            str: URL der ausgewählten Stream-Variante.
        """
        from .media_utils import parse_m3u8_stream_inf

        if src.startswith("file://"):
            return src
        from src.runtime.settings import DEFAULT_USER_AGENT
        from src.player import player_sources_mixin as psm
        request = psm.Request(src, headers={"User-Agent": DEFAULT_USER_AGENT})

        try:
            with psm.urlopen(request, timeout=2.5) as response:
                charset = response.headers.get_content_charset() or "utf-8"
                text = response.read().decode(charset, errors="replace")
        except (OSError, ValueError):
            return src
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        has_separate_audio = any("#EXT-X-MEDIA:TYPE=AUDIO" in l for l in lines)

        # Mindestauflösung aus app_settings laden (default: 1080)
        app_settings = getattr(self.host, "app_settings", None) if self.host else None
        min_height = int(
            (app_settings or {}).get("min_stream_height", 1080) or 1080
        )

        best_variant_url = src
        best_bandwidth = -1

        # Alle qualifizierten Varianten sammeln
        qualified_urls: list[tuple[int, int, str]] = []  # (height, bandwidth, url)
        for index, line in enumerate(lines):
            if not line.startswith("#EXT-X-STREAM-INF:"):
                continue
            attrs = parse_m3u8_stream_inf(line)
            try:
                bandwidth = int(attrs.get("BANDWIDTH", "0") or 0)
            except ValueError:
                bandwidth = 0
            if index + 1 >= len(lines) or lines[index + 1].startswith("#"):
                continue
            resolution = attrs.get("RESOLUTION", "")
            height = 0
            if "x" in resolution:
                try:
                    height = int(resolution.split("x")[1])
                except ValueError:
                    height = 0
            candidate_url = urljoin(src, lines[index + 1])
            qualified_urls.append((height, bandwidth, candidate_url))

        if not qualified_urls:
            return best_variant_url

        # Nur Varianten >= Mindestauflösung zulassen (FA-PL-12c: kein Sub-1080p-Fallback)
        filtered = [
            (h, bw, url) for h, bw, url in qualified_urls
            if h == 0 or h >= min_height
        ]
        if not filtered:
            raise RuntimeError(
                "Stream nicht verfügbar: Es werden nur 1080p und 2K (1440p) unterstützt."
            )
        if has_separate_audio:
            return src
        candidates = filtered

        # Höchste Bandbreite unter den Kandidaten wählen
        for height, bandwidth, candidate_url in candidates:
            if bandwidth >= best_bandwidth:
                best_bandwidth = bandwidth
                best_variant_url = candidate_url

        return best_variant_url
