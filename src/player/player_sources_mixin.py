from __future__ import annotations

import asyncio
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Mapping
from urllib.parse import unquote, urlparse
from urllib.request import Request, urlopen

import logging
import flet as ft

from src.runtime.download_strategy import describe_source_type
from src.runtime.settings import remember_file_source, remember_url_source

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from src.player.player_grid import PlayerGridFlet  # noqa: F401


class PlayerSourcesMixin:
    """Verwaltet Video- und Stream-Quellen, Player-Kacheln und deren Lebenszyklus im Grid.

    Verantwortlichkeiten:
        - Hinzufügen von lokalen Dateien, HLS-Streams und Room-URLs ins Grid.
        - Asynchrone und synchrone Vorauflösung von Stream-Links.
        - Part-Handoff und Verwaltung wachsender Aufnahme-Dateien (Growing Files).
        - Sauberes Entfernen einzelner Kacheln mit Layout-Shift und Statuswiederherstellung.
        - Steuerung von Hover-, Mute- und Einzelfenster-Aktionen.
    """

    if TYPE_CHECKING:
        page: ft.Page
        status: ft.Text
        entries: list[dict[str, Any]]
        sources: list[str]
        grid: Any
        app_settings: dict[str, Any]
        download_dir: Path
        _hovered_entry: dict[str, Any] | None

        _find_entry: Any
        _update_grid_height: Any
        _refresh_file_menu: Any
        _apply_grid_layout_settings: Any
        _refresh_grid_layout: Any
        _remove_entry_from_layout: Any  # PlayerWindowMixin
        _restore_player_runtime_state: Any
        refresh_downloads: Any
        _open_file_picker: Any
        _open_url_dialog: Any
        _remove_player_source: Any
        _refresh_source_button: Any
        _refresh_recordings_menu: Any
        _find_download_job_for_path: Any
        _find_active_download: Any
        _new_player_state: Any
        _ensure_entry_player_state: Callable[[dict[str, Any]], dict[str, Any]]
        _default_player_muted: Any
        _build_player_card: Any
        _new_stream_status: Any
        _refresh_player_detail_entry: Any
        _grid_card_col_value: Any
        _grid_card_width: Any
        auto_record_source: Any
        _sync_player_action_visibility: Any
        _roomcards_player_room_keys: Any
        _snapshot_player_runtime_states: Any
        _capture_player_control_states: Any
        _close_entry_media_gap: Any
        _cancel_player_reconnect_tasks: Any
        _handle_live_cache_close_action: Any
        stop_download: Any
        _finalize_or_prompt_recording: Any


    def _on_player_card_hover(self, event: Any, entry_id: int) -> None:
        """Aktualisiert den Hover-Fokus und die Audio-Fokussierung einer Player-Karte.

        Input:
            event (Any): Flet-Hover-Ereignis mit Datenindikator ('enter', 'leave', bool).
            entry_id (int): ID des betroffenen Player-Eintrags.

        Was passiert:
            1. Prüfung / Validierung: Ermittelt den Eintrag über _find_entry und wertet den Hover-Status aus.
            2. Kernverarbeitung / Logik: Bei aktiviertem single_audio_mode wird das Audio auf die gehoverte Karte
               fokussiert und alle anderen Kacheln stummgeschaltet.
            3. Abschluss / Rückgabe: Die Kartensteuerungen bleiben sichtbar; Hover steuert nur Fokus und Audio.

        Output:
            None.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        event_data = str(getattr(event, "data", "") or "").strip().lower()
        is_hovered = event_data in {"true", "1", "enter", "hover"} or (
            event_data not in {"false", "0", "leave", "exit"} and bool(event_data)
        )
        if is_hovered:
            self._hovered_entry = entry
            self.active_player_id = entry_id
            self._refresh_active_player_badges()
        else:
            if getattr(self, "_hovered_entry", None) == entry:
                self._hovered_entry = None

    def _refresh_active_player_badges(self) -> None:
        """Markiert genau die aktive Kachel und entfernt vorherige Auswahlrahmen."""
        active_id = getattr(self, "active_player_id", None)
        changed = False
        for other_entry in getattr(self, "entries", []) or []:
            card = other_entry.get("card")
            if card is None:
                continue
            is_active = int(other_entry.get("id") or 0) == active_id
            try:
                next_border = (
                    ft.Border.all(2, "#38BDF8")
                    if is_active and not getattr(self, "player_only_mode", False)
                    else None
                )
                if getattr(card, "border", None) != next_border:
                    card.border = next_border
                    changed = True
            except Exception:
                pass
        if changed:
            page = getattr(self, "page", None)
            update = getattr(page, "update", None)
            if callable(update):
                try:
                    update()
                except Exception:
                    pass

        # Debounced Single-Audio-Umschaltung ("Ton folgt Mauszeiger")
        prev_audio_timer = getattr(self, "_single_audio_hover_timer", None)
        if prev_audio_timer is not None:
            try:
                prev_audio_timer.cancel()
            except Exception:
                pass
            self._single_audio_hover_timer = None

        if is_hovered and bool(getattr(self, "app_settings", {}).get("single_audio_mode", False)):
            def _apply_single_audio(target_eid: int) -> None:
                """Wendet den Tonfokus nach der Hover-Entprellung an."""
                # Prüfen, ob die Maus nach 70ms noch auf diesem Eintrag steht
                current_hover = getattr(self, "_hovered_entry", None)
                if not current_hover or current_hover.get("id") != target_eid:
                    return
                master_vol = float(
                    getattr(self, "app_settings", {}).get("master_volume", 100.0)
                    if hasattr(self, "app_settings") and isinstance(self.app_settings, dict)
                    else 100.0
                )
                for other_entry in getattr(self, "entries", []):
                    other_id = other_entry.get("id")
                    other_video = other_entry.get("video")
                    other_state = other_entry.get("player_state")
                    should_mute = other_id != target_eid
                    if isinstance(other_state, dict):
                        other_state["muted"] = should_mute
                        player_vol = float(other_state.get("volume", 100.0) or 0.0)
                    else:
                        player_vol = 100.0
                    if other_video is not None:
                        try:
                            other_video.muted = should_mute
                            other_video.volume = (
                                0.0 if should_mute else (player_vol * master_vol) / 100.0
                            )
                        except Exception:
                            pass
                    sync_mute = getattr(self, "_sync_player_mute_icon", None)
                    if callable(sync_mute):
                        sync_mute(other_entry)

            audio_timer = threading.Timer(0.07, _apply_single_audio, args=(entry_id,))
            audio_timer.daemon = True
            self._single_audio_hover_timer = audio_timer
            audio_timer.start()

    def _display_label(self, src: str) -> str:
        """Erzeugt ein kompaktes, lesbares Label für die Video-Quelle (Dateiname oder Domain).

        Input:
            src (str): Quell-String (Dateipfad, file://-URI oder URL).

        Was passiert:
            1. Prüfung / Validierung: Prüft das Format der Quellangabe (file-URI, HTTP-URL oder relativer/absoluter Pfad).
            2. Kernverarbeitung / Logik: Extrahiert den Dateinamen oder die Domain bzw. den URL-Pfadanteil via urlparse und unquote.
            3. Abschluss / Rückgabe: Liefert den ermittelten Namen oder die ursprüngliche Quelle als Fallback zurück.

        Output:
            str: Lesbare Beschriftung für die Kachel.
        """
        if src.startswith("file:///"):
            p = Path(unquote(urlparse(src).path.lstrip("/")))
            return p.name or src
        if src.startswith("http://") or src.startswith("https://"):
            parsed = urlparse(src)
            name = Path(unquote(parsed.path)).name
            if name:
                return name
            return parsed.netloc or src
        return Path(src).name or src

    def _is_playback_only_source(self, src: str) -> bool:
        """Prüft, ob eine Webquelle nur zur Wiedergabe, jedoch nicht zur direkten Aufnahme unterstützt wird.

        Input:
            src (str): Quell-URL zur Überprüfung.

        Was passiert:
            1. Prüfung / Validierung: Übergibt die URL an die Prüffunktion is_playback_only_source.
            2. Kernverarbeitung / Logik: Gleicht die Domain gegen reine Streaming-Plattformen ab.
            3. Abschluss / Rückgabe: Liefert das boolesche Prüfergebnis zurück.

        Output:
            bool: True bei reinen Wiedergabequellen, andernfalls False.
        """
        from .room_playback import is_playback_only_source

        return is_playback_only_source(src)

    def _display_download_dir(self) -> str:
        """Liefert den Pfad des aktuellen Download-Verzeichnisses als formatierte Zeichenkette.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob self.download_dir gesetzt ist.
            2. Kernverarbeitung / Logik: Fällt bei Fehlen auf DEFAULT_DOWNLOAD_DIR zurück.
            3. Abschluss / Rückgabe: Gibt den Verzeichnispfad als String zurück.

        Output:
            str: Verzeichnispfad für Downloads.
        """
        from src.runtime.settings import DEFAULT_DOWNLOAD_DIR

        return str(self.download_dir or DEFAULT_DOWNLOAD_DIR)

    def _remember_source(self, src: str):
        """Fügt die Quelle der persistierten URL- bzw. Datei-Historie hinzu und aktualisiert die Menüs.

        Input:
            src (str): Hinzugefügte Medienquelle oder URL.

        Was passiert:
            1. Prüfung / Validierung: Aktualisiert URL- und Datei-Historie über Hilfsfunktionen in settings.
            2. Kernverarbeitung / Logik: Prüft, ob sich die Historien geändert haben; bricht bei unverändertem Stand ab.
            3. Abschluss / Rückgabe: Aktualisiert die Menü-Steuerelemente für Quellen, Dateien und Aufnahmen im UI.

        Output:
            None.
        """
        updated_url_history = remember_url_source(src)
        updated_file_history = remember_file_source(src)
        if (
            updated_url_history == self.url_history
            and updated_file_history == self.file_history
        ):
            return
        self.url_history = updated_url_history
        self.file_history = updated_file_history
        self._refresh_source_button()
        self._refresh_file_menu()
        self._refresh_recordings_menu()

    @property
    def _hls_resolver(self):
        """Lazy-instanziierter HlsStreamResolver für diese Instanz."""
        resolver = self.__dict__.get("_hls_stream_resolver_inst")
        if resolver is None:
            from src.player.hls_stream_resolver import HlsStreamResolver
            resolver = HlsStreamResolver(self)
            self._hls_stream_resolver_inst = resolver
        return resolver

    def _resolve_playback_source(self, src: str) -> str:
        """Löst Playlists oder Spezialquellen bei Bedarf in direkt abspielbare Stream-URIs auf."""
        return self._hls_resolver.resolve_playback_source(src)

    def _resolve_hls_master_playlist(self, src: str) -> str:
        """Ermittelt bei HLS-Master-Playlists die bestmögliche Stream-Varianten-URL."""
        return self._hls_resolver.resolve_hls_master_playlist(src)



    GROWING_REFRESH_INTERVAL_SECONDS = 5.0
    GROWING_EOF_TOLERANCE_MS = 1500

    @property
    def _growing_file_manager(self):
        """Lazy-instanziierter GrowingFileManager für diese Instanz."""
        mgr = self.__dict__.get("_growing_file_mgr_inst")
        if mgr is None:
            from src.player.growing_file_manager import GrowingFileManager
            mgr = GrowingFileManager(self)
            self._growing_file_mgr_inst = mgr
        return mgr

    @staticmethod
    def _part_number(path: Path) -> int | None:
        """Ermittelt die Part-Nummer einer Dateiendung im Format '.partN'."""
        from src.player.growing_file_manager import GrowingFileManager
        return GrowingFileManager.part_number(path)

    def _next_part_file(self, path: Path) -> Path | None:
        """Sucht die darauffolgende Part-Datei einer Aufnahme."""
        from src.player.growing_file_manager import GrowingFileManager
        return GrowingFileManager.next_part_file(path)

    def _resolve_growing_file_for_output(
        self, out_p: Path, current: Path | None = None
    ) -> Path | None:
        """Ermittelt die aktuell abzuspielende Datei einer Aufnahme über blockierende Platten-I/O."""
        return self._growing_file_manager.resolve_growing_file_for_output(out_p, current)

    def _take_prefetched_growing_file(self, out_p: Path) -> Path | None:
        """Entnimmt einmalig ein im Hintergrundthread ermitteltes Ergebnis aus dem Prefetch-Cache."""
        return self._growing_file_manager.take_prefetched_growing_file(out_p)

    def _prefetch_growing_files(self) -> dict[str, Path | None]:
        """Führt vorbereitende Platten-I/O für alle aktiven Aufnahmen im Hintergrundthread aus."""
        return self._growing_file_manager.prefetch_growing_files()

    def _has_entry_near_part_eof(self) -> bool:
        """Prüft ohne Platten-I/O, ob eine Kachel kurz vor dem Ende eines .partN-Segments steht."""
        return self._growing_file_manager.has_entry_near_part_eof()

    async def _refresh_growing_file_players_async(self) -> None:
        """Lagert die Festplatten-I/O für wachsende Aufnahmedateien in einen Thread aus und aktualisiert die Player."""
        await self._growing_file_manager.refresh_growing_file_players_async()

    def _on_growing_segment_appended(
        self,
        entry_id: int,
        file_path: Path,
        size_bytes: int,
    ) -> bool:
        """Benachrichtigt die betroffene Kachel ueber ein neues aufgezeichnetes Segment."""
        entry = next(
            (
                candidate
                for candidate in (getattr(self, "entries", []) or [])
                if int(candidate.get("id", -1)) == int(entry_id)
            ),
            None,
        )
        if entry is None:
            return False
        entry["file_path"] = file_path
        return bool(
            self._growing_file_manager.on_segment_appended(
                entry,
                file_path,
                size_bytes,
            )
        )

    def _refresh_growing_file_players(self):
        """Aktualisiert Growing-File-Player und verbindet aktive Aufnahmen mit dem Video-Player."""
        return self._growing_file_manager.refresh_growing_file_players()


    def _is_remote_or_dict_source(self, value: Any) -> bool:
        """Prüft, ob eine Quelle eine externe Netzwerk-Auflösung oder Vorverarbeitung benötigt.

        Input:
            value (Any): Quellangabe als URL-String, Pfad oder Daten-Dictionary.

        Was passiert:
            1. Prüfung / Validierung: Prüft auf bereits vorab aufgelöste Einträge und ignoriert lokale Datei-URIs.
            2. Kernverarbeitung / Logik: Gleicht Quell-Strings gegen Regex-Muster für Chaturbate, Stripchat, xHamster Live oder Web-URLs ab.
            3. Abschluss / Rückgabe: Gibt True zurück, wenn eine Netzwerk-Auflösung erforderlich ist, sonst False.

        Output:
            bool: True bei auflösungsbedürftigen Netzwerkquellen, sonst False.
        """
        from src.runtime.core import (
            ROOM_URL_RE,
            STRIPCHAT_ROOM_URL_RE,
            XHAMSTER_LIVE_ROOM_URL_RE,
        )
        if isinstance(value, dict) and value.get("_pre_resolved"):
            return False
        raw = value.get("source") if isinstance(value, dict) else value
        if not isinstance(raw, str):
            return False
        s = raw.strip()
        if s.startswith("file:///"):
            return False
        return (
            bool(ROOM_URL_RE.match(s))
            or bool(STRIPCHAT_ROOM_URL_RE.match(s))
            or bool(XHAMSTER_LIVE_ROOM_URL_RE.match(s))
            or self._is_playback_only_source(s)
            or (s.startswith(("http://", "https://")) and not s.endswith(".m3u8"))
        )

    def add_sources(self, values: list):
        """Fügt Video- und Streamquellen zum Grid hinzu (bei Netzwerkquellen asynchron entkoppelt).

        Input:
            values (list): Liste von hinzuzufügenden Quellen (Strings oder Konfigurations-Dictionaries).

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob Netzwerk-Quellen vorliegen und page.run_task verfügbar ist.
            2. Kernverarbeitung / Logik: Startet bei Netzwerk-URLs den Hintergrund-Task _async_add_sources_task.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Fällt bei lokalen Quellen oder Fehlern auf synchrone Verarbeitung (_add_sources_sync) zurück.

        Output:
            None: Keine Rückgabe.
        """
        if getattr(self, "_shutdown_started", False):
            return

        remote_sources = any(self._is_remote_or_dict_source(v) for v in values)
        run_task = getattr(self.page, "run_task", None) if hasattr(self, "page") else None
        if callable(run_task) and not getattr(self, "_in_add_sources_worker", False) and remote_sources:
            try:
                run_task(self._async_add_sources_task, list(values))
                return
            except Exception as exc:
                dispatch_error = str(exc)
        else:
            dispatch_error = ""

        if remote_sources and not getattr(self, "_in_add_sources_worker", False):
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                loop = None
            if loop is not None:
                loop.create_task(self._async_add_sources_task(list(values)))
                return
            message = "Netzwerkquelle konnte nicht asynchron geladen werden."
            if dispatch_error:
                message += f" ({dispatch_error})"
            if hasattr(self, "status") and self.status:
                self.status.value = message
                try:
                    self.page.update()
                except Exception:
                    pass
            return
        self._add_sources_sync(values)

    async def _async_add_sources_task(self, values: list):
        """Löst Netzwerk-URLs in einem Hintergrundthread auf und übergibt die Ergebnisse an die synchrone Hinzufügung.

        Input:
            values (list): Liste von hinzuzufügenden Quellen.

        Was passiert:
            1. Prüfung / Validierung: Aktualisiert die UI-Statusanzeige über den Ladevorgang.
            2. Kernverarbeitung / Logik: Löst URLs blockierungsfrei via asyncio.to_thread(_pre_resolve_sources) auf.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Setzt das Worker-Flag und ruft _add_sources_sync im UI-Thread auf.

        Output:
            None: Keine Rückgabe.
        """
        if getattr(self, "_shutdown_started", False):
            return

        if hasattr(self, "status") and self.status:
            self.status.value = f"Lade {len(values)} Quelle(n)..."
            if hasattr(self, "page") and self.page:
                try:
                    self.page.update()
                except Exception:
                    pass

        resolved_payloads = await asyncio.to_thread(self._pre_resolve_sources, values)
        if getattr(self, "_shutdown_started", False):
            return

        try:
            self._in_add_sources_worker = True
            self._add_sources_sync(resolved_payloads)
        finally:
            self._in_add_sources_worker = False

    def _pre_resolve_sources(self, values: list) -> list:
        """Löst Netzwerk- und Plattform-URLs vorbereitend außerhalb des UI-Threads auf.

        Input:
            values (list): Liste von Rohquellen (Strings oder Dictionaries).

        Was passiert:
            1. Prüfung / Validierung: Normalisiert Eingabeelemente und extrahiert Raum-Metadaten.
            2. Kernverarbeitung / Logik: Löst plattformspezifische Streams (Chaturbate, Stripchat, xHamster, Web) und HLS-Varianten auf.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Markiert verarbeitete Elemente mit _pre_resolved=True und gibt die Liste zurück.

        Output:
            list: Liste vorab aufgelöster Quell-Dictionaries.
        """
        from .media_utils import to_media_src
        from src.runtime.core import (
            ROOM_URL_RE,
            STRIPCHAT_ROOM_URL_RE,
            XHAMSTER_LIVE_ROOM_URL_RE,
        )
        resolved = []
        for val in values:
            if isinstance(val, dict):
                item = dict(val)
                raw_source = str(item.get("source") or "").strip()
            else:
                item = {}
                raw_source = str(val or "").strip()

            original_src = to_media_src(raw_source)
            src = original_src
            room_meta = item.get("room")
            room_metadata = dict(room_meta) if isinstance(room_meta, Mapping) else None

            try:
                if ROOM_URL_RE.match(src):
                    from .room_playback import resolve_room_playback_source
                    src = resolve_room_playback_source(src)
                    if room_metadata is None:
                        username = Path(urlparse(original_src).path.rstrip("/")).name
                        if username:
                            room_metadata = {"username": username, "room_key": username}
                elif STRIPCHAT_ROOM_URL_RE.match(src):
                    from .room_playback import resolve_stripchat_room_source
                    src = resolve_stripchat_room_source(src)
                    if room_metadata is None:
                        username = Path(urlparse(original_src).path.rstrip("/")).name
                        if username:
                            room_metadata = {"username": username, "room_key": username}
                elif self._is_playback_only_source(src):
                    from .room_playback import resolve_website_playback_source
                    src = resolve_website_playback_source(src)
                elif XHAMSTER_LIVE_ROOM_URL_RE.match(src):
                    from .room_playback import resolve_xhamster_live_source
                    src = resolve_xhamster_live_source(src)

                playback_src = self._resolve_playback_source(src)
            except Exception as exc:
                playback_src = src
                item["_resolve_error"] = str(exc)

            item["source"] = playback_src
            item["original_source"] = item.get("original_source") or original_src
            if room_metadata:
                item["room"] = room_metadata
            item["_pre_resolved"] = True
            resolved.append(item)
        return resolved

    def _add_sources_sync(self, values: list):
        """Fügt vorbereitete oder lokale Video- und Stream-Quellen synchron in das Player-Grid ein.

        Input:
            values (list): Liste von hinzuzufügenden Quellen oder aufgelösten Dictionaries.

        Was passiert:
            1. Prüfung / Validierung: Prüft jede Quelle auf Gültigkeit, Typ und Duplikate im aktuellen Grid.
            2. Kernverarbeitung / Logik: Erstellt Player-Cards, initialisiert Zustände, richtet Auto-Recording ein und hängt Karten ins UI-Grid.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Aktualisiert Statusmeldungen, Download-Listen, Fensterhöhe und UI-Menüs.

        Output:
            None: Keine Rückgabe.
        """
        from .media_utils import media_src_to_path, to_media_src

        added = 0
        skipped = 0
        last_error: str | None = None
        auto_record_failure: str | None = None
        _total_sources = len(values)

        for _source_index, value in enumerate(values, 1):
            if _total_sources > 1 and hasattr(self, "status"):
                self.status.value = (
                    f"Stream {_source_index} von {_total_sources} wird hinzugefügt …"
                )

            room_metadata: Mapping[str, Any] | None = None
            similar_rooms: list | None = None
            forced_label: str | None = None
            forced_original_src: str | None = None
            is_pre_resolved = isinstance(value, dict) and bool(value.get("_pre_resolved"))
            resolve_err = value.get("_resolve_error") if isinstance(value, Mapping) else None

            if isinstance(value, dict):
                raw_source = str(value.get("source") or "").strip()
                forced_label = str(value.get("label") or "").strip() or None
                forced_original_src = (
                    str(value.get("original_source") or "").strip() or None
                )
                room_meta = value.get("room")
                if isinstance(room_meta, Mapping):
                    room_metadata = room_meta
                similar_rooms = list(value.get("similar_rooms") or []) or None
                value = raw_source

            original_src = to_media_src(value)
            src = original_src
            if not src:
                skipped += 1
                continue

            if not is_pre_resolved:
                from src.runtime.core import (
                    ROOM_URL_RE,
                    STRIPCHAT_ROOM_URL_RE,
                    XHAMSTER_LIVE_ROOM_URL_RE,
                )

                if ROOM_URL_RE.match(src):
                    from .room_playback import resolve_room_playback_source

                    try:
                        src = resolve_room_playback_source(src)
                    except Exception as exc:
                        last_error = f"Room-URL konnte nicht geladen werden: {exc}"
                        skipped += 1
                        continue
                    if room_metadata is None:
                        username = Path(urlparse(original_src).path.rstrip("/")).name
                        if username:
                            room_metadata = {"username": username, "room_key": username}
                elif STRIPCHAT_ROOM_URL_RE.match(src):
                    from .room_playback import resolve_stripchat_room_source

                    try:
                        src = resolve_stripchat_room_source(src)
                    except Exception as exc:
                        last_error = f"Stripchat-URL konnte nicht geladen werden: {exc}"
                        skipped += 1
                        continue
                    if room_metadata is None:
                        username = Path(urlparse(original_src).path.rstrip("/")).name
                        if username:
                            room_metadata = {"username": username, "room_key": username}
                elif self._is_playback_only_source(src):
                    from .room_playback import resolve_website_playback_source

                    try:
                        src = resolve_website_playback_source(src)
                    except Exception as exc:
                        last_error = (
                            "Website-URL konnte nicht für die Wiedergabe geladen werden: "
                            f"{exc}"
                        )
                        skipped += 1
                        continue
                elif XHAMSTER_LIVE_ROOM_URL_RE.match(src):
                    from .room_playback import resolve_xhamster_live_source

                    try:
                        src = resolve_xhamster_live_source(src)
                    except Exception as exc:
                        last_error = f"xHamster-Live-URL konnte nicht geladen werden: {exc}"
                        skipped += 1
                        continue

                if not (
                    src.startswith("http://")
                    or src.startswith("https://")
                    or src.startswith("file:///")
                ):
                    last_error = f"Quelle wird nicht unterstützt: {original_src}"
                    skipped += 1
                    continue

                playback_src = self._resolve_playback_source(src)
            else:
                if resolve_err:
                    last_error = f"Quelle konnte nicht geladen werden: {resolve_err}"
                    skipped += 1
                    continue
                # Raum-URLs dürfen niemals unaufgelöst an die Player-Kachel gelangen
                from src.runtime.core import (
                    ROOM_URL_RE,
                    STRIPCHAT_ROOM_URL_RE,
                    XHAMSTER_LIVE_ROOM_URL_RE,
                )
                if (
                    ROOM_URL_RE.match(src)
                    or STRIPCHAT_ROOM_URL_RE.match(src)
                    or XHAMSTER_LIVE_ROOM_URL_RE.match(src)
                ):
                    last_error = f"Quelle konnte nicht aufgelöst werden: {src}"
                    skipped += 1
                    continue
                playback_src = src
            display_src = forced_original_src or original_src
            label = forced_label or self._display_label(display_src)

            # Duplikat-Schutz (FA-PL-05 / FA-DL-08): Quelle oder Raum bereits geladen?
            existing_entry = None
            for existing in self.entries:
                if existing.get("original_src") == display_src or existing.get("src") == playback_src:
                    existing_entry = existing
                    break
                if room_metadata:
                    entry_room = existing.get("room") or {}
                    if (
                        room_metadata.get("room_key")
                        and room_metadata.get("room_key") == entry_room.get("room_key")
                    ) or (
                        room_metadata.get("username")
                        and room_metadata.get("username") == entry_room.get("username")
                    ):
                        existing_entry = existing
                        break
            if existing_entry is not None:
                skipped += 1
                continue

            entry_id = self.next_entry_id
            self.next_entry_id += 1

            _, source_type = describe_source_type(
                display_src, resolved_url=playback_src
            )
            file_path = media_src_to_path(playback_src)
            active_job = (
                self._find_download_job_for_path(file_path) if file_path else None
            )
            player_state = self._new_player_state()
            if (
                playback_src.startswith(("http://", "https://"))
                or display_src.startswith(("http://", "https://"))
                or active_job is not None
                or self._default_player_muted()
            ):
                player_state["muted"] = True
            detail_status = ft.Text(
                "",
                size=11,
                color=ft.Colors.OUTLINE,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
            )
            detail_meta = ft.Text(
                "",
                size=10,
                color=ft.Colors.OUTLINE,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
            )
            card, video = self._build_player_card(
                entry_id,
                playback_src,
                label,
                original_src=display_src,
                source_type=source_type,
                player_state=player_state,
                detail_status=detail_status,
                detail_meta=detail_meta,
                is_live_cache=False,
            )
            entry: dict[str, Any] = {
                "id": entry_id,
                "src": playback_src,
                "playback_src": playback_src,
                "original_src": display_src,
                "label": label,
                "source_type": source_type,
                "card": card,
                "video": video,
                "file_path": file_path,
                "last_playlist_refresh_size": (
                    int(active_job.get("size_bytes", 0) or 0)
                    if active_job
                    else (file_path.stat().st_size if file_path and file_path.exists() else None)
                ),
                "player_state": player_state,
                "stream_status": self._new_stream_status({"state": "playing"}),
                "detail_status": detail_status,
                "detail_meta": detail_meta,
                "status_overlay": getattr(card, "player_status_overlay", None),
                "status_overlay_text": getattr(
                    card, "player_status_overlay_text", None
                ),
                "media_image": getattr(card, "player_media_image", None),
                "media_type_badge": getattr(card, "player_media_type_badge", None),
                "media_type_text": getattr(card, "player_media_type_text", None),
                "media_type_dot": getattr(card, "player_media_type_dot", None),
                "record_toggle_button": getattr(
                    card, "player_record_toggle_button", None
                ),
                "room": room_metadata,
                "similar_rooms": similar_rooms,
                "start_key": None,
                "created_at_time": time.time(),
            }
            self.sources.append(playback_src)
            self.entries.append(entry)
            if getattr(self, "active_player_id", None) is None:
                self.active_player_id = entry_id
            self._refresh_player_detail_entry(entry)
            try:
                card.col = self._grid_card_col_value()
            except Exception:
                pass
            try:
                card.width = self._grid_card_width()
            except Exception:
                pass
            self._sync_grid_membership()
            refresh_active = getattr(self, "_refresh_active_player_badges", None)
            if callable(refresh_active):
                refresh_active()
            self._remember_source(display_src)
            status_before_auto_record = self.status.value
            if self._is_playback_only_source(display_src) or not getattr(self, "auto_record_enabled", True):
                # The URL was resolved only to feed the player, or auto-record is explicitly disabled.
                entry["auto_record"] = False
            else:
                entry["auto_record"] = self.auto_record_source(
                    display_src, resolved_url=playback_src, entry=entry
                )
                if entry.get("auto_record") and not entry.get("active_download_id"):
                    job = self._find_active_download(display_src, include_live_cache=False)
                    if job is not None:
                        entry["active_download_id"] = job.get("id")
                        job["entry_id"] = entry_id
            # auto_record_source() setzt bei Fehlschlag ggf. self.status.value
            # (z.B. fehlendes Tool). Ohne diesen Capture ging die Meldung unten
            # verloren, weil sie sofort durch die Zusammenfassung ueberschrieben
            # wurde, bevor je ein page.update() lief — siehe Kommentar dort.
            if not entry["auto_record"] and self.status.value != status_before_auto_record:
                auto_record_failure = self.status.value
            self._sync_player_action_visibility(entry)
            added += 1

        # auto_record_source() registriert den Recorder waehrend des
        # Hinzufuegens. Ohne diesen direkten Refresh blieb das Downloadpanel
        # bis zum naechsten Timerlauf oder bis zu einem manuellen Button-Klick
        # hinter dem tatsaechlichen Recorderzustand zurueck.
        if added > 0 and hasattr(self, "download_list"):
            self.refresh_downloads(update_page=False)

        if added == 0 and last_error:
            self.status.value = last_error
        else:
            status_parts = []
            if added > 0:
                status_parts.append(f"{len(self.grid.controls)} Player geladen")
            if skipped > 0:
                status_parts.append(f"{skipped} Quelle(n) übersprungen")
            if not status_parts:
                status_parts.append("Keine gültige Quelle erkannt")
            self.status.value = ". ".join(status_parts) + "."
            if last_error and skipped > 0:
                self.status.value = f"{self.status.value} Letzter Fehler: {last_error}"
            elif auto_record_failure:
                self.status.value = f"{self.status.value} {auto_record_failure}"

        reflow = getattr(self, "_reflow_grid_layout", None)
        if callable(reflow):
            reflow(update_controls=True)
        else:
            update_height = getattr(self, "_update_grid_height", None)
            if callable(update_height):
                update_height()
        self._refresh_file_menu()
        self._sync_active_players_file()
        self.page.update()

    def _sync_active_players_file(self) -> None:
        """Synchronisiert die Raum-Schlüssel aller aktiven Player in die persistente Datei .active_players.json.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Ruft _roomcards_player_room_keys auf, um aktive Raum-Identifikatoren zu sammeln.
            2. Kernverarbeitung / Logik: Schreibt die Raum-Schlüssel über write_active_players in die JSON-Datei.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt alle potenziellen I/O-Ausnahmen geräuschlos ab.

        Output:
            None: Keine Rückgabe.
        """
        try:
            from src.runtime.settings import write_active_players

            keys = self._roomcards_player_room_keys()
            write_active_players(keys)
        except Exception:
            pass

    def remove_source(self, entry_id: int):
        """Entfernt einen Video-Player über dessen ID aus dem Grid und schließt zugehörige Streams.

        Input:
            entry_id (int): Eindeutige Kennung des zu entfernenden Player-Eintrags.

        Was passiert:
            1. Prüfung / Validierung: Prüft die Existenz des Eintrags mit _find_entry.
            2. Kernverarbeitung / Logik: Delegiert das Entfernen an _remove_source_after_snapshot.
            3. Abschluss / Rückgabe: Keine Rückgabe.

        Output:
            None: Keine Rückgabe.
        """
        if self._find_entry(entry_id) is None:
            return
        self._remove_source_after_snapshot(entry_id)

    async def _remove_source_with_runtime_snapshot(self, entry_id: int):
        """Entfernt einen Player nach Sicherung des Laufzeitzustands der verbleibenden Instanzen.

        Input:
            entry_id (int): Eindeutige Kennung des zu entfernenden Player-Eintrags.

        Was passiert:
            1. Prüfung / Validierung: Prüft die Existenz des Eintrags und sichert Laufzeitzustände via _snapshot_player_runtime_states.
            2. Kernverarbeitung / Logik: Entfernt den Eintrag aus dem Layout und ermittelt verschobene Player-IDs.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Stellt nach kurzer Pause die Zustände der verschobenen Player wieder her.

        Output:
            None: Keine Rückgabe.
        """
        if self._find_entry(entry_id) is None:
            return
        try:
            await self._snapshot_player_runtime_states()
        except Exception:
            pass
        shifted_entry_ids = self._remove_source_after_snapshot(
            entry_id, capture_controls=False
        )
        if shifted_entry_ids:
            try:
                await asyncio.sleep(0.3)
                for sid in shifted_entry_ids:
                    await self._restore_player_runtime_state(sid)
            except Exception:
                return

    def _remove_source_after_snapshot(
        self, entry_id: int, capture_controls: bool = True
    ) -> list[int]:
        """Führt das Entfernen eines Players, Beenden zugehöriger Downloads und Neuanordnen der Karten aus.

        Input:
            entry_id (int): Eindeutige Kennung des zu entfernenden Player-Eintrags.
            capture_controls (bool): Ob vor dem Entfernen die Steuerelementzustände erfasst werden sollen. Standard ist True.

        Was passiert:
            1. Prüfung / Validierung: Prüft Eintragsexistenz, erfasst Steuerungszustände und schließt Lücken im Mediastream.
            2. Kernverarbeitung / Logik: Stoppt zugehörige Downloads, bricht Growing-Monitore ab und entfernt Karte aus dem Grid-Layout.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Aktualisiert Menüs und Download-Ansichten und stößt asynchrone Restores für verschobene Karten an.

        Output:
            list[int]: Liste der IDs aller nachfolgenden Player, die im Layout aufgerückt sind.
        """
        if self._find_entry(entry_id) is None:
            return []
        if capture_controls:
            self._capture_player_control_states()
        entry = self._find_entry(entry_id)
        if entry is None:
            return []
        log_event = getattr(self, "_log_player_event", None)
        if callable(log_event):
            log_event(
                "remove_source_started",
                entry,
                trigger="remove_source_after_snapshot",
            )
        self._close_entry_media_gap(entry, "entry_removed")
        cache_status_handled = False
        if entry.get("is_live_cache"):
            try:
                if not self._handle_live_cache_close_action(entry):
                    self.page.update()
                    return []
            except RuntimeError as exc:
                self.status.value = str(exc)
                self.page.update()
                return []
            cache_status_handled = True
        if not entry.get("is_live_cache"):
            related_download = None
            if active_id := entry.get("active_download_id"):
                with (self.__dict__.get("_download_state_lock") or self.__dict__.setdefault("_download_state_lock", threading.RLock())):
                    active_snapshot = list(getattr(self, "active_downloads", []))
                for job in active_snapshot:
                    if job.get("id") == active_id:
                        related_download = job
                        break
            if related_download is None:
                for candidate in (entry.get("original_src"), entry.get("src")):
                    if isinstance(candidate, str) and candidate:
                        related_download = self._find_active_download(
                            candidate, include_live_cache=False
                        )
                    if related_download is not None:
                        break
            if related_download is not None:
                self.stop_download(int(related_download["id"]))
                if entry.get("auto_record"):
                    entry["auto_record"] = False
                entry["active_download_id"] = None
                self._finalize_or_prompt_recording(entry, related_download)
            elif entry.get("pending_recording_job"):
                pending_job = entry.pop("pending_recording_job", None)
                if pending_job:
                    self._finalize_or_prompt_recording(entry, pending_job)
        cancel_mon = getattr(self, "_cancel_growing_monitor", None)
        if callable(cancel_mon):
            cancel_mon(entry)
        cancel_reconnect = getattr(self, "_cancel_player_reconnect_tasks", None)
        if callable(cancel_reconnect):
            cancel_reconnect(entry_id)

        removed_index = next(
            (index for index, item in enumerate(self.entries) if item["id"] == entry_id),
            None,
        )
        shifted_ids: list[int] = []
        if removed_index is not None:
            shifted_ids = [item["id"] for item in self.entries[removed_index + 1:]]

        self._remove_entry_from_layout(entry_id)

        if not cache_status_handled:
            self.status.value = f"{len(self.entries)} Player geladen."
        self._refresh_file_menu()
        self.refresh_downloads(update_page=False)
        self.page.update()
        for sid in shifted_ids:
            self._queue_runtime_restore(sid)
        return shifted_ids

    def _queue_runtime_restore(self, entry_id: int) -> None:
        """Reiht die asynchrone Wiederherstellung des Player-Zustands nach einem Layout-Shift ein.

        Input:
            entry_id (int): Eindeutige Kennung des wiederherzustellenden Player-Eintrags.

        Was passiert:
            1. Prüfung / Validierung: Prüft die Existenz des Eintrags und die Verfügbarkeit von page.run_task.
            2. Kernverarbeitung / Logik: Startet _restore_player_runtime_state als asynchronen Hintergrund-Task.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt Ausnahmen beim Einreihen geräuschlos ab.

        Output:
            None: Keine Rückgabe.
        """
        if self._find_entry(entry_id) is None:
            return
        log_event = getattr(self, "_log_player_event", None)
        if callable(log_event):
            log_event(
                "remove_source_requested",
                self._find_entry(entry_id),
                trigger="remove_source",
            )
        run_task = getattr(self.page, "run_task", None)
        if not callable(run_task):
            return
        try:
            task = run_task(self._restore_player_runtime_state, entry_id)
            entry = self._find_entry(entry_id)
            if entry is not None:
                session = self._get_player_session(entry)
                own_task = getattr(session, "own_task", None)
                if callable(own_task):
                    own_task(task)
        except Exception:
            return


    def stop_all(self, _=None):
        """Beendet alle aktiven Player und leert das Grid, ohne die App herunterzufahren.

        Input:
            _ (Any, optional): Unbenutzter Event-Parameter für Button-Callbacks.

        Was passiert:
            1. Prüfung / Validierung: Zeigt vorübergehend Statusmeldung an.
            2. Kernverarbeitung / Logik: Bricht laufende Growing-Monitore ab und leert Player-Listen sowie Grid-Controls.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Aktualisiert Active-Players-Datei, Grid-Höhe, Menüs und Statusanzeige.

        Output:
            None: Keine Rückgabe.
        """
        log_event = getattr(self, "_log_player_event", None)
        if callable(log_event):
            log_event(
                "stop_all_started",
                entry_count=len(getattr(self, "entries", []) or []),
            )
        # Status-Meldung sofort anzeigen
        if hasattr(self, "status"):
            try:
                self.status.value = "Streams werden beendet …"
                self.page.update()
            except Exception:
                pass

        # Aktive Downloads abbrechen
        with (self.__dict__.get("_download_state_lock") or self.__dict__.setdefault("_download_state_lock", threading.RLock())):
            jobs_to_cancel = list(getattr(self, "active_downloads", []))
        for job in jobs_to_cancel:
            try:
                cancel_fn = getattr(self, "_cancel_download", None)
                if callable(cancel_fn):
                    cancel_fn(job)
            except Exception:
                pass

        cancel_mon = getattr(self, "_cancel_growing_monitor", None)
        for _entry in list(self.entries):
            if callable(cancel_mon):
                try:
                    cancel_mon(_entry)
                except Exception:
                    pass
            _vid = _entry.get("video")
            if _vid is not None:
                try:
                    _vid.autoplay = False
                    _vid.playlist = []
                except Exception:
                    pass
        self.entries.clear()
        self.sources.clear()
        self._sync_grid_membership()
        self._sync_active_players_file()
        reflow = getattr(self, "_reflow_grid_layout", None)
        if callable(reflow):
            reflow(update_controls=True)
        else:
            update_height = getattr(self, "_update_grid_height", None)
            if callable(update_height):
                update_height()
        self.status.value = "Alle Player gestoppt."
        self._refresh_file_menu()
        self.page.update()
        if callable(log_event):
            log_event("stop_all_completed", entry_count=0)


    def mute_all(self, _=None):
        """Schaltet den Ton aller aktuell im Grid geladenen Video-Player stumm.

        Input:
            _ (Any, optional): Unbenutzter Event-Parameter für Button-Callbacks.

        Was passiert:
            1. Prüfung / Validierung: Iteriert über alle vorhandenen Player-Einträge.
            2. Kernverarbeitung / Logik: Setzt muted=True und volume=0 auf den zugehörigen Video-Controls.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Aktualisiert die Statusanzeige mit der Anzahl stummgeschalteter Videos und triggert page.update().

        Output:
            None: Keine Rückgabe.
        """
        muted_count = 0
        for entry in self.entries:
            try:
                entry["video"].muted = True
                entry["video"].volume = 0
                muted_count += 1
            except Exception:
                pass
        if muted_count > 0:
            self.status.value = f"{muted_count} Video(s) stumm geschaltet."
        else:
            self.status.value = "Keine Videos zum Stummschalten."
        self.page.update()


    # Live-Cache-Methoden entfernt (2026-10-01).
    # Archiv: alt/unused_src_20261001/player/live_cache_methods.py

    def open_source_in_separate_window(self, src: str):
        """Öffnet die angegebene Videoquelle in einem eigenständigen, separaten Player-Fenster.

        Input:
            src (str): URL oder Pfad der im Einzelfenster abzuspielenden Videoquelle.

        Was passiert:
            1. Prüfung / Validierung: Baut den CLI-Aufruf über build_main_entry_command mit den Flags --cols 1 und --player-only zusammen.
            2. Kernverarbeitung / Logik: Startet den neuen Prozess plattformspezifisch entkoppelt via subprocess.Popen.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Aktualisiert den Status bei Erfolg oder zeigt eine Fehlermeldung bei Startproblemen an.

        Output:
            None: Keine Rückgabe.
        """

        import sys

        from src.runtime.core import build_main_entry_command

        command = build_main_entry_command("--cols", "1", "--player-only", "--no-record", src)
        # Wenn python.exe verwendet wird, zu pythonw.exe wechseln, um PowerShell-/Konsolen-Fenster zu verhindern
        if command and command[0].lower().endswith("python.exe"):
            pythonw = command[0][:-4] + "w.exe"
            if Path(pythonw).exists():
                command[0] = pythonw

        kwargs: dict[str, Any] = {}
        if sys.platform.startswith("win"):
            kwargs["creationflags"] = (
                getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
            )
            kwargs["stdout"] = subprocess.DEVNULL
            kwargs["stderr"] = subprocess.DEVNULL
        try:
            subprocess.Popen(command, **kwargs)
            self.status.value = "Quelle in separatem Player-Fenster geöffnet."
        except Exception as exc:
            self.status.value = f"Fenster konnte nicht geöffnet werden: {exc}"
        self.page.update()

    def _handle_live_cache_close_action(self, entry: dict[str, Any]) -> bool:
        """Standard-Verhalten fuer Live-Cache: Wenn Kachel geschlossen wird, temporaere Segmente loeschen."""
        key = entry.get("recording_key") or str(entry.get("id"))
        try:
            from src.runtime.dvr_handoff import cleanup_dvr_heartbeat
            cleanup_dvr_heartbeat(key)
        except Exception:
            pass
        return True
