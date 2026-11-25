from __future__ import annotations

import asyncio
import os
import re
from collections.abc import Callable
from pathlib import Path
from urllib.parse import unquote, urlparse

import httpx

from media.backend import is_hls_url


ProgressCallback = Callable[[int, int | None], None]


async def is_hls_vod_url(url: str) -> bool:
    """Return whether an HLS media playlist is finite rather than live."""
    from media.streams import parse_hls_master

    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        response = await client.get(url)
        response.raise_for_status()
        manifest_url = str(response.url)
        text = response.text
        if "#EXTM3U" not in text[:2048]:
            raise ValueError("Die HLS-URL enthält keine gültige Wiedergabeliste.")
        if "#EXT-X-ENDLIST" in text:
            return True
        variants = parse_hls_master(text, manifest_url)
        for variant in variants[:3]:
            media_response = await client.get(variant.url)
            media_response.raise_for_status()
            if "#EXT-X-ENDLIST" in media_response.text:
                return True
    return False


def suggested_download_name(url: str) -> str:
    name = unquote(urlparse(url).path.rsplit("/", 1)[-1]).strip()
    if not name or "." not in name:
        return "video.mp4"
    name = Path(name).name
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    return name or "video.mp4"


async def download_direct_vod(
    url: str,
    destination: Path,
    on_progress: ProgressCallback,
) -> None:
    """Stream a direct media URL to disk, leaving no partial file on failure."""
    if is_hls_url(url):
        raise ValueError("HLS-Playlists müssen über den HLS-Download verarbeitet werden.")

    partial_path = destination.with_name(destination.name + ".part")
    received = 0
    total: int | None = None

    try:
        async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
            async with client.stream(
                "GET", url, headers={"Accept-Encoding": "identity"}
            ) as response:
                response.raise_for_status()
                content_type = response.headers.get("content-type", "").lower()
                if "mpegurl" in content_type or "m3u8" in content_type:
                    raise ValueError("Die URL liefert eine HLS-Wiedergabeliste, keine einzelne Videodatei.")
                if "text/html" in content_type or "application/xhtml" in content_type:
                    raise ValueError("Die URL liefert eine Webseite statt einer Videodatei.")

                try:
                    parsed_length = int(response.headers.get("content-length", ""))
                    total = parsed_length if parsed_length > 0 else None
                except ValueError:
                    total = None

                destination.parent.mkdir(parents=True, exist_ok=True)
                with partial_path.open("wb") as output:
                    async for chunk in response.aiter_bytes(128 * 1024):
                        if not chunk:
                            continue
                        output.write(chunk)
                        received += len(chunk)
                        on_progress(received, total)

        if received == 0:
            raise ValueError("Der Server hat keine Videodaten geliefert.")
        if total is not None and received < total:
            raise OSError("Der Download wurde vorzeitig beendet.")
        os.replace(partial_path, destination)
    except asyncio.CancelledError:
        partial_path.unlink(missing_ok=True)
        raise
    except Exception:
        partial_path.unlink(missing_ok=True)
        raise
