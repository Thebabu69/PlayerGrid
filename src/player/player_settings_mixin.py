from __future__ import annotations

import threading
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from src.runtime.core import append_runtime_log
from src.runtime.download_strategy import get_download_strategy
from src.runtime.settings import (MAX_COLS, MIN_COLS, load_app_settings,
                                       load_completed_download_history,
                                       load_pending_download_queue,
                                       save_app_settings,
                                       save_completed_download_history,
                                       save_pending_download_queue)

if TYPE_CHECKING:
    import flet as ft


class PlayerSettingsMixin:
    """Mixin zur Verwaltung und Persistierung von Player-, Grid- und Download-Einstellungen.

    Verantwortlichkeiten:
        - Speichern und Laden von Konfigurationswerten (Spalten, Fenstergröße, Tabs).
        - Persistieren und Wiederherstellen der Download-Warteschlange und Download-Historie.
        - Bereitstellung von Logging- und Trace-Funktionen für den Player-Lebenszyklus.
    """

    if TYPE_CHECKING:
        page: ft.Page
        player_only_mode: bool
        app_settings: dict[str, Any]
        entries: list[dict[str, Any]]
        active_downloads: list[dict[str, Any]]
        completed_downloads: list[dict[str, Any]]
        cols: int
        cols_dropdown: Any
        status: Any
        download_tab: str
        download_panel_collapsed: bool
        @property
        def _download_queue(self) -> list[dict[str, Any]]: ...
        def _apply_grid_layout_settings(self) -> None: ...
        def _refresh_grid_layout(self, update_controls: bool = False) -> None: ...
        def _update_grid_height(self) -> None: ...
        def _calculate_grid_geometry(self) -> dict[str, Any]: ...
        def _reflow_grid_layout(self, update_controls: bool = False) -> dict[str, Any]: ...

    def _trace_player_flow(self, event: str, **fields: Any) -> None:
        """Schreibt ein strukturiertes Flow-Event in das Runtime-Log für die Player-Ablaufdiagnose.

        Input:
            event (str): Bezeichnung des Ereignisses.
            **fields (Any): Zusätzliche Schlüssel-Wert-Paare für strukturierte Logdaten.

        Was passiert:
            1. Prüfung / Validierung: Ermittelt thread-sicher die Anzahl aktiver und beendeter Downloads.
            2. Kernverarbeitung / Logik: Erfasst die Anzahl aktueller Grid-Einträge und übergibt alle Attribute an append_runtime_log.
            3. Abschluss / Rückgabe: Schreibt den formatierten Log-Eintrag in die Diagnosedatei.

        Output:
            None.
        """
        with (self.__dict__.get("_download_state_lock") or self.__dict__.setdefault("_download_state_lock", threading.RLock())):
            active_running = sum(
                1
                for job in list(getattr(self, "active_downloads", []))
                if job.get("returncode") is None
            )
            completed_count = len(getattr(self, "completed_downloads", []))
        append_runtime_log(
            "player_flow",
            event,
            entries=len(getattr(self, "entries", [])),
            active_downloads=active_running,
            completed_downloads=completed_count,
            **fields,
        )

    def _resolve_initial_cols(self, initial_cols: int) -> int:
        """Bestimmt die initiale Spaltenanzahl unter Berücksichtigung persistierter Benutzereinstellungen.

        Input:
            initial_cols (int): Vorgeschlagene oder über CLI übergebene Spaltenanzahl.

        Was passiert:
            1. Prüfung / Validierung: Begrenzt initial_cols auf den zulässigen Wertebereich [MIN_COLS, MAX_COLS].
            2. Kernverarbeitung / Logik: Prüft, ob der Player-Only-Modus aktiv ist oder ein expliziter Wert übergeben wurde.
               Liest andernfalls den gespeicherten Wert aus den persistenten App-Settings aus.
            3. Abschluss / Rückgabe: Liefert die validierte Spaltenanzahl als Integer zurück.

        Output:
            int: Gültige Spaltenanzahl im Bereich zwischen MIN_COLS und MAX_COLS.
        """
        requested = max(MIN_COLS, min(MAX_COLS, initial_cols))
        if self.player_only_mode or initial_cols != 3:
            return requested
        saved_cols = self.app_settings.get("cols")
        if saved_cols is None:
            return requested
        try:
            return max(MIN_COLS, min(MAX_COLS, int(saved_cols)))
        except (TypeError, ValueError):
            return requested

    def _current_window_size(self) -> tuple[int | None, int | None]:
        """Ermittelt die aktuellen Fensterdimensionen (Breite, Höhe) als Integer-Tupel.

        Input:
            Keine (liest Eigenschaften von self.page.window bzw. self.page).

        Was passiert:
            1. Prüfung / Validierung: Liest Breite und Höhe bevorzugt aus page.window, mit Fallback auf page-Attribute.
            2. Kernverarbeitung / Logik: Konvertiert die ausgelesenen Dimensionen sicher in int-Werte.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt Konvertierungsfehler (TypeError, ValueError) ab und setzt None ein.

        Output:
            tuple[int | None, int | None]: Ein Tupel aus (Breite, Höhe) in Pixeln oder None bei unbekannter Größe.
        """
        # Lese aus page.window (Flet-Window-Objekt)
        width = getattr(self.page.window, "width", None) or getattr(
            self.page, "width", None
        )
        height = getattr(self.page.window, "height", None) or getattr(
            self.page, "height", None
        )
        try:
            width_value = int(width) if width is not None else None
        except (TypeError, ValueError):
            width_value = None
        try:
            height_value = int(height) if height is not None else None
        except (TypeError, ValueError):
            height_value = None
        return width_value, height_value

    def _save_app_settings(self, **updates):
        """Aktualisiert und persistiert Konfigurationswerte in den App-Settings.

        Input:
            **updates: Beliebige Schlüssel-Wert-Paare von zu speichernden Einstellungen.

        Was passiert:
            1. Prüfung / Validierung: Bricht im player_only_mode ab, da keine Einstellungen gespeichert werden sollen.
            2. Kernverarbeitung / Logik: Lädt frische App-Settings von der Festplatte, aktualisiert sie mit den übergebenen Werten
               und speichert sie persistent über save_app_settings.
            3. Abschluss / Rückgabe: Aktualisiert das Instanzattribut self.app_settings mit den neuen Werten.

        Output:
            None.
        """
        if self.player_only_mode:
            return
        # Reload first so changes made by the download-directory picker are not
        # overwritten by an older in-memory settings snapshot.
        merged = load_app_settings()
        merged.update(updates)
        self.app_settings = save_app_settings(merged)

    def _persist_runtime_settings(self):
        """Speichert den aktuellen Laufzeitzustand (Fenstergröße, Spalten, Tabs) in den Einstellungen.

        Input:
            Keine (greift auf Instanzvariablen und Fensterstatus zu).

        Was passiert:
            1. Prüfung / Validierung: Bricht im player_only_mode ab.
            2. Kernverarbeitung / Logik: Fragt aktuelle Fenstergröße, Spaltenanzahl, Download-Tab-Status
               und Roomcard-Refresh-Intervalle ab und packt sie in ein Einstellungs-Dictionary.
            3. Abschluss / Rückgabe: Delegiert die Speicherung an _save_app_settings.

        Output:
            None.
        """
        if self.player_only_mode:
            return
        load_app_settings()
        window_width, window_height = self._current_window_size()
        kwargs = {
            "window_width": window_width,
            "window_height": window_height,
            "cols": self.cols,
            "download_tab": self.download_tab,
            "live_stream_mode": getattr(self, "live_stream_mode", "direct"),
            "download_panel_collapsed": self.download_panel_collapsed,
        }
        rc_browser = getattr(self, "roomcards_browser", None)
        if rc_browser is not None and hasattr(rc_browser, "roomcard_refresh_interval_seconds"):
            kwargs["roomcard_refresh_interval_seconds"] = rc_browser.roomcard_refresh_interval_seconds
        self._save_app_settings(**kwargs)

    def _serialize_completed_downloads(self) -> list[dict[str, Any]]:
        """Serialisiert die Liste abgeschlossener Downloads in ein speicherbares Dictionary-Format.

        Input:
            Keine (liest self.completed_downloads).

        Was passiert:
            1. Prüfung / Validierung: Erstellt thread-sicher unter dem Download-Lock eine Snapshot-Kopie der fertigen Downloads.
            2. Kernverarbeitung / Logik: Iteriert über alle Jobs und formatiert Pfade (Path -> str) sowie Zeitstempel (datetime -> ISO-String).
            3. Abschluss / Rückgabe: Liefert eine Liste JSON-serialisierbarer Dictionaries zurück.

        Output:
            list[dict[str, Any]]: Serialisierte Liste abgeschlossener Download-Datensätze.
        """
        serialized: list[dict[str, Any]] = []
        with (self.__dict__.get("_download_state_lock") or self.__dict__.setdefault("_download_state_lock", threading.RLock())):
            completed_snapshot = list(getattr(self, "completed_downloads", []))
        for job in completed_snapshot:
            started_at = job.get("started_at")
            ended_at = job.get("ended_at")
            output_file = job.get("output_file")
            log_file = job.get("log_file")
            serialized.append(
                {
                    "id": job.get("id"),
                    "room": job.get("room"),
                    "room_name": job.get("room_name"),
                    "source_type": job.get("source_type"),
                    "state": job.get("state"),
                    "returncode": job.get("returncode"),
                    "kept": bool(job.get("kept", True)),
                    "duration_seconds": job.get("duration_seconds"),
                    "size_bytes": job.get("size_bytes", 0),
                    "output_file": (
                        str(output_file)
                        if isinstance(output_file, Path)
                        else output_file
                    ),
                    "log_file": (
                        str(log_file) if isinstance(log_file, Path) else log_file
                    ),
                    "started_at": (
                        started_at.isoformat()
                        if isinstance(started_at, datetime)
                        else started_at
                    ),
                    "ended_at": (
                        ended_at.isoformat()
                        if isinstance(ended_at, datetime)
                        else ended_at
                    ),
                }
            )
        return serialized

    def _persist_completed_downloads(self):
        """Speichert die Historie abgeschlossener Downloads in die persistente Datei.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Ruft _serialize_completed_downloads zur Aufbereitung der Datensätze auf.
            2. Kernverarbeitung / Logik: Schreibt die serialisierten Daten via save_completed_download_history auf die Festplatte.
            3. Abschluss / Rückgabe: Beendet die Persistierung.

        Output:
            None.
        """
        save_completed_download_history(self._serialize_completed_downloads())

    def _restore_completed_downloads(self) -> list[dict]:
        """Lädt und rekonstruiert die Historie abgeschlossener Downloads aus dem persistenten Speicher.

        Input:
            Keine (liest persistente History-Datei).

        Was passiert:
            1. Prüfung / Validierung: Lädt rohe Datensätze über load_completed_download_history und validiert Datumsformate.
            2. Kernverarbeitung / Logik: Rekonstruiert Datetime-, Path- und numerische Typen pro Download-Eintrag.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Überspringt fehlerhafte Einträge und liefert die bereinigte Liste zurück.

        Output:
            list[dict]: Liste rekonstruierter Download-Dictionaries für die In-Memory-Verwaltung.
        """
        restored: list[dict] = []
        for entry in load_completed_download_history():
            try:
                started_at = datetime.fromisoformat(str(entry["started_at"]))
                ended_at = (
                    datetime.fromisoformat(str(entry["ended_at"]))
                    if entry.get("ended_at")
                    else started_at
                )
            except (TypeError, ValueError, KeyError):
                continue
            output_file_raw = entry.get("output_file")
            log_file_raw = entry.get("log_file")
            dur_raw = entry.get("duration_seconds")
            duration_seconds = float(dur_raw) if dur_raw is not None else None
            restored.append(
                {
                    "id": int(entry["id"]),
                    "room": entry["room"],
                    "room_name": entry["room_name"],
                    "source_type": entry.get("source_type") or "-",
                    "started_at": started_at,
                    "ended_at": ended_at,
                    "returncode": int(entry.get("returncode", 0)),
                    "state": entry.get("state") or "finished",
                    "output_file": Path(output_file_raw) if output_file_raw else None,
                    "log_file": Path(log_file_raw) if log_file_raw else None,
                    "duration_seconds": duration_seconds,
                    "size_bytes": int(entry.get("size_bytes", 0) or 0),
                    "speed_bytes_per_sec": 0.0,
                    "sampled_at": ended_at,
                    "stop_requested": False,
                }
            )
        return restored


    def _next_download_id_from_history(self) -> int:
        """Ermittelt die nächste freie Download-ID basierend auf der Historie.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Liest thread-sicher alle vorhandenen Job-IDs aus self.completed_downloads.
            2. Kernverarbeitung / Logik: Ermittelt den Maximalwert der bisher vergebenen IDs.
            3. Abschluss / Rückgabe: Gibt den nächsthöheren ganzzahligen Bezeichner (max + 1) zurück.

        Output:
            int: Nächste freie fortlaufende Download-ID.
        """
        with (self.__dict__.get("_download_state_lock") or self.__dict__.setdefault("_download_state_lock", threading.RLock())):
            identifiers = [int(job.get("id", 0) or 0) for job in list(getattr(self, "completed_downloads", []))]
        return max(identifiers, default=0) + 1

    def _serialize_download_queue(self) -> list[dict[str, Any]]:
        """Serialisiert die Warteschlange anstehender Downloads in ein JSON-kompatibles Format.

        Input:
            Keine (greift auf self._download_queue zu).

        Was passiert:
            1. Prüfung / Validierung: Durchläuft alle Jobs in der aktuellen Download-Warteschlange.
            2. Kernverarbeitung / Logik: Konvertiert Path-Objekte für Verzeichnisse und Ausgabedateien in Strings.
            3. Abschluss / Rückgabe: Erstellt eine kompakte Liste mit Metadaten für die Persistierung.

        Output:
            list[dict[str, Any]]: Liste JSON-serialisierbarer Warteschlangen-Einträge.
        """
        serialized: list[dict[str, Any]] = []
        for job in self._download_queue:
            target_dir = job.get("target_dir")
            output_file = job.get("output_file")
            serialized.append(
                {
                    "source": job.get("source"),
                    "target_dir": (
                        str(target_dir) if isinstance(target_dir, Path) else target_dir
                    ),
                    "output_file": (
                        str(output_file)
                        if isinstance(output_file, Path)
                        else output_file
                    ),
                    "room_metadata": job.get("room_metadata"),
                    "original_source": job.get("original_source"),
                    "auto_play_in_player": bool(job.get("auto_play_in_player", False)),
                }
            )
        return serialized

    def _persist_download_queue(self):
        """Speichert die aktuelle Download-Warteschlange persistent auf Datenträger.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Serialisiert anstehende Jobs über _serialize_download_queue.
            2. Kernverarbeitung / Logik: Schreibt die Liste via save_pending_download_queue in die persistente Queue-Datei.
            3. Abschluss / Rückgabe: Beendet den Schreibvorgang.

        Output:
            None.
        """
        save_pending_download_queue(self._serialize_download_queue())

    def _restore_download_queue(self) -> list[dict]:
        """Lädt die zuvor gespeicherte Download-Warteschlange wieder in den Speicher.

        Input:
            Keine (liest persistente Queue-Datei).

        Was passiert:
            1. Prüfung / Validierung: Lädt persistierte Einträge via load_pending_download_queue und prüft Quell- und Zielpfade.
            2. Kernverarbeitung / Logik: Weist jedem Job die passende Download-Strategie zu und instanziiert Path-Objekte.
            3. Abschluss / Rückgabe: Gibt die Liste vorbereiteter 'waiting'-Download-Jobs zurück.

        Output:
            list[dict]: Liste wiederhergestellter Download-Aufträge im Status 'waiting'.
        """
        restored: list[dict] = []
        for entry in load_pending_download_queue():
            source = entry.get("source")
            target_dir_raw = entry.get("target_dir")
            if not source or not target_dir_raw:
                continue
            output_file_raw = entry.get("output_file")
            restored.append(
                {
                    "state": "waiting",
                    "source": source,
                    "strategy": get_download_strategy(source),
                    "target_dir": Path(target_dir_raw),
                    "output_file": (
                        Path(output_file_raw) if output_file_raw else None
                    ),
                    "room_metadata": entry.get("room_metadata"),
                    "original_source": entry.get("original_source"),
                    "auto_play_in_player": bool(
                        entry.get("auto_play_in_player", False)
                    ),
                }
            )
        return restored
