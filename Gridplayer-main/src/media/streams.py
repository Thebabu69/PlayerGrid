from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urljoin

import httpx

from media.backend import is_hls_url


@dataclass(frozen=True)
class HlsVariant:
    url: str
    label: str
    bandwidth: int | None
    resolution: str | None
    has_external_audio: bool


@dataclass(frozen=True)
class StreamInspection:
    summary: str
    variants: list[HlsVariant]


def _attribute_list(value: str) -> dict[str, str]:
    """Parse comma-delimited HLS attributes while respecting quoted values."""
    result: dict[str, str] = {}
    current: list[str] = []
    quoted = False
    parts: list[str] = []
    for char in value:
        if char == '"':
            quoted = not quoted
        if char == "," and not quoted:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    if current:
        parts.append("".join(current))
    for part in parts:
        key, separator, raw = part.partition("=")
        if separator:
            result[key.strip().upper()] = raw.strip().strip('"')
    return result


def parse_hls_master(text: str, manifest_url: str) -> list[HlsVariant]:
    lines = [line.strip() for line in text.splitlines()]
    variants: list[HlsVariant] = []
    pending: dict[str, str] | None = None
    for line in lines:
        if line.startswith("#EXT-X-STREAM-INF:"):
            pending = _attribute_list(line.partition(":")[2])
        elif line and not line.startswith("#") and pending is not None:
            resolution = pending.get("RESOLUTION")
            bandwidth = None
            try:
                bandwidth = int(pending.get("AVERAGE-BANDWIDTH") or pending.get("BANDWIDTH", ""))
            except ValueError:
                pass
            pieces = [resolution or "Auflösung unbekannt"]
            if bandwidth:
                pieces.append(f"{bandwidth // 1000} kbit/s")
            if pending.get("CODECS"):
                codecs = pending["CODECS"].replace('"', "")
                pieces.append(codecs)
            external_audio = "AUDIO" in pending
            if external_audio:
                pieces.append("separate Tonspur")
            variants.append(
                HlsVariant(
                    url=urljoin(manifest_url, line),
                    label=" · ".join(pieces),
                    bandwidth=bandwidth,
                    resolution=resolution,
                    has_external_audio=external_audio,
                )
            )
            pending = None
    return sorted(variants, key=lambda item: (item.bandwidth or 0, item.resolution or ""), reverse=True)


async def inspect_stream_url(url: str) -> StreamInspection:
    """Inspect HLS manifests, or report basic HTTP metadata for a direct URL."""
    if is_hls_url(url):
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
            response = await client.get(url)
            response.raise_for_status()
        body = response.text
        if "#EXTM3U" not in body[:2048]:
            raise ValueError("Die URL endet auf .m3u8, enthält aber keine gültige HLS-Wiedergabeliste.")
        variants = parse_hls_master(body, str(response.url))
        if variants:
            if any(variant.has_external_audio for variant in variants):
                summary = (
                    f"HLS-Masterplaylist mit {len(variants)} Qualitätsstufen und separater Tonspur. "
                    "Die Masterplaylist bleibt als Quelle erhalten, damit Bild und Ton gemeinsam gewählt werden; "
                    "Qualität bestimmt der Player adaptiv."
                )
            else:
                summary = (
                    f"HLS-Masterplaylist mit {len(variants)} Qualitätsstufen. "
                    "Eine Variante kann direkt geöffnet werden."
                )
            return StreamInspection(summary, variants)
        return StreamInspection(
            "HLS-Medienplaylist ohne Qualitätsauswahl. Die Qualität wird von der Playlist bzw. dem Player bestimmt.",
            [],
        )

    try:
        async with httpx.AsyncClient(timeout=12, follow_redirects=True) as client:
            response = await client.head(url)
            response.raise_for_status()
        content_type = response.headers.get("content-type", "unbekannt").split(";", 1)[0]
        if content_type in {"text/html", "application/xhtml+xml"}:
            return StreamInspection(
                "Die URL zeigt auf eine Webseite, nicht direkt auf eine Mediendatei. "
                "Eingebettete Streams werden nicht automatisch extrahiert.",
                [],
            )
        length = response.headers.get("content-length")
        details = f"HTTP-Medienquelle · Typ: {content_type}"
        if length and length.isdigit():
            details += f" · Größe: {int(length) / (1024 * 1024):.1f} MB"
        return StreamInspection(details + ". Auflösung: automatische Auswahl durch Player/Server.", [])
    except httpx.HTTPError:
        return StreamInspection(
            "Direkte HTTP(S)-Quelle. Server-Metadaten sind nicht verfügbar; Auflösung wählt der Player/Server.",
            [],
        )
