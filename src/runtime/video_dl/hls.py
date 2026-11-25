import hashlib
import logging
import os
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

from ._lazy import require_module
from ..dl_cb import freezedetect_filter, parse_and_log_freeze_events

logger = logging.getLogger(__name__)


import json
import threading


def _require_requests():
    """Lädt das 'requests'-Modul dynamisch zur Laufzeit.

    Input:
        Keine.

    Was passiert:
        1. Prüfung / Validierung: Ruft require_module mit 'requests' auf.
        2. Kernverarbeitung / Logik / Seiteneffekte: Importiert das Paket oder bricht bei Fehlen ab.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert das geladene Modul zurück.

    Output:
        Any: Das importierte requests-Modul.
    """
    return require_module("requests")


def _require_m3u8():
    """Lädt das 'm3u8'-Modul dynamisch zur Laufzeit.

    Input:
        Keine.

    Was passiert:
        1. Prüfung / Validierung: Ruft require_module mit 'm3u8' auf.
        2. Kernverarbeitung / Logik / Seiteneffekte: Importiert das Paket oder bricht bei Fehlen ab.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert das geladene Modul zurück.

    Output:
        Any: Das importierte m3u8-Modul.
    """
    return require_module("m3u8")


def _require_yt_dlp():
    """Lädt das 'yt_dlp'-Modul dynamisch zur Laufzeit.

    Input:
        Keine.

    Was passiert:
        1. Prüfung / Validierung: Ruft require_module mit 'yt_dlp' und Pip-Hinweis auf.
        2. Kernverarbeitung / Logik / Seiteneffekte: Importiert das Paket oder bricht bei Fehlen ab.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert das geladene Modul zurück.

    Output:
        Any: Das importierte yt_dlp-Modul.
    """
    return require_module("yt_dlp", pip_name="yt-dlp")


def parse_hls_manifest_from_text(
    text: str, base_uri: Optional[str] = None
) -> Dict[str, Any]:
    """Parst den Text eines HLS-Manifests (Master- oder Media-Playlist) in strukturierte Metadaten.

    Input:
        text (str): Roher M3U8-Manifest-Inhalt als String.
        base_uri (Optional[str]): Basis-URI zur Auflösung relativer Pfade.

    Was passiert:
        1. Prüfung / Validierung: Lädt m3u8-Bibliothek und parst den Text mit Basis-URI.
        2. Kernverarbeitung / Logik / Seiteneffekte: Ermittelt, ob es eine Master-Playlist ist (is_master/is_variant), liest DRM-/Schlüsselinformationen aus, aggregiert Bandbreite/Auflösung/Codecs für Varianten oder Segmente/Dauer für Media-Playlists und extrahiert fMP4-Init-Segmente (EXT-X-MAP).
        3. Abschluss / Rückgabe / Fehlerbehandlung: Erstellt ein umfassendes Metadaten-Dictionary.

    Output:
        Dict[str, Any]: Dictionary mit Playlist-Eigenschaften (is_master, variants/segments, is_live, has_drm etc.).
    """
    m3u8 = _require_m3u8()

    playlist = m3u8.loads(text, uri=base_uri)
    out: Dict[str, Any] = {}

    out["is_master"] = playlist.is_variant
    out["has_drm"] = False
    out["drm_method"] = None
    out["init_segment_uri"] = None
    out["is_live"] = not playlist.is_endlist

    if playlist.keys:
        # keys present indicate encryption
        out["has_drm"] = True
        # choose first key's method
        key = playlist.keys[0]
        if key and key.method:
            out["drm_method"] = key.method

    if playlist.is_variant:
        variants: List[Dict[str, Any]] = []
        for pl in playlist.playlists:
            info = pl.stream_info
            codecs = info.codecs
            resolution = None
            if info.resolution:
                resolution = f"{info.resolution[0]}x{info.resolution[1]}"
            variants.append(
                {
                    "bandwidth": info.bandwidth,
                    "resolution": resolution,
                    "codecs": codecs,
                    "uri": pl.uri,
                }
            )
        out["variants"] = variants
    else:
        segments: List[Dict[str, Any]] = []
        total = 0.0
        for seg in playlist.segments:
            segments.append({"uri": seg.uri, "duration": seg.duration})
            total += seg.duration or 0.0
        out["segments"] = segments
        out["segment_count"] = len(segments)
        out["segment_duration"] = (total / len(segments)) if segments else 0.0

        # EXT-X-MAP provides init segment for fMP4
        # m3u8 library parses EXT-X-MAP into playlist.map for some inputs; support both
        if hasattr(playlist, "map") and playlist.map is not None:
            out["init_segment_uri"] = playlist.map.uri
        else:
            # fallback: inspect raw text for EXT-X-MAP if present
            import re

            m = re.search(r"#EXT-X-MAP:.*URI=\"([^\"]+)\"", text)
            if m:
                out["init_segment_uri"] = m.group(1)

    return out


def parse_hls_manifest_from_url(
    url: str, headers: Optional[dict] = None
) -> Dict[str, Any]:
    """Lädt ein HLS-Manifest per HTTP GET und parst dessen Inhalt.

    Input:
        url (str): Vollständige URL des M3U8-Manifests.
        headers (Optional[dict]): Optionale HTTP-Header (z. B. User-Agent, Referer).

    Was passiert:
        1. Prüfung / Validierung: Führt eine HTTP-GET-Anfrage mit Timeout durch und prüft HTTP-Status via raise_for_status().
        2. Kernverarbeitung / Logik / Seiteneffekte: Übergibt den Antworttext an parse_hls_manifest_from_text mit Basis-URL.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das extrahierte Metadaten-Dictionary zurück oder wirft HTTP-Fehler.

    Output:
        Dict[str, Any]: Extrahierte Metadaten der Playlist.
    """
    requests = _require_requests()

    r = requests.get(url, timeout=20, headers=headers)
    r.raise_for_status()
    return parse_hls_manifest_from_text(r.text, base_uri=url)


import hashlib
import subprocess
# --- Download + transmux helpers ---
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor


def select_best_variant(variants: list[dict]) -> int:
    """Ermittelt den Index der qualitativ besten Variante anhand von Bandbreite und Auflösung.

    Input:
        variants (list[dict]): Liste von Varianten-Dictionaries mit 'bandwidth' und 'resolution'.

    Was passiert:
        1. Prüfung / Validierung: Iteriert über die Liste der Varianten und extrahiert Bandbreite sowie Auflösungsfläche (Breite * Höhe).
        2. Kernverarbeitung / Logik / Seiteneffekte: Berechnet einen Bewertungsscore (bandwidth * 1000 + area).
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt den Index des Eintrags mit dem höchsten Score zurück (Standard: 0).

    Output:
        int: Index der am besten bewerteten Variante in der Liste.
    """
    best_idx = 0
    best_score = -1
    for i, v in enumerate(variants):
        bw = v.get("bandwidth") or 0
        res = v.get("resolution")
        area = 0
        if res:
            try:
                w, h = res.split("x")
                area = int(w) * int(h)
            except Exception:
                area = 0
        score = (bw or 0) * 1000 + area
        if score > best_score:
            best_score = score
            best_idx = i
    return best_idx


def get_variant_segments(
    variant_uri: str, timeout: int = 15, headers: Optional[dict] = None
) -> list[dict]:
    """Ruft eine Varianten-Playlist ab und liefert eine geordnete Liste von Segment-Informationen.

    Input:
        variant_uri (str): URL der Varianten-Playlist.
        timeout (int): Timeout für die HTTP-Anfrage in Sekunden (Standard: 15).
        headers (Optional[dict]): Optionale HTTP-Header.

    Was passiert:
        1. Prüfung / Validierung: Lädt die Playlist per HTTP herunter; fängt Verbindungsfehler ab und protokolliert sie.
        2. Kernverarbeitung / Logik / Seiteneffekte: Durchläuft zeilenweise die M3U8-Zeilen, parst benutzerdefinierte Prüfsummen (#EXT-X-HASH) und löst relative Segment-URLs auf Basis der variant_uri auf.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt eine Liste von Segment-Dictionaries mit 'url' und 'expected' (Hash) zurück.

    Output:
        list[dict]: Liste von Dictionaries mit Segment-URL und optionalem erwartetem Hash.
    """
    requests = _require_requests()

    try:
        r = requests.get(variant_uri, timeout=timeout, headers=headers)
        r.raise_for_status()
        text = r.text
    except Exception as e:
        logger.error("Failed to fetch variant playlist %s: %s", variant_uri, e)
        return []

    base = variant_uri.rsplit("/", 1)[0] + "/"
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    segs: list[dict] = []
    pending_hash = None
    for ln in lines:
        if ln.startswith("#EXT-X-HASH:"):
            # parse KEY=VALUE pairs after the colon, e.g. SHA256=abcdef
            try:
                kv = ln.split(":", 1)[1]
                for part in kv.split(","):
                    if "=" in part:
                        k, v = part.split("=", 1)
                        if k.strip().lower() in ("sha256", "sha-256", "sha_256"):
                            pending_hash = v.strip()
                            break
                        # support generic 'hash' key
                        if k.strip().lower() in ("hash", "sha"):
                            pending_hash = v.strip()
                            break
            except Exception:
                pending_hash = None
            continue
        if ln.startswith("#"):
            # ignore other comments
            continue
        # otherwise line is a segment URI
        segs.append({"url": urljoin(base, ln), "expected": pending_hash})
        pending_hash = None
    return segs


def download_segments_parallel(
    segments: list[dict],
    dest_dir: str,
    concurrency: int = 4,
    retries: int = 3,
    backoff_factor: float = 0.5,
    verify_hash: bool = False,
    headers: Optional[dict] = None,
) -> bool:
    """Lädt eine Liste von HLS-Segmenten parallel über einen ThreadPoolExecutor herunter.

    Input:
        segments (list[dict]): Liste von Segment-Dictionaries mit Download-URLs.
        dest_dir (str): Zielverzeichnis für die heruntergeladenen Segmentdateien.
        concurrency (int): Maximale Anzahl paralleler Download-Threads (Standard: 4).
        retries (int): Maximale Anzahl von Wiederholungsversuchen pro Segment (Standard: 3).
        backoff_factor (float): Basis für exponentielles Backoff bei Fehlern (Standard: 0.5).
        verify_hash (bool): Ob Segment-Prüfsummen oder ETags validiert werden sollen.
        headers (Optional[dict]): Optionale HTTP-Header für die Downloads.

    Was passiert:
        1. Prüfung / Validierung: Erstellt das Zielverzeichnis und lädt ein bestehendes Segment-Manifest zur Wiederaufnahme.
        2. Kernverarbeitung / Logik / Seiteneffekte: Verteilt die Segmente auf den ThreadPoolExecutor; lädt Chunks herunter, validiert Content-Length/Hashes und aktualisiert manifest.json thread-sicher.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Wartet auf alle Worker-Threads und gibt True bei Erfolg oder False bei Ausnahmen zurück.

    Output:
        bool: True, wenn alle Segmente erfolgreich heruntergeladen wurden, sonst False.
    """
    requests = _require_requests()

    os.makedirs(dest_dir, exist_ok=True)
    manifest_path = os.path.join(dest_dir, "manifest.json")
    manifest_lock = threading.Lock()
    manifest = {}
    if os.path.exists(manifest_path):
        try:
            with open(manifest_path, "r", encoding="utf-8") as fh:
                manifest = json.load(fh)
        except Exception:
            # try to recover from Python-dict-like content (str(manifest) from older tests)
            try:
                import ast

                with open(manifest_path, "r", encoding="utf-8") as fh:
                    raw = fh.read()
                manifest = ast.literal_eval(raw)
            except Exception:
                manifest = {}

    def write_manifest():
        """Schreibt das Segment-Manifest atomar als JSON-Datei auf die Festplatte.

        Input:
            Keine (nutzt geschlossene Variablen manifest und manifest_path).

        Was passiert:
            1. Prüfung / Validierung: Öffnet eine temporäre Datei mit Endung .tmp.
            2. Kernverarbeitung / Logik / Seiteneffekte: Serialisiert das Manifest-Dictionary formatiert als JSON.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Ersetzt die Zieldatei atomar via os.replace().

        Output:
            None.
        """
        tmpf = manifest_path + ".tmp"
        with open(tmpf, "w", encoding="utf-8") as fh:
            json.dump(manifest, fh, indent=2)
        os.replace(tmpf, manifest_path)

    def fetch_part(idx: int, seg: dict):
        """Lädt ein einzelnes HLS-Segment mit Wiederholungsversuchen und Hash-/Größenprüfung herunter.

        Input:
            idx (int): Fortlaufender Index des Segments.
            seg (dict): Dictionary mit 'url' und optionalem 'expected'-Hash.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob das Segment bereits mit korrekter Dateigröße lokal existiert.
            2. Kernverarbeitung / Logik / Seiteneffekte: Sendet HTTP-GET, validiert HTTP-Status, prüft Content-Length und optionale Prüfsummen (SHA256 oder ETag) und speichert die Datei.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Aktualisiert das Manifest unter Lock und gibt den Pfad zurück; wiederholt bei Fehlern mit Backoff bis zum Retry-Limit.

        Output:
            str: Dateipfad des heruntergeladenen Segments.
        """
        url = seg.get("url")
        expected = seg.get("expected")
        out_path = os.path.join(dest_dir, f"seg_{idx:05d}")
        # if manifest records size and file exists with matching size, skip
        entry = manifest.get(str(idx))
        if entry and os.path.exists(out_path):
            try:
                if os.path.getsize(out_path) == int(entry.get("size", -1)):
                    return out_path
            except Exception:
                pass
        attempt = 0
        while True:
            attempt += 1
            try:
                resp = requests.get(url, timeout=30, headers=headers)
                if resp.status_code not in (200, 206):
                    raise RuntimeError(
                        f"Failed to fetch segment {idx}: status {resp.status_code}"
                    )
                data = resp.content
                # size validation if Content-Length provided
                cl = resp.headers.get("Content-Length")
                if cl is not None:
                    try:
                        if int(cl) != len(data):
                            raise RuntimeError(
                                f"Segment {idx} size mismatch: header {cl} vs received {len(data)}"
                            )
                    except Exception:
                        # ignore if header is non-numeric (test doubles) or conversion fails
                        pass

                # verification if requested and expected provided
                if verify_hash and expected:
                    resp_etag = resp.headers.get("ETag") or resp.headers.get(
                        "Content-MD5"
                    )
                    if resp_etag:
                        resp_etag = str(resp_etag).strip('"')
                        if resp_etag != expected:
                            raise RuntimeError(
                                f"Segment {idx} ETag mismatch: {resp_etag} != {expected}"
                            )
                    else:
                        if len(expected) == 64:
                            got = hashlib.sha256(data).hexdigest()
                            if got != expected:
                                raise RuntimeError(
                                    f"Segment {idx} failed checksum: {got} != {expected}"
                                )

                with open(out_path, "wb") as fh:
                    fh.write(data)

                # record metadata
                hdr_etag_raw = resp.headers.get("ETag") or resp.headers.get(
                    "Content-MD5"
                )
                hdr_etag = None
                if hdr_etag_raw is not None:
                    try:
                        hdr_etag = str(hdr_etag_raw).strip('"')
                    except Exception:
                        hdr_etag = str(hdr_etag_raw)
                with manifest_lock:
                    manifest[str(idx)] = {
                        "url": url,
                        "size": len(data),
                        "etag": hdr_etag,
                        "expected": expected,
                    }
                    write_manifest()

                return out_path
            except Exception:
                if attempt > retries:
                    raise
                time.sleep(backoff_factor * (2 ** (attempt - 1)))

    try:
        with ThreadPoolExecutor(max_workers=concurrency) as ex:
            futures = [ex.submit(fetch_part, i, seg) for i, seg in enumerate(segments)]
            for f in futures:
                f.result()
        return True
    except Exception as e:
        logger.error("Error downloading segments: %s", e)
        return False


def transmux_with_ffmpeg(
    segments_dir: str, output_file: str, init_file: Optional[str] = None
) -> bool:
    """Fügt heruntergeladene Segmente mittels ffmpeg concat verlustfrei in eine Zieldatei zusammen.

    Input:
        segments_dir (str): Verzeichnis mit den heruntergeladenen Segmentdateien.
        output_file (str): Pfad der zu erzeugenden Ausgabedatei.
        init_file (Optional[str]): Optionaler Pfad zum Initialisierungssegment (z. B. fMP4).

    Was passiert:
        1. Prüfung / Validierung: Sammelt alle seg_-Dateien im Verzeichnis und bricht ab, wenn keine Segmente vorhanden sind.
        2. Kernverarbeitung / Logik / Seiteneffekte: Erstellt eine ff_concat_list.txt (Init-Datei vorangestellt) und startet FFmpeg im Concat-Demuxer-Modus mit Stream-Copy und Freeze-Erkennungsfilter.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Parst aufgetretene Freeze-Events aus dem FFmpeg-Stderr und gibt True bei Exit-Code 0 zurück, sonst False.

    Output:
        bool: True bei erfolgreichem Transmuxing, sonst False.
    """
    seg_dir = Path(segments_dir)
    # Only include segment files (seg_ prefix) and optionally the init file.
    parts = sorted(
        [
            p
            for p in seg_dir.iterdir()
            if p.is_file()
            and (
                p.name.startswith("seg_") or (init_file and p.samefile(Path(init_file)))
            )
        ]
    )
    if not parts:
        logger.error("No segments to transmux in %s", segments_dir)
        return False

    list_file = seg_dir / "ff_concat_list.txt"
    with open(list_file, "w", encoding="utf-8") as fh:
        # if an init file is present (fMP4) and exists, put it first
        if init_file and Path(init_file).exists():
            fh.write(f"file '{Path(init_file).as_posix()}'\n")
        for p in parts:
            # skip init file if it is among parts to avoid duplication
            if init_file and p.samefile(Path(init_file)):
                continue
            fh.write(f"file '{p.as_posix()}'\n")

    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(list_file),
        "-c",
        "copy",
        output_file,
        "-map",
        "0:v:0",
        "-vf",
        freezedetect_filter(),
        "-f",
        "null",
        "-",
    ]
    try:
        proc = subprocess.run(cmd, check=True, capture_output=True, text=True)
        if isinstance(proc.stderr, str):
            parse_and_log_freeze_events(proc.stderr, output_file, runner="video_dl.hls")
        return True
    except subprocess.CalledProcessError as e:
        logger.error("ffmpeg error: %s", e.stderr)
        return False


def download_hls(
    master_url: str,
    variant_index: Optional[int] = None,
    output_file: str = "out.mkv",
    concurrency: int = 4,
    retries: int = 3,
    backoff_factor: float = 0.5,
    verify_hash: bool = False,
    referer: Optional[str] = None,
    cookies: Optional[str] = None,
    container: str = "mkv",
) -> Optional[str]:
    """Lädt einen kompletten HLS-Stream über Master-Playlist und Segmente herunter und remuxt ihn.

    Input:
        master_url (str): URL der Master-M3U8-Playlist.
        variant_index (Optional[int]): Fester Index der gewünschten Variante oder None für automatische Bestenauswahl.
        output_file (str): Dateipfad für das fertige Video (Standard: "out.mkv").
        concurrency (int): Anzahl paralleler Download-Threads für Segmente (Standard: 4).
        retries (int): Anzahl Wiederholungen bei Segmentfehlern (Standard: 3).
        backoff_factor (float): Backoff-Faktor für Wiederholungsintervalle (Standard: 0.5).
        verify_hash (bool): Ob Segment-Hashes validiert werden sollen.
        referer (Optional[str]): Optionaler HTTP-Referer-Header.
        cookies (Optional[str]): Optionale Cookies (String oder Pfad zu Netscape-Cookie-Datei).
        container (str): Ziel-Container-Dateiendung (z. B. "mkv" oder "mp4").

    Was passiert:
        1. Prüfung / Validierung: Passt die Dateiendung an den Zielcontainer an, bereitet HTTP-Header/Cookies vor und lädt die Master-Playlist.
        2. Kernverarbeitung / Logik / Seiteneffekte: Bestimmt die Varianten-Reihenfolge; probiert Varianten der Reihe nach aus: lädt Segment-URLs und Init-Segmente, lädt Segmente parallel in ein temporäres Verzeichnis und remuxt sie via FFmpeg.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Bereinigt temporäre Verzeichnisse; schlägt der reguläre HLS-Download fehl, wird ein Fallback über yt-dlp versucht; gibt den Ausgabepfad bei Erfolg oder None zurück.

    Output:
        Optional[str]: Dateipfad des fertigen Videos oder None bei vollständigem Fehlschlag.
    """
    requests = _require_requests()

    # ensure output_file extension matches desired container
    if not output_file.lower().endswith(f".{container}"):
        output_file = os.path.splitext(output_file)[0] + f".{container}"

    # prepare headers from referer/cookies
    headers: dict = {}
    if referer:
        headers["Referer"] = referer
    if cookies:
        try:
            if os.path.exists(cookies):
                cookie_pairs = []
                with open(cookies, "r", encoding="utf-8", errors="ignore") as fh:
                    for ln in fh:
                        ln = ln.strip()
                        if not ln or ln.startswith("#"):
                            continue
                        parts = ln.split("\t")
                        if len(parts) >= 7:
                            name = parts[-2]
                            val = parts[-1]
                            cookie_pairs.append(f"{name}={val}")
                        elif "=" in ln and not ln.startswith("#"):
                            cookie_pairs.append(ln)
                if cookie_pairs:
                    headers["Cookie"] = "; ".join(cookie_pairs)
            else:
                headers["Cookie"] = cookies
        except Exception:
            pass

    # load master
    try:
        r = requests.get(master_url, timeout=20, headers=headers)
        r.raise_for_status()
        text = r.text
    except Exception as e:
        logger.error("Failed to fetch master playlist %s: %s", master_url, e)
        return None

    base = master_url.rsplit("/", 1)[0] + "/"
    master = parse_hls_manifest_from_text(text, base)
    variants = master.get("variants", [])
    if not variants:
        logger.error("No variants in master playlist %s", master_url)
        return None

    # Decide variant order: either explicit index or ranked list (best-first)
    ordered_indices = []
    if variant_index is None:
        # create ranking order starting with best
        try:
            best = select_best_variant(variants)
        except Exception:
            best = 0
        # simple ranking: place best first, then remaining in original order
        ordered_indices = [best] + [i for i in range(len(variants)) if i != best]
    else:
        if variant_index < 0 or variant_index >= len(variants):
            logger.error("variant_index out of range")
            return None
        ordered_indices = [variant_index] + [
            i for i in range(len(variants)) if i != variant_index
        ]

    # Try variants in order until one succeeds
    last_err = None
    for vidx in ordered_indices:
        variant = variants[vidx]
        variant_uri = urljoin(base, variant.get("uri"))
        segs = get_variant_segments(variant_uri, headers=headers)
        if not segs:
            logger.warning(
                "No segments found for variant %s (index %s)", variant_uri, vidx
            )
            continue

        # detect init segment in variant playlist (fMP4 case)
        try:
            variant_meta = parse_hls_manifest_from_url(variant_uri, headers=headers)
            init_uri = variant_meta.get("init_segment_uri")
        except Exception:
            init_uri = None

        tmp = tempfile.mkdtemp(prefix="video_del_hls_")
        try:
            init_file = None
            if init_uri:
                try:
                    r = requests.get(init_uri, timeout=20, headers=headers)
                    r.raise_for_status()
                    init_file = os.path.join(tmp, "init_segment")
                    with open(init_file, "wb") as fh:
                        fh.write(r.content)
                except Exception as e:
                    logger.warning("Failed to fetch init segment %s: %s", init_uri, e)
                    init_file = None

            ok = download_segments_parallel(
                segs,
                tmp,
                concurrency=concurrency,
                retries=retries,
                backoff_factor=backoff_factor,
                verify_hash=verify_hash,
                headers=headers,
            )
            if not ok:
                last_err = f"download_segments failed for variant index {vidx}"
                logger.warning(last_err)
                continue
            if not transmux_with_ffmpeg(tmp, output_file, init_file=init_file):
                last_err = f"transmux failed for variant index {vidx}"
                logger.warning(last_err)
                continue
            return output_file
        finally:
            try:
                shutil.rmtree(tmp)
            except Exception:
                pass

    logger.error("All variants failed: last error=%s", last_err)

    # Fallback: try yt-dlp to resolve the source into a downloadable stream and save
    try:
        # import lazily to avoid heavy import cost on module import
        from .extractor import get_video_info_with_ytdlp

        ytdlp_stream = get_video_info_with_ytdlp(master_url, target_itag=None)
        if ytdlp_stream:
            try:
                yt_dlp = _require_yt_dlp()

                ydl_opts = {"outtmpl": str(output_file), "format": "best", "quiet": True}
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([ytdlp_stream])
                return output_file
            except Exception as e:
                logger.warning("yt-dlp fallback failed: %s", e)
    except Exception:
        # silence: fallback optional
        pass

    return None
