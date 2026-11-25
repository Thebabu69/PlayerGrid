# src/player/room_playback.py

from __future__ import annotations

import json
import subprocess
import re
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlparse
from urllib.request import Request, urlopen

from src.runtime.core import (
    STRIPCHAT_ROOM_URL_RE,
    XHAMSTER_LIVE_ROOM_URL_RE,
    is_command_available,
    resolve_command,
    run_supervised_process,
)

CHROME_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)


def is_playback_only_source(url: str) -> bool:
    """Prüft, ob eine URL zu einer reinen Wiedergabeplattform ohne direkte Downloadunterstützung gehört.

    Input:
        url (str): Zu überprüfende Quell-URL.

    Was passiert:
        1. Prüfung / Validierung: Parst den Hostnamen aus der übergebenen URL und konvertiert ihn in Kleinbuchstaben.
        2. Kernverarbeitung / Logik: Gleicht den Hostnamen gegen bekannte Domains ab (z. B. pornhub.com, xhamster.com, phncdn.com).
        3. Abschluss / Rückgabe: Gibt True zurück, wenn es sich um eine reine Wiedergabequelle handelt, andernfalls False.

    Output:
        bool: True bei reinen Wiedergabeplattformen, sonst False.
    """
    host = (urlparse(url).hostname or "").lower()
    return host == "pornhub.com" or host.endswith(".pornhub.com") or (
        host == "xhamster.com" or host.endswith(".xhamster.com")
    ) or host == "phncdn.com" or host.endswith(".phncdn.com")


def _referer_for_playback(url: str) -> str | None:
    """Ermittelt den passenden Referer- bzw. Origin-Header für Webseiten- oder CDN-URLs.

    Input:
        url (str): Ziel-URL für die HTTP-Anfrage.

    Was passiert:
        1. Prüfung / Validierung: Analysiert Schema und Hostnamen der URL via urlparse.
        2. Kernverarbeitung / Logik: Setzt spezifische Referer für Plattformen wie Pornhub/CDN oder
           leitet den Ursprung aus Schema und Netzwerkadresse (netloc) ab.
        3. Abschluss / Rückgabe: Liefert die Referer-URL als String oder None, falls kein Referer ermittelt werden kann.

    Output:
        str | None: Ermittelte Referer-URL oder None.
    """
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host == "pornhub.com" or host.endswith(".pornhub.com") or host.endswith(
        ".phncdn.com"
    ):
        return "https://pornhub.com"
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return None


def playback_http_headers(original_url: str) -> dict[str, str] | None:
    """Liefert die erforderlichen HTTP-Header für Flet-Video beim Abspielen geschützter Stream-Quellen.

    Input:
        original_url (str): Ursprüngliche Quell-URL des Videos.

    Was passiert:
        1. Prüfung / Validierung: Prüft über is_playback_only_source, ob für die URL spezielle Header notwendig sind.
        2. Kernverarbeitung / Logik: Ermittelt den Referer-Header über _referer_for_playback.
        3. Abschluss / Rückgabe: Erzeugt ein Dictionary mit User-Agent und Referer oder gibt None zurück.

    Output:
        dict[str, str] | None: Dictionary mit User-Agent und Referer oder None.
    """
    if not is_playback_only_source(original_url):
        return None
    referer = _referer_for_playback(original_url)
    if not referer:
        return None
    return {"User-Agent": CHROME_USER_AGENT, "Referer": referer}


def _run_yt_dlp_url_probe(
    room_url: str, *extra_args: str, timeout: float = 5.0
) -> subprocess.CompletedProcess[str]:
    """Führt einen schnellen yt-dlp URL-Probe (-g) mit einstellbarem Timeout aus.

    Input:
        room_url (str): Aufzulösende Raum-URL.
        *extra_args (str): Zusätzliche Befehlszeilenargumente für yt-dlp (z. B. Format-Selektoren).
        timeout (float): Maximales Zeitlimit in Sekunden (Standard: 5.0s).

    Was passiert:
        1. Prüfung / Validierung: Löst den yt-dlp-Befehlspfad auf und setzt die Argumentliste zusammen.
        2. Kernverarbeitung / Logik: Startet den Subprozess überwacht via run_supervised_process mit Timeout.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt TimeoutExpired ab und gibt ein CompletedProcess-Objekt
           mit entsprechendem Fehlercode (124) und Meldung zurück.

    Output:
        subprocess.CompletedProcess[str]: Ergebnis des Subprozess-Aufrufs.
    """
    cmd = [resolve_command("yt-dlp"), "-g", *extra_args, room_url]
    runner = (
        subprocess.run
        if getattr(subprocess.run, "__module__", "") != "subprocess"
        else run_supervised_process
    )
    try:
        return runner(
            cmd,
            text=True,
            capture_output=True,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=124,
            stdout="",
            stderr=f"yt-dlp Timeout nach {timeout}s",
        )


def _run_website_playback_probe(
    page_url: str, *, impersonate: bool, timeout: float = 5.0
) -> subprocess.CompletedProcess[str]:
    """Löst eine Webseiten-URL ohne Download zu einer direkten Medien-URL auf.

    Input:
        page_url (str): Aufzulösende Webseiten-URL.
        impersonate (bool): Gibt an, ob Browser-Impersonation (Chrome) verwendet werden soll.
        timeout (float): Maximales Zeitlimit in Sekunden (Standard: 5.0s).

    Was passiert:
        1. Prüfung / Validierung: Ermittelt Referer und baut die Argumentliste für yt-dlp auf.
        2. Kernverarbeitung / Logik: Ergänzt optional '--impersonate chrome' und führt den Prozess überwacht mit Timeout aus.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt Timeouts ab und liefert das CompletedProcess-Objekt zurück.

    Output:
        subprocess.CompletedProcess[str]: Ergebnis des yt-dlp-Subprozesses.
    """
    command = [resolve_command("yt-dlp"), "-g", "--user-agent", CHROME_USER_AGENT]
    if referer := _referer_for_playback(page_url):
        command.extend(["--referer", referer])
    if impersonate:
        command.extend(["--impersonate", "chrome"])
    command.append(page_url)
    runner = (
        subprocess.run
        if getattr(subprocess.run, "__module__", "") != "subprocess"
        else run_supervised_process
    )
    try:
        return runner(
            command,
            text=True,
            capture_output=True,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(
            args=command,
            returncode=124,
            stdout="",
            stderr=f"yt-dlp Timeout nach {timeout}s",
        )


def _extract_first_url(proc: subprocess.CompletedProcess[str]) -> str | None:
    """Extrahiert die erste nicht-leere URL-Zeile aus der Standardausgabe eines yt-dlp-Prozesses.

    Input:
        proc (subprocess.CompletedProcess[str]): Abgeschlossener Subprozess mit Textausgabe.

    Was passiert:
        1. Prüfung / Validierung: Liest proc.stdout zeilenweise aus und bereinigt Whitespace.
        2. Kernverarbeitung / Logik: Filtert leere Zeilen heraus.
        3. Abschluss / Rückgabe: Gibt die erste gefundene Zeile als URL zurück oder None, wenn keine Zeilen existieren.

    Output:
        str | None: Erste gefundene URL oder None.
    """
    lines = [line.strip() for line in (proc.stdout or "").splitlines() if line.strip()]
    return lines[0] if lines else None


_EDGE_HLS_CACHE: dict[str, tuple[str, float]] = {}
_EDGE_HLS_CACHE_TTL = 10.0


def resolve_chaturbate_edge_hls(room_url: str) -> str | None:
    """Ruft die synchrone HLS-Master-Playlist (llhls.m3u8) über die Chaturbate-Edge-API ab.

    Input:
        room_url (str): URL des Chaturbate-Raums.

    Was passiert:
        1. Prüfung / Validierung: Parst den Raum-Slug aus dem Pfad der Raum-URL; bricht bei fehlendem Slug mit None ab.
        2. Cache-Prüfung: Prüft, ob für den Slug bereits eine frische URL im Speicher gecacht ist (TTL: 10s).
        3. Kernverarbeitung / Logik: Sendet eine AJAX-POST-Anfrage an die Chaturbate-Edge-API mit Raum-Slug und Headern.
        4. Abschluss / Rückgabe / Fehlerbehandlung: Dekodiert die JSON-Antwort, extrahiert bei Erfolg die Master-Playlist-URL,
           schreibt sie in den Speicher-Cache und fängt Netzwerk- oder JSON-Fehler stillschweigend ab.

    Output:
        str | None: URL der HLS-Master-Playlist oder None bei Fehler.
    """
    import time

    parsed = urlparse(room_url)
    slug = Path(parsed.path.rstrip("/")).name.strip()
    if not slug:
        return None

    now = time.monotonic()
    if slug in _EDGE_HLS_CACHE:
        cached_url, expires_at = _EDGE_HLS_CACHE[slug]
        if now < expires_at:
            return cached_url

    data = urlencode({"room_slug": slug}).encode("utf-8")
    ref = room_url if room_url.endswith("/") else f"{room_url}/"
    req = Request(
        "https://chaturbate.com/get_edge_hls_url_ajax/",
        data=data,
        headers={
            "User-Agent": CHROME_USER_AGENT,
            "X-Requested-With": "XMLHttpRequest",
            "Referer": ref,
        },
    )
    try:
        with urlopen(req, timeout=4.0) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
            if payload.get("success") and payload.get("url"):
                resolved = str(payload["url"])
                _EDGE_HLS_CACHE[slug] = (resolved, now + _EDGE_HLS_CACHE_TTL)
                return resolved
    except Exception:
        pass
    return None


def resolve_room_playback_source(room_url: str) -> str:
    """Löst eine Room-Seiten-URL in eine direkt abspielbare Stream-URL auf.

    Input:
        room_url (str): Raum-URL von Chaturbate, Stripchat oder xHamsterLive.

    Was passiert:
        1. Prüfung / Validierung: Gleicht die URL gegen Regex für Stripchat und xHamsterLive ab oder prüft auf Chaturbate.
        2. Kernverarbeitung / Logik: Delegiert an spezialisierte Resolver oder ruft für Chaturbate die Edge-HLS-API ab.
           Falls nötig, wird yt-dlp mit Kaskade für 1440p und 1080p als Fallback ausgeführt.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt die aufgelöste Medien-URL zurück oder wirft RuntimeError.

    Output:
        str: Direkt abspielbare Stream-URL.
    """
    if STRIPCHAT_ROOM_URL_RE.match(room_url):
        return resolve_stripchat_room_source(room_url)
    if XHAMSTER_LIVE_ROOM_URL_RE.match(room_url):
        return resolve_xhamster_live_source(room_url)
    if "chaturbate.com" in room_url.lower():
        try:
            if edge_url := resolve_chaturbate_edge_hls(room_url):
                return edge_url
        except RuntimeError:
            raise

    if not is_command_available("yt-dlp"):
        raise RuntimeError('Tool fehlt: "yt-dlp"')
    attempts = [
        (
            "bestvideo[width=2560][height=1440]+bestaudio/best[width=2560][height=1440]",
        ),
        (
            "bestvideo[width=1920][height=1080]+bestaudio/best[width=1920][height=1080]",
        ),
    ]
    last_error = ""
    for attempt in attempts:
        proc = _run_yt_dlp_url_probe(
            room_url, *(("-f", attempt[0]) if attempt else ()), timeout=4.0
        )
        if proc.returncode == 0:
            if resolved_url := _extract_first_url(proc):
                return resolved_url
            last_error = "Keine abspielbare Stream-URL gefunden."
            continue
        last_error = (
            (proc.stderr or proc.stdout or "").strip()
            or f"yt-dlp fehlgeschlagen (ExitCode {proc.returncode})"
        )
        if "Requested format is not available" in last_error:
            continue
    raise RuntimeError(
        last_error
        or "Stream nicht verfügbar: Es werden nur 1080p und 2K (1440p) unterstützt."
    )


def resolve_website_playback_source(page_url: str) -> str:
    """Löst Webseiten-Quellen ausschließlich für die Wiedergabe auf.

    Input:
        page_url (str): URL der Webseite (z. B. Pornhub, xHamster).

    Was passiert:
        1. Prüfung / Validierung: Prüft die Verfügbarkeit von yt-dlp und wirft RuntimeError bei Fehlen.
        2. Kernverarbeitung / Logik: Führt Probe-Aufrufe mit und ohne Browser-Impersonation aus,
           um Cloudflare- und Bot-Protection zu umgehen.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert die erste gültige Stream-URL oder wirft RuntimeError.

    Output:
        str: Aufgelöste Medien-URL zur Wiedergabe.
    """
    if not is_command_available("yt-dlp"):
        raise RuntimeError('Tool fehlt: "yt-dlp"')
    last_error = ""
    for impersonate in (True, False):
        proc = _run_website_playback_probe(page_url, impersonate=impersonate, timeout=4.0)
        if proc.returncode == 0:
            if resolved_url := _extract_first_url(proc):
                return resolved_url
            last_error = "Keine abspielbare Medien-URL gefunden."
        else:
            last_error = (
                (proc.stderr or proc.stdout or "").strip()
                or f"yt-dlp fehlgeschlagen (ExitCode {proc.returncode})"
            )
    raise RuntimeError(last_error or "Keine abspielbare Medien-URL gefunden.")


def resolve_stripchat_room_source(room_url: str) -> str:
    """Ermittelt die aktuelle HLS-Master-Playlist eines Stripchat-Rooms.

    Input:
        room_url (str): URL des Stripchat-Raums.

    Was passiert:
        1. Prüfung / Validierung: Lädt den HTML-Quelltext der Raum-Seite und prüft den Preloaded-State auf Private Show oder Offline-Status.
        2. Kernverarbeitung / Logik: Extrahiert Model-ID und Fallback-Domains, konstruiert die Master-Playlist-URL und parst Stream-Varianten
           inklusive Mouflon-PSCH-Signaturen.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Initialisiert den lokalen Mouflon-Proxy für die Playlist und gibt die Proxy-URL zurück;
           wirft RuntimeError bei Offline-Status oder Zugriffsproblemen.

    Output:
        str: URL der aufgelösten (oder durch Mouflon geproxten) HLS-Stream-Quelle.
    """
    from src.runtime.settings import DEFAULT_USER_AGENT

    request = Request(
        room_url,
        headers={
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "de-DE,de;q=0.9,en-US;q=0.8,en;q=0.7",
            "Referer": room_url,
            "User-Agent": DEFAULT_USER_AGENT,
        },
    )
    try:
        with urlopen(request, timeout=5.0) as response:
            html = response.read().decode(
                response.headers.get_content_charset() or "utf-8",
                errors="replace",
            )
    except OSError as exc:
        raise RuntimeError(f"Stripchat-Seite konnte nicht geladen werden: {exc}") from exc

    # 1. Prüfe Preloaded-State auf Private Show / Offline-Status
    hosts = ["doppiocdn.com"]
    model_id = None
    start_tag = html.find("window.__PRELOADED_STATE__")
    if start_tag != -1:
        end_tag = html.find("</script>", start_tag)
        m_json = re.search(
            r"window\.__PRELOADED_STATE__\s*=\s*(.+?);?$",
            html[start_tag:end_tag],
            re.DOTALL,
        )
        if m_json:
            try:
                preloaded = json.loads(m_json.group(1).rstrip(";"))
                view_cam = preloaded.get("viewCam", {})
                show = view_cam.get("show")
                if (
                    isinstance(show, dict)
                    and show
                    and not show.get("isDeleted")
                    and not show.get("endedAt")
                    and not show.get("endBy")
                    and not show.get("isEnded")
                    and show.get("mode") in ("p2p", "private", "group", "ticket", "spy")
                ):
                    raise RuntimeError("Model is in a private show")
                model_data = view_cam.get("model", {})
                if isinstance(model_data, dict):
                    if model_data.get("isLive") is False or model_data.get("isOnline") is False:
                        raise RuntimeError("Room is offline")
                    if model_data.get("id"):
                        model_id = str(model_data["id"])
            except json.JSONDecodeError:
                pass

    # 2. Fallback-Domains auslesen (z. B. doppiocdn.com, doppiocdn.media)
    host_m = re.search(r"fallbackDomains\b[^]]*?\[([^\]]+)\]", html)
    if host_m:
        found_hosts = re.findall(r'["\']([a-zA-Z0-9\.\-]+)["\']', host_m.group(1))
        if found_hosts:
            hosts = found_hosts

    # 3. Model-ID aus JSON-Attributen extrahieren, falls noch nicht gefunden
    if not model_id:
        mod_match = re.search(r'"model"\s*:\s*\{[^}]*?"id"\s*:\s*(\d+)', html)
        if mod_match:
            model_id = mod_match.group(1)
        else:
            m_direct = re.search(r'"modelId"\s*:\s*(\d+)', html)
            if m_direct:
                model_id = m_direct.group(1)

    candidate_master: str | None = None
    if model_id:
        host = hosts[0]
        candidate_master = f"https://edge-hls.{host}/hls/{model_id}/master/{model_id}_auto.m3u8"
    else:
        # Fallback: M3U8-Links in der Seite durchsuchen
        candidates = []
        for match in re.finditer(
            r"""https?://[^"'<>\\\s]+?\.m3u8(?:\?[^"'<>\\\s]*)?""", html
        ):
            candidates.append(
                match.group(0)
                .replace("\\/", "/")
                .replace("\\u0026", "&")
                .replace("&amp;", "&")
            )
        if candidates:
            candidate_master = next(
                (url for url in candidates if "/master/" in url or "_auto.m3u8" in url),
                candidates[0],
            )
            candidate_master = urljoin(room_url, candidate_master)

    if not candidate_master:
        raise RuntimeError("Keine HLS-Playlist auf der Stripchat-Seite gefunden.")

    # 4. Master-Playlist abrufen, Mouflon PSCH-Tokens extrahieren und signierte Variante wählen
    try:
        req_chk = Request(
            candidate_master,
            headers={"User-Agent": DEFAULT_USER_AGENT, "Referer": room_url},
        )
        with urlopen(req_chk, timeout=3.5) as resp_chk:
            chk_text = resp_chk.read().decode("utf-8", errors="replace")
            if "#EXT-X-MOUFLON-ADVERT" in chk_text or "/cpa/v2/" in chk_text:
                raise RuntimeError("Model is in a private show (CPA advert trap)")

            psch_keys = re.findall(
                r"#EXT-X-MOUFLON:PSCH:([^:\r\n]+):([^\r\n]+)", chk_text
            )
            from src.runtime.mouflon import load_mouflon_keys
            known_keys = load_mouflon_keys()
            psch_token = None
            for p_ver, p_key in psch_keys:
                if p_key in known_keys:
                    psch_token = (p_ver, p_key)
                    break
            if not psch_token and psch_keys:
                psch_token = psch_keys[0]

            # Varianten mit Bandbreite extrahieren
            lines = chk_text.splitlines()
            variants: list[tuple[int, str]] = []
            for i, line in enumerate(lines):
                if line.startswith("#EXT-X-STREAM-INF:"):
                    bw = 0
                    bw_m = re.search(r"BANDWIDTH=(\d+)", line)
                    if bw_m:
                        bw = int(bw_m.group(1))
                    if i + 1 < len(lines):
                        nxt = lines[i + 1].strip()
                        if nxt and not nxt.startswith("#"):
                            variants.append((bw, urljoin(candidate_master, nxt)))

            if variants:
                variants.sort(key=lambda item: item[0], reverse=True)
                best_variant_url = variants[0][1]
                if psch_token and "pkey=" not in best_variant_url:
                    p_ver, p_key = psch_token
                    sep = "&" if "?" in best_variant_url else "?"
                    best_variant_url = f"{best_variant_url}{sep}psch={p_ver}&pkey={p_key}"

                # Probe auf gewählte Variante
                req_var = Request(
                    best_variant_url,
                    headers={"User-Agent": DEFAULT_USER_AGENT, "Referer": room_url},
                )
                with urlopen(req_var, timeout=3.5) as resp_var:
                    var_text = resp_var.read().decode("utf-8", errors="replace")
                    if "#EXT-X-MOUFLON-ADVERT" in var_text or "/cpa/v2/" in var_text:
                        raise RuntimeError("Model is in a private show (CPA advert trap)")

                from src.runtime.mouflon import get_or_create_mouflon_proxy
                return get_or_create_mouflon_proxy(best_variant_url, referer=room_url)
    except RuntimeError:
        raise
    except Exception:
        pass

    from src.runtime.mouflon import get_or_create_mouflon_proxy
    return get_or_create_mouflon_proxy(candidate_master, referer=room_url)


def resolve_xhamster_live_source(room_url: str) -> str:
    """Ermittelt die aktuelle HLS-Master-Playlist eines xHamster-Live-Rooms.

    Input:
        room_url (str): URL des xHamster-Live-Raums.

    Was passiert:
        1. Prüfung / Validierung: Validiert das URL-Format per Regex (XHAMSTER_LIVE_ROOM_URL_RE).
        2. Kernverarbeitung / Logik: Versucht zunächst die Auflösung über das Stripchat-Backend.
           Schlägt dies fehl, wird die HTML-Seite direkt geladen und nach .m3u8-Playlists durchsucht.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Wählt bevorzugt die Master-Playlist aus und gibt die absolute URL zurück;
           wirft ValueError bzw. RuntimeError bei ungültigen URLs oder fehlendem Stream.

    Output:
        str: Absolute URL der Master-Playlist.
    """
    if not XHAMSTER_LIVE_ROOM_URL_RE.match(room_url):
        raise ValueError("Keine xHamster-Live-Room-URL.")

    # xHamsterLive nutzt das Stripchat-Backend
    try:
        return resolve_stripchat_room_source(room_url)
    except RuntimeError:
        raise
    except Exception:
        pass

    from src.runtime.settings import DEFAULT_USER_AGENT

    request = Request(
        room_url,
        headers={
            "Accept": "text/html,application/xhtml+xml",
            "Referer": room_url,
            "User-Agent": DEFAULT_USER_AGENT,
        },
    )
    try:
        with urlopen(request, timeout=5.0) as response:
            html = response.read().decode(
                response.headers.get_content_charset() or "utf-8",
                errors="replace",
            )
    except OSError as exc:
        raise RuntimeError(
            f"xHamster-Live-Seite konnte nicht geladen werden: {exc}"
        ) from exc

    candidates = []
    for match in re.finditer(
        r"""https?://[^"'<>\\\s]+?\.m3u8(?:\?[^"'<>\\\s]*)?""", html
    ):
        candidates.append(
            match.group(0)
            .replace("\\/", "/")
            .replace("\\u0026", "&")
            .replace("&amp;", "&")
        )
    if not candidates:
        raise RuntimeError(
            "Keine HLS-Playlist auf der xHamster-Live-Seite gefunden."
        )
    master = next(
        (url for url in candidates if "/master/" in url or "_auto.m3u8" in url),
        candidates[0],
    )
    return urljoin(room_url, master)

