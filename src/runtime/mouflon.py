from __future__ import annotations

import base64
import hashlib
import http.server
import itertools
import json
import logging
from pathlib import Path
import threading
from urllib.parse import urljoin

from .core import app_path

logger = logging.getLogger(__name__)

MOUFLON_KEYS_FILENAME = "stripchat_mouflon_keys.json"
_cached_key_hashes: dict[str, bytes] = {}


def get_mouflon_keys_path() -> Path:
    """Ermittelt den absoluten Dateipfad zur Konfigurationsdatei der Mouflon-Schlüssel.

    Input:
        Keine.

    Was passiert:
        1. Ermittlung des Datenverzeichnisses über `app_path("data")`.
        2. Sicherstellen der Verzeichnisexistenz (`mkdir`).
        3. Zusammensetzen und Rückgabe des Zielpfads mit `MOUFLON_KEYS_FILENAME`.

    Output:
        Path: Absoluter Pfad zur Mouflon-Schlüsseldatei `stripchat_mouflon_keys.json`.
    """
    data_dir = app_path("data")
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / MOUFLON_KEYS_FILENAME


def load_mouflon_keys() -> dict[str, str]:
    """Lädt bekannte Mouflon-Entschlüsselungsschlüssel (Mapping von pkey zu pdkey) aus der JSON-Datei.

    Input:
        Keine.

    Was passiert:
        1. Ermittlung des Dateipfads über `get_mouflon_keys_path` mit Fallback auf das Root-Verzeichnis.
        2. Einlesen der JSON-Datei bei Existenz; bei Fehlen Rückgabe eines leeren Wörterbuchs.
        3. Parsen des JSON-Inhalts und Validierung als Wörterbuch.
        4. Rückgabe des Schlüssel-Mappings oder eines leeren Wörterbuchs bei Lese- oder JSON-Fehlern.

    Output:
        dict[str, str]: Wörterbuch mit pkey-pdkey-Paaren.
    """
    keys_file = get_mouflon_keys_path()
    if not keys_file.exists():
        # Fallback auf Workspace-Wurzel oder alt/ falls vorhanden
        root_file = app_path() / MOUFLON_KEYS_FILENAME
        if root_file.exists():
            keys_file = root_file
        else:
            return {}
    try:
        with keys_file.open("r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception as exc:
        logger.warning(f"Fehler beim Laden von {MOUFLON_KEYS_FILENAME}: {exc}")
        return {}


def save_mouflon_keys(keys: dict[str, str]) -> None:
    """Speichert oder aktualisiert Mouflon-Entschlüsselungsschlüssel in der persistenten JSON-Datei.

    Input:
        keys (dict[str, str]): Wörterbuch neuer oder aktualisierter Schlüsselpaare.

    Was passiert:
        1. Ermittlung des Schlüsseldateipfads via `get_mouflon_keys_path`.
        2. Laden vorhandener Schlüssel via `load_mouflon_keys` und Aktualisieren mit den neuen Werten.
        3. Atomares Schreiben der formatierten JSON-Struktur mit Einrückung in die Datei.
        4. Abfangen von I/O-Fehlern und Protokollierung über den Logger.

    Output:
        None: Speichert die Daten auf dem Dateisystem.
    """
    keys_file = get_mouflon_keys_path()
    try:
        existing = load_mouflon_keys()
        existing.update(keys)
        with keys_file.open("w", encoding="utf-8") as f:
            json.dump(existing, f, indent=2)
    except Exception as exc:
        logger.warning(f"Fehler beim Speichern von {MOUFLON_KEYS_FILENAME}: {exc}")


def decode_mouflon_segment(encrypted_b64: str, pdkey: str) -> str:
    """Dekodiert ein Base64-verschlüsseltes Mouflon-Segment mittels SHA256-XOR-Keystream.

    Input:
        encrypted_b64 (str): Verschlüsselter und URL-Safe Base64-kodierter Segment-String.
        pdkey (str): Entschlüsselungsschlüssel (Klartext oder 'hex:'-Präfix).

    Was passiert:
        1. Berechnung und Zwischenspeichern des 32-Byte-Schlüssel-Hashes (SHA-256 oder Hex-Bytes).
        2. Bereinigen und Auffüllen des URL-Safe Base64-Paddings ('-', '_' zu '+', '/').
        3. Base64-Dekodierung in Rohbytes.
        4. Byte-weise XOR-Verknüpfung der Chiffrate mit dem zyklischen Keystream.
        5. Dekodierung des resultierenden Klartexts als UTF-8 mit Ersetzungszeichen bei Fehlern.

    Output:
        str: Entschlüsselter Klartext-Segmentname bzw. URI.
    """
    if pdkey not in _cached_key_hashes:
        if pdkey.startswith("hex:"):
            _cached_key_hashes[pdkey] = bytes.fromhex(pdkey[4:])
        else:
            _cached_key_hashes[pdkey] = hashlib.sha256(pdkey.encode("utf-8")).digest()
    hash_bytes = _cached_key_hashes[pdkey]
    
    # URL-Safe Base64 Padding korrigieren
    padded = encrypted_b64.replace("-", "+").replace("_", "/")
    padded += "=" * ((4 - len(padded) % 4) % 4)
    encrypted_data = base64.b64decode(padded)
    
    decrypted = bytes(
        a ^ b for (a, b) in zip(encrypted_data, itertools.cycle(hash_bytes))
    )
    return decrypted.decode("utf-8", errors="replace")


def extract_mouflon_info(m3u8_text: str) -> tuple[str | None, str | None]:
    """Extrahiert die Mouflon-Protokollversion (v1/v2) und den pkey aus dem M3U8-Header.

    Input:
        m3u8_text (str): Roher Textinhalt der M3U8-Playlist.

    Was passiert:
        1. Zeilenweises Durchsuchen des Playlists-Texts.
        2. Auffinden der Markierungszeile `#EXT-X-MOUFLON:PSCH:`.
        3. Aufspalten der Doppelpunkte und Extrahieren von Versionsstring und Schlüsselkennung.
        4. Rückgabe von (Version, pkey) oder (None, None) bei Fehlen.

    Output:
        tuple[str | None, str | None]: 2-Tupel aus (psch_version, pkey) oder (None, None).
    """
    for line in m3u8_text.splitlines():
        line = line.strip()
        if line.startswith("#EXT-X-MOUFLON:PSCH:"):
            parts = line.split(":")
            if len(parts) >= 4:
                return parts[2], parts[3]
    return None, None


def decode_m3u8_content(
    content: str,
    base_url: str = "",
    custom_keys: dict[str, str] | None = None,
) -> tuple[str, bool]:
    """Dekodiert eine Mouflon-obfuskierte M3U8-Playlist und ersetzt Dummy-Links durch entschlüsselte Segmente.

    Input:
        content (str): Roher Textinhalt der M3U8-Playlist.
        base_url (str): Optionale Basis-URL zur Auflösung relativer Segmentpfade (Standard: "").
        custom_keys (dict[str, str] | None): Optionales Wörterbuch mit Mouflon-Schlüsseln.

    Was passiert:
        1. Prüfung auf Vorhandensein des Mouflon-Headers (`#EXT-X-MOUFLON:`); falls abwesend, unveränderte Rückgabe mit False.
        2. Extrahieren von Version (v1 oder v2) und pkey via `extract_mouflon_info`.
        3. Laden und Nachschlagen des passenden `pdkey`; Abbruch bei fehlendem Schlüssel.
        4. Iteration über alle Zeilen, Entschlüsseln der FILE-/URI-Tags und Ersetzen der 'media.mp4'-Dummies.
        5. Rekonstruktion der Playlist als String und Rückgabe mit Erfolgs-Flag True.

    Output:
        tuple[str, bool]: Tupel aus bereinigtem M3U8-Text und Erfolgs-Boolean (True wenn dekodiert).
    """
    if "#EXT-X-MOUFLON:" not in content:
        return content, False

    psch, pkey = extract_mouflon_info(content)
    if not psch or not pkey:
        return content, False

    keys = custom_keys if custom_keys is not None else load_mouflon_keys()
    pdkey = keys.get(pkey)

    # Wenn kein pdkey bekannt ist, können wir den Stream nicht dekodieren
    if not pdkey:
        return content, False

    mouflon_dummy = "media.mp4"
    if psch == "v1":
        file_attr = "#EXT-X-MOUFLON:FILE:"
    elif psch == "v2":
        file_attr = "#EXT-X-MOUFLON:URI:"
    else:
        return content, False

    decoded_lines: list[str] = []
    last_decoded_file: str | None = None

    for line in content.splitlines():
        if line.startswith(file_attr):
            try:
                if psch == "v1":
                    last_decoded_file = decode_mouflon_segment(
                        line[len(file_attr):].strip(), pdkey
                    )
                elif psch == "v2":
                    uri = line[len(file_attr):].strip()
                    parts = uri.split("_")
                    if len(parts) >= 3 and parts[-1].startswith("part") and parts[-2].isdigit():
                        encoded_part = parts[-3]
                    elif len(parts) >= 2:
                        encoded_part = parts[-2]
                    else:
                        encoded_part = None

                    if encoded_part:
                        decoded_part = decode_mouflon_segment(
                            encoded_part[::-1], pdkey
                        )
                        resolved_uri = uri.replace(encoded_part, decoded_part)
                    else:
                        resolved_uri = uri
                    if base_url:
                        last_decoded_file = urljoin(base_url, resolved_uri)
                    else:
                        last_decoded_file = resolved_uri
            except Exception as exc:
                logger.debug(f"Fehler bei Mouflon-Segmentdekodierung: {exc}")
                last_decoded_file = None
            continue

        if mouflon_dummy in line and last_decoded_file:
            if line.startswith("#EXT-X-PART:"):
                # Ersetze die Dummy-URI im PART-Tag
                import re
                line_fixed = re.sub(r'URI="[^"]*media\.mp4"', f'URI="{last_decoded_file}"', line)
                if line_fixed == line:
                    line_fixed = line.replace(mouflon_dummy, last_decoded_file)
                decoded_lines.append(line_fixed)
            elif line.strip().endswith(mouflon_dummy) or line.strip() == mouflon_dummy:
                decoded_lines.append(last_decoded_file)
            else:
                decoded_lines.append(line.replace(mouflon_dummy, last_decoded_file))
            last_decoded_file = None
        else:
            decoded_lines.append(line)

    return "\n".join(decoded_lines), True


class MouflonHLSProxy:
    """Lokaler HTTP-Proxy-Server, der Mouflon-Playlists on-the-fly für FFmpeg dekodiert.

    Attribute:
        upstream_url (str): Ursprüngliche Upstream-M3U8-URL des Streams.
        referer (str): HTTP-Referer-Header für Upstream-Anfragen.
        user_agent (str): HTTP-User-Agent für Upstream-Anfragen.
        keys (dict[str, str]): Wörterbuch bekannter Mouflon-Schlüssel.
        port (int): Dynamisch zugewiesener lokaler TCP-Port des HTTP-Servers.
        _server (http.server.HTTPServer | None): Instanz des laufenden HTTP-Servers oder None.
        _thread (threading.Thread | None): Hintergrundthread, in dem der Server läuft.
    """

    def __init__(
        self,
        upstream_url: str,
        referer: str = "",
        user_agent: str = "",
        keys: dict[str, str] | None = None,
    ):
        """Initialisiert die MouflonHLSProxy-Instanz mit Upstream-URL, Headern und Schlüsseln.

        Input:
            upstream_url (str): Upstream-Stream-URL.
            referer (str): Optionaler Referer-Header (Standard: 'https://stripchat.com').
            user_agent (str): Optionaler User-Agent-String.
            keys (dict[str, str] | None): Optionales Schlüsselwörterbuch; falls None, wird `load_mouflon_keys` genutzt.

        Was passiert:
            1. Zuweisung der Upstream-URL, Referer- und User-Agent-Header.
            2. Laden der Mouflon-Schlüssel via `load_mouflon_keys`, falls keine übergeben wurden.
            3. Initialisierung der internen Server- und Thread-Referenzen.

        Output:
            None: Initialisiert das Proxy-Objekt.
        """
        self.upstream_url = upstream_url
        self.referer = referer or "https://stripchat.com"
        self.user_agent = user_agent or "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        self.keys = keys or load_mouflon_keys()
        self._server: http.server.HTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.port = 0

    def start(self) -> str:
        """Startet den lokalen HTTP-Server im Hintergrund und liefert die lokale Proxy-URL.

        Input:
            Keine.

        Was passiert:
            1. Erzeugung der internen `_Handler`-Klasse zur Abwicklung von HTTP-GET-Requests.
            2. Bindung des HTTPServers an '127.0.0.1' mit Port 0 (automatische Portvergabe des OS).
            3. Auslesen des zugewiesenen Ports und Starten der `serve_forever`-Schleife in einem Daemon-Thread.
            4. Rückgabe der lokalen Proxy-M3U8-URL.

        Output:
            str: Lokale URL zur dekodierten Playlist (z. B. 'http://127.0.0.1:<port>/live.m3u8').
        """
        from urllib.request import Request, urlopen

        proxy_self = self

        class _Handler(http.server.BaseHTTPRequestHandler):
            """HTTP-Request-Handler für den lokalen Mouflon HLS-Proxy-Server."""

            def do_GET(self):
                """Behandelt GET-Anfragen, ruft die Upstream-Playlist ab und liefert sie dekodiert aus.

                Input:
                    Keine (Instanzmethode des Request-Handlers).

                Was passiert:
                    1. Aufbau des HTTP-Requests mit konfiguriertem User-Agent und Referer zur Upstream-URL.
                    2. Abruf des Rohinhalts via `urlopen` mit 8 Sekunden Timeout.
                    3. On-the-fly Dekodierung des M3U8-Inhalts via `decode_m3u8_content`.
                    4. Senden des HTTP-Status 200, Content-Type 'application/vnd.apple.mpegurl' und der UTF-8-Nutzlast.
                    5. Im Fehlerfall: Senden des HTTP-Status 500 mit Fehlermeldung.

                Output:
                    None: Schreibt die HTTP-Antwort direkt auf den Ausgabestream `wfile`.
                """
                try:
                    req = Request(
                        proxy_self.upstream_url,
                        headers={
                            "User-Agent": proxy_self.user_agent,
                            "Referer": proxy_self.referer,
                        },
                    )
                    with urlopen(req, timeout=8) as resp:
                        raw_text = resp.read().decode("utf-8", errors="replace")

                    decoded_text, is_decoded = decode_m3u8_content(
                        raw_text,
                        base_url=proxy_self.upstream_url,
                        custom_keys=proxy_self.keys,
                    )
                    data = decoded_text.encode("utf-8")
                    self.send_response(200)
                    self.send_header(
                        "Content-Type", "application/vnd.apple.mpegurl"
                    )
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.end_headers()
                    self.wfile.write(data)
                except Exception as exc:
                    self.send_error(500, str(exc))

            def log_message(self, *args):
                """Unterdrückt das standardmäßige Konsolen-Logging eingehender HTTP-Anfragen.

                Input:
                    *args (Any): Beliebige Argumente der Standard-Logging-Methode.

                Was passiert:
                    1. Verwerfen aller Logging-Parameter ohne Konsolenausgabe.

                Output:
                    None: Verhindert störende Terminalausgaben.
                """
                pass

        self._server = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
        self.port = self._server.server_address[1]
        self._thread = threading.Thread(
            target=self._server.serve_forever, daemon=True
        )
        self._thread.start()
        return f"http://127.0.0.1:{self.port}/live.m3u8"

    def stop(self) -> None:
        """Stoppt den lokalen Proxy-Server und gibt den Port und Netzwerkressourcen frei.

        Input:
            Keine.

        Was passiert:
            1. Prüfung, ob `self._server` aktiv ist; falls nicht, früher Abbruch.
            2. Herunterfahren des Servers via `shutdown()` und Schließen des Sockets via `server_close()`.
            3. Abfangen etwaiger Socket-Exceptions und Zurücksetzen der Referenz auf None.

        Output:
            None: Beendet den HTTP-Server.
        """
        if self._server:
            try:
                self._server.shutdown()
                self._server.server_close()
            except Exception:
                pass
            self._server = None


_active_mouflon_proxies: dict[str, tuple[MouflonHLSProxy, str]] = {}


def get_or_create_mouflon_proxy(upstream_url: str, referer: str = "") -> str:
    """Liefert eine lokale Proxy-URL für Mouflon-Streams oder die unveränderte URL als Fallback.

    Input:
        upstream_url (str): Zu prüfende Stream-URL.
        referer (str): Optionaler HTTP-Referer-Header.

    Was passiert:
        1. Vorfilterung der Hostnamen ('doppiocdn', 'stripchat', 'xhamster'); bei Nichterfüllung direkte Rückgabe von `upstream_url`.
        2. Laden bekannter Mouflon-Schlüssel; falls keine Schlüssel vorhanden sind, unveränderte Rückgabe.
        3. Prüfung auf bereits laufenden Proxy für dieselbe Upstream-URL im Cache `_active_mouflon_proxies`.
        4. Instanziierung eines neuen `MouflonHLSProxy`, Start des Servers und Cachen des Ergebnisses.
        5. Rückgabe der lokalen Proxy-URL oder der Upstream-URL bei Fehlern.

    Output:
        str: Lokale Proxy-URL oder unveränderte Upstream-URL.
    """
    if not any(h in upstream_url.lower() for h in ("doppiocdn", "stripchat", "xhamster")):
        return upstream_url
    keys = load_mouflon_keys()
    if not keys:
        return upstream_url
    if upstream_url in _active_mouflon_proxies:
        proxy_inst, local_url = _active_mouflon_proxies[upstream_url]
        if proxy_inst._server is not None:
            return local_url
    proxy = MouflonHLSProxy(upstream_url=upstream_url, referer=referer, keys=keys)
    try:
        local_url = proxy.start()
        _active_mouflon_proxies[upstream_url] = (proxy, local_url)
        return local_url
    except Exception as exc:
        logger.warning(f"Konnte Mouflon-Proxy nicht starten: {exc}")
        return upstream_url


def stop_all_mouflon_proxies() -> None:
    """Stoppt alle aktiven lokalen Mouflon-HLS-Proxy-Instanzen und leert den Cache.

    Input:
        Keine.

    Was passiert:
        1. Iteration über alle im globalen Cache `_active_mouflon_proxies` registrierten Proxy-Instanzen.
        2. Aufruf von `stop()` auf jeder Instanz zum Beenden der HTTP-Server und Freigeben der Sockets.
        3. Leeren des Wörterbuchs `_active_mouflon_proxies`.

    Output:
        None: Bereinigt alle aktiven Proxy-Server.
    """
    for proxy_inst, _ in _active_mouflon_proxies.values():
        proxy_inst.stop()
    _active_mouflon_proxies.clear()

