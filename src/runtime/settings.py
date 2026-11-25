from __future__ import annotations

import json
import math
import os
import threading
import time
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from uuid import uuid4

import psutil

from .core import app_path

DATA_DIR = app_path("data")
DEFAULT_DOWNLOAD_DIR = DATA_DIR / "Downloads"
DOWNLOAD_DIR_CONFIG = DATA_DIR / ".download_dir.txt"
LEGACY_SOURCE_HISTORY_CONFIG = DATA_DIR / ".source_history.txt"
URL_HISTORY_CONFIG = DATA_DIR / ".url_history.txt"
FILE_HISTORY_CONFIG = DATA_DIR / ".file_history.txt"
APP_SETTINGS_CONFIG = DATA_DIR / ".app_settings.json"
DOWNLOAD_HISTORY_CONFIG = DATA_DIR / ".download_history.json"
PENDING_DOWNLOAD_QUEUE_CONFIG = DATA_DIR / ".pending_download_queue.json"
PLAYER_LINK_INBOX_DIR = DATA_DIR / ".player_link_inbox"
DOWNLOAD_REQUEST_INBOX_DIR = DATA_DIR / ".download_request_inbox"
ACTIVE_PLAYERS_FILE = DATA_DIR / ".active_players.json"
MAIN_APP_HEARTBEAT_FILE = DATA_DIR / ".main_app_heartbeat"
# Single-file inbox for Roomcards → Player actions (atomic write)
ROOMCARDS_INBOX_FILE = DATA_DIR / ".inbox.json"
MAX_SOURCE_HISTORY = 20
MAX_COMPLETED_DOWNLOAD_HISTORY = 200
MAX_PENDING_DOWNLOAD_QUEUE = 50
# Spalten-Stepper in der Menueleiste erlaubt 1-8; hier gleich halten,
# sonst wird eine gespeicherte Auswahl beim Neustart stillschweigend gekappt.
MIN_COLS = 1
MAX_COLS = 8
# Standard-User-Agent für ausgehende HTTP-Anfragen (HLS-Auflösung, Strategie-Check usw.)
DEFAULT_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

_SETTINGS_LOCK = threading.RLock()


def _atomic_write_json(
    config_path: Path,
    payload: Any,
    indent: int | None = 2,
    ensure_ascii: bool = False,
) -> None:
    """Schreibt JSON-Daten atomar und kollisionsfrei über eine temporäre Datei.

    Input:
        config_path (Path): Zieldateipfad der JSON-Konfigurationsdatei.
        payload (Any): Zu serialisierende Python-Datenstruktur.
        indent (int | None): Anzahl Leerzeichen für Einrückung (Standard: 2).
        ensure_ascii (bool): Ob Nicht-ASCII-Zeichen escaped werden sollen (Standard: False).

    Was passiert:
        1. Sicherstellen, dass das übergeordnete Verzeichnis existiert.
        2. Formatieren des Payloads als JSON-String.
        3. Schreiben in eine prozess- und zeitstempel-eindeutige temporäre Datei unter `_SETTINGS_LOCK`.
        4. Atomare Ersetzung der Zieldatei via `os.replace` mit Bereinigung im Fehlerfall.

    Output:
        None: Schreibt die Datei atomar auf das Dateisystem.
    """
    config_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = config_path.with_name(
        f"{config_path.name}.tmp.{os.getpid()}_{time.time_ns()}"
    )
    content = json.dumps(
        payload,
        indent=indent,
        sort_keys=True if indent is not None else False,
        ensure_ascii=ensure_ascii,
    )
    with _SETTINGS_LOCK:
        try:
            tmp_path.write_text(content, encoding="utf-8")
            os.replace(tmp_path, config_path)
        except Exception as exc:
            try:
                from .core import append_runtime_log

                append_runtime_log(
                    "system_resilience",
                    "atomic_write_json_replace_failed",
                    path=str(config_path),
                    error=str(exc),
                )
            except Exception:
                pass
            try:
                config_path.write_text(content, encoding="utf-8")
            except Exception:
                pass
            finally:
                try:
                    if tmp_path.exists():
                        tmp_path.unlink(missing_ok=True)
                except Exception:
                    pass

DEFAULT_APP_SETTINGS = {
    "window_width": 1700,
    "window_height": 1000,
    "cols": 3,
    "download_tab": "active",
    "download_panel_collapsed": False,
    "live_stream_mode": "direct",
    "download_dir": str(DEFAULT_DOWNLOAD_DIR),  # Download-Verzeichnis
    "roomcard_refresh_interval_seconds": 60,
    "roomcard_fetch_limit": 90,
    "roomcard_favorites": [],
    "roomcard_favorite_thumbnails": {},
    "download_prompt_on_complete": False,
    "last_session_sources": [],
    "master_volume": 100.0,
    "default_player_volume": 100.0,
    "default_player_muted": True,
    "single_audio_mode": False,  # Feature: Ton folgt dem Maus-Hover / Fokus
    "roomcard_feed_url": "",
    "roomcard_keywords": "",
    "roomcard_tags": "",
    "roomcard_tag_match_mode": "any",
    "roomcard_web_keywords": "",
    "roomcard_web_tags": [],
    "roomcard_web_tag_mode": "any",
    "roomcard_window_width": 1280,
    "roomcard_window_height": 900,
    "roomcard_preview_fps": 15.0,
    # Silence/Freeze Detection: Logging nur, kein Abort
    # Begründung: Nutzer möchte Videos nicht abbrechen wenn Person Zimmer verlässt
    # Stattdessen: Post-Processing mit video_trim.py basierend auf geloggten Events
    "silence_detection_enabled": False,
    "silence_abort_threshold_seconds": 120,
    "freeze_detection_enabled": False,
    "freeze_abort_threshold_seconds": 120,

    # Audio Processing
    "loudness_measurement_enabled": True,  # Feature-Flag für Loudness-Normalisierung
    "loudness_threshold_db": -20.0,        # Schwellenwert: Normalisiere wenn < -20 dB
    "loudness_target_db": -16.0,           # Ziel-Lautstärke: Normalisiere auf -16 LUFS

    # UI & Stream-Qualität
    "ui_scale": 1.0,          # UI-Skalierungsfaktor (1.0 – 2.0)
    "min_stream_height": 1080, # Mindestauflösung für HLS-Playback-Variantenauswahl (px)
    "pause_on_minimize": True, # Pausiert Player bei Minimierung des Fensters zur Ressourcenschonung
}
ROOMCARD_REFRESH_INTERVAL_VALUES = {0, 5, 10, 15, 30, 60, 120}
ROOMCARD_FETCH_LIMIT_VALUES = {0, 30, 60, 90, 120, 180, 200, 360}
DOWNLOAD_TAB_VALUES = {"active", "kept", "deleted"} # nicht mehr ajtuell, nur noche ein tab
LIVE_STREAM_MODE_VALUES = {"direct"}
ROOMCARD_TAG_MATCH_MODE_VALUES = {"any", "all"}
ROOMCARD_WEB_TAG_MODE_VALUES = {"any", "all", "exclude"}
TRUE_SETTING_VALUES = {"1", "true", "yes", "on"}
FALSE_SETTING_VALUES = {"0", "false", "no", "off"}


def _normalize_bool_setting(value: Any, default: bool) -> bool:
    """Normalisiert boolesche Einstellungen ohne Truthiness-Fehler bei Textwerten."""
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in TRUE_SETTING_VALUES:
            return True
        if normalized in FALSE_SETTING_VALUES:
            return False
        return default
    if value is None:
        return default
    return bool(value)


def _normalize_download_dir(value: str | Path) -> str:
    """Normalisiert den Pfad des Download-Verzeichnisses und validiert ihn.

    Input:
        value (str | Path): Roher Pfadstring oder Path-Objekt.

    Was passiert:
        1. Bereinigen von Leerzeichen; bei leerem Wert Rückgabe von `DEFAULT_DOWNLOAD_DIR`.
        2. Auflösung relativer Pfade und Tilde-Expansion via `Path.expanduser().resolve()`.
        3. Rückgabe des absoluten Pfadstrings oder Fallback auf `DEFAULT_DOWNLOAD_DIR` bei Fehlern.

    Output:
        str: Absoluter, normalisierter Pfadstring des Download-Ordners.
    """
    text = str(value or "").strip()
    if not text:
        return str(DEFAULT_DOWNLOAD_DIR)
    try:
        resolved = Path(text).expanduser().resolve()
        return str(resolved)
    except Exception:
        return str(DEFAULT_DOWNLOAD_DIR)


def load_download_dir() -> Path:
    """Lädt das konfigurierte Download-Verzeichnis aus den App-Einstellungen.

    Input:
        Keine.

    Was passiert:
        1. Einlesen der aktuellen Einstellungen über `load_app_settings`.
        2. Auslesen des Werts 'download_dir' (Fallback auf `DEFAULT_DOWNLOAD_DIR`).
        3. Automatische Erstellung des Verzeichnisses auf der Festplatte (`mkdir(parents=True, exist_ok=True)`).
        4. Rückgabe als `Path`-Objekt.

    Output:
        Path: Pfadobjekt zum aktiven Download-Verzeichnis.
    """
    settings = load_app_settings()
    raw_value = settings.get("download_dir", "").strip()
    if not raw_value:
        return DEFAULT_DOWNLOAD_DIR
    try:
        path = Path(raw_value).expanduser().resolve()
        # Erstelle Ordner automatisch wenn nicht vorhanden
        path.mkdir(parents=True, exist_ok=True)
        return path
    except Exception:
        pass
    return DEFAULT_DOWNLOAD_DIR


def save_download_dir(path: Path) -> Path:
    """Speichert ein neues Download-Verzeichnis in den App-Einstellungen.

    Input:
        path (Path): Neues Zielverzeichnis.

    Was passiert:
        1. Auflösung des absoluten Pfads und Erstellen des Ordners bei Bedarf.
        2. Laden der aktuellen Einstellungen via `load_app_settings`.
        3. Aktualisieren des Schlüssels 'download_dir' und Speichern via `save_app_settings`.
        4. Rückgabe des aufgelösten `Path`-Objekts.

    Output:
        Path: Aufgelöster Pfad des gespeicherten Download-Verzeichnisses.
    """
    resolved = path.expanduser().resolve()
    try:
        resolved.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    settings = load_app_settings()
    settings["download_dir"] = str(resolved)
    save_app_settings(settings)
    return resolved


def _normalize_url_history(values: Sequence[str]) -> list[str]:
    """Bereinigt, dedupliziert und begrenzt eine Liste von Verlaufs-URLs.

    Input:
        values (Sequence[str]): Liste roher URL-Strings.

    Was passiert:
        1. Entfernen führender/nachfolgender Leerzeichen und Anführungszeichen.
        2. Validierung auf gültiges HTTP-/HTTPS-Schema.
        3. Deduplizierung unter Beibehaltung der Reihenfolge.
        4. Begrenzung auf maximal `MAX_SOURCE_HISTORY` Einträge.

    Output:
        list[str]: Normalisierte Liste gültiger HTTP(S)-URLs.
    """
    normalized: list[str] = []
    seen: set[str] = set()
    for raw_value in values:
        value = raw_value.strip().strip('"').strip("'")
        if not value:
            continue
        if not (value.startswith("http://") or value.startswith("https://")):
            continue
        if value in seen:
            continue
        normalized.append(value)
        seen.add(value)
        if len(normalized) >= MAX_SOURCE_HISTORY:
            break
    return normalized


def _normalize_file_history(values: Sequence[str]) -> list[str]:
    """Bereinigt, dedupliziert und begrenzt eine Liste von Verlaufs-Datei-URIs.

    Input:
        values (Sequence[str]): Liste roher Datei-URI-Strings.

    Was passiert:
        1. Bereinigen von Leerzeichen und Anführungszeichen.
        2. Validierung auf das Dateischema ('file:///').
        3. Deduplizierung über ein Besuchs-Set.
        4. Begrenzung auf maximal `MAX_SOURCE_HISTORY` Einträge.

    Output:
        list[str]: Normalisierte Liste gültiger Datei-URIs.
    """
    normalized: list[str] = []
    seen: set[str] = set()
    for raw_value in values:
        value = raw_value.strip().strip('"').strip("'")
        if not value or not value.startswith("file:///"):
            continue
        if value in seen:
            continue
        normalized.append(value)
        seen.add(value)
        if len(normalized) >= MAX_SOURCE_HISTORY:
            break
    return normalized


def _load_history_lines(path: Path) -> list[str]:
    """Liest Textzeilen aus einer Verlaufs-Konfigurationsdatei ein.

    Input:
        path (Path): Pfad zur Verlaufsdatei.

    Was passiert:
        1. Versuch des Einlesens des Dateiinhalts im UTF-8-Zeichensatz.
        2. Aufspalten des Textes in einzelne Zeilen.
        3. Rückgabe der Zeilenliste oder einer leeren Liste bei fehlender Datei.

    Output:
        list[str]: Liste der gelesenen Textzeilen.
    """
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []


def load_url_history() -> list[str]:
    """Lädt den Verlauf zuletzt verwendeter Stream- und Web-URLs.

    Input:
        Keine.

    Was passiert:
        1. Einlesen der Zeilen aus `URL_HISTORY_CONFIG`.
        2. Falls vorhanden: Normalisierung über `_normalize_url_history`.
        3. Falls nicht vorhanden: Einlesen und Migration aus der Legacy-Datei `LEGACY_SOURCE_HISTORY_CONFIG`.
        4. Rückgabe der normalisierten URL-Liste.

    Output:
        list[str]: Liste der zuletzt genutzten URLs.
    """
    raw_values = _load_history_lines(URL_HISTORY_CONFIG)
    if raw_values:
        return _normalize_url_history(raw_values)
    return _normalize_url_history(_load_history_lines(LEGACY_SOURCE_HISTORY_CONFIG))


def save_url_history(values: Sequence[str]) -> list[str]:
    """Speichert eine Liste von Stream-URLs im persistenten URL-Verlauf.

    Input:
        values (Sequence[str]): Zu speichernde URL-Strings.

    Was passiert:
        1. Normalisierung und Begrenzung der URLs via `_normalize_url_history`.
        2. Sicherstellen der Verzeichnisexistenz.
        3. Zeilenweises Schreiben der URLs in `URL_HISTORY_CONFIG` mit UTF-8-Kodierung.
        4. Rückgabe der bereinigten Liste.

    Output:
        list[str]: Gespeicherte und normalisierte URL-Liste.
    """
    normalized = _normalize_url_history(values)
    URL_HISTORY_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    URL_HISTORY_CONFIG.write_text("\n".join(normalized), encoding="utf-8")
    return normalized


def remember_url_source(value: str) -> list[str]:
    """Fügt eine Stream-URL an oberster Stelle des URL-Verlaufs ein und persistiert diesen.

    Input:
        value (str): Neu hinzugefügte URL.

    Was passiert:
        1. Bereinigung des Strings von Leerzeichen und Anführungszeichen.
        2. Prüfung auf HTTP(S)-Schema; bei Nichtübereinstimmung unveränderter Rückgabewert.
        3. Einfügen an den Anfang der Historie und Persistierung via `save_url_history`.

    Output:
        list[str]: Aktualisierte Liste des URL-Verlaufs.
    """
    normalized_value = value.strip().strip('"').strip("'")
    if not normalized_value.startswith(("http://", "https://")):
        return load_url_history()
    return save_url_history([normalized_value, *load_url_history()])


def load_file_history() -> list[str]:
    """Lädt den Verlauf zuletzt geöffneter lokaler Mediendateien (file:/// URIs).

    Input:
        Keine.

    Was passiert:
        1. Einlesen der Zeilen aus `FILE_HISTORY_CONFIG`.
        2. Normalisierung via `_normalize_file_history` bei Vorhandensein.
        3. Fallback auf `LEGACY_SOURCE_HISTORY_CONFIG`, falls noch keine neue Verlaufsdatei existiert.
        4. Rückgabe der normalisierten Datei-URI-Liste.

    Output:
        list[str]: Liste zuletzt geöffneter Datei-URIs.
    """
    raw_values = _load_history_lines(FILE_HISTORY_CONFIG)
    if raw_values:
        return _normalize_file_history(raw_values)
    return _normalize_file_history(_load_history_lines(LEGACY_SOURCE_HISTORY_CONFIG))


def save_file_history(values: Sequence[str]) -> list[str]:
    """Speichert die Liste lokaler Datei-URIs im persistenten Dateiverlauf.

    Input:
        values (Sequence[str]): Liste von Datei-URIs.

    Was passiert:
        1. Normalisierung und Begrenzung via `_normalize_file_history`.
        2. Sicherstellen der Verzeichnisexistenz.
        3. Schreiben der Zeilen in `FILE_HISTORY_CONFIG` mit UTF-8-Kodierung.
        4. Rückgabe der bereinigten Liste.

    Output:
        list[str]: Gespeicherte und normalisierte Datei-URI-Liste.
    """
    normalized = _normalize_file_history(values)
    FILE_HISTORY_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    FILE_HISTORY_CONFIG.write_text("\n".join(normalized), encoding="utf-8")
    return normalized


def remember_file_source(value: str) -> list[str]:
    """Fügt eine Datei-URI an oberster Stelle des Dateiverlaufs ein und speichert diesen ab.

    Input:
        value (str): Neu hinzugefügte Datei-URI ('file:///...').

    Was passiert:
        1. Bereinigung von Leerzeichen und Anführungszeichen.
        2. Prüfung auf Präfix 'file:///'; bei Fehlen unveränderter Verlauf.
        3. Voranstellen an die bestehende Historie und Speichern via `save_file_history`.

    Output:
        list[str]: Aktualisierte Liste des Dateiverlaufs.
    """
    normalized_value = value.strip().strip('"').strip("'")
    if not normalized_value.startswith("file:///"):
        return load_file_history()
    return save_file_history([normalized_value, *load_file_history()])


def load_source_history() -> list[str]:
    """Lädt den kombinierten Verlauf aus Web-URLs und lokalen Mediendateien.

    Input:
        Keine.

    Was passiert:
        1. Abruf der URL-Historie via `load_url_history`.
        2. Abruf der Datei-Historie via `load_file_history`.
        3. Zusammenführen beider Listen zu einer Gesamtliste.

    Output:
        list[str]: Kombinierte Quellenliste aus URLs und Datei-URIs.
    """
    return [*load_url_history(), *load_file_history()]


def _normalize_player_link(value: str) -> str:
    """Validiert und normalisiert einen Link-String (URL oder file:/// URI) für die Player-Übergabe.

    Input:
        value (str): Zu prüfender Link-String.

    Was passiert:
        1. Entfernen führender/nachfolgender Leerzeichen und Anführungszeichen.
        2. Prüfung auf gültiges Schema ('http://', 'https://' oder 'file:///').
        3. Rückgabe des bereinigten Strings oder leerer String bei Ungültigkeit.

    Output:
        str: Bereinigter Link-String oder leerer String bei ungültigem Format.
    """
    normalized_value = value.strip().strip('"').strip("'")
    if not normalized_value:
        return ""
    if normalized_value.startswith(("http://", "https://", "file:///")):
        return normalized_value
    return ""


def _build_player_link_payload(
    value: str,
    label: str | None = None,
    original_source: str | None = None,
) -> dict[str, str] | None:
    """Erstellt ein standardisiertes Übergabewörterbuch für Player-Links mit optionalem Label und Originalquelle.

    Input:
        value (str): Quellen-URL oder Datei-URI.
        label (str | None): Optionales Anzeigelabel für den Player.
        original_source (str | None): Optionale ursprüngliche URL vor Auflösungen.

    Was passiert:
        1. Normalisierung des Quellenwerts über `_normalize_player_link`.
        2. Rückgabe von None, falls die Quelle ungültig ist.
        3. Aufbau des Wörterbuchs mit 'source' sowie bedarfsweiser Ergänzung von 'label' und 'original_source'.

    Output:
        dict[str, str] | None: Wörterbuch für die IPC-Warteschlange oder None.
    """
    normalized_value = _normalize_player_link(value)
    if not normalized_value:
        return None
    payload = {"source": normalized_value}
    label_text = str(label or "").strip()
    if label_text:
        payload["label"] = label_text
    normalized_original = _normalize_player_link(str(original_source or ""))
    if normalized_original:
        payload["original_source"] = normalized_original
    return payload


def enqueue_player_link(
    value: str, label: str | None = None, original_source: str | None = None
) -> str | None:
    """Schreibt einen Link in die Eingangs-Warteschlange der Player-Instanz (IPC via Dateisystem).

    Input:
        value (str): Zu übergebender Stream- oder Medienlink.
        label (str | None): Optionales Anzeigelabel.
        original_source (str | None): Optionale ursprüngliche Raum- oder Master-URL.

    Was passiert:
        1. Erstellung des Payloads via `_build_player_link_payload`.
        2. Sicherstellen der Verzeichnisexistenz von `PLAYER_LINK_INBOX_DIR`.
        3. Erzeugung eines zeitstempel- und UUID-basierten Dateinamens.
        4. Schreiben der JSON-Nutzlast in die Inbox-Datei.

    Output:
        str | None: Normalisierter Quell-String bei Erfolg, sonst None.
    """
    payload = _build_player_link_payload(
        value, label=label, original_source=original_source
    )
    if payload is None:
        return None
    PLAYER_LINK_INBOX_DIR.mkdir(parents=True, exist_ok=True)
    file_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}_{uuid4().hex}.txt"
    target = PLAYER_LINK_INBOX_DIR / file_name
    target.write_text(json.dumps(payload, ensure_ascii=True), encoding="utf-8")
    return payload["source"]


def load_pending_player_links(limit: int | None = None) -> list[dict[str, str]]:
    """Liest und konsumiert ausstehende Player-Links aus dem Inbox-Verzeichnis.

    Input:
        limit (int | None): Maximale Anzahl zu lesender Einträge oder None für alle.

    Was passiert:
        1. Prüfung, ob `PLAYER_LINK_INBOX_DIR` existiert; falls nicht, Rückgabe einer leeren Liste.
        2. Iteration über alle '*.txt'-Dateien in alphabetischer Reihenfolge.
        3. Einlesen des Inhalts und sofortiges Löschen der Inbox-Datei (Consume-Prinzip).
        4. Dekodieren des JSON- oder Klartext-Inhalts in ein standardisiertes Wörterbuch.
        5. Sammeln der Einträge bis zum Erreichen des optionalen Limits.

    Output:
        list[dict[str, str]]: Liste konsumierter Link-Payloads mit 'source' und optionalem 'label'.
    """
    if not PLAYER_LINK_INBOX_DIR.exists():
        return []
    consumed: list[dict[str, str]] = []
    for inbox_file in sorted(PLAYER_LINK_INBOX_DIR.glob("*.txt")):
        try:
            raw_text = inbox_file.read_text(encoding="utf-8")
        except OSError:
            continue
        try:
            inbox_file.unlink()
        except OSError:
            continue
        payload = None
        try:
            decoded = json.loads(raw_text)
        except json.JSONDecodeError:
            decoded = None
        if isinstance(decoded, dict):
            payload = _build_player_link_payload(
                str(decoded.get("source") or ""),
                label=str(decoded.get("label") or ""),
                original_source=str(decoded.get("original_source") or ""),
            )
        else:
            payload = _build_player_link_payload(raw_text)
        if payload is None:
            continue
        consumed.append(payload)
        if limit is not None and len(consumed) >= limit:
            break
    return consumed


def enqueue_download_request(value: str) -> str | None:
    """Schreibt eine Download-Anforderung in die Eingangs-Warteschlange der Player-Instanz.

    Input:
        value (str): URL oder Pfad des anzufordernden Downloads.

    Was passiert:
        1. Normalisierung des Links via `_normalize_player_link`.
        2. Sicherstellen der Verzeichnisexistenz von `DOWNLOAD_REQUEST_INBOX_DIR`.
        3. Erstellung einer temporären Anforderungsdatei mit Zeitstempel und UUID.
        4. Schreiben des bereinigten Link-Strings in die Datei.

    Output:
        str | None: Normalisierter Link-String bei Erfolg, sonst None.
    """
    normalized_value = _normalize_player_link(value)
    if not normalized_value:
        return None
    DOWNLOAD_REQUEST_INBOX_DIR.mkdir(parents=True, exist_ok=True)
    file_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}_{uuid4().hex}.txt"
    target = DOWNLOAD_REQUEST_INBOX_DIR / file_name
    target.write_text(normalized_value, encoding="utf-8")
    return normalized_value


def load_pending_download_requests(limit: int | None = None) -> list[str]:
    """Liest und konsumiert wartende Download-Anforderungen aus dem Eingangsverzeichnis.

    Input:
        limit (int | None): Maximale Anzahl einzulesender Anforderungen.

    Was passiert:
        1. Prüfung der Verzeichnisexistenz von `DOWNLOAD_REQUEST_INBOX_DIR`.
        2. Durchlaufen aller Inbox-Dateien, Auslesen des Texts und Löschen der Datei.
        3. Validierung jedes Eintrags über `_normalize_player_link`.
        4. Rückgabe der gesammelten Download-Links.

    Output:
        list[str]: Liste eingegangener Download-Quellen.
    """
    if not DOWNLOAD_REQUEST_INBOX_DIR.exists():
        return []
    consumed: list[str] = []
    for inbox_file in sorted(DOWNLOAD_REQUEST_INBOX_DIR.glob("*.txt")):
        try:
            raw_text = inbox_file.read_text(encoding="utf-8")
        except OSError:
            continue
        try:
            inbox_file.unlink()
        except OSError:
            continue
        normalized_value = _normalize_player_link(raw_text)
        if not normalized_value:
            continue
        consumed.append(normalized_value)
        if limit is not None and len(consumed) >= limit:
            break
    return consumed


def load_pending_roomcards_web_request() -> dict[str, Any] | None:
    """Liest und löscht eine ausstehende Roomcards-Web-Anfrage aus der Inbox-Datei (.inbox.json).

    Input:
        Keine.

    Was passiert:
        1. Prüfung, ob `ROOMCARDS_INBOX_FILE` existiert.
        2. Einlesen des Dateiinhalts und atomares Löschen der Datei via `unlink`.
        3. Dekodierung der JSON-Nutzlast und Validierung als Wörterbuch.
        4. Rückgabe des Payloads (z. B. Action 'open' oder 'download') oder None bei Fehlern.

    Output:
        dict[str, Any] | None: Wörterbuch der Anforderung oder None.
    """
    if not ROOMCARDS_INBOX_FILE.exists():
        return None
    try:
        raw_text = ROOMCARDS_INBOX_FILE.read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        ROOMCARDS_INBOX_FILE.unlink()
    except OSError:
        pass
    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    return payload


def write_active_players(
    active_player_keys: list[str] | set[str] | Sequence[str] | None = None,
) -> None:
    """Schreibt die Liste aktiver Player-Schlüssel samt App-PID atomar in die Statusdatei.

    Input:
        active_player_keys (list[str] | set[str] | Sequence[str] | None): Aktuell aktive Player-Schlüssel.

    Was passiert:
        1. Bereinigung, Kleinschreibung und Sortierung der eindeutigen Player-Schlüssel.
        2. Erstellung des JSON-Payloads mit aktueller PID, UTC-Zeitstempel und Schlüsseln.
        3. Atomares Schreiben in `ACTIVE_PLAYERS_FILE` via `_atomic_write_json`.

    Output:
        None: Aktualisiert die Statusdatei auf der Festplatte.
    """
    normalized = sorted(
        {str(k).strip().lower() for k in (active_player_keys or []) if str(k).strip()}
    )
    payload = {
        "app_pid": os.getpid(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "active_player_keys": normalized,
    }
    _atomic_write_json(ACTIVE_PLAYERS_FILE, payload, indent=None, ensure_ascii=True)


def read_active_players() -> list[str]:
    """Liest die aktiven Player-Schlüssel ein und prüft, ob der Hauptprozess noch lebt.

    Input:
        Keine.

    Was passiert:
        1. Einlesen von `ACTIVE_PLAYERS_FILE` und Dekodieren des JSON-Payloads.
        2. Überprüfung der Prozess-PID via `psutil.pid_exists`; bei totem Prozess sofortige Rückgabe einer leeren Liste.
        3. Extrahieren und Bereinigen der Player-Schlüssel.
        4. Fallback auf `MAIN_APP_HEARTBEAT_FILE` bei fehlender Datei.

    Output:
        list[str]: Liste aktiver, kleingeschriebener Player-Schlüssel.
    """
    try:
        if ACTIVE_PLAYERS_FILE.exists():
            raw_text = ACTIVE_PLAYERS_FILE.read_text(encoding="utf-8")
            payload = json.loads(raw_text)
            if isinstance(payload, dict):
                app_pid = payload.get("app_pid")
                if app_pid is not None:
                    try:
                        if not psutil.pid_exists(int(app_pid)):
                            return []
                    except (TypeError, ValueError):
                        pass
                keys = payload.get("active_player_keys")
                if isinstance(keys, list):
                    return [str(k).strip().lower() for k in keys if str(k).strip()]
    except (OSError, json.JSONDecodeError):
        pass

    # Fallback fuer Kompatibilitaet / Tests mit isoliertem MAIN_APP_HEARTBEAT_FILE
    heartbeat = read_main_app_heartbeat()
    if isinstance(heartbeat, dict):
        keys = heartbeat.get("active_player_keys")
        if isinstance(keys, list):
            return [str(k).strip().lower() for k in keys if str(k).strip()]
    return []


def touch_main_app_heartbeat(active_player_keys: list[str] | None = None) -> None:
    """Aktualisiert die Heartbeat-Datei der Hauptanwendung zur Lebendigkeitsüberwachung.

    Input:
        active_player_keys (list[str] | None): Optional Liste aktiver Player-Schlüssel.

    Was passiert:
        1. Sicherstellen der Verzeichnisexistenz.
        2. Schreiben eines JSON-Heartbeats mit UTC-Zeitstempel in `MAIN_APP_HEARTBEAT_FILE`.
        3. Aufruf von `write_active_players` zur synchronen Statusaktualisierung.

    Output:
        None: Aktualisiert die Heartbeat-Dateien.
    """
    MAIN_APP_HEARTBEAT_FILE.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "active_player_keys": list(active_player_keys or []),
    }
    MAIN_APP_HEARTBEAT_FILE.write_text(
        json.dumps(payload, ensure_ascii=True), encoding="utf-8"
    )
    write_active_players(active_player_keys)


def read_main_app_heartbeat() -> dict[str, Any] | None:
    """Liest die Daten des Hauptanwendungs-Heartbeats aus der Statusdatei ein.

    Input:
        Keine.

    Was passiert:
        1. Einlesen des Texts aus `MAIN_APP_HEARTBEAT_FILE` (Rückgabe von None bei Fehlern).
        2. Dekodieren des JSON-Strings in ein Wörterbuch.
        3. Rückgabe der Heartbeat-Struktur oder None bei ungültigem JSON.

    Output:
        dict[str, Any] | None: Wörterbuch mit Zeitstempel und aktiven Playern, oder None.
    """
    try:
        raw_text = MAIN_APP_HEARTBEAT_FILE.read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    return payload


def main_app_heartbeat_is_fresh(max_age_seconds: int = 5) -> bool:
    """Prüft, ob der Heartbeat der Hauptanwendung innerhalb der Toleranzzeit aktualisiert wurde.

    Input:
        max_age_seconds (int): Maximales Alter in Sekunden (Standard: 5).

    Was passiert:
        1. Abruf des Dateiänderungszeitpunkts (`st_mtime`) von `MAIN_APP_HEARTBEAT_FILE`.
        2. Berechnung des Alters in Sekunden im Vergleich zur aktuellen Systemzeit.
        3. Vergleich des Alters mit `max_age_seconds`.
        4. Rückgabe von True bei Frische, andernfalls False.

    Output:
        bool: True, wenn der Heartbeat aktuell ist, sonst False.
    """
    try:
        heartbeat_stat = MAIN_APP_HEARTBEAT_FILE.stat()
    except OSError:
        return False
    age_seconds = datetime.now().timestamp() - heartbeat_stat.st_mtime
    return age_seconds <= max_age_seconds


def _normalize_window_dimension(value: Any) -> int:
    """Normalisiert eine Fensterabmessung (Breite oder Höhe) robust auf 640 bis 7680 Pixel.

    Input:
        value (Any): Roher Eingabewert (Zahl oder String).

    Was passiert:
        1. Versuch der Konvertierung in einen Integer; bei Fehlern oder None Fallback auf 800.
        2. Beschränkung nach unten auf mindestens 640 Pixel.
        3. Begrenzung nach oben auf maximal 7680 Pixel.

    Output:
        int: Gültige Pixelanzahl im Bereich von 640 bis 7680.
    """
    try:
        if value is None:
            return 800  # Sicherer Standardwert, falls überhaupt nichts übergeben wurde
            
        number = int(value)
    except (TypeError, ValueError):
        # NIEMALS None zurückgeben! Nutze 800 als robusten Fallback.
        return 800
        
    if number < 640:
        return 640  # Statt None setzen wir die feste Untergrenze von 640 Pixeln an
        
    return min(number, 7680)


def _normalize_roomcard_window_width(value: Any) -> int:
    """Normalisiert die Fensterbreite des Roomcards-Fensters auf mindestens 800 Pixel.

    Input:
        value (Any): Rohe Fensterbreite als Zahl oder String.

    Was passiert:
        1. Konvertierung in Ganzzahl mit Fallback auf den Standardwert bei Fehlern oder None.
        2. Setzen der Mindestbreite auf 800 Pixel.
        3. Deckelung auf maximal 7680 Pixel.

    Output:
        int: Normalisierte Fensterbreite in Pixeln.
    """
    try:
        if value is None:
            return int(DEFAULT_APP_SETTINGS["roomcard_window_width"])
            
        number = int(value)
    except (TypeError, ValueError):
        return int(DEFAULT_APP_SETTINGS["roomcard_window_width"])
        
    if number < 800:
        return 800  # Setze die feste Untergrenze auf 800 statt abzustürzen
        
    return min(number, 7680)



def _normalize_roomcard_window_height(value: Any) -> int:
    """Normalisiert die Fensterhöhe des Roomcards-Fensters auf mindestens 600 Pixel.

    Input:
        value (Any): Rohe Fensterhöhe als Zahl oder String.

    Was passiert:
        1. Konvertierung in Ganzzahl mit Fallback auf den Standardwert bei Fehlern.
        2. Prüfung der Untergrenze von mindestens 600 Pixeln.
        3. Deckelung auf maximal 4320 Pixel.

    Output:
        int: Normalisierte Fensterhöhe in Pixeln.
    """
    try:
        number = int(value)
    except (TypeError, ValueError):
        return int(DEFAULT_APP_SETTINGS["roomcard_window_height"])
    if number < 600:
        return int(DEFAULT_APP_SETTINGS["roomcard_window_height"])
    return min(number, 4320)


def _normalize_cols(value: Any) -> int:
    """Normalisiert die Anzahl der Spalten im Videoraster auf den erlaubten Bereich (1 bis 8).

    Input:
        value (Any): Gewünschte Spaltenanzahl.

    Was passiert:
        1. Konvertierung in Integer (Fallback auf Standardwert bei Fehlern).
        2. Eingrenzung des Werts zwischen `MIN_COLS` (1) und `MAX_COLS` (8).
        3. Rückgabe der gültigen Spaltenanzahl.

    Output:
        int: Ganzzahlige Spaltenanzahl zwischen 1 und 8.
    """
    try:
        number = int(value)
    except (TypeError, ValueError):
        return int(DEFAULT_APP_SETTINGS["cols"])
    return max(MIN_COLS, min(MAX_COLS, number))


def _normalize_download_tab(value: Any) -> str:
    """Normalisiert den Bezeichner des ausgewählten Download-Tabs auf erlaubte Werte.

    Input:
        value (Any): Name des Tabs ('active', 'kept', 'deleted').

    Was passiert:
        1. Konvertierung in Kleinbuchstaben und Entfernen von Whitespace.
        2. Abgleich mit der Menge `DOWNLOAD_TAB_VALUES`.
        3. Rückgabe des Werts oder Fallback auf den Standard-Tab.

    Output:
        str: Gültiger Tab-Bezeichner.
    """
    text = str(value or "").strip().lower()
    if text in DOWNLOAD_TAB_VALUES:
        return text
    return str(DEFAULT_APP_SETTINGS["download_tab"])


def _normalize_live_stream_mode(value: Any) -> str:
    """Normalisiert den Live-Stream-Modus (obsolet, liefert stets 'direct').

    Input:
        value (Any): Beliebiger Moduswert.

    Was passiert:
        1. Ignorieren des Eingabewerts zugunsten des einzig unterstützten Modus.
        2. Rückgabe von 'direct'.

    Output:
        str: Konstanter String 'direct'.
    """
    return "direct"


def _normalize_roomcard_refresh_interval(value: Any) -> int:
    """Normalisiert das automatische Aktualisierungsintervall für Raumkarten in Sekunden.

    Input:
        value (Any): Gewünschtes Aktualisierungsintervall in Sekunden.

    Was passiert:
        1. Konvertierung in Ganzzahl (Fallback auf Standardwert bei Fehlern).
        2. Abgleich mit den diskreten Werten in `ROOMCARD_REFRESH_INTERVAL_VALUES`.
        3. Rückgabe des validierten Intervalls oder des Standardwerts.

    Output:
        int: Gültiges Intervall in Sekunden (z. B. 0, 5, 10, 15, 30, 60, 120).
    """
    try:
        number = int(value)
    except (TypeError, ValueError):
        return int(DEFAULT_APP_SETTINGS["roomcard_refresh_interval_seconds"])
    if number in ROOMCARD_REFRESH_INTERVAL_VALUES:
        return number
    return int(DEFAULT_APP_SETTINGS["roomcard_refresh_interval_seconds"])


def _normalize_roomcard_fetch_limit(value: Any) -> int:
    """Normalisiert das Limit abzurufender Raumkarten auf erlaubte Stufen.

    Input:
        value (Any): Gewünschtes Raumkartenlimit.

    Was passiert:
        1. Konvertierung in Ganzzahl (Fallback auf Standardwert bei Typ-/Wertefehlern).
        2. Abgleich mit der Wertemenge `ROOMCARD_FETCH_LIMIT_VALUES`.
        3. Rückgabe des Limits oder des Standardwerts (90).

    Output:
        int: Validierte Obergrenze abzurufender Räume.
    """
    try:
        number = int(value)
    except (TypeError, ValueError):
        return int(DEFAULT_APP_SETTINGS["roomcard_fetch_limit"])
    if number in ROOMCARD_FETCH_LIMIT_VALUES:
        return number
    return int(DEFAULT_APP_SETTINGS["roomcard_fetch_limit"])


ROOMCARD_PREVIEW_FPS_MIN = 1.0
ROOMCARD_PREVIEW_FPS_MAX = 30.0


def _normalize_roomcard_preview_fps(value: Any) -> float:
    """Normalisiert die Bildrate der MJPEG-Hover-Vorschau auf den Bereich 1.0 bis 30.0 FPS.

    Input:
        value (Any): Bildrate als Zahl oder String.

    Was passiert:
        1. Typüberprüfung (Ausschluss von Booleans) und Konvertierung in Float.
        2. Prüfung auf Endlichkeit (Ausschluss von NaN und Unendlich).
        3. Begrenzung auf das Intervall [`ROOMCARD_PREVIEW_FPS_MIN`, `ROOMCARD_PREVIEW_FPS_MAX`].

    Output:
        float: Gültige Bildrate zwischen 1.0 und 30.0.
    """
    default = float(DEFAULT_APP_SETTINGS["roomcard_preview_fps"])
    if isinstance(value, bool):
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if number != number or number in (float("inf"), float("-inf")):
        return default
    return max(ROOMCARD_PREVIEW_FPS_MIN, min(ROOMCARD_PREVIEW_FPS_MAX, number))


def _normalize_silence_detection_enabled(value: Any) -> bool:
    """Normalisiert das Aktivierungsflag für die Audio-Stille-Erkennung.

    Input:
        value (Any): Wahrheitswert, Zahl oder String ('true', '1', 'yes', 'on').

    Was passiert:
        1. Direkte Übernahme bei Booleans.
        2. Textueller Abgleich typischer Wahrheitswerte bei Strings.
        3. Fallback auf den Standardwert bei sonstigen Typen.

    Output:
        bool: True, wenn Stille-Erkennung aktiviert ist, andernfalls False.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.lower() in ("true", "1", "yes", "on")
    return bool(DEFAULT_APP_SETTINGS.get("silence_detection_enabled", True))


def _normalize_silence_abort_threshold(value: Any) -> int:
    """Normalisiert die Zeitgrenze für Stille-Erkennung auf mindestens 1 Sekunde.

    Input:
        value (Any): Schwellenwert in Sekunden.

    Was passiert:
        1. Konvertierung in Ganzzahl mit Fallback auf den Standardwert bei Fehlern.
        2. Sicherstellen einer Mindestzeit von mindestens 1 Sekunde.

    Output:
        int: Schwellenwert in Sekunden (mindestens 1).
    """
    try:
        threshold = int(value)
        return max(1, threshold)  # Mindestens 1 Sekunde
    except (TypeError, ValueError):
        return int(DEFAULT_APP_SETTINGS.get("silence_abort_threshold_seconds", 120))


def _normalize_freeze_detection_enabled(value: Any) -> bool:
    """Normalisiert das Aktivierungsflag für die Standbild-Erkennung (Freeze-Detection).

    Input:
        value (Any): Wahrheitswert, Zahl oder String ('true', '1', 'yes', 'on').

    Was passiert:
        1. Direkte Rückgabe bei booleschem Typ.
        2. Auswertung von Wahrheits-Strings ('true', '1', 'yes', 'on') in Kleinbuchstaben.
        3. Rückfall auf den konfigurierten Standardwert bei abweichenden Formaten.

    Output:
        bool: True, wenn Bild-Einfrier-Erkennung aktiv ist, sonst False.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.lower() in ("true", "1", "yes", "on")
    return bool(DEFAULT_APP_SETTINGS.get("freeze_detection_enabled", True))


def _normalize_freeze_abort_threshold(value: Any) -> int:
    """Normalisiert die Dauer-Schwelle für Standbild-Erkennung auf mindestens 1 Sekunde.

    Input:
        value (Any): Schwellenwert in Sekunden.

    Was passiert:
        1. Konvertierung in Ganzzahl mit Fallback auf den Standardwert bei Fehlern.
        2. Sicherstellen der Mindestdauer von 1 Sekunde.

    Output:
        int: Gültiger Schwellenwert in Sekunden.
    """
    try:
        threshold = int(value)
        return max(1, threshold)  # Mindestens 1 Sekunde
    except (TypeError, ValueError):
        return int(DEFAULT_APP_SETTINGS.get("freeze_abort_threshold_seconds", 120))


def _normalize_loudness_measurement_enabled(value: Any) -> bool:
    """Normalisiert das Flag für die automatische Lautstärkemessung und -normalisierung.

    Input:
        value (Any): Wahrheitswert oder String.

    Was passiert:
        1. Direkte Prüfung auf booleschen Typ.
        2. Textuelle Auswertung bei String-Eingaben.
        3. Rückgabe des Standardwerts bei sonstigen Typen.

    Output:
        bool: True bei aktiver Lautstärkenormalisierung, andernfalls False.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.lower() in ("true", "1", "yes", "on")
    return bool(DEFAULT_APP_SETTINGS.get("loudness_measurement_enabled", True))


def _normalize_loudness_threshold_db(value: Any) -> float:
    """Normalisiert den Schwellenwert für die Lautheitsmessung auf -100.0 bis 0.0 dB.

    Input:
        value (Any): Schwellenwert in Dezibel.

    Was passiert:
        1. Konvertierung in Gleitkommazahl (Fallback auf Standardwert bei Fehlern).
        2. Begrenzung des Werts auf das Intervall von -100.0 bis 0.0 dB.

    Output:
        float: Normalisierter Dezibel-Schwellenwert.
    """
    try:
        threshold = float(value)
        return max(-100.0, min(0.0, threshold))  # Zwischen -100 und 0 dB
    except (TypeError, ValueError):
        return float(DEFAULT_APP_SETTINGS.get("loudness_threshold_db", -20.0))


def _normalize_loudness_target_db(value: Any) -> float:
    """Normalisiert die Ziellautstärke (LUFS / dB) auf den Bereich -70.0 bis -5.0 LUFS.

    Input:
        value (Any): Gewünschte Ziellautstärke.

    Was passiert:
        1. Konvertierung in Gleitkommazahl (Fallback auf Standardwert bei Fehlern).
        2. Begrenzung auf das Intervall zwischen -70.0 und -5.0 LUFS.

    Output:
        float: Normalisierte Ziellautstärke in LUFS.
    """
    try:
        target = float(value)
        return max(-70.0, min(-5.0, target))  # Zwischen -70 und -5 LUFS
    except (TypeError, ValueError):
        return float(DEFAULT_APP_SETTINGS.get("loudness_target_db", -16.0))


def _normalize_default_player_volume(value: Any) -> float:
    """Normalisiert die Standard-Lautstärke neuer Player auf den Bereich von 0.0 bis 100.0 Prozent.

    Input:
        value (Any): Lautstärkewert.

    Was passiert:
        1. Konvertierung in Float mit Fallback auf Standardwert bei Fehlern.
        2. Begrenzung auf das Intervall [0.0, 100.0].

    Output:
        float: Lautstärkewert zwischen 0.0 und 100.0.
    """
    try:
        volume = float(value)
    except (TypeError, ValueError):
        return float(DEFAULT_APP_SETTINGS["default_player_volume"])
    return max(0.0, min(100.0, volume))


def _normalize_roomcard_favorites(value: Any) -> list[str]:
    """Bereinigt, dedupliziert und normalisiert die Liste favorisierter Raumnamen.

    Input:
        value (Any): Sequenz von Raumnamen oder Raum-URLs.

    Was passiert:
        1. Typvalidierung (Ausschluss von Strings und Nicht-Sequenzen).
        2. Extrahieren des Raumnamens aus URLs oder Bereinigen des Namens (Kleinbuchstaben, Trim).
        3. Deduplizierung über ein Besuchs-Set unter Beibehaltung der Reihenfolge.

    Output:
        list[str]: Bereinigte Liste eindeutiger Favoriten-Raumnamen.
    """
    if value is None:
        return list(DEFAULT_APP_SETTINGS["roomcard_favorites"])
    if isinstance(value, (str, bytes, bytearray)) or not isinstance(value, Sequence):
        return list(DEFAULT_APP_SETTINGS["roomcard_favorites"])

    normalized: list[str] = []
    seen: set[str] = set()
    for raw_value in value:
        cleaned = str(raw_value or "").strip().lower().strip("/")
        if not cleaned:
            continue
        if cleaned.startswith("https://") or cleaned.startswith("http://"):
            cleaned = Path(urlparse(cleaned).path.rstrip("/")).name.strip().lower()
        if not cleaned or cleaned in seen:
            continue
        normalized.append(cleaned)
        seen.add(cleaned)
    return normalized


def _normalize_roomcard_favorite_thumbnails(value: Any) -> dict[str, str]:
    """Bereinigt und normalisiert die Zuordnung von Favoriten-Raumnamen zu Vorschaubild-URLs.

    Input:
        value (Any): Wörterbuch mit Raumnamen als Schlüssel und Thumbnail-URLs als Werte.

    Was passiert:
        1. Typüberprüfung auf Mapping/Dict.
        2. Normalisierung der Schlüssel auf Kleinbuchstaben und Bereinigung der URLs.
        3. Ausschluss ungültiger oder leerer Einträge.

    Output:
        dict[str, str]: Bereinigtes Wörterbuch mit Raumschlüssel zu Bild-URL.
    """
    if not isinstance(value, Mapping):
        return dict(DEFAULT_APP_SETTINGS["roomcard_favorite_thumbnails"])

    normalized: dict[str, str] = {}
    for raw_key, raw_url in value.items():
        key = str(raw_key or "").strip().lower().strip("/")
        if key.startswith("https://") or key.startswith("http://"):
            key = Path(urlparse(key).path.rstrip("/")).name.strip().lower()
        url = str(raw_url or "").strip()
        if key and url and (url.startswith("http://") or url.startswith("https://") or url.startswith("/")):
            normalized[key] = url
    return normalized


def _normalize_roomcard_web_tags(value: Any) -> list[str]:
    """Normalisiert die Liste ausgewählter Web-Tags für Raumkarten.

    Input:
        value (Any): Sequenz von Tag-Strings.

    Was passiert:
        1. Prüfung auf gültige Sequenz (Ausschluss von Strings/Bytes).
        2. Trimmen der Tag-Strings und Filtern leerer Einträge.
        3. Deduplizierung unter Erhalt der ursprünglichen Reihenfolge.

    Output:
        list[str]: Bereinigte Liste von Tag-Strings.
    """
    if value is None:
        return list(DEFAULT_APP_SETTINGS["roomcard_web_tags"])
    if isinstance(value, (str, bytes, bytearray)) or not isinstance(value, Sequence):
        return list(DEFAULT_APP_SETTINGS["roomcard_web_tags"])
    normalized: list[str] = []
    seen: set[str] = set()
    for raw_value in value:
        cleaned = str(raw_value or "").strip()
        if not cleaned or cleaned in seen:
            continue
        normalized.append(cleaned)
        seen.add(cleaned)
    return normalized


def _normalize_roomcard_tag_match_mode(value: Any) -> str:
    """Normalisiert den Tag-Filtermodus des eingebetteten Roomcards-Browsers."""
    cleaned = str(value or "").strip().lower()
    return cleaned if cleaned in ROOMCARD_TAG_MATCH_MODE_VALUES else "any"


def _normalize_roomcard_web_tag_mode(value: Any) -> str:
    """Normalisiert den Web-Tag-Modus auf 'any', 'all' oder 'exclude'.

    Input:
        value (Any): Gewünschter Filtermodus.

    Was passiert:
        1. Bereinigung und Konvertierung in Kleinbuchstaben.
        2. Abgleich mit der Menge `ROOMCARD_WEB_TAG_MODE_VALUES`.
        3. Rückgabe des Modus oder Fallback auf 'any'.

    Output:
        str: Gültiger Tag-Modus ('any', 'all' oder 'exclude').
    """
    cleaned = str(value or "").strip().lower()
    return cleaned if cleaned in ROOMCARD_WEB_TAG_MODE_VALUES else "any"


def normalize_app_settings(values: Mapping[str, Any] | None) -> dict[str, Any]:
    """Validiert und vervollständigt ein Wörterbuch von Anwendungseinstellungen mit sicheren Standardwerten.

    Input:
        values (Mapping[str, Any] | None): Rohe Einstellungen aus Datei oder Eingabe, oder None.

    Was passiert:
        1. Initialisierung mit den Standardwerten aus `DEFAULT_APP_SETTINGS`.
        2. Bei übergebenem Mapping: Sukzessive Normalisierung jedes Schlüssels über spezifische Hilfsfunktionen (Fenstermaße, Audio, Downloads, Roomcards, Erkennung).
        3. Sicherstellen der Typ- und Wertebereichsintegrität für alle Konfigurationsparameter.
        4. Rückgabe des vollständig validierten Einstellungs-Wörterbuchs.

    Output:
        dict[str, Any]: Vollständiges, typsicheres Wörterbuch der Anwendungseinstellungen.
    """
    data = dict(DEFAULT_APP_SETTINGS)
    if values is None:
        return data
    data["window_width"] = _normalize_window_dimension(values.get("window_width"))
    data["window_height"] = _normalize_window_dimension(values.get("window_height"))
    data["cols"] = _normalize_cols(values.get("cols"))
    data["download_tab"] = _normalize_download_tab(values.get("download_tab"))
    data["download_panel_collapsed"] = _normalize_bool_setting(
        values.get("download_panel_collapsed"),
        DEFAULT_APP_SETTINGS["download_panel_collapsed"],
    )
    data["live_stream_mode"] = _normalize_live_stream_mode(
        values.get("live_stream_mode")
    )
    data["roomcard_refresh_interval_seconds"] = _normalize_roomcard_refresh_interval(
        values.get("roomcard_refresh_interval_seconds")
    )
    data["roomcard_fetch_limit"] = _normalize_roomcard_fetch_limit(
        values.get("roomcard_fetch_limit")
    )
    data["roomcard_favorites"] = _normalize_roomcard_favorites(
        values.get("roomcard_favorites")
    )
    data["roomcard_favorite_thumbnails"] = _normalize_roomcard_favorite_thumbnails(
        values.get("roomcard_favorite_thumbnails")
    )
    data["download_prompt_on_complete"] = _normalize_bool_setting(
        values.get("download_prompt_on_complete"), False
    )
    data["master_volume"] = _normalize_default_player_volume(
        values.get("master_volume", DEFAULT_APP_SETTINGS["master_volume"])
    )
    data["default_player_volume"] = _normalize_default_player_volume(
        values.get("default_player_volume")
    )
    raw_default_muted = values.get("default_player_muted", True)
    data["default_player_muted"] = _normalize_bool_setting(
        raw_default_muted,
        False if "default_player_muted" in values else True,
    )
    data["single_audio_mode"] = _normalize_bool_setting(
        values.get("single_audio_mode"), False
    )
    data["roomcard_feed_url"] = str(values.get("roomcard_feed_url", "") or "").strip()
    data["roomcard_keywords"] = str(values.get("roomcard_keywords", "") or "").strip()
    raw_rc_tags = values.get("roomcard_tags", "")
    if isinstance(raw_rc_tags, Sequence) and not isinstance(raw_rc_tags, (str, bytes, bytearray)):
        data["roomcard_tags"] = ",".join(str(t).strip() for t in raw_rc_tags if str(t).strip())
    else:
        data["roomcard_tags"] = str(raw_rc_tags or "").strip()
    data["roomcard_tag_match_mode"] = _normalize_roomcard_tag_match_mode(
        values.get("roomcard_tag_match_mode")
    )
    data["roomcard_web_keywords"] = str(values.get("roomcard_web_keywords", "") or "").strip()
    data["roomcard_web_tags"] = _normalize_roomcard_web_tags(
        values.get("roomcard_web_tags")
    )
    data["roomcard_web_tag_mode"] = _normalize_roomcard_web_tag_mode(
        values.get("roomcard_web_tag_mode")
    )
    data["roomcard_window_width"] = _normalize_roomcard_window_width(
        values.get("roomcard_window_width")
    )
    data["roomcard_window_height"] = _normalize_roomcard_window_height(
        values.get("roomcard_window_height")
    )
    data["roomcard_preview_fps"] = _normalize_roomcard_preview_fps(
        values.get("roomcard_preview_fps", DEFAULT_APP_SETTINGS["roomcard_preview_fps"])
    )

    # Preserve last_session_sources when saving/restoring settings
    try:
        raw_last = values.get("last_session_sources", [])
    except Exception:
        raw_last = []
    if (
        raw_last is None
        or isinstance(raw_last, (str, bytes, bytearray))
        or not isinstance(raw_last, Sequence)
    ):
        data["last_session_sources"] = list(DEFAULT_APP_SETTINGS["last_session_sources"])
    else:
        data["last_session_sources"] = [str(s).strip() for s in raw_last if s]

    # Silence-Detection-Settings
    data["silence_detection_enabled"] = _normalize_silence_detection_enabled(
        values.get("silence_detection_enabled")
    )
    data["silence_abort_threshold_seconds"] = _normalize_silence_abort_threshold(
        values.get("silence_abort_threshold_seconds")
    )

    # Freeze-Detection-Settings
    data["freeze_detection_enabled"] = _normalize_freeze_detection_enabled(
        values.get("freeze_detection_enabled")
    )
    data["freeze_abort_threshold_seconds"] = _normalize_freeze_abort_threshold(
        values.get("freeze_abort_threshold_seconds")
    )

    # Audio Processing Settings
    data["loudness_measurement_enabled"] = _normalize_loudness_measurement_enabled(
        values.get("loudness_measurement_enabled")
    )
    data["loudness_threshold_db"] = _normalize_loudness_threshold_db(
        values.get("loudness_threshold_db")
    )
    data["loudness_target_db"] = _normalize_loudness_target_db(
        values.get("loudness_target_db")
    )

    # Download Directory
    data["download_dir"] = _normalize_download_dir(
        values.get("download_dir", str(DEFAULT_DOWNLOAD_DIR))
    )

    # UI-Skalierung (1.0 – 2.0)
    try:
        raw_scale = float(values.get("ui_scale", 1.0) or 1.0)
        data["ui_scale"] = max(1.0, min(2.0, raw_scale))
    except (TypeError, ValueError):
        data["ui_scale"] = 1.0

    # Mindestauflösung für HLS-Variantenauswahl (z. B. 1080)
    try:
        raw_min_height = int(values.get("min_stream_height", 1080) or 1080)
        data["min_stream_height"] = max(0, raw_min_height)
    except (TypeError, ValueError):
        data["min_stream_height"] = 1080

    # Pausieren bei Minimierung (Standard: True)
    data["pause_on_minimize"] = _normalize_bool_setting(
        values.get("pause_on_minimize"),
        DEFAULT_APP_SETTINGS["pause_on_minimize"],
    )

    return data


def load_app_settings() -> dict[str, Any]:
    """Lädt die persistenten Anwendungseinstellungen aus der JSON-Konfigurationsdatei ein.

    Input:
        Keine.

    Was passiert:
        1. Versuch des Einlesens von `APP_SETTINGS_CONFIG` als UTF-8-Text.
        2. Dekodierung der JSON-Datenstruktur.
        3. Vollständige Validierung und Ergänzung von Standardwerten via `normalize_app_settings`.
        4. Bei Dateifehlen, Dekodierfehlern oder ungültigem Format Rückgabe der standardisierten Einstellungen.

    Output:
        dict[str, Any]: Gültiges Wörterbuch der aktuellen Anwendungseinstellungen.
    """
    # Immer durch normalize_app_settings() laufen, auch wenn keine/eine kaputte
    # Config-Datei existiert: DEFAULT_APP_SETTINGS baeckt String-Werte (z.B.
    # "download_dir": str(DEFAULT_DOWNLOAD_DIR)) zur Importzeit von settings.py
    # ein. Ein direktes dict(DEFAULT_APP_SETTINGS) umgeht die "lebende"
    # DEFAULT_DOWNLOAD_DIR-Referenz in normalize_app_settings() und lieferte
    # dadurch bei fehlender Datei einen anderen download_dir-Wert als bei einer
    # (leeren) vorhandenen — inkonsistent und in Tests mit gepatchtem
    # DEFAULT_DOWNLOAD_DIR nicht isolierbar.
    try:
        raw_text = APP_SETTINGS_CONFIG.read_text(encoding="utf-8")
    except FileNotFoundError:
        return normalize_app_settings({})

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        return normalize_app_settings({})

    if not isinstance(parsed, dict):
        return normalize_app_settings({})
    return normalize_app_settings(parsed)


def save_app_settings(values: Mapping[str, Any]) -> dict[str, Any]:
    """Speichert Anwendungseinstellungen nach vollständiger Validierung atomar in der Konfigurationsdatei.

    Input:
        values (Mapping[str, Any]): Zu speichernde Einstellungswerte.

    Was passiert:
        1. Validierung und Normalisierung aller Schlüssel via `normalize_app_settings`.
        2. Atomares und kollisionsfreies Schreiben der JSON-Datei via `_atomic_write_json`.
        3. Rückgabe des normalisierten Wörterbuchs.

    Output:
        dict[str, Any]: Gespeichertes, normalisiertes Einstellungs-Wörterbuch.
    """
    normalized = normalize_app_settings(values)
    _atomic_write_json(APP_SETTINGS_CONFIG, normalized)
    return normalized


def load_last_session_sources() -> list[str]:
    """Lädt die in der letzten Sitzung geöffneten Medien- und Stream-Quellen.

    Input:
        Keine.

    Was passiert:
        1. Einlesen der App-Einstellungen über `load_app_settings`.
        2. Auslesen des Schlüssels 'last_session_sources'.
        3. Bereinigen und Filtern der Quellenliste.
        4. Rückgabe der Liste oder einer leeren Liste im Fehlerfall.

    Output:
        list[str]: Liste zuletzt aktiver Quellen-URLs bzw. Pfade.
    """
    try:
        settings = load_app_settings()
        sources = settings.get("last_session_sources", [])
        if isinstance(sources, list):
            return [str(s).strip() for s in sources if s]
    except Exception:
        pass
    return []


def save_session_sources(sources: Sequence[str]) -> None:
    """Speichert die aktuell geöffneten Medienquellen für die nächste Sitzungswiederherstellung ab.

    Input:
        sources (Sequence[str]): Sequenz aktiver Quellen-Strings.

    Was passiert:
        1. Erwerb des Locks `_SETTINGS_LOCK` zur Vermeidung paralleler Schreibkonflikte.
        2. Laden der bestehenden Einstellungen via `load_app_settings`.
        3. Aktualisieren von 'last_session_sources' mit bereinigten, nicht-leeren Strings.
        4. Atomares Speichern über `save_app_settings`.

    Output:
        None: Persistiert die Sitzungsquellen.
    """
    try:
        with _SETTINGS_LOCK:
            settings = load_app_settings()
            settings["last_session_sources"] = [str(s).strip() for s in sources if s]
            save_app_settings(settings)
    except Exception:
        pass


def get_pause_on_minimize_setting() -> bool:
    """Gibt zurück, ob die Wiedergabe bei Minimierung des Fensters pausiert werden soll.

    Input:
        Keine.

    Was passiert:
        1. Lädt die aktuellen Einstellungen über `load_app_settings()`.
        2. Gibt den booleschen Wert für 'pause_on_minimize' zurück (Standard: True).

    Output:
        bool: True wenn bei Minimierung pausiert werden soll, sonst False.
    """
    try:
        settings = load_app_settings()
        return bool(settings.get("pause_on_minimize", True))
    except Exception:
        return True


def _normalize_history_datetime(value: Any) -> str | None:
    """Normalisiert Datums- und Zeitangaben im ISO-Format für den Downloadverlauf.

    Input:
        value (Any): Rohe Zeitangabe als String oder Objekt.

    Was passiert:
        1. Konvertierung in String und Entfernen von Whitespace.
        2. Rückgabe von None bei leerem String, sonst des bereinigten Texts.

    Output:
        str | None: Normalisierter ISO-Zeitstempel oder None.
    """
    text = str(value or "").strip()
    if not text:
        return None
    return text


def _normalize_history_path(value: Any) -> str | None:
    """Normalisiert Dateipfade für den Verlauf und expandiert Benutzerverzeichnisse.

    Input:
        value (Any): Dateipfad als String oder Path.

    Was passiert:
        1. Umwandlung in String und Bereinigung von Leerzeichen.
        2. Tilde-Expansion (`expanduser`) über `Path`.
        3. Rückgabe des normalisierten Pfadstrings oder None bei leerer Eingabe.

    Output:
        str | None: Expandierter Dateipfadstring oder None.
    """
    text = str(value or "").strip()
    if not text:
        return None
    return str(Path(text).expanduser())


def _parse_duration_seconds(value: Any) -> float | int | None:
    """Normalisiert eine Zeitdauer in Sekunden auf eine positive endliche Zahl.

    Input:
        value (Any): Rohe Dauerangabe als Zahl oder String.

    Was passiert:
        1. Ausschluss von Bytes, leeren Werten und None.
        2. Konvertierung in Float mit Abfangen von Type-, Value- und Overflow-Fehlern.
        3. Prüfung auf Endlichkeit und Nicht-Negativität (>= 0).
        4. Rückgabe als Integer bei ganzzahligen Werten oder auf 2 Nachkommastellen gerundeter Float.

    Output:
        float | int | None: Gültige Sekundenanzahl oder None.
    """
    if value is None or value == "" or isinstance(value, (bytes, bytearray)):
        return None
    try:
        val = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(val) or val < 0:
        return None
    try:
        if val.is_integer():
            return int(val)
        return round(val, 2)
    except (OverflowError, ValueError):
        return None


def _normalize_completed_download_entry(
    value: Mapping[str, Any],
) -> dict[str, Any] | None:
    """Validiert und normalisiert die Daten eines abgeschlossenen Downloads für die persistente JSON-Historie.

    Input:
        value (Mapping[str, Any]): Rohdaten des Download-Eintrags.

    Was passiert:
        1. Typüberprüfung auf Mapping und Parsen der numerischen ID.
        2. Validierung von Raum- und Statusattributen ('room', 'room_name', 'state').
        3. Normalisierung numerischer Attribute (Returncode, Dateigröße, Dauer).
        4. Validierung und Normalisierung von Pfaden und Start-/Endzeitpunkten.
        5. Rückgabe des typsicheren Historien-Wörterbuchs oder None bei ungültigen Pflichtfeldern.

    Output:
        dict[str, Any] | None: Normalisierter Historieneintrag oder None.
    """
    if not isinstance(value, Mapping):
        return None
    try:
        # KORREKTUR Zeile 404: Standardwert "" verhindert die Übergabe von None an int()
        identifier = int(value.get("id", ""))
    except (TypeError, ValueError, OverflowError):
        return None
    room = str(value.get("room") or "").strip()
    room_name = str(value.get("room_name") or "").strip()
    source_type = str(value.get("source_type") or "").strip()
    state = str(value.get("state") or "").strip().lower()
    if not room or not room_name:
        return None
    if state not in {"finished", "stopped", "error"}:
        state = "finished"
    try:
        # KORREKTUR Zeile 416: Standardwert "" sorgt für Pylance-Typensicherheit
        returncode = int(value.get("returncode", ""))
    except (TypeError, ValueError, OverflowError):
        returncode = 0 if state == "finished" else 1
    try:
        size_bytes = max(0, int(value.get("size_bytes") or 0))
    except (TypeError, ValueError, OverflowError):
        size_bytes = 0
    output_file = _normalize_history_path(value.get("output_file"))
    log_file = _normalize_history_path(value.get("log_file"))
    duration_seconds = _parse_duration_seconds(value.get("duration_seconds"))
    started_at = _normalize_history_datetime(value.get("started_at"))
    ended_at = _normalize_history_datetime(value.get("ended_at")) or started_at
    if not started_at:
        return None
    return {
        "id": identifier,
        "room": room,
        "room_name": room_name,
        "source_type": source_type or "-",
        "state": state,
        "returncode": returncode,
        "kept": bool(value.get("kept", True)),
        "size_bytes": size_bytes,
        "speed_bytes_per_sec": 0.0,
        "output_file": output_file,
        "log_file": log_file,
        "duration_seconds": duration_seconds,
        "started_at": started_at,
        "ended_at": ended_at,
    }


def load_completed_download_history() -> list[dict[str, Any]]:
    """Lädt den Verlauf abgeschlossener Downloads aus der JSON-Historie ein.

    Input:
        Keine.

    Was passiert:
        1. Einlesen von `DOWNLOAD_HISTORY_CONFIG` als UTF-8-Text.
        2. Dekodieren der JSON-Liste (Rückgabe einer leeren Liste bei Fehlern).
        3. Iterative Validierung jedes Eintrags über `_normalize_completed_download_entry`.
        4. Begrenzung auf maximal `MAX_COMPLETED_DOWNLOAD_HISTORY` Einträge.

    Output:
        list[dict[str, Any]]: Liste validierter, abgeschlossener Download-Datensätze.
    """
    try:
        raw_text = DOWNLOAD_HISTORY_CONFIG.read_text(encoding="utf-8")
    except (FileNotFoundError, UnicodeDecodeError, OSError):
        return []
    try:
        payload = json.loads(raw_text)
    except (json.JSONDecodeError, UnicodeDecodeError, TypeError):
        return []
    if not isinstance(payload, list):
        return []
    normalized: list[dict[str, Any]] = []
    for item in payload:
        if not isinstance(item, Mapping):
            continue
        entry = _normalize_completed_download_entry(item)
        if entry is not None:
            normalized.append(entry)
        if len(normalized) >= MAX_COMPLETED_DOWNLOAD_HISTORY:
            break
    return normalized


def save_completed_download_history(
    values: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Speichert die Historie abgeschlossener Downloads atomar in der JSON-Datei.

    Input:
        values (Sequence[Mapping[str, Any]]): Zu speichernde Download-Einträge.

    Was passiert:
        1. Normalisierung und Validierung aller Einträge via `_normalize_completed_download_entry`.
        2. Begrenzung auf maximal `MAX_COMPLETED_DOWNLOAD_HISTORY` Datensätze.
        3. Atomares Schreiben der JSON-Datei via `_atomic_write_json`.
        4. Rückgabe der gespeicherten Liste.

    Output:
        list[dict[str, Any]]: Gespeicherte Historienliste.
    """
    normalized: list[dict[str, Any]] = []
    for item in values:
        entry = _normalize_completed_download_entry(item)
        if entry is None:
            continue
        normalized.append(entry)
        if len(normalized) >= MAX_COMPLETED_DOWNLOAD_HISTORY:
            break
    _atomic_write_json(DOWNLOAD_HISTORY_CONFIG, normalized)
    return normalized


def _normalize_pending_download_queue_entry(
    value: Mapping[str, Any],
) -> dict[str, Any] | None:
    """Validiert und normalisiert die Daten eines wartenden Download-Auftrags in der Queue.

    Input:
        value (Mapping[str, Any]): Rohdaten des wartenden Download-Auftrags.

    Was passiert:
        1. Validierung des 'source'-Strings und des Zielverzeichnisses 'target_dir'.
        2. Normalisierung von Ausgabepfad, Raum-Metadaten und ursprünglicher Quelle.
        3. Typisierung des Auto-Play-Flags als Boolean.
        4. Rückgabe des validierten Queue-Wörterbuchs oder None bei fehlenden Pflichtangaben.

    Output:
        dict[str, Any] | None: Wörterbuch für die Warteschlange oder None.
    """
    source = str(value.get("source") or "").strip()
    if not source:
        return None
    target_dir = _normalize_history_path(value.get("target_dir"))
    if not target_dir:
        return None
    output_file = _normalize_history_path(value.get("output_file"))
    room_metadata = value.get("room_metadata")
    if not isinstance(room_metadata, Mapping):
        room_metadata = None
    original_source = value.get("original_source")
    original_source = str(original_source).strip() if original_source else None
    return {
        "source": source,
        "target_dir": target_dir,
        "output_file": output_file,
        "room_metadata": dict(room_metadata) if room_metadata else None,
        "original_source": original_source,
        "auto_play_in_player": bool(value.get("auto_play_in_player", False)),
    }


def load_pending_download_queue() -> list[dict[str, Any]]:
    """Lädt die Liste wartender Download-Aufträge aus der persistenten Queue-Datei.

    Input:
        Keine.

    Was passiert:
        1. Einlesen der JSON-Datei `PENDING_DOWNLOAD_QUEUE_CONFIG`.
        2. Dekodierung der Liste (Rückgabe einer leeren Liste bei Fehlern oder Fehlen).
        3. Validierung der Aufträge via `_normalize_pending_download_queue_entry`.
        4. Begrenzung auf maximal `MAX_PENDING_DOWNLOAD_QUEUE` Aufträge.

    Output:
        list[dict[str, Any]]: Liste wartender Download-Aufträge.
    """
    try:
        raw_text = PENDING_DOWNLOAD_QUEUE_CONFIG.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError:
        return []
    if not isinstance(payload, list):
        return []
    normalized: list[dict[str, Any]] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        entry = _normalize_pending_download_queue_entry(item)
        if entry is not None:
            normalized.append(entry)
        if len(normalized) >= MAX_PENDING_DOWNLOAD_QUEUE:
            break
    return normalized


def save_pending_download_queue(
    values: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Speichert die Warteschlange ausstehender Download-Aufträge atomar ab.

    Input:
        values (Sequence[Mapping[str, Any]]): Liste wartender Aufträge.

    Was passiert:
        1. Normalisierung aller Einträge via `_normalize_pending_download_queue_entry`.
        2. Begrenzung auf maximal `MAX_PENDING_DOWNLOAD_QUEUE` Einträge.
        3. Atomares Schreiben der JSON-Datei via `_atomic_write_json`.
        4. Rückgabe der gespeicherten Queue-Liste.

    Output:
        list[dict[str, Any]]: Gespeicherte Download-Warteschlange.
    """
    normalized: list[dict[str, Any]] = []
    for item in values:
        entry = _normalize_pending_download_queue_entry(item)
        if entry is None:
            continue
        normalized.append(entry)
        if len(normalized) >= MAX_PENDING_DOWNLOAD_QUEUE:
            break
    _atomic_write_json(PENDING_DOWNLOAD_QUEUE_CONFIG, normalized)
    return normalized
