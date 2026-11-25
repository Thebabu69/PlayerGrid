"""PlayerGrid Runtime Type Definitions.

Centralizes TypedDicts, type aliases, and common data structures across PlayerGrid.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Mapping, Optional, TypedDict
import flet as ft


class PlayerEntryDict(TypedDict, total=False):
    """Repräsentiert einen Slot-Eintrag im Player-Grid samt UI-Controls und Laufzeitmetadaten.

    Felder:
        id (int): Eindeutige ID des Player-Slots.
        src (str): Aktuelle Medien-Quelle / URL.
        playback_src (str): URL oder Pfad, der tatsächlich abgespielt wird.
        original_src (str): Ursprüngliche Quell-URL vor Auflösung.
        label (str): Anzeigename oder Raumnamen.
        source_type (str): Medientyp ('stream', 'file' etc.).
        card (Any): Flet-Karten-Control der Grid-Kachel.
        video (Any): Video-Player-Control (z. B. Flet Video).
        file_path (Optional[Path]): Lokaler Dateipfad bei lokalen Medien oder DVR-Segmenten.
        last_playlist_refresh_size (Optional[int]): Letzte Dateigröße bei Playlist-Refreshs.
        player_state (dict[str, Any]): Aktueller Wiedergabestatus.
        stream_status (dict[str, Any]): Statusinformationen des Live-Streams.
        detail_status (Optional[ft.Text]): UI-Textelement für Statusanzeige.
        detail_meta (Optional[ft.Text]): UI-Textelement für Metadaten.
        status_overlay (Optional[Any]): Overlay-Control für Status.
        status_overlay_text (Optional[Any]): Text-Control des Status-Overlays.
        media_image (Optional[Any]): Vorschaubild-Control.
        record_toggle_button (Optional[Any]): UI-Button zum Umschalten der Aufnahme.
        room (Optional[Mapping[str, Any]]): Metadaten des Raums.
        similar_rooms (Optional[list[Any]]): Liste ähnlicher Räume.
        start_key (Optional[str]): Startschlüssel für Caching.
        created_at_time (float): Zeitstempel der Erstellung.
        auto_record (Optional[bool]): Ob automatische Aufnahme aktiv ist.
        auto_keep_confirmed (Optional[bool]): Ob Behalten der Datei bestätigt wurde.
        auto_record_confirmed (Optional[bool]): Ob Aufnahme dialogseitig bestätigt wurde.
        is_live_cache (Optional[bool]): Flag für Live-Cache-Wiedergabe.
    """
    id: int
    src: str
    playback_src: str
    original_src: str
    label: str
    source_type: str
    card: Any
    video: Any
    file_path: Optional[Path]
    last_playlist_refresh_size: Optional[int]
    player_state: dict[str, Any]
    stream_status: dict[str, Any]
    detail_status: Optional[ft.Text]
    detail_meta: Optional[ft.Text]
    status_overlay: Optional[Any]
    status_overlay_text: Optional[Any]
    media_image: Optional[Any]
    record_toggle_button: Optional[Any]
    room: Optional[Mapping[str, Any]]
    similar_rooms: Optional[list[Any]]
    start_key: Optional[str]
    created_at_time: float
    auto_record: Optional[bool]
    auto_keep_confirmed: Optional[bool]
    auto_record_confirmed: Optional[bool]
    is_live_cache: Optional[bool]


class DownloadJobDict(TypedDict, total=False):
    """Repräsentiert einen aktiven oder beendeten Download-Job im Download-Manager.

    Felder:
        url (str): Download-URL des Medien-Streams.
        source (Optional[str]): Aufgelöste Stream-Quelle.
        original_source (Optional[str]): Ursprüngliche Quell-URL.
        room (Optional[str]): Raumname oder Kennung.
        room_name (Optional[str]): Anzeigename des Raums.
        runner (str): Name des Download-Runners ('dl_cb', 'hls_download' etc.).
        target_dir (Path | str): Zielordner für Download-Dateien.
        output_file (Optional[Path | str]): Pfad zur finalen Zieldatei.
        process (Optional[subprocess.Popen]): Subprozess-Instanz des Downloaders.
        returncode (Optional[int]): Rückgabecode des beendeten Prozesses.
        stop_requested (bool): Flag, ob ein Stopp angefordert wurde.
        size_bytes (int): Aktuelle Dateigröße in Bytes.
        speed_bps (Optional[float]): Aktuelle Download-Geschwindigkeit in Bytes/s.
        is_live_cache (bool): Kennzeichnet interne Live-Cache-Aufnahmen.
        room_metadata (Optional[Mapping[str, Any]]): Zusätzliche Metadaten des Raums.
        status (Optional[str]): Aktueller Statusstring des Downloads.
    """
    url: str
    source: Optional[str]
    original_source: Optional[str]
    room: Optional[str]
    room_name: Optional[str]
    runner: str
    target_dir: Path | str
    output_file: Optional[Path | str]
    process: Optional[subprocess.Popen]
    returncode: Optional[int]
    stop_requested: bool
    size_bytes: int
    speed_bps: Optional[float]
    is_live_cache: bool
    room_metadata: Optional[Mapping[str, Any]]
    status: Optional[str]


class StreamClassificationDict(TypedDict, total=False):
    """Aggregierte Zähler für aktive, inaktive und gesamte Streams im Player-Grid.

    Felder:
        total (int): Gesamtzahl aller konfigurierten Streams.
        active (int): Anzahl aktuell aktiver bzw. erreichbarer Streams.
        inactive (int): Anzahl inaktiver oder offline geschalteter Streams.
    """
    total: int
    active: int
    inactive: int


class DownloadSessionStatsDict(TypedDict, total=False):
    """Aggregierte Statistiken zur laufenden Download-Sitzung.

    Felder:
        active_count (int): Anzahl aktuell laufender Downloads.
        current_speed_str (str): Formatierte Gesamtdownload-Geschwindigkeit.
        total_downloaded_str (str): Formatierte Gesamtgröße der aktuellen Sitzung.
        completed_count (int): Anzahl erfolgreich abgeschlossener Downloads.
        completed_volume_str (str): Formatiertes Gesamtvolumen aller abgeschlossenen Downloads.
        avg_speed_str (str): Formatierte durchschnittliche Download-Geschwindigkeit.
    """
    active_count: int
    current_speed_str: str
    total_downloaded_str: str
    completed_count: int
    completed_volume_str: str
    avg_speed_str: str
