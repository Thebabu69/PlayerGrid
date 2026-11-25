import hashlib
import logging
import os
import re
from pathlib import Path
from typing import Any, Optional, cast
from urllib.parse import parse_qs, urlparse

from ._lazy import require_module
from .host_adapter import HostAdapter, HostAdapterRegistry
from .sidx import parse_byte_range, parse_sidx_data

logger = logging.getLogger(__name__)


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


def _require_yt_dlp():
    """Lädt das 'yt_dlp'-Modul sowie dessen Utilities dynamisch zur Laufzeit.

    Input:
        Keine.

    Was passiert:
        1. Prüfung / Validierung: Stellt sicher, dass yt_dlp.utils und yt_dlp verfügbar sind.
        2. Kernverarbeitung / Logik / Seiteneffekte: Importiert die Bibliotheken über require_module.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert das geladene yt_dlp-Modul zurück.

    Output:
        Any: Das importierte yt_dlp-Modul.
    """
    require_module("yt_dlp.utils", pip_name="yt-dlp")
    return require_module("yt_dlp", pip_name="yt-dlp")


USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/137.0.0.0 Safari/537.36"
)
ANDROID_CLIENT_VERSION = "20.10.38"
ANDROID_USER_AGENT = (
    f"com.google.android.youtube/{ANDROID_CLIENT_VERSION} (Linux; U; Android 14 gzip)"
)


def extract_video_id(video_url: str) -> Optional[str]:
    """Extrahiert die Video-ID aus verschiedenen YouTube-URL-Varianten (Watch, Short, Embed, youtu.be).

    Input:
        video_url (str): Zu analysierende Video-URL.

    Was passiert:
        1. Prüfung / Validierung: Parst die URL in ihre Komponenten (netloc, path, query).
        2. Kernverarbeitung / Logik / Seiteneffekte: Bei 'youtu.be' wird der Pfad als ID extrahiert; bei 'youtube.com' wird der Query-Parameter 'v' oder Pfadpräfixe wie 'shorts/', 'embed/' oder 'live/' ausgewertet.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt den ID-String zurück oder None, wenn kein Muster zutrifft.

    Output:
        Optional[str]: YouTube-Video-ID oder None bei ungültiger oder unbekannter URL.
    """
    parsed = urlparse(video_url)

    if parsed.netloc.endswith("youtu.be"):
        return parsed.path.strip("/") or None

    if parsed.netloc.endswith("youtube.com"):
        video_id = parse_qs(parsed.query).get("v", [None])[0]
        if video_id:
            return video_id

        parts = [part for part in parsed.path.split("/") if part]
        if len(parts) >= 2 and parts[0] in {"shorts", "embed", "live"}:
            return parts[1]

    return None


def fetch_youtubei_player_response(video_url: str) -> Optional[dict[str, Any]]:
    """Fragt die interne YouTubei-Player-API über Android-Client-Signaturen für Streaming-Formate ab.

    Input:
        video_url (str): URL des YouTube-Videos.

    Was passiert:
        1. Prüfung / Validierung: Extrahiert die Video-ID und ruft die YouTube-Watch-Seite ab, um den INNERTUBE_API_KEY auszulesen.
        2. Kernverarbeitung / Logik / Seiteneffekte: Führt einen HTTP-POST-Request gegen die YouTubei v1/player-API mit Android-Client-Context aus.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das JSON-Ergebnis als Dictionary zurück oder None bei Fehlern.

    Output:
        Optional[dict[str, Any]]: Strukturierte Antwort der YouTubei-Player-API oder None bei Fehlern.
    """
    requests = _require_requests()

    video_id = extract_video_id(video_url)
    if not video_id:
        print("Fehler: Konnte keine Video-ID aus der URL extrahieren.")
        return None

    watch_response = requests.get(
        f"https://www.youtube.com/watch?v={video_id}",
        headers={"User-Agent": USER_AGENT},
        timeout=20,
    )
    if watch_response.status_code != 200:
        print(
            f"Fehler beim Abrufen der Watch-Seite: Status {watch_response.status_code}"
        )
        return None

    api_key_match = re.search(r'"INNERTUBE_API_KEY":"([^"]+)"', watch_response.text)
    if not api_key_match:
        print("Fehler: Konnte den API-Key nicht aus der Watch-Seite extrahieren.")
        return None

    player_response = requests.post(
        f"https://www.youtube.com/youtubei/v1/player?key={api_key_match.group(1)}",
        headers={
            "User-Agent": ANDROID_USER_AGENT,
            "Content-Type": "application/json",
            "X-YouTube-Client-Name": "3",
            "X-YouTube-Client-Version": ANDROID_CLIENT_VERSION,
        },
        json={
            "videoId": video_id,
            "contentCheckOk": True,
            "racyCheckOk": True,
            "context": {
                "client": {
                    "clientName": "ANDROID",
                    "clientVersion": ANDROID_CLIENT_VERSION,
                    "androidSdkVersion": 34,
                    "hl": "de",
                    "gl": "DE",
                }
            },
        },
        timeout=20,
    )
    if player_response.status_code != 200:
        print(
            f"Fehler beim Abrufen der player-API: Status {player_response.status_code}"
        )
        return None

    return cast(dict[str, Any], player_response.json())


def extract_ranges_from_player_response(
    player_response: dict[str, Any], target_itag: int
) -> Optional[dict[str, tuple[int, int]]]:
    """Extrahiert Byte-Bereiche für Initialisierung und Index aus den Streaming-Daten eines Formats.

    Input:
        player_response (dict[str, Any]): Antwort-Dictionary der YouTubei-Player-API.
        target_itag (int): Ziel-Format-Kennung (itag).

    Was passiert:
        1. Prüfung / Validierung: Liest 'streamingData' und alle Formate (adaptiveFormats und formats) aus.
        2. Kernverarbeitung / Logik / Seiteneffekte: Sucht das Format mit passendem itag und parst 'initRange' sowie 'indexRange'.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt ein Dictionary mit 'init_range' und 'index_range' als Integer-Tupel zurück oder None.

    Output:
        Optional[dict[str, tuple[int, int]]]: Dictionary mit Byte-Bereichen oder None bei fehlenden Daten.
    """
    streaming_data = player_response.get("streamingData")
    if not isinstance(streaming_data, dict):
        return None

    all_formats = [
        *cast(list[dict[str, Any]], streaming_data.get("adaptiveFormats") or []),
        *cast(list[dict[str, Any]], streaming_data.get("formats") or []),
    ]

    for fmt in all_formats:
        raw_itag = fmt.get("itag")
        if raw_itag is None:
            continue
        try:
            itag = int(raw_itag)
        except (TypeError, ValueError):
            continue

        if itag != target_itag:
            continue

        init_range = parse_byte_range(fmt.get("initRange"))
        index_range = parse_byte_range(fmt.get("indexRange"))
        if not init_range or not index_range:
            return None

        return {
            "init_range": init_range,
            "index_range": index_range,
        }

    return None


def fetch_and_parse_sidx(url, start_byte, end_byte):
    """Lädt die SIDX-Box eines Medien-Streams per HTTP-Range-Request und ermittelt absolute Chunk-Bereiche.

    Input:
        url (str): URL der Mediendatei.
        start_byte (int | str): Start-Byte des Index-Bereichs.
        end_byte (int | str): End-Byte des Index-Bereichs.

    Was passiert:
        1. Prüfung / Validierung: Führt einen Range-Request für das angegebene Byte-Intervall durch.
        2. Kernverarbeitung / Logik / Seiteneffekte: Parst die empfangenen Rohdaten mit parse_sidx_data(), extrahiert optional ETag/Content-MD5 und berechnet absolute Start- und End-Offsets für alle Medien-Chunks basierend auf index_range_end + 1.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt die erweiterte Liste von Chunk-Metadaten zurück oder None bei Fehlern.

    Output:
        Optional[list[dict[str, Any]]]: Liste der Chunks mit absoluten Byte-Grenzen oder None.
    """
    requests = _require_requests()

    headers = {"Range": f"bytes={start_byte}-{end_byte}"}
    try:
        response = requests.get(
            url,
            headers=headers,
            stream=True,
            timeout=SIDX_REQUEST_TIMEOUT,
        )
    except requests.RequestException as exc:
        logger.warning("SIDX-Index konnte nicht geladen werden: url=%s error=%s", url, exc)
        return None

    if response.status_code not in [200, 206]:
        print(f"Fehler beim Download: Status {response.status_code}")
        return None

    chunks = parse_sidx_data(response.content)
    if not chunks:
        return None

    # Capture ETag or Content-MD5 from the indexRange response if available and
    # attach to each chunk as expected_etag so download_chunks_parallel can use it.
    etag = None
    hdr = response.headers.get("ETag") or response.headers.get("Content-MD5")
    if hdr:
        etag = hdr.strip('"')

    # Compute absolute ranges: assume the first referenced media byte starts
    # immediately after the end of the indexRange we downloaded.
    base = int(end_byte) + 1

    for c in chunks:
        # keep old fields, add absolute_start/absolute_end for convenience
        c["absolute_start"] = base + int(c.get("start_byte", 0))
        c["absolute_end"] = base + int(c.get("end_byte", 0))
        if etag:
            c["expected_etag"] = etag

    return chunks


def select_best_format_with_ytdlp(
    video_url: str,
    max_width: int = 2560,
    max_height: int = 1440,
    prefer_codecs: list[str] | None = None,
) -> Optional[dict]:
    """Wählt aus yt-dlp das optimale Format unter Beachtung von Maximalauflösung und Codec-Präferenzen aus.

    Input:
        video_url (str): Quell-URL des Videos.
        max_width (int): Maximale gewünschte Bildbreite (Standard: 2560).
        max_height (int): Maximale gewünschte Bildhöhe (Standard: 1440).
        prefer_codecs (list[str] | None): Bevorzugte Video-/Audiocodecs.

    Was passiert:
        1. Prüfung / Validierung: Extrahiert Videoinformationen und Formatliste ohne Download über yt-dlp.
        2. Kernverarbeitung / Logik / Seiteneffekte: Berechnet für jedes Format einen Score basierend auf Bitrate (tbr/abr), gekappter Auflösungsfläche und Bonus für bevorzugte Codecs.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert das Format-Dictionary mit der höchsten Punktzahl zurück oder None.

    Output:
        Optional[dict]: Format-Metadaten des besten Treffers oder None bei Fehlern.
    """
    yt_dlp = _require_yt_dlp()

    prefer_codecs = prefer_codecs or []
    ydl_opts: dict[str, Any] = {"format": "best", "quiet": True}
    try:
        with yt_dlp.YoutubeDL(cast(Any, ydl_opts)) as ydl:
            info = ydl.extract_info(video_url, download=False)
            if not info:
                return None
            formats = info.get("formats") or []
            best = None
            best_score = -1
            for f in formats:
                # gather metrics
                bw = f.get("tbr") or f.get("abr") or f.get("width") or 0
                width = f.get("width") or 0
                height = f.get("height") or 0
                # resolution penalty if larger than max
                width_clamped = min(width or max_width, max_width)
                height_clamped = min(height or max_height, max_height)
                area = (width_clamped * height_clamped) or 0
                codec_score = 0
                codecs = f.get("acodec", "") + " " + f.get("vcodec", "")
                for pc in prefer_codecs:
                    if pc in codecs:
                        codec_score += 1000
                score = (bw or 0) * 1000 + area + codec_score
                if score > best_score:
                    best_score = score
                    best = f
            return best
    except Exception:
        return None


def get_video_info_with_ytdlp(video_url: str, target_itag: int | None) -> Optional[str]:
    """Ermittelt eine direkte Stream-URL für ein bestimmtes itag oder wählt automatisch das beste Format.

    Input:
        video_url (str): Quell-URL des Videos.
        target_itag (int | None): Gesuchte Formatkennung (itag) oder None für beste Qualität.

    Was passiert:
        1. Prüfung / Validierung: Fragt Metadaten via yt-dlp im Quiet-Modus ab.
        2. Kernverarbeitung / Logik / Seiteneffekte: Sucht nach Übereinstimmung mit target_itag oder ruft select_best_format_with_ytdlp auf.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt die direkte Stream-URL des gewählten Formats zurück oder None bei Fehlern.

    Output:
        Optional[str]: Direkte Abspiel- bzw. Download-URL des Streams oder None.
    """
    yt_dlp = _require_yt_dlp()

    ydl_opts: dict[str, Any] = {"format": "best", "quiet": True}
    try:
        with yt_dlp.YoutubeDL(cast(Any, ydl_opts)) as ydl:
            info_dict = ydl.extract_info(video_url, download=False)
            if not info_dict:
                return None

            formats = info_dict.get("formats") or []
            if target_itag:
                for fmt in formats:
                    if fmt.get("format_id") == str(target_itag):
                        return fmt.get("url")
                # fallback: not found
                return None
            # auto-select best
            best = select_best_format_with_ytdlp(video_url)
            if best:
                return best.get("url")
            return None
    except yt_dlp.utils.DownloadError as e:
        print(f"Fehler beim Abrufen der Videoinformationen mit yt-dlp: {e}")
        return None


import shutil
# --- utilities to build HTTP Range headers for sidx-referenced chunks and download them in parallel ---
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

SIDX_REQUEST_TIMEOUT = (5.0, 20.0)


def download_chunks_parallel(
    url: str,
    chunks: list[dict],
    dest_path: str,
    concurrency: int = 4,
    retries: int = 3,
    backoff_factor: float = 0.5,
    verify_hash: bool = False,
    tmp_dir: str | None = None,
) -> bool:
    """Lädt Chunks anhand absoluter Byte-Ranges parallel herunter und fügt sie zur Zieldatei zusammen.

    Input:
        url (str): URL des Medien-Streams.
        chunks (list[dict]): Liste von Chunk-Dictionaries mit absoluten Start- und End-Offsets.
        dest_path (str): Dateipfad für die zusammengefügte Ausgabedatei.
        concurrency (int): Anzahl paralleler Worker-Threads (Standard: 4).
        retries (int): Anzahl Wiederholungsversuche je Chunk (Standard: 3).
        backoff_factor (float): Multiplikator für exponentielles Backoff (Standard: 0.5).
        verify_hash (bool): Ob Prüfsummen oder ETags validiert werden sollen.
        tmp_dir (str | None): Optionales temporäres Verzeichnis zur Wiederaufnahme.

    Was passiert:
        1. Prüfung / Validierung: Prüft Vorhandensein von absolute_start und absolute_end in allen Chunks und richtet das temporäre Verzeichnis ein.
        2. Kernverarbeitung / Logik / Seiteneffekte: Lädt Teilstücke parallel über ThreadPoolExecutor herunter, validiert Chunk-Größen und Prüfsummen und konkateniert die fertigen Teile in der richtigen Reihenfolge in dest_path.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Bereinigt temporäre Dateien (falls vom System angelegt) und gibt True bei Erfolg zurück, False bei Fehlern.

    Output:
        bool: True bei erfolgreichem Download und Zusammenbau, sonst False.
    """
    requests = _require_requests()

    # build ordered list of (start,end,size) using absolute fields if available
    parts = []
    for c in chunks:
        if "absolute_start" not in c or "absolute_end" not in c:
            return False
        start = int(c["absolute_start"])
        end = int(c["absolute_end"])
        size = end - start + 1
        # prefer explicit expected_hash (sha256) but fall back to expected_etag
        expected = c.get("expected_hash") or c.get("expected_etag")
        parts.append((start, end, size, expected))

    created_tmp = False
    if tmp_dir is None:
        tmp_dir = tempfile.mkdtemp(prefix="video_del_chunks_")
        created_tmp = True
    else:
        os.makedirs(tmp_dir, exist_ok=True)

    tmp_files: list[str | None] = [None] * len(parts)

    def fetch_part(idx, start, end, size, expected):
        """Lädt einen einzelnen Byte-Bereich mit Wiederholungslogik und Integritätsprüfung herunter.

        Input:
            idx (int): Index des Chunks.
            start (int): Start-Byte für den HTTP-Range-Header.
            end (int): End-Byte für den HTTP-Range-Header.
            size (int): Erwartete Chunk-Größe in Bytes.
            expected (Any): Erwarteter Hash- oder ETag-Wert.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob der Chunk bereits vollständig im temporären Verzeichnis existiert.
            2. Kernverarbeitung / Logik / Seiteneffekte: Führt HTTP-Range-GET durch, validiert Statuscode (200/206), Länge und optionale Prüfsummen (ETag/SHA256) und schreibt die Daten auf Platte.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Protokolliert Fortschritt und liefert den Pfad der Teildatei zurück; wiederholt bei Fehlern mit Backoff bis zum Retry-Limit.

        Output:
            str: Dateipfad des heruntergeladenen Chunks.
        """
        tmp_path = os.path.join(tmp_dir, f"part_{idx}")
        # resume if file already exists and size matches
        if os.path.exists(tmp_path):
            existing = os.path.getsize(tmp_path)
            if existing == size:
                return tmp_path
            # if partial, remove and refetch to keep logic simple
            try:
                os.remove(tmp_path)
            except Exception:
                pass

        attempt = 0
        while True:
            attempt += 1
            try:
                headers = {"Range": f"bytes={start}-{end}"}
                resp = requests.get(
                    url,
                    headers=headers,
                    stream=True,
                    timeout=SIDX_REQUEST_TIMEOUT,
                )
                if resp.status_code not in [200, 206]:
                    raise RuntimeError(
                        f"Failed to fetch chunk {idx}: status {resp.status_code}"
                    )
                data = resp.content
                if len(data) != size:
                    if len(data) < size:
                        raise RuntimeError(
                            f"Chunk {idx} smaller than expected: {len(data)} != {size}"
                        )
                # if expected present, prefer ETag header verification when server provides it,
                # otherwise fall back to sha256 comparison when expected looks like a sha256 hex digest
                if verify_hash and expected:
                    resp_etag = None
                    try:
                        resp_etag = resp.headers.get("ETag") or resp.headers.get(
                            "Content-MD5"
                        )
                        if resp_etag:
                            resp_etag = resp_etag.strip('"')
                    except Exception:
                        resp_etag = None

                    if resp_etag:
                        if resp_etag != expected:
                            raise RuntimeError(
                                f"Chunk {idx} ETag mismatch: {resp_etag} != {expected}"
                            )
                    else:
                        # fallback to sha256 comparison for strong validation
                        if len(expected) == 64:
                            got = hashlib.sha256(data).hexdigest()
                            if got != expected:
                                raise RuntimeError(
                                    f"Chunk {idx} failed checksum: {got} != {expected}"
                                )

                with open(tmp_path, "wb") as fh:
                    fh.write(data)
                # progress: count part_* files in tmp_dir
                try:
                    total_parts = len(parts)
                    part_files = [
                        n for n in os.listdir(tmp_dir) if n.startswith("part_")
                    ]
                    done_count = 0
                    for fn in part_files:
                        fp = os.path.join(tmp_dir, fn)
                        try:
                            if os.path.getsize(fp) > 0:
                                done_count += 1
                        except Exception:
                            pass
                    percent = (done_count / total_parts) * 100 if total_parts else 100
                    logger.info(
                        "Progress: %d/%d (%.1f%%)", done_count, total_parts, percent
                    )
                except Exception:
                    pass
                return tmp_path
            except Exception:
                if attempt > retries:
                    raise
                sleep_time = backoff_factor * (2 ** (attempt - 1))
                time.sleep(sleep_time)

    try:
        with ThreadPoolExecutor(max_workers=concurrency) as ex:
            futures = []
            for i, (start, end, size, expected) in enumerate(parts):
                futures.append(ex.submit(fetch_part, i, start, end, size, expected))

            for i, f in enumerate(futures):
                try:
                    tmp_files[i] = f.result()
                except Exception as exc:
                    logger.error(
                        "Chunk-Download fehlgeschlagen: url=%s chunk=%d error=%s",
                        url,
                        i,
                        exc,
                    )
                    return False

        # concatenate
        with open(dest_path, "wb") as out_fh:
            for p in tmp_files:
                if p is None:
                    continue
                with open(p, "rb") as in_fh:
                    shutil.copyfileobj(in_fh, out_fh)
    finally:
        # cleanup only when we created the temp dir
        if created_tmp:
            try:
                shutil.rmtree(tmp_dir)
            except Exception:
                pass

    return True


def download_and_merge_audio_video(
    video_url: str,
    output_dir: str = "downloads",
    referer: Optional[str] = None,
    cookies: Optional[str] = None,
    container: str = "mkv",
) -> Optional[str]:
    """Lädt Video- und Audiospuren mittels yt-dlp herunter und remuxt sie in den Zielcontainer.

    Input:
        video_url (str): Quell-URL des Videos.
        output_dir (str): Zielverzeichnis für die Ausgabedatei (Standard: "downloads").
        referer (Optional[str]): Optionaler Referer-Header.
        cookies (Optional[str]): Optionale Netscape-Cookie-Datei oder roher Cookie-Header.
        container (str): Gewünschtes Container-Dateiformat (Standard: "mkv").

    Was passiert:
        1. Prüfung / Validierung: Erstellt das Zielverzeichnis und verarbeitet übergebene Referer- und Cookie-Angaben.
        2. Kernverarbeitung / Logik / Seiteneffekte: Sucht zuerst das beste Format via select_best_format_with_ytdlp; lädt Video und Audio herunter und verknüpft sie verlustfrei im gewünschten Zielformat; greift bei Fehlern auf generische Formatselektoren zurück.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert den Pfad der erstellten Container-Datei zurück oder fängt DownloadError ab und liefert None.

    Output:
        Optional[str]: Dateipfad der erzeugten Videodatei oder None bei Fehler.
    """
    yt_dlp = _require_yt_dlp()

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # prepare http headers and cookiefile options for yt-dlp
    headers: dict[str, str] = {}
    cookiefile: Optional[str] = None
    if referer:
        headers["Referer"] = referer
    if cookies:
        # if cookies is a file path, try to parse Netscape format into a Cookie header
        try:
            if os.path.exists(cookies):
                # parse netscape cookies: name is 6th, value is 7th column (tab-separated)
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
                            # fallback line like 'name=value'
                            cookie_pairs.append(ln)
                if cookie_pairs:
                    headers["Cookie"] = "; ".join(cookie_pairs)
                else:
                    # give yt-dlp the cookiefile directly
                    cookiefile = cookies
            else:
                # treat cookies as raw Cookie header string
                headers["Cookie"] = cookies
        except Exception:
            cookiefile = cookies

    # attempt: select specific best format via yt-dlp, try it; on failure fallback to previous generic format string
    try:
        best = select_best_format_with_ytdlp(video_url)
    except Exception:
        best = None

    tried = []

    def _apply_headers(opts: dict):
        """Trägt HTTP-Header und Cookie-Dateien in das yt-dlp-Optionen-Dictionary ein.

        Input:
            opts (dict): Zu modifizierendes Options-Dictionary für yt-dlp.

        Was passiert:
            1. Prüfung / Validierung: Prüft das Vorhandensein von headers und cookiefile im äußeren Kontext.
            2. Kernverarbeitung / Logik / Seiteneffekte: Ergänzt 'http_headers' und 'cookiefile' in opts.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Modifiziert opts in-place.

        Output:
            None.
        """
        if headers:
            opts["http_headers"] = headers
        if cookiefile:
            opts["cookiefile"] = cookiefile

    if best and best.get("format_id"):
        fmtid = best.get("format_id")
        tried.append(f"format={fmtid}")
        ydl_opts = {
            "format": str(fmtid),
            "outtmpl": str(output_path / "%(title)s [%(id)s].%(ext)s"),
            "merge_output_format": container,
            "keepvideo": True,
            "noplaylist": True,
            "quiet": True,
        }
        _apply_headers(ydl_opts)
        try:
            with yt_dlp.YoutubeDL(cast(Any, ydl_opts)) as ydl:
                info_dict = ydl.extract_info(video_url, download=True)
                if info_dict:
                    merged_path = Path(ydl.prepare_filename(info_dict)).with_suffix(
                        f".{container}"
                    )
                    return str(merged_path)
        except Exception as e:
            logger.warning("Failed to download with selected format %s: %s", fmtid, e)

    # fallback: original broad format selector
    tried.append(
        "format=bv*[width<=2560][height<=1440]+ba/b[width<=2560][height<=1440]"
    )
    ydl_opts2: dict[str, Any] = {
        "format": "bv*[width<=2560][height<=1440]+ba/b[width<=2560][height<=1440]",
        "outtmpl": str(output_path / "%(title)s [%(id)s].%(ext)s"),
        "merge_output_format": container,
        "keepvideo": True,
        "noplaylist": True,
        "quiet": True,
    }
    _apply_headers(ydl_opts2)

    try:
        with yt_dlp.YoutubeDL(cast(Any, ydl_opts2)) as ydl:
            info_dict = ydl.extract_info(video_url, download=True)
            if not info_dict:
                return None

            merged_path = Path(ydl.prepare_filename(info_dict)).with_suffix(
                f".{container}"
            )
            return str(merged_path)
    except yt_dlp.utils.DownloadError as e:
        print(
            f"Fehler beim Herunterladen und Zusammenführen von Audio/Video (tried {tried}): {e}"
        )
        return None


def download_stream_using_sidx(
    url: str,
    index_start: int,
    index_end: int,
    dest_path: str,
    concurrency: int = 4,
    retries: int = 3,
    backoff_factor: float = 0.5,
    verify_hash: bool = False,
) -> bool:
    """Lädt einen segmentierten Medien-Stream über SIDX-Indizierung vollständig herunter.

    Input:
        url (str): Quell-URL des Streams.
        index_start (int): Start-Byte des SIDX-Bereichs.
        index_end (int): End-Byte des SIDX-Bereichs.
        dest_path (str): Zieldateipfad für den zusammengefügten Stream.
        concurrency (int): Anzahl paralleler Download-Threads (Standard: 4).
        retries (int): Anzahl Wiederholungsversuche bei Chunk-Fehlern (Standard: 3).
        backoff_factor (float): Exponentieller Backoff-Faktor (Standard: 0.5).
        verify_hash (bool): Ob Segment-Prüfsummen validiert werden sollen.

    Was passiert:
        1. Prüfung / Validierung: Lädt und analysiert die SIDX-Box über fetch_and_parse_sidx().
        2. Kernverarbeitung / Logik / Seiteneffekte: Delegiert das Herunterladen und Konkatenieren der Chunks an download_chunks_parallel().
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt True bei erfolgreichem Gesamtablauf zurück, sonst False.

    Output:
        bool: True bei Erfolg, False wenn Chunks nicht geladen werden konnten.
    """
    chunks = fetch_and_parse_sidx(url, index_start, index_end)
    if not chunks:
        return False
    # maintain backward-compatible call signature: only pass verify_hash when True
    if verify_hash:
        return download_chunks_parallel(
            url,
            chunks,
            dest_path,
            concurrency=concurrency,
            retries=retries,
            backoff_factor=backoff_factor,
            verify_hash=True,
        )
    else:
        return download_chunks_parallel(
            url,
            chunks,
            dest_path,
            concurrency=concurrency,
            retries=retries,
            backoff_factor=backoff_factor,
        )


class YouTubeHostAdapter(HostAdapter):
    """Host-Adapter für YouTube-Videos unter Verwendung von yt-dlp und YouTubei-Player-APIs."""

    def supports(self, video_url: str) -> bool:
        """Prüft, ob die angegebene Video-URL eine gültige YouTube-Video-ID enthält.

        Input:
            video_url (str): Zu untersuchende Video-URL.

        Was passiert:
            1. Prüfung / Validierung: Übergibt die URL an extract_video_id().
            2. Kernverarbeitung / Logik / Seiteneffekte: Prüft, ob eine Video-ID zurückgegeben wurde.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert True bei erkannter ID, sonst False.

        Output:
            bool: True, falls es sich um ein unterstütztes YouTube-Video handelt, sonst False.
        """
        return extract_video_id(video_url) is not None

    def get_stream_url(self, video_url: str, target_itag: int) -> Optional[str]:
        """Ermittelt eine direkte Stream-URL für das gewünschte YouTube-Format bzw. itag.

        Input:
            video_url (str): YouTube-Video-URL.
            target_itag (int): Format-Identifikator (itag).

        Was passiert:
            1. Prüfung / Validierung: Validiert Video-URL und Formatkennung.
            2. Kernverarbeitung / Logik / Seiteneffekte: Ruft get_video_info_with_ytdlp mit dem target_itag auf.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt die direkte Stream-URL oder None zurück.

        Output:
            Optional[str]: Direkte Abspiel-URL oder None bei Fehler.
        """
        return get_video_info_with_ytdlp(video_url, target_itag)

    def get_ranges(
        self, video_url: str, target_itag: int
    ) -> Optional[dict[str, tuple[int, int]]]:
        """Extrahiert Byte-Bereiche für Initialisierungs- und Index-Segmente aus dem Player-Response.

        Input:
            video_url (str): YouTube-Video-URL.
            target_itag (int): Format-Identifikator (itag).

        Was passiert:
            1. Prüfung / Validierung: Ruft die YouTubei-Player-API via fetch_youtubei_player_response auf.
            2. Kernverarbeitung / Logik / Seiteneffekte: Extrahiert die Byte-Bereiche über extract_ranges_from_player_response.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das Bereichs-Dictionary zurück oder None.

        Output:
            Optional[dict[str, tuple[int, int]]]: Dictionary mit 'init_range' und 'index_range' oder None.
        """
        player_response = fetch_youtubei_player_response(video_url)
        if not player_response:
            return None
        return extract_ranges_from_player_response(player_response, target_itag)

    def download_and_merge(
        self,
        video_url: str,
        output_dir: str = "downloads",
        referer: Optional[str] = None,
        cookies: Optional[str] = None,
        container: str = "mkv",
        **kwargs,
    ) -> Optional[str]:
        """Lädt Audio- und Video-Streams herunter und führt sie verlustfrei in einem Zielcontainer zusammen.

        Input:
            video_url (str): YouTube-Video-URL.
            output_dir (str): Zielverzeichnis für die Ausgabedatei (Standard: "downloads").
            referer (Optional[str]): Optionaler Referer-Header.
            cookies (Optional[str]): Optionale Cookie-Angabe oder Pfad zur Cookie-Datei.
            container (str): Ziel-Containerformat (Standard: "mkv").
            **kwargs: Zusätzliche ungenutzte Adapter-Optionen.

        Was passiert:
            1. Prüfung / Validierung: Prüft Zielordner und Parameter.
            2. Kernverarbeitung / Logik / Seiteneffekte: Delegiert an download_and_merge_audio_video().
            3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt den Pfad der resultierenden Videodatei zurück oder None.

        Output:
            Optional[str]: Dateipfad des fertigen Videos oder None bei Fehler.
        """
        return download_and_merge_audio_video(
            video_url,
            output_dir=output_dir,
            referer=referer,
            cookies=cookies,
            container=container,
        )


_host_registry = HostAdapterRegistry()
_host_registry.register(YouTubeHostAdapter())


def get_host_adapter(video_url: str) -> Optional[HostAdapter]:
    """Ermittelt den passenden Host-Adapter für eine gegebene Video-URL aus der globalen Registry.

    Input:
        video_url (str): Zu untersuchende Video-URL.

    Was passiert:
        1. Prüfung / Validierung: Übergibt die Video-URL an die globale HostAdapterRegistry-Instanz.
        2. Kernverarbeitung / Logik / Seiteneffekte: Gleicht die URL gegen alle registrierten Adapter (z. B. YouTube) ab.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt den ersten passenden HostAdapter zurück oder None.

    Output:
        Optional[HostAdapter]: Gefundener Host-Adapter oder None bei fehlender Unterstützung.
    """
    return _host_registry.resolve(video_url)
