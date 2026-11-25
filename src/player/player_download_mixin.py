from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
import threading
import time
import uuid
from asyncio import CancelledError
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Mapping, cast
from urllib.parse import unquote, urlparse

import flet as ft

from src.runtime.core import append_runtime_log
from src.runtime.settings import load_app_settings

if TYPE_CHECKING:
    from src.player.player_grid import PlayerGridFlet  # noqa: F401

VIDEO_SUFFIXES = {".mkv", ".mp4", ".ts", ".avi", ".mov", ".webm", ".mpg"}
DOWNLOAD_REFRESH_SLOW_CYCLE_SECONDS = 2.0
DOWNLOAD_REFRESH_SLOW_CYCLE_LOG_INTERVAL_SECONDS = 30.0


class PlayerDownloadMixin:
    """Verwaltet Downloads, Aufnahmen und das Downloadpanel des Players.

    Input:
        Keine direkten Instanz-Parameter (Mixin-Klasse).

    Was passiert:
        1. Verwaltet aktive und abgeschlossene Downloads sowie deren Threadsicherung (_download_state_lock).
        2. Steuert Hintergrundschleifen (_download_refresh_loop) zur Statusaktualisierung von Downloads und Streams.
        3. Stellt UI-Elemente und Dialoge für Downloadkonfiguration, Fortschrittsanzeige und Protokollierung bereit.

    Output:
        None: Stellt Mixin-Methoden für PlayerGridFlet bereit.
    """

    if TYPE_CHECKING:
        page: ft.Page
        status: ft.Text
        entries: list[dict[str, Any]]
        sources: list[str]
        grid: Any
        app_settings: dict[str, Any]
        download_dir: Path
        active_downloads: list[dict[str, Any]]
        completed_downloads: list[dict[str, Any]]
        _download_state_lock_attr: threading.RLock | None
        _termination_threads: list[threading.Thread]
        download_panel: Any
        download_panel_visible: bool
        _download_refresh_started: bool
        _download_refresh_task: Any
        _download_queue_jobs: list[dict[str, Any]]

        download_target_dir_input: Any
        download_file_name_input: Any
        download_dialog_error_text: Any
        tab_kept_text: Any
        tab_deleted_button: Any
        tab_deleted_text: Any
        download_list: Any
        download_dialog_source_text: Any
        download_dialog_report_text: Any
        download_dialog_hint_text: Any
        download_dialog_start_button: Any
        download_dialog: Any
        roomcards_browser: Any

        _start_guard_key: Any
        _register_start_key: Any
        _display_label: Any
        _save_app_settings: Any
        _update_download_panel_height: Any
        _update_grid_height: Any
        add_sources: Any
        _refresh_file_menu: Any
        _show_dialog: Any
        _find_active_download: Any
        _trace_player_flow: Any
        _roomcards_player_room_keys: Any
        _close_dialog: Any
        _refresh_downloads_menu: Any
        _remember_source: Any
        _start_key_in_use: Any
        _persist_download_queue: Any
        _room_name_from_url: Any
        _prompt_duplicate_download: Any
        _release_start_key: Any
        def _unlink_path_with_retries(self, path: Path) -> None: ...
        async def _unlink_path_with_retries_async(self, path: Path, timeout_seconds: float = 1.5) -> None: ...
        def _rename_path_with_retries(self, source: Path, target: Path, timeout_seconds: float = 1.5) -> None: ...
        async def _rename_path_with_retries_async(self, source: Path, target: Path, timeout_seconds: float = 1.5) -> None: ...
        async def _stop_players_for_file_async(self, file_path: Path) -> dict[str, Any] | None: ...
        def _stop_players_for_file_sync(self, file_path: Path) -> dict[str, Any] | None: ...
        async def _stop_players_for_files_async(self, file_paths: list[Path]) -> list[dict[str, Any]]: ...
        def _stop_players_for_files_sync(self, file_paths: list[Path]) -> list[dict[str, Any]]: ...
        def _entry_matches_file(self, entry: dict[str, Any], target_file: Path | str) -> bool: ...
        def _find_recording_files(self, output_file: Path | str | None) -> list[Path]: ...
        _persist_completed_downloads: Any
        _visible_download_jobs: Any
        _entry_related_download_jobs: Any
        _entry_room_url: Any
        _find_entry: Any
        start_recording: Any
        _terminate_process_tree: Any
        _stop_running_downloads: Any
        _download_job_room_key: Any
        _display_download_dir: Any
        _open_roomcard_download_dialog: Any
        _open_roomcard_in_grid: Any
        _shutdown_started: bool
        _refresh_entry_stream_statuses: Any
        _refresh_player_detail_controls: Any
        _snapshot_player_runtime_states: Any
        _refresh_growing_file_players: Any
        _refresh_growing_file_players_async: Any
        live_recording_badge: Any
        download_summary: Any
        download_metrics: Any
        top_speed_text: Any
        top_volume_text: Any
        top_streams_text: Any
        top_download_status_chip: Any
        tab_active_text: Any
        tab_active_button: Any
        tab_kept_button: Any





    # Deaktiviert gemäß Entscheidung 08.10. (FA-DL-11, FA-DL-23): Downloads laufen unbegrenzt parallel.
    # MAX_CONCURRENT_DOWNLOADS = 3

    @property
    def _download_state_lock(self) -> threading.RLock:
        """Liefert das RLock für atomare Operationen auf Download-Listen.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob _download_state_lock_attr bereits initialisiert ist.
            2. Kernverarbeitung: Erzeugt ein neues threading.RLock, falls keines existiert.
            3. Abschluss / Rückgabe: Gibt das RLock-Objekt zurück.

        Output:
            threading.RLock: Lock-Objekt zur Synchronisierung von active_downloads und completed_downloads.
        """
        lock = getattr(self, "_download_state_lock_attr", None)
        if lock is None:
            lock = threading.RLock()
            self._download_state_lock_attr = lock
        return lock

    @property
    def _download_panel_builder(self):
        """Liefert den lazy-instanziierten UI-Builder für das Download-Panel.

        Input:
            Keine (außer self).

        Output:
            DownloadPanelBuilder: Builder zur Generierung von Tabellenzeilen und Zellen.
        """
        from src.ui.download_panel_builder import DownloadPanelBuilder

        if not hasattr(self, "_cached_download_panel_builder") or self._cached_download_panel_builder is None:
            safe_host = cast("PlayerGridFlet", self)
            self._cached_download_panel_builder = DownloadPanelBuilder(safe_host)

        return self._cached_download_panel_builder

    @_download_state_lock.setter
    def _download_state_lock(self, val: threading.RLock):
        """Setzt das RLock für atomare Operationen auf Download-Listen.

        Input:
            val (threading.RLock): Zu setzendes Lock-Objekt.

        Was passiert:
            1. Zuweisung: Speichert die übergebene Lock-Instanz im Attribut _download_state_lock_attr.

        Output:
            None.
        """
        self._download_state_lock_attr = val

    @property
    def _download_queue(self) -> list[dict]:
        """Gibt die Liste der wartenden Download-Aufträge zurück.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob _download_queue_jobs initialisiert ist.
            2. Kernverarbeitung: Initialisiert bei Bedarf eine leere Liste.
            3. Abschluss / Rückgabe: Gibt die Liste der wartenden Jobs zurück.

        Output:
            list[dict]: Liste der wartenden Download-Auftrags-Dictionaries.
        """
        queue = getattr(self, "_download_queue_jobs", None)
        if queue is None:
            queue = []
            self._download_queue_jobs = queue
        return queue

    def _start_download_refresh_loop(self):
        """Startet die asynchrone Hintergrundschleife zur Aktualisierung der Download-Anzeige.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob der Loop bereits läuft oder page / run_task nicht verfügbar ist.
            2. Kernverarbeitung: Setzt _download_refresh_started auf True und startet _download_refresh_loop als Page-Task.
            3. Abschluss / Fehlerbehandlung: Fängt Ausnahmen ab und setzt den Status bei Fehlschlag zurück.

        Output:
            None.
        """
        page = getattr(self, "page", None)
        if self._download_refresh_started or page is None:
            return
        run_task = getattr(page, "run_task", None)
        if not callable(run_task):
            return
        try:
            self._download_refresh_started = True
            self._download_refresh_task = run_task(
                self._download_refresh_loop
            )
        except Exception:
            self._download_refresh_started = False
            self._download_refresh_task = None
            return

        if not self._player_runtime_refresh_started:
            try:
                self._player_runtime_refresh_started = True
                self._player_runtime_refresh_task = run_task(
                    self._player_runtime_fallback_loop
                )
            except Exception as exc:
                self._player_runtime_refresh_started = False
                self._player_runtime_refresh_task = None
                append_runtime_log(
                    "system_resilience",
                    "player_runtime_refresh_dispatch_failed",
                    error_type=type(exc).__name__,
                    error=str(exc),
                )

    def _consume_pending_player_links(self):
        """Konsumiert externe Player-Links aus der IPC-Ablage und fügt sie dem Grid hinzu.

        Input:
            Keine.

        Was passiert:
            1. Laden: Ruft load_pending_player_links aus src.runtime.settings auf.
            2. Kernverarbeitung: Übergibt gefundene Links an self.add_sources().
            3. Abschluss: Verarbeitet alle anstehenden Quellen.

        Output:
            None.
        """
        from src.runtime.settings import load_pending_player_links

        pending_links = load_pending_player_links()
        if pending_links:
            self.add_sources(pending_links)

    def _consume_pending_download_requests(self):
        """Konsumiert externe Download-Anfragen und startet sie ohne modalen Dialog.

        Input:
            Keine.

        Was passiert:
            1. Laden: Ruft load_pending_download_requests(limit=1) aus src.runtime.settings ab.
            2. Kernverarbeitung: Startet bei vorhandenen Anfragen den ersten Eintrag via _start_download_without_dialog.

        Output:
            None.
        """
        from src.runtime.settings import load_pending_download_requests

        pending_requests = load_pending_download_requests(limit=1)
        if pending_requests:
            self._start_download_without_dialog(pending_requests[0])

    def _consume_pending_roomcards_web_request(self):
        """Konsumiert eine Roomcards-Web-Anfrage aus einem externen Browser-Prozess.

        Input:
            Keine.

        Was passiert:
            1. Laden & Prüfung: Ruft load_pending_roomcards_web_request auf und validiert Quelle und URL.
            2. Verzweigung: Öffnet bei action == 'download' den Download-Dialog (_open_roomcard_download_dialog), andernfalls die Grid-Wiedergabe (_open_roomcard_in_grid).

        Output:
            None.
        """
        from src.runtime.settings import load_pending_roomcards_web_request

        payload = load_pending_roomcards_web_request()
        if not payload:
            return
        source = str(payload.get("source") or "").strip()
        if not source:
            return
        room = payload.get("room") if isinstance(payload.get("room"), dict) else {}
        if payload.get("action") == "download":
            self._open_roomcard_download_dialog(source, room)
        else:
            self._open_roomcard_in_grid(source, room)

    async def _download_refresh_loop(self):
        """Hintergrundschleife zur periodischen Aktualisierung von Download-Fortschritten, Stream-Stati und externen Links.

        Input:
            Keine.

        Was passiert:
            1. Zyklus: Schläft 1 Sekunde pro Durchlauf solange _shutdown_started False ist.
            2. IPC & Abfragen: Konsumiert externe Links, Download-Requests und Roomcard-Anfragen.
            3. Aktualisierungen: Aktualisiert Stream-Status, Download-Warteschlange, Tabellenzeilen, Detailsteuerungen und Growing-Files.
            4. UI-Rendering: Löst page.update() nur bei echten Zustandsänderungen oder aktiven Downloads aus.
            5. Fehlerbehandlung: Fängt Einzelfehler resilient ab und bricht bei Session-Zerstörung oder Shutdown ab.

        Output:
            None.
        """
        loop_id = uuid.uuid4().hex
        log_event = getattr(self, "_log_player_event", None)

        def context():
            """Liefert Prozess-lokale Grid-/Page-Kennungen und die Loop-ID."""
            page = getattr(self, "page", None)
            return {
                "grid_id": id(self),
                "page_id": id(page) if page is not None else None,
                "loop_id": loop_id,
            }

        def entry_ids():
            """Liefert die IDs der aktuell im Grid beobachteten Einträge."""
            return [
                entry.get("id")
                for entry in (getattr(self, "entries", None) or [])
                if isinstance(entry, dict)
            ]

        if callable(log_event):
            log_event(
                "download_refresh_loop_started",
                **context(),
                entry_ids=entry_ids(),
            )
        reason = "error"
        try:
            reason = await self._download_refresh_cycles(context, entry_ids)
        except CancelledError:
            reason = "cancelled"
            raise
        finally:
            if callable(log_event):
                log_event(
                    "download_refresh_loop_stopped",
                    **context(),
                    entry_ids=entry_ids(),
                    reason=reason,
                )

    async def _download_refresh_cycles(self, context, entry_ids):
        """Führt Refresh-Zyklen mit korrelierbaren Zustands- und Zeitdaten aus."""
        last_state_signature = None
        last_slow_cycle_log_at = None
        last_entry_ids = entry_ids()
        while not self._shutdown_started:
            await asyncio.sleep(5)
            if getattr(self, "_page_session_destroyed", False):
                return "session_destroyed"
            page = getattr(self, "page", None)
            if page is None or bool(getattr(page, "is_closed", False)) or bool(getattr(page, "closed", False)):
                self._page_session_destroyed = True
                return "session_destroyed"
            cycle_started = time.monotonic()
            refresh_stage = "consume_pending_player_links"
            stage_started = cycle_started
            stage_elapsed_ms = {}

            def start_stage(name):
                """Schließt die Zeitmessung des vorherigen Schritts ab."""
                nonlocal refresh_stage, stage_started
                now = time.monotonic()
                stage_elapsed_ms[refresh_stage] = round((now - stage_started) * 1000)
                refresh_stage = name
                stage_started = now

            try:
                # FA-RC-25: Heartbeat-Schreiben im 1-s-Takt entfernt;
                # die Aktiv-Markierung erfolgt rein ereignisbasiert beim Start/Ende der Karte.
                consumed_links = False
                consumed_dl = False
                consumed_rc = False
                try:
                    consumed_links = bool(self._consume_pending_player_links())
                except Exception as exc:
                    append_runtime_log(
                        "system_resilience",
                        "consume_pending_player_links_failed",
                        error=str(exc),
                    )
                start_stage("consume_pending_download_requests")
                try:
                    consumed_dl = bool(self._consume_pending_download_requests())
                except Exception as exc:
                    append_runtime_log(
                        "system_resilience",
                        "consume_pending_download_requests_failed",
                        error=str(exc),
                    )
                start_stage("consume_pending_roomcards_web_request")
                try:
                    consumed_rc = bool(self._consume_pending_roomcards_web_request())
                except Exception as exc:
                    append_runtime_log(
                        "system_resilience",
                        "consume_pending_roomcards_web_request_failed",
                        error=str(exc),
                    )

                # Stream-Stati werden aus nativen EOF-/Reconnect-Ereignissen aktualisiert.
                # Der 5-s-Zyklus bleibt nur als IPC-, Queue- und UI-Fallback bestehen.
                start_stage("read_download_state")
                with self._download_state_lock:
                    has_active_dl = bool(self.active_downloads)
                    has_queue = bool(self._download_queue)

                if has_queue:
                    start_stage("check_download_queue")
                    try:
                        self._check_download_queue()
                    except Exception as exc:
                        append_runtime_log(
                            "system_resilience",
                            "check_download_queue_failed",
                            error=str(exc),
                        )

                # Nur aktualisieren, wenn tatsächlich aktive Downloads vorliegen oder einmalig bei Statuswechsel
                if has_active_dl:
                    start_stage("refresh_downloads")
                    try:
                        self.refresh_downloads(
                            update_page=False,
                            refresh_player_controls=False,
                        )
                    except Exception as exc:
                        append_runtime_log(
                            "system_resilience",
                            "refresh_downloads_failed",
                            error=str(exc),
                        )
                start_stage("refresh_player_detail_controls")
                try:
                    self._refresh_player_detail_controls()
                except Exception as exc:
                    append_runtime_log(
                        "system_resilience",
                        "refresh_player_detail_controls_failed",
                        error=str(exc),
                    )

                # UI-Aktualisierung: page.update() nur bei strukturellen Kachel- oder Link-Änderungen.
                # Laufende Downloads aktualisieren nur ihre eigenen Controls via refresh_downloads(update_page=False).
                start_stage("build_state_signature")
                current_entry_ids = entry_ids()
                if current_entry_ids != last_entry_ids:
                    log_event = getattr(self, "_log_player_event", None)
                    if callable(log_event):
                        log_event(
                            "download_refresh_entries_changed",
                            **context(),
                            entry_ids_before=last_entry_ids,
                            entry_ids_after=current_entry_ids,
                        )
                    last_entry_ids = current_entry_ids
                entries_sig = tuple(
                    (
                        e.get("id"),
                        e.get("player_state", {}).get("playing"),
                        e.get("stream_status", {}).get("state"),
                        e.get("stream_status", {}).get("reason"),
                    )
                    for e in self.entries
                ) if self.entries else ()
                current_sig = entries_sig

                if consumed_links or consumed_dl or consumed_rc or current_sig != last_state_signature:
                    last_state_signature = current_sig
                    page = getattr(self, "page", None)
                    if page is not None and hasattr(page, "update"):
                        start_stage("page_update")
                        page.update()
            except Exception as e:
                entries = getattr(self, "entries", []) or []
                entry_ids = [
                    entry.get("id")
                    for entry in entries
                    if isinstance(entry, dict)
                ]
                error_fields = {
                    **context(),
                    "error_type": type(e).__name__,
                    "error": str(e),
                    "stage": refresh_stage,
                    "entry_count": len(entries),
                    "entry_ids": entry_ids,
                }
                log_event = getattr(self, "_log_player_event", None)
                if "destroyed session" in str(e).lower():
                    self._page_session_destroyed = True
                    if callable(log_event):
                        log_event(
                            "download_refresh_session_destroyed",
                            **error_fields,
                        )
                    return "session_destroyed"
                if self._shutdown_started:
                    break
                append_runtime_log(
                    "player_flow",
                    "download-refresh-error",
                    **error_fields,
                )
                if callable(log_event):
                    log_event("download_refresh_failed", **error_fields)
            finally:
                cycle_completed = time.monotonic()
                elapsed_ms = round((cycle_completed - cycle_started) * 1000)
                stage_elapsed_ms[refresh_stage] = round(
                    (cycle_completed - stage_started) * 1000
                )
                if (
                    elapsed_ms >= DOWNLOAD_REFRESH_SLOW_CYCLE_SECONDS * 1000
                    and (
                        last_slow_cycle_log_at is None
                        or cycle_completed - last_slow_cycle_log_at
                        >= DOWNLOAD_REFRESH_SLOW_CYCLE_LOG_INTERVAL_SECONDS
                    )
                ):
                    last_slow_cycle_log_at = cycle_completed
                    entries = getattr(self, "entries", []) or []
                    log_event = getattr(self, "_log_player_event", None)
                    if callable(log_event):
                        log_event(
                            "download_refresh_slow_cycle",
                            **context(),
                            stage=refresh_stage,
                            elapsed_ms=elapsed_ms,
                            stage_elapsed_ms=stage_elapsed_ms,
                            entry_count=len(entries),
                            entry_ids=[
                                entry.get("id")
                                for entry in entries
                                if isinstance(entry, dict)
                            ],
                        )
        return "shutdown"

    async def _player_runtime_fallback_loop(self) -> None:
        """Führt begrenzte Runtime- und Growing-Prüfungen getrennt vom IPC-Refresh aus."""
        reason = "shutdown"
        try:
            while (
                not self._shutdown_started
                and not getattr(self, "_page_session_destroyed", False)
            ):
                await asyncio.sleep(5)
                page = getattr(self, "page", None)
                if (
                    page is None
                    or bool(getattr(page, "is_closed", False))
                    or bool(getattr(page, "closed", False))
                ):
                    reason = "session_destroyed"
                    self._page_session_destroyed = True
                    return

                entries = getattr(self, "entries", []) or []
                download_lock = getattr(self, "_download_state_lock", None)
                if download_lock is None:
                    has_active_downloads = bool(
                        getattr(self, "active_downloads", [])
                    )
                else:
                    with download_lock:
                        has_active_downloads = bool(
                            getattr(self, "active_downloads", [])
                        )
                has_runtime_candidates = any(
                    isinstance(entry, dict) and not entry.get("stream_ended")
                    for entry in entries
                )
                if has_runtime_candidates:
                    try:
                        await asyncio.wait_for(
                            self._snapshot_player_runtime_states(),
                            timeout=0.25,
                        )
                    except (asyncio.TimeoutError, TimeoutError):
                        append_runtime_log(
                            "system_resilience",
                            "player_runtime_snapshot_timeout",
                            timeout_seconds=0.25,
                        )
                    except RuntimeError as exc:
                        if "destroyed session" in str(exc).lower():
                            reason = "session_destroyed"
                            self._page_session_destroyed = True
                            return
                        append_runtime_log(
                            "system_resilience",
                            "player_runtime_snapshot_failed",
                            error=str(exc),
                        )
                    except Exception as exc:
                        append_runtime_log(
                            "system_resilience",
                            "player_runtime_snapshot_failed",
                            error=str(exc),
                        )

                    try:
                        await asyncio.wait_for(
                            self._refresh_entry_stream_statuses(),
                            timeout=0.25,
                        )
                    except (asyncio.TimeoutError, TimeoutError):
                        append_runtime_log(
                            "system_resilience",
                            "stream_status_refresh_timeout",
                            timeout_seconds=0.25,
                        )
                    except RuntimeError as exc:
                        if "destroyed session" in str(exc).lower():
                            reason = "session_destroyed"
                            self._page_session_destroyed = True
                            return
                        append_runtime_log(
                            "system_resilience",
                            "stream_status_refresh_failed",
                            error=str(exc),
                        )
                    except Exception as exc:
                        append_runtime_log(
                            "system_resilience",
                            "stream_status_refresh_failed",
                            error=str(exc),
                        )

                has_growing_candidates = has_active_downloads or any(
                    isinstance(entry, dict)
                    and (
                        bool(entry.get("is_live_cache"))
                        or bool(entry.get("pending_recording_job"))
                        or bool(entry.get("stream_offline"))
                    )
                    for entry in entries
                )
                if has_growing_candidates:
                    try:
                        await asyncio.wait_for(
                            self._refresh_growing_file_players_async(),
                            timeout=0.25,
                        )
                    except (asyncio.TimeoutError, TimeoutError):
                        append_runtime_log(
                            "system_resilience",
                            "growing_refresh_timeout",
                            timeout_seconds=0.25,
                        )
                    except RuntimeError as exc:
                        if "destroyed session" in str(exc).lower():
                            reason = "session_destroyed"
                            self._page_session_destroyed = True
                            return
                        append_runtime_log(
                            "system_resilience",
                            "refresh_growing_file_players_async_failed",
                            error=str(exc),
                        )
                    except Exception as exc:
                        append_runtime_log(
                            "system_resilience",
                            "refresh_growing_file_players_async_failed",
                            error=str(exc),
                        )
        except asyncio.CancelledError:
            reason = "cancelled"
            raise
        finally:
            append_runtime_log(
                "system_resilience",
                "player_runtime_fallback_stopped",
                reason=reason,
            )

    def _on_download_process_terminated(self, download_id: int, returncode: int) -> None:
        """Verarbeitet ein Prozessende direkt, statt auf den naechsten Poll-Zyklus zu warten."""
        if getattr(self, "_shutdown_started", False):
            return
        page = getattr(self, "page", None)
        run_task = getattr(page, "run_task", None)
        if callable(run_task):
            try:
                run_task(
                    self._async_on_download_process_terminated,
                    int(download_id),
                    int(returncode),
                )
                return
            except Exception as exc:
                append_runtime_log(
                    "system_resilience",
                    "process_terminated_dispatch_failed",
                    download_id=int(download_id),
                    error_type=type(exc).__name__,
                    error=str(exc),
                )
        # A process watcher runs on a daemon thread.  Applying UI state here
        # would call page/control updates from that thread and can deadlock
        # exactly when a stream reaches EOF.  Production pages are expected
        # to provide run_task; keep this fallback state-free for lightweight
        # non-Flet hosts and log the rejected dispatch otherwise.
        if page is not None:
            append_runtime_log(
                "system_resilience",
                "process_terminated_ui_dispatch_unavailable",
                download_id=int(download_id),
            )
            return
        self._apply_download_process_termination(download_id, returncode)

    async def _async_on_download_process_terminated(
        self,
        download_id: int,
        returncode: int,
    ) -> None:
        """UI-nahe Async-Dispatch-Variante fuer Prozessende-Events."""
        self._apply_download_process_termination(download_id, returncode)

    def _apply_download_process_termination(
        self,
        download_id: int,
        returncode: int,
    ) -> None:
        """Wendet Prozessende-State im Worker-/UI-Kontext threadsicher an."""
        now = datetime.now()
        with self._download_state_lock:
            job = next(
                (
                    candidate
                    for candidate in self.active_downloads
                    if int(candidate.get("id", -1)) == int(download_id)
                ),
                None,
            )
            if job is None:
                return
            if job.get("returncode") is not None:
                return
            job["returncode"] = int(returncode)
            job["ended_at"] = now
            if job.get("stop_requested"):
                job["state"] = "stopped"
            elif int(returncode) == 0:
                job["state"] = "finished"
            else:
                job["state"] = "error"

        append_runtime_log(
            "download",
            "process_terminated",
            download_id=int(download_id),
            returncode=int(returncode),
            state=str(job.get("state") or ""),
        )
        output_file = job.get("output_file")
        if isinstance(output_file, str):
            output_file = Path(output_file)
        if isinstance(output_file, Path):
            size_bytes = 0
            try:
                size_bytes = output_file.stat().st_size
            except OSError:
                pass
            entry_id = job.get("entry_id")
            if entry_id is not None:
                segment_callback = getattr(self, "_on_growing_segment_appended", None)
                if callable(segment_callback):
                    try:
                        segment_callback(int(entry_id), output_file, size_bytes)
                    except Exception as exc:
                        append_runtime_log(
                            "system_resilience",
                            "growing_process_exit_callback_failed",
                            download_id=int(download_id),
                            entry_id=int(entry_id),
                            error_type=type(exc).__name__,
                            error=str(exc),
                        )
        try:
            self.refresh_downloads(update_page=True)
        except RuntimeError as exc:
            if "destroyed session" not in str(exc).lower():
                append_runtime_log(
                    "system_resilience",
                    "process_terminated_refresh_failed",
                    download_id=int(download_id),
                    error_type=type(exc).__name__,
                    error=str(exc),
                )
        except Exception as exc:
            append_runtime_log(
                "system_resilience",
                "process_terminated_refresh_failed",
                download_id=int(download_id),
                error_type=type(exc).__name__,
                error=str(exc),
            )

    def refresh_downloads(
        self,
        _=None,
        update_page: bool = True,
        refresh_player_controls: bool = True,
    ):
        """Aktualisiert alle Download-Zustände, Tabellenzeilen und Zähler in der Benutzeroberfläche.

        Input:
            _ (Any, optional): Unbenutzter Event-Parameter für Callback-Aufrufe. Standard ist None.
            update_page (bool, optional): Ob page.update() am Ende ausgeführt werden soll. Standard ist True.
            refresh_player_controls (bool, optional): Ob Player-Detailcontrols aktualisiert werden. Standard ist True.

        Was passiert:
            1. Prüfung / Vorbereitung: Aktualisiert Download-Stati (_update_download_states) und Detailcontrols.
            2. Aggregation: Berechnet aktive, behaltene und gelöschte Auftrags- und Volumenzähler sowie Session- und Durchschnittsgeschwindigkeiten.
            3. UI-Synchronisierung: Aktualisiert Menüleisten-Texte (Top-Speed, Volumen, Streams), Download-Badges, Tab-Reiter und Tabellenzeilen.
            4. Fortschritt & Render: Berechnet den Gesamtdownloadfortschritt und rendert die Seite, falls update_page True ist.

        Output:
            None.
        """
        self._update_download_states()
        if refresh_player_controls:
            self._refresh_player_detail_controls()
        with self._download_state_lock:
            active_snapshot = list(self.active_downloads)
            completed_snapshot = list(self.completed_downloads)
        visible_active = self._visible_download_jobs(active_snapshot)
        visible_completed = self._visible_download_jobs(completed_snapshot)
        kept_jobs = [j for j in visible_completed if j.get("kept", True)]
        deleted_jobs = [j for j in visible_completed if not j.get("kept", True)]
        active_count = len(visible_active)
        kept_count = len(kept_jobs)
        deleted_count = len(deleted_jobs)
        total_count = active_count + kept_count + deleted_count
        active_bytes = sum(int(job.get("size_bytes", 0) or 0) for job in visible_active)
        kept_bytes = sum(int(job.get("size_bytes", 0) or 0) for job in kept_jobs)
        deleted_bytes = sum(int(job.get("size_bytes", 0) or 0) for job in deleted_jobs)
        total_bytes = active_bytes + kept_bytes + deleted_bytes
        total_speed = sum(
            float(job.get("speed_bytes_per_sec", 0.0) or 0.0)
            for job in active_snapshot
        )
        if hasattr(self, "live_recording_badge"):
            self.live_recording_badge.visible = active_count > 0

        avg_active_speed = (total_speed / active_count) if active_count > 0 else 0.0
        avg_active_str = f" (Ø {self._format_speed(avg_active_speed)}/Datei)" if active_count > 0 else ""

        now = time.time()
        session_start = getattr(self, "_download_session_start_time", None)
        if session_start is None and active_count > 0:
            self._download_session_start_time = now
            session_start = now

        hist_speed_str = ""
        hist_avg_speed = 0.0
        if session_start is not None and total_bytes > 0:
            elapsed = max(1.0, now - session_start)
            hist_avg_speed = total_bytes / elapsed
            if hist_avg_speed > 0:
                hist_speed_str = f"  ·  Ø-Session {self._format_speed(hist_avg_speed)}"

        free_disk_str = ""
        try:
            download_dir_path = getattr(self, "download_dir", None) or Path.home()
            usage = shutil.disk_usage(download_dir_path)
            free_disk_str = f"  ·  Frei {self._format_size(usage.free)}"
        except Exception:
            pass

        # Stream-Zähler (Gesamt, Aktiv, Inaktiv)
        total_streams = 0
        active_streams = 0
        inactive_streams = 0
        for e in (getattr(self, "entries", []) or []):
            if str(e.get("source_type") or "").strip() == "Datei":
                continue
            total_streams += 1
            p_state = e.get("player_state", {})
            s_state = e.get("stream_status", {})
            is_playing = bool(p_state.get("playing", True))
            is_stalled = s_state.get("state") in ("stalled", "paused", "interrupted", "error")
            if is_playing and not is_stalled:
                active_streams += 1
            else:
                inactive_streams += 1

        # Menüleisten-Werte oben synchronisieren
        if hasattr(self, "top_speed_text") and self.top_speed_text:
            if total_speed > 0:
                if hist_avg_speed > 0:
                    self.top_speed_text.value = f"⚡ {self._format_speed(total_speed)} (Ø {self._format_speed(hist_avg_speed)})"
                else:
                    self.top_speed_text.value = f"⚡ {self._format_speed(total_speed)}"
                self.top_speed_text.color = "#38BDF8"
            else:
                self.top_speed_text.value = "⚡ 0 B/s"
                self.top_speed_text.color = "#94A3B8"

        if hasattr(self, "top_volume_text") and self.top_volume_text:
            self.top_volume_text.value = f"📦 {self._format_size(total_bytes)} ({self._format_size(kept_bytes)} fertig)"

        if hasattr(self, "top_streams_text") and self.top_streams_text:
            self.top_streams_text.value = f"📺 {total_streams} ({active_streams} aktiv · {inactive_streams} inaktiv)"

        if hasattr(self, "top_download_status_chip") and self.top_download_status_chip:
            self.top_download_status_chip.tooltip = (
                f"Streams: {total_streams} ({active_streams} aktiv, {inactive_streams} inaktiv)\n"
                f"Downloads: ↓ {self._format_speed(total_speed)} (Ø {self._format_speed(hist_avg_speed)} Session)\n"
                f"Volumen: {self._format_size(total_bytes)} ({self._format_size(kept_bytes)} fertig){free_disk_str}\n"
                f"Klick zum Ein-/Ausblenden (D)"
            )

        if hasattr(self, "download_summary") and self.download_summary:
            self.download_summary.value = f"Aktiv {active_count} | Behalten {kept_count} | Gelöscht {deleted_count} | Gesamt {total_count}"
        if hasattr(self, "download_metrics") and self.download_metrics:
            self.download_metrics.value = (
                f"↓ {self._format_speed(total_speed)}{avg_active_str} | "
                f"Aktiv: {active_count} ({self._format_size(active_bytes)}) | "
                f"Behalten: {kept_count} ({self._format_size(kept_bytes)}) | "
                f"Gelöscht: {deleted_count} ({self._format_size(deleted_bytes)})"
            )
        network_badge = getattr(self, "network_status_badge", None)
        if network_badge is not None:
            from src.runtime.download_strategy import is_live_recordable_source

            active_recs = 0
            active_dls = 0
            for job in visible_active:
                src_val = str(job.get("original_source") or job.get("room") or "").strip()
                if is_live_recordable_source(src_val):
                    active_recs += 1
                else:
                    active_dls += 1

            active_streams = sum(
                1
                for e in self.entries
                if str(e.get("source_type") or "").strip() != "Datei"
                and bool(e.get("player_state", {}).get("playing", True))
            )
            active_files = sum(
                1
                for e in self.entries
                if str(e.get("source_type") or "").strip() == "Datei"
                and bool(e.get("player_state", {}).get("playing", True))
            )

            total_active_sum = active_recs + active_dls + active_streams + active_files

            badge_parts = []
            if total_speed > 0:
                badge_parts.append(f"⚡ {self._format_speed(total_speed)}")
            if active_recs > 0:
                badge_parts.append(f"🔴 {active_recs} Aufnahme{'n' if active_recs > 1 else ''}")
            if active_dls > 0:
                badge_parts.append(f"📥 {active_dls} Download{'s' if active_dls > 1 else ''}")
            if active_streams > 0:
                badge_parts.append(f"🟢 {active_streams} Stream{'s' if active_streams > 1 else ''}")
            if active_files > 0:
                badge_parts.append(f"▶️ {active_files} Datei{'en' if active_files > 1 else ''}")
            if total_active_sum > 0:
                badge_parts.append(f"📊 {total_active_sum} Gesamt")

            network_badge.value = "  ·  ".join(badge_parts) if badge_parts else "🌐 Standby"

        stats_text = getattr(self, "download_stats_text", None)
        if stats_text is not None:
            stats_text.value = (
                f"Aktiv {active_count} ({self._format_size(active_bytes)})"
                f" / {total_count} ({self._format_size(total_bytes)}) gesamt"
                f"  ·  ↓ {self._format_speed(total_speed)}{avg_active_str}"
                f"{hist_speed_str}"
                f"  ·  Geladen {self._format_size(kept_bytes)}"
                f"{free_disk_str}"
            )
        if getattr(self, "download_tab", None) not in {"active", "kept", "deleted"}:
            self.download_tab = "active"
        if getattr(self, "tab_active_text", None) is not None:
            self.tab_active_text.value = f"Aktiv ({active_count})"
        if getattr(self, "tab_kept_text", None) is not None:
            self.tab_kept_text.value = f"Fertig ({kept_count})"
        if getattr(self, "tab_deleted_text", None) is not None:
            self.tab_deleted_text.value = f"Gelöscht ({deleted_count})"
        if getattr(self, "tab_active_button", None) is not None:
            is_active = self.download_tab == "active"
            self.tab_active_button.bgcolor = ft.Colors.with_opacity(0.15, "#38BDF8") if is_active else ft.Colors.TRANSPARENT
            self.tab_active_button.border = (
                ft.Border.all(1, "#38BDF8") if is_active else ft.Border.all(1, ft.Colors.TRANSPARENT)
            )
        if getattr(self, "tab_active_text", None) is not None:
            self.tab_active_text.color = (
                "#38BDF8"
                if self.download_tab == "active"
                else ft.Colors.ON_SURFACE_VARIANT
            )
            self.tab_active_text.weight = ft.FontWeight.W_600 if self.download_tab == "active" else ft.FontWeight.W_500
        if getattr(self, "tab_kept_button", None) is not None:
            is_kept = self.download_tab == "kept"
            self.tab_kept_button.bgcolor = ft.Colors.with_opacity(0.15, "#38BDF8") if is_kept else ft.Colors.TRANSPARENT
            self.tab_kept_button.border = (
                ft.Border.all(1, "#38BDF8") if is_kept else ft.Border.all(1, ft.Colors.TRANSPARENT)
            )
        if getattr(self, "tab_kept_text", None) is not None:
            self.tab_kept_text.color = (
                "#38BDF8"
                if self.download_tab == "kept"
                else ft.Colors.ON_SURFACE_VARIANT
            )
            self.tab_kept_text.weight = ft.FontWeight.W_600 if self.download_tab == "kept" else ft.FontWeight.W_500
        if getattr(self, "tab_deleted_button", None) is not None:
            is_deleted = self.download_tab == "deleted"
            self.tab_deleted_button.bgcolor = ft.Colors.with_opacity(0.15, "#38BDF8") if is_deleted else ft.Colors.TRANSPARENT
            self.tab_deleted_button.border = (
                ft.Border.all(1, "#38BDF8") if is_deleted else ft.Border.all(1, ft.Colors.TRANSPARENT)
            )
        if getattr(self, "tab_deleted_text", None) is not None:
            self.tab_deleted_text.color = (
                "#38BDF8"
                if self.download_tab == "deleted"
                else ft.Colors.ON_SURFACE_VARIANT
            )
            self.tab_deleted_text.weight = ft.FontWeight.W_600 if self.download_tab == "deleted" else ft.FontWeight.W_500

        rows = self._build_download_rows(
            self._current_download_jobs(), self.download_tab
        )
        self.download_list.controls = rows
        self._reflow_grid_layout(update_controls=True)

        # Fortschrittsbalken aktualisieren (Gesamtfortschritt aller aktiven Downloads)
        progress_bar = getattr(self, "download_progress_bar", None)
        if progress_bar is not None:
            if active_count > 0:
                total_downloaded = sum(
                    int(j.get("downloaded_bytes", 0) or 0) for j in visible_active
                )
                total_size = sum(
                    int(j.get("size_bytes", 0) or 0) for j in visible_active
                )
                progress_bar.value = (
                    min(1.0, total_downloaded / total_size) if total_size > 0 else None
                )
                progress_bar.visible = True
            else:
                progress_bar.value = 0
                progress_bar.visible = False

        if update_page:
            self.page.update()
        else:
            self._update_download_widgets_targeted()

    def _update_download_widgets_targeted(self) -> None:
        """Aktualisiert gezielt nur Download- und Status-Widgets statt des gesamten Page-Trees."""
        if getattr(self, "player_only_mode", False):
            return
        controls_to_update = (
            getattr(self, "top_speed_text", None),
            getattr(self, "top_volume_text", None),
            getattr(self, "top_streams_text", None),
            getattr(self, "top_download_status_chip", None),
            getattr(self, "download_summary", None),
            getattr(self, "download_metrics", None),
            getattr(self, "network_status_badge", None),
            getattr(self, "download_stats_text", None),
            getattr(self, "download_progress_bar", None),
            getattr(self, "download_list", None),
        )
        for ctrl in controls_to_update:
            if ctrl is not None and hasattr(ctrl, "update"):
                try:
                    if getattr(ctrl, "page", None) is not None:
                        ctrl.update()
                except Exception:
                    pass

    def _on_tab_click(self, tab_name: str):
        """Wechselt den aktiven Reiter im Download-Panel ('active', 'kept', 'deleted').

        Input:
            tab_name (str): Name des ausgewählten Reiters.

        Was passiert:
            1. Zuweisung: Setzt self.download_tab auf tab_name.
            2. Persistenz: Speichert die Reiterauswahl in den App-Settings.
            3. UI-Aktualisierung: Ruft self.refresh_downloads() auf.

        Output:
            None.
        """
        self.download_tab = tab_name
        self._save_app_settings(download_tab=self.download_tab)
        self.refresh_downloads()

    def on_download_prompt_change(self, e: Any):
        """Speichert die Einstellung für Abschlussabfragen nach Download-Beendigung.

        Input:
            e (Any): Flet-Event mit dem Checkbox- oder Switch-Wert.

        Was passiert:
            1. Extraktion: Liest den booleschen Zustand des auslösenden Controls aus.
            2. Persistenz: Speichert download_prompt_on_complete in den App-Settings.

        Output:
            None.
        """
        value = bool(getattr(e.control, "value", False))
        self._save_app_settings(download_prompt_on_complete=value)

    def _show_download_complete_prompt(self, job: dict):
        """Öffnet einen Bestätigungsdialog zur Entscheidung, ob eine Datei behalten oder gelöscht werden soll.

        Input:
            job (dict): Download-Job-Dictionary mit Metadaten und Ausgabepfad.

        Was passiert:
            1. Extraktion: Liest Raumnamen und Zieldatei aus dem Job-Dictionary.
            2. Dialog-Erstellung: Baut einen ft.AlertDialog mit 'Löschen'- und 'Speichern'-Schaltflächen.
            3. Anzeige: Öffnet den modalen Dialog über self._show_dialog(dlg).

        Output:
            None.
        """
        room_name = job.get("room_name") or job.get("room", "Download")
        dlg = ft.AlertDialog(
            title=ft.Text(f"{room_name}: Herunterladen fertig"),
            content=ft.Column(
                spacing=8,
                tight=True,
                controls=[
                    ft.Text(
                        f"Datei: {job.get('output_file', 'unknown').name if job.get('output_file') else 'unknown'}"
                    ),
                    ft.Text("Behalten oder löschen?"),
                ],
            ),
            actions=cast(
                list[ft.Control],
                [
                    ft.OutlinedButton(
                        content=ft.Text("Löschen"),
                        on_click=lambda _e, did=job[
                            "id"
                        ]: self._handle_download_prompt_response(did, kept=False, dlg=dlg),
                    ),
                    ft.FilledButton(
                        "Speichern",
                        on_click=lambda _e, did=job[
                            "id"
                        ]: self._handle_download_prompt_response(did, kept=True, dlg=dlg),
                    ),
                ],
            ),
        )
        self._show_dialog(dlg)

    async def _handle_download_prompt_response_async(
        self, download_id: int, kept: bool, dlg: ft.AlertDialog | None = None
    ) -> None:
        """Verarbeitet die Benutzerentscheidung im Abschlussdialog asynchron und non-blocking.

        Input:
            download_id (int): Eindeutige Kennung des abgeschlossenen Download-Auftrags.
            kept (bool): True wenn die Datei behalten werden soll, False bei Löschwunsch.
            dlg (ft.AlertDialog | None, optional): Zu schließende Dialog-Instanz. Standard ist None.

        Was passiert:
            1. Dialog & Status: Schließt den Dialog und markiert job['kept'] unter Lock.
            2. Datei-Entfernung: Bei kept=False stoppt mpv-Instanzen asynchron und löscht Zieldateien mit Retries.
            3. Entkopplung: Setzt Referenzen in aktiven Player-Kacheln auf None.
            4. Abschluss: Persistiert die Liste, setzt den Status-Text und stößt refresh_downloads() an.

        Output:
            None.
        """
        self._close_dialog()
        with self._download_state_lock:
            job = next(
                (x for x in self.completed_downloads if x["id"] == download_id), None
            )
            if job:
                job["kept"] = kept
                output_file = job.get("output_file")
                room_name = job.get("room_name", "Download")
            else:
                output_file = None
                room_name = "Download"
        if job:
            if not kept:
                if isinstance(output_file, str):
                    output_file = Path(output_file)
                targets_to_delete: list[Path] = []
                if isinstance(output_file, Path):
                    for found in self._find_recording_files(output_file):
                        if found not in targets_to_delete:
                            targets_to_delete.append(found)
                    if output_file not in targets_to_delete:
                        targets_to_delete.append(output_file)

                if targets_to_delete:
                    # H2: mpv Safe-Stop vor Dateilöschung
                    try:
                        await self._stop_players_for_files_async(targets_to_delete)
                    except Exception:
                        pass

                    # H1: Non-blocking Unlink
                    for target_file in targets_to_delete:
                        if not target_file.exists():
                            continue
                        try:
                            await self._unlink_path_with_retries_async(target_file)
                        except (RuntimeError, OSError) as exc:
                            self.status.value = str(exc)
                            self.page.update()
                            return

                    # Setze file_path auf None für Kacheln, die gelöschte Dateien referenziert haben
                    for entry in getattr(self, "entries", []):
                        for target_p in targets_to_delete:
                            if self._entry_matches_file(entry, target_p):
                                entry["file_path"] = None

            self._persist_completed_downloads()
            status = "behalten" if kept else "gelöscht"
            self.status.value = (
                f"{room_name}: Als {status} markiert."
            )
        self.refresh_downloads()
        self.page.update()

    def _handle_download_prompt_response_sync(
        self, download_id: int, kept: bool, dlg: ft.AlertDialog | None = None
    ) -> None:
        """Verarbeitet die Benutzerentscheidung im Abschlussdialog synchron.

        Input:
            download_id (int): Eindeutige Kennung des abgeschlossenen Download-Auftrags.
            kept (bool): True wenn die Datei behalten werden soll, False bei Löschwunsch.
            dlg (ft.AlertDialog | None, optional): Zu schließende Dialog-Instanz. Standard ist None.

        Was passiert:
            1. Dialog & Status: Schließt den Dialog und aktualisiert job['kept'] threadsicher.
            2. Bereinigung: Bei kept=False stoppt verknüpfte Player synchron und löscht Zieldateien vom Dateisystem.
            3. Entkopplung & Persistenz: Entfernt Dateipfade aus Kacheln und persistiert die Downloadliste.
            4. Aktualisierung: Setzt die Statuszeile und aktualisiert das UI via refresh_downloads().

        Output:
            None.
        """
        self._close_dialog()
        with self._download_state_lock:
            job = next(
                (x for x in self.completed_downloads if x["id"] == download_id), None
            )
            if job:
                job["kept"] = kept
                output_file = job.get("output_file")
                room_name = job.get("room_name", "Download")
            else:
                output_file = None
                room_name = "Download"
        if job:
            if not kept:
                if isinstance(output_file, str):
                    output_file = Path(output_file)
                targets_to_delete: list[Path] = []
                if isinstance(output_file, Path):
                    for found in self._find_recording_files(output_file):
                        if found not in targets_to_delete:
                            targets_to_delete.append(found)
                    if output_file not in targets_to_delete:
                        targets_to_delete.append(output_file)

                if targets_to_delete:
                    # H2: mpv Safe-Stop vor Dateilöschung (sync)
                    try:
                        self._stop_players_for_files_sync(targets_to_delete)
                    except Exception:
                        pass

                    def _delete_files_in_background():
                        """Löscht die Zielpfade asynchron im Hintergrund."""
                        for target_file in targets_to_delete:
                            if not target_file.exists():
                                continue
                            try:
                                self._unlink_path_with_retries(target_file)
                            except (RuntimeError, OSError) as exc:
                                append_runtime_log(
                                    "player_flow",
                                    "delete_target_file_failed",
                                    file=str(target_file),
                                    error=str(exc),
                                )

                    t = threading.Thread(
                        target=_delete_files_in_background,
                        daemon=True,
                    )
                    t.start()
                    # Bei direktem synchronen Aufruf (z. B. Unit-Tests/CLI) bis zu 0.5s warten;
                    # danach läuft die Löschung resilient im Hintergrund weiter ohne UI-Freeze.
                    t.join(timeout=0.5)

                    for entry in getattr(self, "entries", []):
                        for target_p in targets_to_delete:
                            if self._entry_matches_file(entry, target_p):
                                entry["file_path"] = None

            self._persist_completed_downloads()
            status = "behalten" if kept else "gelöscht"
            self.status.value = (
                f"{room_name}: Als {status} markiert."
            )
        self.refresh_downloads()
        self.page.update()

    def _handle_download_prompt_response(
        self, download_id: int, kept: bool, dlg: ft.AlertDialog | None = None
    ) -> None:
        """Leitet die Abschlussdialog-Antwort bevorzugt asynchron über den Event-Loop oder synchron weiter.

        Input:
            download_id (int): Eindeutige Kennung des abgeschlossenen Download-Auftrags.
            kept (bool): True wenn die Datei behalten werden soll, False bei Löschwunsch.
            dlg (ft.AlertDialog | None, optional): Zu schließende Dialog-Instanz. Standard ist None.

        Was passiert:
            1. Dialog: Schließt den modalen Dialog.
            2. Task-Dispatch: Versucht die Verarbeitung asynchron über page.run_task oder den laufenden asyncio-Loop zu delegieren.
            3. Fallback: Ruft bei fehlendem oder inaktivem Loop _handle_download_prompt_response_sync auf.

        Output:
            None.
        """
        self._close_dialog()
        run_task = getattr(self.page, "run_task", None) if hasattr(self, "page") else None
        if callable(run_task):
            try:
                run_task(
                    self._handle_download_prompt_response_async,
                    download_id,
                    kept,
                    dlg,
                )
                return
            except Exception:
                pass

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None

        if loop is not None and loop.is_running():
            loop.create_task(
                self._handle_download_prompt_response_async(download_id, kept, dlg)
            )
            return

        self._handle_download_prompt_response_sync(download_id, kept, dlg)

    def _current_download_jobs(self) -> list[dict]:
        """Gibt die Download-Aufträge für das aktuell ausgewählte Download-Tab (Aktiv, Behalten, Gelöscht) zurück.

        Input:
            Keine.

        Was passiert:
            1. Snapshot: Erstellt unter _download_state_lock Kopien von active_downloads und completed_downloads.
            2. Filterung: Filtert abgeschlossene Jobs über _visible_download_jobs nach 'kept' oder 'deleted'.
            3. Fallback: Liefert für den Reiter 'active' alle sichtbaren aktiven Downloads.

        Output:
            list[dict]: Liste der gefilterten Download-Job-Dictionaries.
        """
        with self._download_state_lock:
            active_snapshot = list(self.active_downloads)
            completed_snapshot = list(self.completed_downloads)
        visible_completed = self._visible_download_jobs(completed_snapshot)
        if self.download_tab == "kept":
            return [j for j in visible_completed if j.get("kept", True)]
        if self.download_tab == "deleted":
            return [j for j in visible_completed if not j.get("kept", True)]
        return self._visible_download_jobs(active_snapshot)

    def _live_panel_entries(self) -> list[dict[str, Any]]:
        """Filtert alle aktiven Player-Einträge nach nicht-lokalen Livestreams.

        Input:
            Keine.

        Was passiert:
            1. Iteration: Durchläuft alle Kacheleinträge in self.entries.
            2. Filterung: Schließt Einträge mit is_live_cache oder source_type == 'Datei' aus.

        Output:
            list[dict[str, Any]]: Liste der echten Livestream-Einträge.
        """
        entries: list[dict[str, Any]] = []
        for entry in self.entries:
            if entry.get("is_live_cache"):
                continue
            source_type = str(entry.get("source_type") or "").strip()
            if source_type == "Datei":
                continue
            entries.append(entry)
        return entries

    def _build_download_rows(self, jobs: list[dict], tab_name: str) -> list[ft.Control]:
        """Erstellt die UI-Tabellenzeilen für die Download-Ansicht via DownloadPanelBuilder.

        Input:
            jobs (list[dict]): Liste anzuzeigender Download-Aufträge.
            tab_name (str): Aktueller Reiter ('active', 'kept', 'deleted').

        Output:
            list[ft.Control]: Liste von Flet-Controls (Zeilen) für die Tabellenanzeige.
        """
        return self._download_panel_builder.build_download_rows(jobs, tab_name)

    def _entry_active_recording_job(self, entry: dict[str, Any]) -> dict | None:
        """Findet den laufenden Recorder-Job für eine Kachel, ausgenommen Live-Caches.

        Input:
            entry (dict[str, Any]): Kachel-Dictionary aus self.entries.

        Was passiert:
            1. Abfrage: Durchläuft verwandte Download-Jobs via _entry_related_download_jobs.
            2. Prüfung: Ignoriert is_live_cache-Jobs und prüft auf state == 'running' ohne returncode.
            3. Abschluss: Gibt den ersten passenden Job oder None zurück.

        Output:
            dict | None: Aktiver Aufnahme-Job oder None.
        """
        for job in self._entry_related_download_jobs(entry):
            if job.get("is_live_cache"):
                continue
            if job.get("state") == "running" and job.get("returncode") is None:
                return job
        return None

    def _entry_recording_source(self, entry: dict[str, Any]) -> str | None:
        """Ermittelt die aufnehmbare Room-URL für einen Kacheleintrag.

        Input:
            entry (dict[str, Any]): Kachel-Dictionary aus self.entries.

        Was passiert:
            1. Ermittlung: Extrahiert die Room-URL via _entry_room_url(entry).
            2. Strategieprüfung: Prüft get_download_strategy(room_url) auf vorhandenen runner und Tool-Verfügbarkeit.
            3. Rückgabe: Gibt die Room-URL bei Aufnehmbarkeit zurück, sonst None.

        Output:
            str | None: Valide Room-URL oder None.
        """
        from src.runtime.download_strategy import get_download_strategy, missing_tools

        room_url = self._entry_room_url(entry)
        if not room_url:
            return None
        strategy = get_download_strategy(room_url)
        if strategy.runner is None or missing_tools(strategy):
            return None
        return room_url

    def _toggle_entry_recording(self, entry_id: int) -> None:
        """Schaltet die Aufnahme für einen Kacheleintrag um (Start oder Stopp).

        Input:
            entry_id (int): Eindeutige Kennung des Player-Eintrags.

        Was passiert:
            1. Validierung: Sucht den Eintrag via _find_entry(entry_id).
            2. Stoppen: Beendet einen bereits laufenden Job via stop_download.
            3. Starten: Ermittelt die Aufnahme-URL und stößt start_recording an bzw. zeigt Hinweis bei Inkompatibilität.

        Output:
            None.
        """
        entry = self._find_entry(entry_id)
        if entry is None:
            return
        active_job = self._entry_active_recording_job(entry)
        if active_job is not None:
            self.stop_download(int(active_job["id"]))
            return
        room_url = self._entry_recording_source(entry)
        if not room_url:
            self.status.value = "Für diese Quelle ist keine Aufnahme möglich."
            self.page.update()
            return
        self.start_recording(room_url)

    def _download_action_button(
        self,
        icon: ft.IconData,
        tooltip: str,
        on_click,
        disabled: bool = False,
        icon_color=None,
    ) -> ft.IconButton:
        """Erstellt eine Icon-Schaltfläche via DownloadPanelBuilder (Kompatibilitäts-Delegation)."""
        return self._download_panel_builder.create_action_button(
            icon=icon,
            tooltip=tooltip,
            on_click=on_click,
            disabled=disabled,
            icon_color=icon_color,
        )

    def _download_cell(
        self,
        text: str,
        width: int,
        bold: bool = False,
        color: str | None = None,
    ) -> ft.Container:
        """Erstellt eine standardisierte Tabellenzelle via DownloadPanelBuilder (Kompatibilitäts-Delegation)."""
        return self._download_panel_builder.create_cell(
            text=text,
            width=width,
            bold=bold,
            color=color,
        )

    def _download_file_cell(self, file_name: str, width: int) -> ft.Container:
        """Erstellt eine Dateinamen-Badge-Zelle via DownloadPanelBuilder (Kompatibilitäts-Delegation)."""
        return self._download_panel_builder.create_file_cell(file_name, width)

    def _download_log_path(self, job: dict) -> Path | None:
        """Ermittelt den Pfad zur Log-Datei eines Download-Auftrags.

        Input:
            job (dict): Download-Job-Dictionary.

        Was passiert:
            1. Extraktion: Liest den Schlüssel 'log_file' aus dem Job.
            2. Validierung: Konvertiert String-Pfade in ein Path-Objekt oder übernimmt bestehende Path-Instanzen.
            3. Fallback: Liefert None, falls kein Log-Pfad angegeben ist.

        Output:
            Path | None: Pfad zur Log-Datei oder None.
        """
        log_file = job.get("log_file")
        if isinstance(log_file, Path):
            return log_file
        if isinstance(log_file, str) and log_file.strip():
            return Path(log_file)
        return None

    def open_download_log(self, job: dict):
        """Öffnet die Log-Datei des Downloads in der Standardanwendung des Betriebssystems.

        Input:
            job (dict): Download-Job-Dictionary mit Log-Metadaten.

        Was passiert:
            1. Pfadprüfung: Ermittelt den Pfad über _download_log_path und prüft dessen Existenz.
            2. Systemaufruf: Öffnet die Datei unter Windows via os.startfile().
            3. Fehlerbehandlung / Feedback: Setzt Statusmeldungen bei Erfolg oder Fehlern und ruft page.update().

        Output:
            None.
        """
        log_path = self._download_log_path(job)
        if log_path is None:
            self.status.value = "Keine Log-Datei für diesen Download vorhanden."
            self.page.update()
            return
        if not log_path.exists():
            self.status.value = f"Log-Datei fehlt: {log_path}"
            self.page.update()
            return
        try:
            os.startfile(str(log_path))  # type: ignore[attr-defined]
        except (AttributeError, OSError) as exc:
            self.status.value = f"Log-Datei konnte nicht geöffnet werden: {exc}"
            self.page.update()
            return
        self.status.value = f"Log-Datei geöffnet: {log_path.name}"
        self.page.update()

    def open_download_folder(self, job: dict):
        """Öffnet den Speicherordner des Downloads und markiert die Datei im Windows Explorer.

        Input:
            job (dict): Download-Job-Dictionary mit Metadaten.

        Was passiert:
            1. Ermittelt die Ausgabedatei output_file oder das Zielverzeichnis target_dir.
            2. Öffnet unter Windows den Explorer mit Dateiselektion (explorer /select, <Pfad>).
            3. Fällt bei fehlender Einzeldatei auf os.startfile für das Verzeichnis zurück.

        Output:
            None.
        """
        output_file = job.get("output_file")
        target_path: Path | None = None
        if output_file:
            cand = Path(output_file)
            if cand.exists():
                target_path = cand
            elif not cand.is_absolute() and job.get("target_dir"):
                cand_abs = Path(job["target_dir"]) / cand
                if cand_abs.exists():
                    target_path = cand_abs
            # Falls Datei segmentiert wurde (z.B. datei.part1.mkv)
            if target_path is None and job.get("target_dir"):
                td = Path(job["target_dir"])
                stem = cand.stem
                for part_file in td.glob(f"{stem}*.mkv"):
                    if part_file.exists():
                        target_path = part_file
                        break

        if target_path is None and job.get("target_dir"):
            td = Path(job["target_dir"])
            if td.exists():
                target_path = td

        if target_path is None:
            self.status.value = "Keine Datei oder Verzeichnis für diesen Download gefunden."
            self.page.update()
            return

        try:
            resolved = target_path.resolve()
            if resolved.is_file():
                subprocess.Popen(f'explorer /select,"{resolved}"')
                self.status.value = f"Datei im Explorer markiert: {resolved.name} ({resolved.parent})"
            else:
                os.startfile(str(resolved))  # type: ignore[attr-defined]
                self.status.value = f"Ordner geöffnet: {resolved}"
        except Exception as exc:
            self.status.value = f"Ordner konnte nicht geöffnet werden: {exc}"
        self.page.update()

    # Hilfsmethode: Einzelnen Eintrag aus completed_downloads entfernen.
    def remove_completed_download(self, download_id: int):
        """Entfernt einen einzelnen beendeten Download-Auftrag aus der Historie.

        Input:
            download_id (int): Kennung des zu entfernenden Auftrags.

        Was passiert:
            1. Filterung: Entfernt den Auftrag mit übereinstimmender ID threadsicher aus completed_downloads.
            2. Persistenz: Persistiert die bereinigte Liste via _persist_completed_downloads().
            3. UI-Feedback: Aktualisiert Statusmeldung und Downloadanzeige.

        Output:
            None.
        """
        with self._download_state_lock:
            before = len(self.completed_downloads)
            self.completed_downloads = [
                x for x in self.completed_downloads if x["id"] != download_id
            ]
            changed = len(self.completed_downloads) < before
        if changed:
            self._persist_completed_downloads()
            self.status.value = "Beendeter Download aus Liste entfernt."
        else:
            self.status.value = "Download wurde nicht gefunden."
        self.refresh_downloads()

    def clear_completed_downloads(self, _=None):
        """Leert die gesamte Liste aller beendeten Download-Aufträge.

        Input:
            _ (Any, optional): Unbenutzter Event-Parameter für Callback-Aufrufe. Standard ist None.

        Was passiert:
            1. Prüfung / Leerung: Leert self.completed_downloads threadsicher unter _download_state_lock.
            2. Persistenz: Speichert den leeren Zustand auf die Festplatte.
            3. Aktualisierung: Setzt die Statusmeldung und ruft refresh_downloads() auf.

        Output:
            None.
        """
        with self._download_state_lock:
            count = len(self.completed_downloads)
            if count == 0:
                self.status.value = "Keine beendeten Downloads zum Entfernen."
                self.refresh_downloads()
                return
            self.completed_downloads.clear()
        self._persist_completed_downloads()
        self.status.value = f"{count} beendete Download(s) entfernt."
        self.refresh_downloads()

    def toggle_download_kept(self, download_id: int):
        """Schaltet den Status eines abgeschlossenen Downloads zwischen 'behalten' und 'gelöscht' um.

        Input:
            download_id (int): Kennung des Download-Auftrags.

        Was passiert:
            1. Zustandsänderung: Invertiert das 'kept'-Flag des Auftrags threadsicher unter Lock.
            2. Persistenz: Speichert den geänderten Zustand via _persist_completed_downloads().
            3. Aktualisierung: Meldet die Statusänderung in der Statuszeile und aktualisiert das UI.

        Output:
            None.
        """
        with self._download_state_lock:
            job = next(
                (x for x in self.completed_downloads if x["id"] == download_id), None
            )
            if job:
                should_keep = not job.get("kept", True)
                job["kept"] = should_keep
                room_name = job.get('room_name', 'Download')
            else:
                should_keep = None
                room_name = None
        if should_keep is not None:
            self._persist_completed_downloads()
            status = "behalten" if should_keep else "gelöscht"
            self.status.value = (
                f"{room_name}: Als {status} markiert."
            )
            self.refresh_downloads()

    def play_download_file(self, output_file: Path | None):
        """Startet eine heruntergeladene lokale Videodatei in einem neuen Player-Slot.

        Input:
            output_file (Path | None): Pfad zur lokalen Videodatei.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob output_file angegeben ist und im Dateisystem existiert.
            2. Wiedergabe: Übergibt den Pfad an self.add_sources([str(output_file)]).
            3. Fehlerbehandlung: Zeigt eine Statusmeldung an, falls die Datei noch nicht verfügbar ist.

        Output:
            None.
        """
        if not output_file or not output_file.exists():
            self.status.value = "Datei ist noch nicht verfügbar."
            self.page.update()
            return
        self.add_sources([str(output_file)])

    def _has_player_for_output_file(self, output_file: Path) -> bool:
        """Prüft, ob für eine Ausgabedatei bereits ein Player-Eintrag im Grid existiert.

        Input:
            output_file (Path): Zu überprüfender Dateipfad.

        Was passiert:
            1. URI-Ermittlung: Konvertiert den Pfad in eine URI-Darstellung.
            2. Iteration: Durchsucht alle Kacheln nach übereinstimmendem file_path, src oder playback_src.
            3. Abschluss: Liefert True bei Match, andernfalls False.

        Output:
            bool: True wenn bereits eine Kachel diese Datei abspielt, sonst False.
        """
        target_uri = output_file.as_uri()
        for entry in self.entries:
            file_path = entry.get("file_path")
            if isinstance(file_path, Path) and file_path == output_file:
                return True
            if any(
                str(entry.get(field) or "").strip() == target_uri
                for field in ("src", "playback_src")
            ):
                return True
        return False

    def _auto_play_download_in_player(self, job: Mapping[str, Any]) -> bool:
        """Startet eine fertige Download-Datei automatisch in einem neuen Player-Slot.

        Input:
            job (Mapping[str, Any]): Download-Job-Dictionary mit output_file und Quell-Metadaten.

        Was passiert:
            1. Validierung: Prüft, ob output_file existiert und noch kein Player dafür aktiv ist.
            2. Nutzlast-Bau: Erstellt das Source-Dictionary inklusive Label und Metadaten.
            3. Start: Übergibt die Quelle an self.add_sources().

        Output:
            bool: True bei erfolgreichem Start oder bereits existierendem Player, False bei ungültiger Datei.
        """
        output_file = job.get("output_file")
        if not isinstance(output_file, Path) or not output_file.exists():
            return False
        if self._has_player_for_output_file(output_file):
            return True
        source_payload: dict[str, Any] = {
            "source": str(output_file),
            "label": str(job.get("room_name") or output_file.name).strip()
            or output_file.name,
        }
        original_source = str(
            job.get("original_source") or job.get("room") or ""
        ).strip()
        if original_source.startswith(("http://", "https://", "file:///")):
            source_payload["original_source"] = original_source
        room_metadata = job.get("room_metadata")
        if isinstance(room_metadata, Mapping):
            source_payload["room"] = dict(room_metadata)
        self.add_sources([source_payload])
        return True

    def _retry_pending_auto_play_downloads(self) -> bool:
        """Versucht, ausstehende automatische Wiedergaben für abgeschlossene Downloads nachzuholen.

        Input:
            Keine.

        Was passiert:
            1. Iteration: Durchläuft beendete Downloads mit auto_play_in_player=True und ungesetztem auto_play_consumed.
            2. Ausführung: Ruft für 'finished'-Aufträge _auto_play_download_in_player() auf.
            3. Status: Setzt auto_play_consumed auf True, um Doppelstarts zu verhindern.

        Output:
            bool: True wenn mindestens ein Eintrag konsumiert wurde, andernfalls False.
        """
        changed = False
        with self._download_state_lock:
            completed_snapshot = list(self.completed_downloads)
        for job in completed_snapshot:
            if not job.get("auto_play_in_player"):
                continue
            if job.get("auto_play_consumed"):
                continue
            if str(job.get("state") or "").strip().lower() != "finished":
                job["auto_play_consumed"] = True
                changed = True
                continue
            if self._auto_play_download_in_player(job):
                job["auto_play_consumed"] = True
                changed = True
        return changed

    def _download_status_text(self, job: dict) -> str:
        """Gibt eine lesbare deutsche Statusbeschreibung für einen Download-Auftrag zurück.

        Input:
            job (dict): Download-Job-Dictionary mit 'state' und 'returncode'.

        Was passiert:
            1. Übersetzung: Ordnet den internen Statuswerten ('running', 'stopping', 'waiting', 'finished', 'stopped', 'error') deutsche Beschriftungen zu.
            2. Fallback: Ermittelt bei fehlendem Status anhand des laufenden Prozesses 'Läuft' oder 'Unbekannt'.

        Output:
            str: Benutzerfreundlicher deutscher Status-String.
        """
        state = job.get("state")
        if state == "running":
            return "Läuft"
        if state == "reconnecting":
            return "Neuverbindung..."
        if state == "stopping":
            return "Stoppt..."
        if state == "waiting":
            return "Wartet"
        if state == "finished":
            return "Fertig"
        if state == "stopped":
            return "Gestoppt"
        if state == "error":
            code = job.get("returncode")
            return f"Fehler ({code})"
        if job.get("returncode") is None and job.get("process") is not None:
            return "Läuft"
        return "Unbekannt"

    def _format_duration(self, job: dict) -> str:
        """Formatiert die Gesamtlaufzeit eines Downloads als 'MM:SS' oder 'HH:MM:SS'.

        Input:
            job (dict): Download-Job-Dictionary mit duration_seconds, started_at und ended_at.

        Was passiert:
            1. Berechnung: Liest duration_seconds aus oder berechnet die Differenz zwischen Start und Ende/Jetzt.
            2. Zerlegung: Wandelt Sekunden in Stunden, Minuten und Restsekunden um.
            3. Formatierung: Formatiert als zweistellige Zeitblöcke.

        Output:
            str: Formatierter Dauer-String ('HH:MM:SS' bzw. 'MM:SS').
        """
        duration_sec = job.get("duration_seconds")
        if duration_sec is not None and duration_sec > 0:
            total = int(duration_sec)
        else:
            started_at: datetime = job["started_at"]
            ended_at: datetime | None = job.get("ended_at")
            end = ended_at or datetime.now()
            total = max(0, int((end - started_at).total_seconds()))
        h = total // 3600
        m = (total % 3600) // 60
        s = total % 60
        if h > 0:
            return f"{h:02d}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"

    def _format_size(self, size_bytes: int) -> str:
        """Formatiert eine Bytezahl in lesbare Einheiten (B, KB, MB, GB, TB).

        Input:
            size_bytes (int): Dateigröße in Bytes.

        Was passiert:
            1. Validierung: Normiert negative Zahlen auf 0.
            2. Skalierung: Teilt wiederholt durch 1024, bis die passende Einheit erreicht ist.
            3. Formatierung: Gibt Bytes ganzzahlig und höhere Einheiten mit einer Nachkommastelle aus.

        Output:
            str: Formatierte Größenangabe mit Einheit (z. B. '12.4 MB').
        """
        value = float(max(0, size_bytes))
        units = ["B", "KB", "MB", "GB", "TB"]
        idx = 0
        while value >= 1024 and idx < len(units) - 1:
            value /= 1024
            idx += 1
        if idx == 0:
            return f"{int(value)} {units[idx]}"
        return f"{value:.1f} {units[idx]}"

    def _format_speed(self, speed_bytes_per_sec: float | int) -> str:
        """Formatiert eine Übertragungsrate in lesbare Einheiten pro Sekunde.

        Input:
            speed_bytes_per_sec (float | int): Übertragungsgeschwindigkeit in Bytes pro Sekunde.

        Was passiert:
            1. Normierung: Wandelt den Wert in einen nicht-negativen Float um.
            2. Formatierung: Nutzt _format_size() und hängt '/s' an.

        Output:
            str: Formatierte Geschwindigkeit (z. B. '2.5 MB/s').
        """
        speed = float(max(0.0, float(speed_bytes_per_sec)))
        return f"{self._format_size(int(speed))}/s"

    def _update_download_states(self):
        """Aktualisiert Download-Zustände reentrancy-sicher (H-3).

        Was passiert:
            Ist bereits ein anderer Thread in der Aktualisierung, wird der Aufruf
            übersprungen (nicht blockierend), damit Jobs nicht doppelt verarbeitet werden.
        """
        guard = self.__dict__.get("_download_update_guard")
        if guard is None:
            guard = self.__dict__.setdefault("_download_update_guard", threading.Lock())
        if not guard.acquire(blocking=False):
            return
        try:
            self._update_download_states_impl()
        finally:
            guard.release()

    def _update_download_states_impl(self):
        """Aktualisiert Dateigrößen, Geschwindigkeiten und Prozesszustände aller aktiven Downloads.

        Input:
            Keine.

        Was passiert:
            1. Dateierkennung: Sucht oder schätzt fehlende output_file-Pfade und prüft Segment- bzw. Temp-Dateien (.part, .ytdl).
            2. Geschwindigkeitsberechnung: Berechnet die Übertragungsrate über gleitende Durchschnitte anhand der Größenänderung seit dem letzten Sample.
            3. Prozessüberwachung: Fragt Prozess-Returncodes ab; schaltet bei Stream-Abbrüchen ggf. auf Auto-Reconnect (bis max 5 Versuche).
            4. Verschiebung: Überführt beendete Downloads in completed_downloads, triggert ggf. Auto-Play oder Abschluss-Dialoge und speichert den Zustand.

        Output:
            None.
        """
        with self._download_state_lock:
            all_jobs = list(self.active_downloads) + list(self.completed_downloads)
            active_snapshot = list(self.active_downloads)
        claimed_paths = {
            p
            for p in (
                job.get("output_file") for job in all_jobs if job.get("output_file")
            )
            if isinstance(p, Path)
        }
        moved_to_completed: list[dict] = []
        for job in active_snapshot:
            proc: subprocess.Popen | None = job.get("process")
            if not job.get("output_file"):
                guessed = self._guess_output_file(job, claimed_paths)
                if guessed:
                    job["output_file"] = guessed
                    claimed_paths.add(guessed)
            output_file: Path | None = job.get("output_file")
            if isinstance(output_file, str):
                output_file = Path(output_file)
                job["output_file"] = output_file
            current_size = 0
            if output_file:
                if output_file.exists():
                    try:
                        current_size = output_file.stat().st_size
                    except OSError:
                        pass
                else:
                    # Check for dl_cb segmented parts (.part1.mkv, .part2.mkv, ...)
                    try:
                        # O(1) direkte Prüfung auf gängige Part-Dateien statt ganzem Verzeichnis-Scan
                        found_part = False
                        for p_idx in range(1, 9):
                            candidate = output_file.with_name(f"{output_file.stem}.part{p_idx}{output_file.suffix}")
                            if candidate.exists():
                                try:
                                    current_size += candidate.stat().st_size
                                    found_part = True
                                except OSError:
                                    pass
                        if not found_part:
                            parent_dir = output_file.parent
                            if parent_dir.exists():
                                stem_prefix = f"{output_file.stem}.part"
                                for p in parent_dir.iterdir():
                                    if (
                                        p.is_file()
                                        and p.name.startswith(stem_prefix)
                                        and p.suffix.lower() == output_file.suffix.lower()
                                    ):
                                        try:
                                            current_size += p.stat().st_size
                                        except OSError:
                                            pass
                    except OSError:
                        pass

                    # Check for yt-dlp .part or similar temp files
                    if current_size == 0:
                        for suffix in [".part", ".ytdl"]:
                            part_file = output_file.with_suffix(output_file.suffix + suffix)
                            if part_file.exists():
                                try:
                                    current_size = part_file.stat().st_size
                                    break
                                except OSError:
                                    pass
            now = datetime.now()
            previous_size = int(job.get("size_bytes", 0) or 0)
            previous_sampled_at: datetime | None = job.get("sampled_at")
            if previous_sampled_at is not None:
                elapsed = (now - previous_sampled_at).total_seconds()
                if elapsed >= 0.5:
                    instant_speed = (
                        (current_size - previous_size) / elapsed
                        if current_size >= previous_size
                        else 0.0
                    )
                    prev_speed = float(job.get("speed_bytes_per_sec", 0.0) or 0.0)
                    job["speed_bytes_per_sec"] = (
                        0.7 * prev_speed + 0.3 * instant_speed
                        if prev_speed > 0
                        else instant_speed
                    )
                    job["sampled_at"] = now
            else:
                job["speed_bytes_per_sec"] = 0.0
                job["sampled_at"] = now
            job["size_bytes"] = current_size
            if job.get("returncode") is None:
                rc = proc.poll() if proc is not None else None
                if rc is None:
                    job["state"] = (
                        "stopping" if job.get("stop_requested") else "running"
                    )
                    continue
                job["returncode"] = rc
                job["ended_at"] = now

            if job.get("stop_requested"):
                job["state"] = "stopped"
            elif job.get("returncode") == 0:
                job["state"] = "finished"
            else:
                from src.runtime.download_strategy import get_download_strategy, is_live_recordable_source

                source = str(job.get("original_source") or job.get("room") or "").strip()
                retry_count = int(job.get("retry_count", 0) or 0)
                max_retries = 5

                # 1. Permanente Fehler im Logfile ermitteln (kein Reconnect erlaubt)
                is_permanent_error = False
                log_path = self._download_log_path(job)
                if log_path and log_path.is_file():
                    try:
                        content = log_path.read_text(encoding="utf-8", errors="replace")
                        permanent_patterns = (
                            "Es werden nur 1080p und 2K unterstützt",
                            "Requested format is not available",
                            "No video formats found",
                            "Room is offline",
                            "Channel is offline",
                        )
                        if any(pattern in content for pattern in permanent_patterns):
                            is_permanent_error = True
                            append_runtime_log(
                                "system_resilience",
                                "download_permanent_error_detected",
                                source=source,
                                log_path=str(log_path),
                            )
                    except Exception as log_exc:
                        append_runtime_log(
                            "system_resilience",
                            "read_download_log_failed",
                            source=source,
                            error=str(log_exc),
                        )

                if (
                    not is_permanent_error
                    and is_live_recordable_source(source)
                    and retry_count < max_retries
                    and not job.get("is_live_cache")
                ):
                    retry_after = job.get("retry_after")
                    if retry_after is None:
                        # Reconnect-Backoff berechnen und Job in reconnecting-Zustand parken
                        retry_delay = min(60, 5 * (2 ** retry_count))
                        job["retry_after"] = now + timedelta(seconds=retry_delay)
                        job["state"] = "reconnecting"
                        job["speed_bytes_per_sec"] = 0.0
                        room_name = job.get("room_name") or job.get("room") or source
                        self.status.value = (
                            f"Stream unterbrochen — Auto-Reconnect {retry_count + 1}/{max_retries} "
                            f"in {retry_delay}s für {room_name}..."
                        )
                        continue
                    elif now < retry_after:
                        # Wartezeit noch nicht abgelaufen
                        job["state"] = "reconnecting"
                        job["speed_bytes_per_sec"] = 0.0
                        continue
                    else:
                        # Wartezeit abgelaufen -> Reconnect ausführen
                        strategy = get_download_strategy(source)
                        target_dir = job.get("target_dir") or self.download_dir
                        output_file = job.get("output_file")
                        next_retry = retry_count + 1
                        try:
                            with self._download_state_lock:
                                self.active_downloads[:] = [
                                    j for j in self.active_downloads if j is not job
                                ]
                            new_started = self._start_download_for_strategy(
                                source,
                                strategy,
                                target_dir=target_dir,
                                output_file=output_file,
                            )
                            if new_started:
                                with self._download_state_lock:
                                    if self.active_downloads:
                                        self.active_downloads[-1]["retry_count"] = next_retry
                                room_name = job.get("room_name") or job.get("room") or source
                                self.status.value = (
                                    f"Stream unterbrochen — Auto-Reconnect {next_retry}/{max_retries} "
                                    f"für {room_name}..."
                                )
                                continue
                            else:
                                with self._download_state_lock:
                                    self.active_downloads.append(job)
                        except Exception as exc:
                            append_runtime_log(
                                "system_resilience",
                                "auto_reconnect_start_failed",
                                source=source,
                                error=str(exc),
                            )
                            with self._download_state_lock:
                                if job not in self.active_downloads:
                                    self.active_downloads.append(job)
                job["state"] = "error" 
            job["speed_bytes_per_sec"] = 0.0
            if not job.get("ended_at"):
                job["ended_at"] = now
            if job.get("duration_seconds") is None and isinstance(output_file, Path) and output_file.is_file() and current_size > 0:
                def _probe_job_duration(_job=job, _file=output_file) -> None:
                    """Ermittelt die Mediendauer im Hintergrundthread ohne Blockade des UI-Loops (H-2)."""
                    try:
                        from src.runtime.video_trim import probe_duration
                        dur = probe_duration(_file)
                        if dur > 0:
                            _job["duration_seconds"] = dur
                    except Exception as exc:
                        append_runtime_log(
                            "system_resilience", "probe_duration_failed", error=str(exc)
                        )

                threading.Thread(
                    target=_probe_job_duration, daemon=True, name="probe_duration"
                ).start()
            moved_to_completed.append(job)


        if moved_to_completed:
            with self._download_state_lock:
                moved_ids = {job["id"] for job in moved_to_completed}
                self.active_downloads[:] = [
                    job for job in self.active_downloads if job["id"] not in moved_ids
                ]
                self.completed_downloads.extend(moved_to_completed)
            for entry in getattr(self, "entries", []):
                if entry.get("active_download_id") in moved_ids:
                    entry["active_download_id"] = None
            for job in moved_to_completed:
                if not job.get("auto_play_in_player") or job.get("is_live_cache"):
                    job["auto_play_consumed"] = True
                    continue
                if job.get("state") != "finished":
                    job["auto_play_consumed"] = True
                    continue

                if self._auto_play_download_in_player(job):
                    job["auto_play_consumed"] = True
            prompt_on_complete = self.app_settings.get(
                "download_prompt_on_complete", False
            )
            if prompt_on_complete:
                for job in moved_to_completed:
                    if job.get("state") == "finished" and not job.get("is_live_cache"):
                        # Auto-record jobs associated with a player entry are prompted via
                        # _finalize_or_prompt_recording in the player stream lifecycle.
                        if job.get("entry_id") is not None or any(
                            e.get("active_download_id") == job.get("id")
                            for e in getattr(self, "entries", [])
                        ):
                            continue
                        self._show_download_complete_prompt(job)
                        break
        if self._retry_pending_auto_play_downloads() or moved_to_completed:
            self._persist_completed_downloads()
        if moved_to_completed:
            self._check_download_queue()

    def _guess_output_file(self, job: dict, claimed_paths: set[Path]) -> Path | None:
        """Findet anhand von Zeitstempel und Raumnamen die wahrscheinlichste Ausgabedatei eines externen Downloaders.

        Input:
            job (dict): Download-Job-Dictionary mit Zielverzeichnis und Startzeit.
            claimed_paths (set[Path]): Bereits von anderen Jobs beanspruchte Pfade.

        Was passiert:
            1. Verzeichnis-Scan: Durchsucht das Zielverzeichnis nach Videodateien mit bekannten Endungen.
            2. Vorfilterung: Ignoriert bereits beanspruchte Dateien und Dateien vor dem Start-Schwellenwert (-90s).
            3. Bewertung: Bewertet Kandidaten nach Namensübereinstimmung (Raumname) und Zeitnähe zur Startzeit.
            4. Auswahl: Liefert den am besten passenden Dateipfad.

        Output:
            Path | None: Passendste Videodatei oder None.
        """
        search_root = job.get("target_dir")
        if not isinstance(search_root, Path):
            search_root = self.download_dir
        if not search_root.exists():
            return None
        started_at: datetime = job["started_at"]
        threshold = started_at - timedelta(seconds=90)
        room_name = (job.get("room_name") or "").lower()
        best_file: Path | None = None
        best_score: tuple[int, float] | None = None
        for path in search_root.iterdir():
            if path.suffix.lower() not in VIDEO_SUFFIXES:
                continue
            if path in claimed_paths:
                continue
            try:
                mtime = path.stat().st_mtime
            except OSError:
                continue
            mtime_dt = datetime.fromtimestamp(mtime)
            if mtime_dt < threshold:
                continue
            name = path.name.lower()
            score = 0
            if room_name and name.startswith(f"{room_name}_"):
                score += 500
            elif room_name and room_name in name:
                score += 250
            score -= int(abs((mtime_dt - started_at).total_seconds()))
            key = (score, mtime)
            if best_score is None or key > best_score:
                best_score = key
                best_file = path
        return best_file

    def stop_download(self, download_id: int):
        """Beendet einen laufenden Download-Job kontrolliert über dessen Prozessbaum.

        Input:
            download_id (int): Eindeutige Kennung des abzubrechenden Download-Auftrags.

        Was passiert:
            1. Validierung: Sucht den aktiven Job und setzt das Flag stop_requested auf True.
            2. Terminierung: Startet einen Daemon-Thread mit _terminate_process_tree(proc).
            3. UI-Feedback: Aktualisiert Download-Stati und die Statuszeile.

        Output:
            None.
        """
        with self._download_state_lock:
            job = next((x for x in self.active_downloads if x["id"] == download_id), None)
            if not job or job.get("returncode") is not None or job.get("stop_requested"):
                return
            job["stop_requested"] = True
            proc = job.get("process")
            room_label = job.get("room_name") or job.get("room")
        if proc is not None:
            thread = threading.Thread(
                target=self._terminate_process_tree,
                args=(proc,),
                daemon=True,
            )
            thread.start()
            if hasattr(self, "_termination_threads") and isinstance(self._termination_threads, list):
                self._termination_threads = [t for t in self._termination_threads if t.is_alive()]
                self._termination_threads.append(thread)
        self._update_download_states()
        self.status.value = (
            f"Download wird beendet: {room_label}"
        )
        self.refresh_downloads()

    def stop_all_downloads(self, _=None):
        """Beendet alle gegenwärtig laufenden Download- und Aufnahme-Prozesse.

        Input:
            _ (Any, optional): Unbenutzter Event-Parameter für Callback-Aufrufe. Standard ist None.

        Was passiert:
            1. Abbruch: Ruft self._stop_running_downloads() auf, um alle aktiven Prozesse zu beenden.
            2. Feedback: Aktualisiert die Statuszeile mit der Anzahl gestoppter Aufträge und ruft refresh_downloads().

        Output:
            None.
        """
        stopped_count = self._stop_running_downloads()
        if stopped_count:
            self.status.value = f"{stopped_count} Download(s) werden beendet."
        else:
            self.status.value = "Keine aktiven Downloads."
        self.refresh_downloads()

    def _append_download_job(
        self,
        source: str,
        proc: subprocess.Popen,
        output_file: Path | None = None,
        log_file: Path | None = None,
        original_source: str | None = None,
        room_metadata: Mapping[str, Any] | None = None,
        target_dir: Path | None = None,
        is_live_cache: bool = False,
        auto_play_in_player: bool = False,
        start_key: str = "",
    ):
        """Registriert einen neu gestarteten Download-Prozess in der Liste der aktiven Downloads.

        Input:
            source (str): Abspiel- oder Download-Quelle.
            proc (subprocess.Popen): Prozess-Objekt des Downloaders / Recorders.
            output_file (Path | None, optional): Geplanter Ausgabepfad. Standard ist None.
            log_file (Path | None, optional): Pfad zur Log-Datei. Standard ist None.
            original_source (str | None, optional): Ursprüngliche Quell-URL. Standard ist None.
            room_metadata (Mapping[str, Any] | None, optional): Plattform-Metadaten des Raumes. Standard ist None.
            target_dir (Path | None, optional): Zielverzeichnis. Standard ist None.
            is_live_cache (bool, optional): Ob der Job als temporärer Puffer dient. Standard ist False.
            auto_play_in_player (bool, optional): Ob die Datei nach Fertigstellung abgespielt werden soll. Standard ist False.
            start_key (str, optional): Start-Guard-Schlüssel zur Deduplizierung. Standard ist ''.

        Was passiert:
            1. Prozessschutz: Ordnet den Prozess dem Kill-Job-Objekt (Windows Job Object) zu.
            2. Metadaten-Extraktion: Ermittelt Quellentyp, Anzeigenamen und Raumnamen.
            3. Registrierung: Erstellt das Job-Dictionary und hängt es threadsicher an active_downloads an.
            4. Tracing & UI: Protokolliert das Ereignis im Player-Flow und ruft refresh_downloads(update_page=False).

        Output:
            None.
        """
        from src.runtime.core import ROOM_URL_RE, assign_process_to_kill_job
        from src.runtime.download_strategy import describe_source_type

        assign_process_to_kill_job(proc)

        _, source_type = describe_source_type(source)
        resolved_original_source = str(original_source or source).strip()
        resolved_room_name = ""
        if isinstance(room_metadata, Mapping):
            resolved_room_name = str(room_metadata.get("username") or "").strip()
        if not resolved_room_name and ROOM_URL_RE.match(resolved_original_source):
            resolved_room_name = self._room_name_from_url(
                resolved_original_source
            ).strip()
        if not resolved_room_name:
            resolved_room_name = self._display_label(source)
        with self._download_state_lock:
            download_id = self.next_download_id
            job_dict = {
                "id": download_id,
                "room": source,
                "room_name": resolved_room_name,
                "original_source": resolved_original_source,
                "room_metadata": (
                    dict(room_metadata) if isinstance(room_metadata, Mapping) else None
                ),
                "source_type": source_type,
                "started_at": datetime.now(),
                "ended_at": None,
                "process": proc,
                "returncode": None,
                "state": "running",
                "output_file": output_file,
                "log_file": log_file,
                "target_dir": target_dir,
                "is_live_cache": is_live_cache,
                "size_bytes": 0,
                "speed_bytes_per_sec": 0.0,
                "sampled_at": datetime.now(),
                "stop_requested": False,
                "auto_play_in_player": bool(auto_play_in_player),
                "auto_play_consumed": False,
                "start_key": start_key,
            }
            self.active_downloads.append(job_dict)
            self.next_download_id += 1
            registered_room_key = self._download_job_room_key(job_dict)

        # Reaktiver Watcher (Push statt reinem 1s-Polling):
        # Wartet in einem leichtgewichtigen Daemon-Thread auf das Prozessende und stößt
        # sofort _update_download_states() & refresh_downloads() an.
        if proc is not None and hasattr(proc, "wait"):
            def _watch_proc_exit(p=proc, jid=download_id) -> None:
                """Wartet auf Prozessende und meldet einen direkten Exit-Event."""
                try:
                    returncode = p.wait()
                except Exception as exc:
                    append_runtime_log(
                        "system_resilience",
                        "download_process_wait_failed",
                        download_id=jid,
                        error_type=type(exc).__name__,
                        error=str(exc),
                    )
                    return
                if not isinstance(returncode, int):
                    append_runtime_log(
                        "download",
                        "process_wait_returncode_ignored",
                        download_id=jid,
                        returncode_type=type(returncode).__name__,
                    )
                    return
                self._on_download_process_terminated(jid, int(returncode))

            threading.Thread(
                target=_watch_proc_exit,
                daemon=True,
                name=f"proc-watch-{download_id}",
            ).start()

        self._trace_player_flow(
            "download_job_registered",
            download_id=download_id,
            source=source,
            room_name=resolved_room_name,
            room_key=registered_room_key,
            output_file=str(output_file) if output_file else None,
            log_file=str(log_file) if log_file else None,
            target_dir=str(target_dir) if target_dir else None,
            is_live_cache=bool(is_live_cache),
            auto_play_in_player=bool(auto_play_in_player),
        )
        self.refresh_downloads(update_page=False)


    def _build_download_output_path(
        self, source: str, suffix: str = ".mkv", target_dir: Path | None = None
    ) -> Path:
        """Erstellt einen eindeutigen Zieldateipfad mit Zeitstempel im Download-Verzeichnis.

        Input:
            source (str): Quell-URL oder Pfad.
            suffix (str, optional): Dateiendung inklusive Punkt. Standard ist '.mkv'.
            target_dir (Path | None, optional): Zielverzeichnis. Standard ist None (nutzt self.download_dir).

        Was passiert:
            1. Namenszerlegung: Extrahiert den Basisnamen aus URL-Pfad oder Hostnamen.
            2. Zeitstempel: Erzeugt einen Zeitstempel im Format 'YYYYMMDD_HHMMSS'.
            3. Pfadbau: Kombiniert Zielordner, Basisname, Zeitstempel und Endung.

        Output:
            Path: Absoluter Ziel-Dateipfad.
        """
        parsed = urlparse(source)
        stem = Path(unquote(parsed.path)).stem if parsed.path else ""
        base_name = stem or parsed.netloc or "download"
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target_root = (target_dir or self.download_dir).expanduser().resolve()
        return target_root / f"{base_name}_{timestamp}{suffix}"

    def _build_download_log_path(self, prefix: str = "dl_cb") -> Path:
        """Erstellt einen Zeitstempel-basierten Pfad für Download-Logdateien im Log-Ordner.

        Input:
            prefix (str, optional): Namenspräfix der Logdatei. Standard ist 'dl_cb'.

        Was passiert:
            1. Verzeichnisprüfung: Stellt sicher, dass das Verzeichnis 'logs' im Skriptverzeichnis existiert.
            2. Pfadgenerierung: Baut den Dateinamen mit Zeitstempel auf.

        Output:
            Path: Vollständiger Pfad zur neuen Logdatei.
        """
        from src.runtime.core import SCRIPT_DIR

        logs_dir = SCRIPT_DIR / "logs"
        logs_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return logs_dir / f"{prefix}_{timestamp}.log"

    def _download_name_suffix(self, strategy) -> str:
        """Liefert die Standard-Dateiendung (.mp4 oder .mkv) basierend auf der Download-Strategie.

        Input:
            strategy (DownloadStrategy): Ausgewählte Strategie für den Download.

        Was passiert:
            1. Prüfung: Prüft den Strategy-Runner (z. B. 'hls_download').
            2. Endung: Liefert '.mp4' für HLS-Downloads und sonst '.mkv'.

        Output:
            str: Dateiendung inklusive Punkt ('.mp4' oder '.mkv').
        """
        if strategy.runner == "hls_download":
            return ".mp4"
        return ".mkv"

    def _normalize_download_file_name(self, value: str, suffix: str) -> str:
        """Validiert und normalisiert den vom Benutzer eingegebenen Zieldateinamen.

        Input:
            value (str): Vom Benutzer eingegebener Dateiname.
            suffix (str): Standardmäßige Dateiendung (z. B. '.mkv').

        Was passiert:
            1. Bereinigung: Entfernt führende und nachgestellte Leerzeichen.
            2. Validierung: Prüft auf ungültige Sonderzeichen (<>:"/\\|?*), Punkt-/Leerzeichen-Endungen und Pfadtrenner.
            3. Endungsergänzung: Hängt den standardmäßigen suffix an, falls keine Erweiterung vorhanden ist.

        Output:
            str: Bereinigter, valider Dateiname oder leerer String.
        """
        name = value.strip()
        if not name:
            return ""
        invalid_chars = set('<>:"/\\|?*')
        if any(char in invalid_chars for char in name):
            raise ValueError("Dateiname enthält unzulässige Zeichen.")
        if name.endswith(".") or name.endswith(" "):
            raise ValueError("Dateiname darf nicht mit Punkt oder Leerzeichen enden.")
        candidate = Path(name)
        if candidate.name != name:
            raise ValueError("Dateiname darf keinen Pfad enthalten.")
        if not candidate.suffix:
            name = f"{name}{suffix}"
        return name

    def _build_download_dialog_state(
        self,
        source: str,
        target_dir_raw: str,
        requested_file_name_raw: str = "",
    ) -> dict[str, Any]:
        """Berechnet den Validierungs- und UI-Zustand des Download-Dialogs synchron.

        Input:
            source (str): Zu prüfende Medien- oder Stream-Quelle.
            target_dir_raw (str): Roh-Eingabe des Zielverzeichnisses.
            requested_file_name_raw (str, optional): Wunschdateiname. Standard ist ''.

        Was passiert:
            1. Strategieermittlung: Ermittelt die Download-Strategie synchron via get_download_strategy().
            2. Toolprüfung: Prüft auf fehlende CLI-Werkzeuge via missing_tools().
            3. Zustandserstellung: Delegiert an _build_download_dialog_state_impl().

        Output:
            dict[str, Any]: Zustands-Dictionary mit Validierungsergebnis, Pfaden und Startberechtigung.
        """
        from src.runtime.download_strategy import (
            get_download_strategy,
            missing_tools,
        )

        strategy = get_download_strategy(source)
        missing = missing_tools(strategy)
        return self._build_download_dialog_state_impl(
            source, strategy, missing, target_dir_raw, requested_file_name_raw
        )

    async def _build_download_dialog_state_async(
        self,
        source: str,
        target_dir_raw: str,
        requested_file_name_raw: str = "",
    ) -> dict[str, Any]:
        """Berechnet den Validierungs- und UI-Zustand des Download-Dialogs asynchron und non-blocking.

        Input:
            source (str): Zu prüfende Medien- oder Stream-Quelle.
            target_dir_raw (str): Roh-Eingabe des Zielverzeichnisses.
            requested_file_name_raw (str, optional): Wunschdateiname. Standard ist ''.

        Was passiert:
            1. Strategieermittlung: Löst die Strategie asynchron via get_download_strategy_async() auf.
            2. Toolprüfung: Prüft auf fehlende CLI-Werkzeuge.
            3. Zustandserstellung: Delegiert an _build_download_dialog_state_impl().

        Output:
            dict[str, Any]: Zustands-Dictionary mit Validierungsergebnis, Pfaden und Startberechtigung.
        """
        from src.runtime.download_strategy import (get_download_strategy_async,
                                                        missing_tools)

        strategy = await get_download_strategy_async(source)
        missing = missing_tools(strategy)
        return self._build_download_dialog_state_impl(
            source, strategy, missing, target_dir_raw, requested_file_name_raw
        )

    def _build_download_dialog_state_impl(
        self,
        source: str,
        strategy,
        missing,
        target_dir_raw: str,
        requested_file_name_raw: str = "",
    ) -> dict[str, Any]:
        """Erzeugt das Zustands-Dictionary für den Download-Dialog mit Pfadvalidierung und Speicherplatzprüfung.

        Input:
            source (str): Quell-URL oder Pfad.
            strategy (DownloadStrategy): Ermittelte Download-Strategie.
            missing (list[str]): Liste fehlender CLI-Tools.
            target_dir_raw (str): Roher Zielpfad-String.
            requested_file_name_raw (str, optional): Optionaler Wunschdateiname. Standard ist ''.

        Was passiert:
            1. Verzeichnisvalidierung: Prüft und expandiert den Zielordner.
            2. Dateinamenvalidierung: Normalisiert den Dateinamen (_normalize_download_file_name), sofern von der Strategie unterstützt.
            3. Konflikt- und Speicherprüfung: Prüft auf Doppelstarts via Start-Guard, laufende Downloads und mindestens 1.0 GB freien Festplattenspeicher.
            4. Zusammenstellung: Baut den Strategiebericht und Hinweistexte zusammen.

        Output:
            dict[str, Any]: Zustands-Dictionary mit can_start, error, report, hint, target_dir und output_file.
        """
        from src.runtime.download_strategy import format_strategy_report

        report = format_strategy_report(strategy, missing)
        supports_custom_name = strategy.runner in {"hls_download", "video_dl"}
        suffix = self._download_name_suffix(strategy)
        target_dir_text = target_dir_raw.strip()
        requested_file_name = requested_file_name_raw.strip()
        error: str | None = None
        target_dir: Path | None = None
        output_file: Path | None = None
        if not target_dir_text:
            error = "Bitte Zielpfad angeben."
        else:
            try:
                target_dir = Path(target_dir_text).expanduser().resolve()
            except (OSError, RuntimeError, ValueError):
                error = "Zielpfad ist ungültig."
        if error is None and requested_file_name:
            if not supports_custom_name:
                error = "Dateiname ist für diese Downloadstrategie nicht verfügbar."
            else:
                try:
                    normalized_name = self._normalize_download_file_name(
                        requested_file_name, suffix
                    )
                except ValueError as exc:
                    error = str(exc)
                else:
                    if target_dir is not None:
                        output_file = target_dir / normalized_name
        if error is None and strategy.runner is None:
            error = "Für diese Quelle ist kein Download verfügbar."
        elif error is None and missing:
            error = f"Start blockiert: {', '.join(missing)} fehlt."
        elif error is None:
            start_key = self._start_guard_key(
                "download", source, original_source=source, mode="record"
            )
            with self._download_state_lock:
                duplicate_running = any(
                    job.get("room") == source
                    and job.get("returncode") is None
                    and not job.get("is_live_cache")
                    for job in list(self.active_downloads)
                )
            if self._start_key_in_use(start_key) or duplicate_running:
                error = "Download bereits aktiv."
        if error is None and target_dir is not None:
            from src.runtime.core import check_free_disk_space
            has_space, free_gb = check_free_disk_space(target_dir, min_gb=1.0)
            if not has_space:
                error = f"Speicherplatz knapp: Nur noch {free_gb:.1f} GB frei (mindestens 1.0 GB benötigt)."
        hint = (
            f"Optionaler Dateiname: leer = automatisch ({suffix})."
            if supports_custom_name
            else "Dateiname wird von dieser Downloadstrategie automatisch vergeben."
        )
        return {
            "strategy": strategy,
            "missing": missing,
            "report": report,
            "error": error,
            "target_dir": target_dir,
            "output_file": output_file,
            "supports_custom_name": supports_custom_name,
            "hint": hint,
            "can_start": error is None,
        }

    def _refresh_download_dialog_state(self):
        """Aktualisiert die Validierung und Steuerelemente des Download-Dialogs synchron.

        Input:
            Keine.

        Was passiert:
            1. Quellenprüfung: Liest download_dialog_source aus.
            2. Zustand: Berechnet den Dialogzustand via _build_download_dialog_state.
            3. UI-Update: Übergibt das Ergebnis an _update_download_dialog_ui.

        Output:
            None.
        """
        source = self.download_dialog_source
        if not source:
            return
        state = self._build_download_dialog_state(
            source,
            self.download_target_dir_input.value or "",
            self.download_file_name_input.value or "",
        )
        self._update_download_dialog_ui(state)

    async def _refresh_download_dialog_state_async(self):
        """Aktualisiert die Validierung und Steuerelemente des Download-Dialogs asynchron.

        Input:
            Keine.

        Was passiert:
            1. Quellenprüfung: Liest download_dialog_source aus.
            2. Zustand: Berechnet den Zustand asynchron via _build_download_dialog_state_async.
            3. UI-Update: Aktualisiert die Steuerelemente via _update_download_dialog_ui.

        Output:
            None.
        """
        source = self.download_dialog_source
        if not source:
            return
        state = await self._build_download_dialog_state_async(
            source,
            self.download_target_dir_input.value or "",
            self.download_file_name_input.value or "",
        )
        self._update_download_dialog_ui(state)

    def _update_download_dialog_ui(self, state: dict[str, Any]):
        """Überträgt das berechnete Status-Dictionary auf die Controls des Download-Dialogs.

        Input:
            state (dict[str, Any]): Zustands-Dictionary aus der Dialog-Validierung.

        Was passiert:
            1. Textaktualisierung: Setzt Quellentext, Strategiebericht, Hinweistext und Fehlermeldungen.
            2. Steuerung: Aktiviert oder deaktiviert das Dateinamen-Eingabefeld und die Start-Schaltfläche.

        Output:
            None.
        """
        self.download_dialog_source_text.value = (
            f"Quelle: {self._display_label(self.download_dialog_source or '')}"
        )
        self.download_dialog_report_text.value = state["report"]
        self.download_dialog_hint_text.value = state["hint"]
        self.download_file_name_input.disabled = not bool(state["supports_custom_name"])
        self.download_dialog_error_text.value = state["error"] or ""
        self.download_dialog_start_button.disabled = not bool(state["can_start"])

    def _on_download_dialog_input_change(self, _=None):
        """Reagiert auf Benutzereingaben im Dialog und startet eine entprellte Neuvalidierung.

        Input:
            _ (Any, optional): Unbenutzter Event-Parameter für Callback-Aufrufe. Standard ist None.

        Was passiert:
            1. Entprellung: Bricht einen eventuell laufenden Debounce-Task ab.
            2. Task-Start: Startet _debounced_refresh_download_dialog() als neuen asynchronen Task.

        Output:
            None.
        """
        if self._download_dialog_debounce_task:
            self._download_dialog_debounce_task.cancel()
        self._download_dialog_debounce_task = asyncio.ensure_future(
            self._debounced_refresh_download_dialog()
        )

    async def _debounced_refresh_download_dialog(self):
        """Aktualisiert die Validierung und Vorschau im Download-Dialog entprellt nach Eingabeänderungen.

        Input:
            Keine.

        Was passiert:
            1. Verzögerung: Wartet 300 ms ab (asyncio.sleep).
            2. Aktualisierung: Führt _refresh_download_dialog_state_async() aus.
            3. Render: Löst page.update() aus.

        Output:
            None.
        """
        await asyncio.sleep(0.3)
        await self._refresh_download_dialog_state_async()
        self.page.update()

    def open_download_dialog(
        self,
        source: str,
        room_metadata: Mapping[str, Any] | None = None,
        original_source: str | None = None,
    ):
        """Öffnet den modalen Download-Konfigurationsdialog für eine Medienquelle.

        Input:
            source (str): Quell-URL oder Stream-Adresse.
            room_metadata (Mapping[str, Any] | None, optional): Plattform-Metadaten des Raumes. Standard ist None.
            original_source (str | None, optional): Ursprüngliche Quell-URL. Standard ist None.

        Was passiert:
            1. Zustandsinitialisierung: Setzt Quell- und Metadaten-Attribute für den Dialog.
            2. Vorbelegung: Initialisiert Zielverzeichnis- und Dateinamen-Felder.
            3. Validierung & Anzeige: Führt _refresh_download_dialog_state() aus und öffnet den Dialog über _show_dialog().

        Output:
            None.
        """
        self.download_dialog_source = source
        self.download_dialog_room_metadata = (
            dict(room_metadata) if isinstance(room_metadata, Mapping) else None
        )
        normalized_original_source = str(original_source or "").strip()
        self.download_dialog_original_source = normalized_original_source or source
        self.download_target_dir_input.value = self._display_download_dir()
        self.download_file_name_input.value = ""
        self._refresh_download_dialog_state()
        self._show_dialog(self.download_dialog)

    def _start_download_without_dialog(
        self,
        source: str,
        room_metadata: Mapping[str, Any] | None = None,
        original_source: str | None = None,
    ) -> bool:
        """Startet einen Download-Auftrag direkt ohne Anzeige des modalen Dialogs.

        Input:
            source (str): Quell-URL des Downloads.
            room_metadata (Mapping[str, Any] | None, optional): Plattform-Metadaten des Raumes. Standard ist None.
            original_source (str | None, optional): Ursprüngliche Quell-URL. Standard ist None.

        Was passiert:
            1. Validierung: Prüft den Download-Zustand via _build_download_dialog_state.
            2. Abbruch: Bricht bei fehlender Startberechtigung ab und setzt den Fehlertext im Status.
            3. Verzeichnis & Menü: Erstellt das Zielverzeichnis und aktualisiert die Menüs.
            4. Ausführung: Startet den Download (_start_download_for_strategy) und öffnet die Quelle parallel im Grid (_open_download_source_in_player).

        Output:
            bool: True wenn der Download gestartet wurde, sonst False.
        """
        from src.runtime.settings import save_download_dir

        room_key = (
            str(
                (room_metadata or {}).get("username")
                if isinstance(room_metadata, Mapping)
                else ""
            )
            .strip()
            .lower()
        )
        self._trace_player_flow(
            "download_start_without_dialog_requested",
            source=source,
            original_source=str(original_source or "").strip() or source,
            room_key=room_key,
        )
        state = self._build_download_dialog_state(
            source, self._display_download_dir(), ""
        )
        if not state["can_start"]:
            self._trace_player_flow(
                "download_start_without_dialog_blocked",
                source=source,
                room_key=room_key,
                error=state["error"] or state["report"],
            )
            self.status.value = state["error"] or state["report"]
            self.page.update()
            return False
        target_dir: Path = state["target_dir"]
        target_dir.mkdir(parents=True, exist_ok=True)
        self.download_dir = save_download_dir(target_dir)
        self.app_settings = load_app_settings()
        self._refresh_downloads_menu()
        started = self._start_download_for_strategy(
            source,
            state["strategy"],
            target_dir=target_dir,
            output_file=state["output_file"],
            room_metadata=room_metadata,
            original_source=original_source,
            auto_play_in_player=True,
        )
        opened_in_player = False
        if started:
            opened_in_player = self._open_download_source_in_player(
                source,
                room_metadata=room_metadata,
                original_source=original_source,
            )
            self._remember_source(source)
            self.status.value = state["report"]
        self._trace_player_flow(
            "download_start_without_dialog_result",
            source=source,
            room_key=room_key,
            started=bool(started),
            opened_in_player=bool(opened_in_player),
            target_dir=str(target_dir),
            output_file=str(state["output_file"]) if state["output_file"] else None,
        )
        self.page.update()
        return started

    def _open_download_source_in_player(
        self,
        source: str,
        room_metadata: Mapping[str, Any] | None = None,
        original_source: str | None = None,
    ) -> bool:
        """Öffnet die herunterzuladende Live-Quelle direkt parallel im Player-Grid zur Live-Wiedergabe.

        Input:
            source (str): Quell-URL.
            room_metadata (Mapping[str, Any] | None, optional): Plattform-Metadaten des Raumes. Standard ist None.
            original_source (str | None, optional): Ursprüngliche Quell-URL. Standard ist None.

        Was passiert:
            1. Validierung: Prüft auf leere Quellen und Duplikate in bestehenden Kacheln oder geöffneten Roomcards.
            2. Quellenextraktion: Bestimmt die Wiedergabequelle bevorzugt aus explicit_playback_source oder explicit_room_url.
            3. Hinzufügen: Erstellt die Nutzlast mit skip_live_cache=True und übergibt sie an self.add_sources().

        Output:
            bool: True wenn die Quelle dem Grid hinzugefügt wurde, andernfalls False.
        """
        normalized_source = str(source or "").strip()
        room_key = ""
        if isinstance(room_metadata, Mapping):
            room_key = str(room_metadata.get("username") or "").strip().lower()
        normalized_original_source = str(original_source or "").strip() or normalized_source
        self._trace_player_flow(
            "download_player_handoff_requested",
            source=normalized_source,
            original_source=normalized_original_source,
            room_key=room_key,
        )
        if not normalized_source:
            self._trace_player_flow("download_player_handoff_skipped_empty_source")
            return False
        if room_key and room_key in self._roomcards_player_room_keys():
            self._trace_player_flow(
                "download_player_handoff_skipped_room_already_open",
                source=normalized_source,
                room_key=room_key,
                player_room_keys=sorted(self._roomcards_player_room_keys()),
            )
            return False
        for entry in self.entries:
            for field_name in ("original_src", "src", "playback_src"):
                candidate = str(entry.get(field_name) or "").strip()
                if candidate and candidate in {normalized_source, normalized_original_source}:
                    self._trace_player_flow(
                        "download_player_handoff_skipped_duplicate_source",
                        source=normalized_source,
                        original_source=normalized_original_source,
                        duplicate_field=field_name,
                        duplicate_value=candidate,
                    )
                    return False
        playback_source = normalized_source
        if isinstance(room_metadata, Mapping):
            explicit_playback_source = str(room_metadata.get("playback_source") or "").strip()
            explicit_room_url = str(room_metadata.get("room_url") or "").strip()
            if explicit_playback_source:
                playback_source = explicit_playback_source
            elif explicit_room_url:
                playback_source = explicit_room_url
        payload: dict[str, Any] = {
            "source": playback_source,
            "label": str(
                (room_metadata or {}).get("username") if isinstance(room_metadata, Mapping) else ""
            ).strip() or self._display_label(normalized_original_source),
            "original_source": normalized_original_source,
            "skip_live_cache": True,
        }
        if isinstance(room_metadata, Mapping):
            payload["room"] = dict(room_metadata)
            get_similar_rooms = getattr(self.roomcards_browser, "get_similar_rooms", None)
            if callable(get_similar_rooms):
                try:
                    sim_res = get_similar_rooms(dict(room_metadata))
                    if isinstance(sim_res, (list, tuple, set)):
                        payload["similar_rooms"] = list(sim_res)
                except Exception:
                    pass
        self._trace_player_flow(
            "download_player_handoff_adding_source",
            source=normalized_source,
            payload_source=str(payload.get("source") or ""),
            payload_label=str(payload.get("label") or ""),
            room_key=room_key,
        )
        self.add_sources([payload])
        self._trace_player_flow(
            "download_player_handoff_added",
            source=normalized_source,
            room_key=room_key,
            player_room_keys=sorted(self._roomcards_player_room_keys()),
        )
        return True

    def start_download_from_dialog(self, _=None):
        """Startet den Download anhand der im modalen Konfigurationsdialog eingegebenen Werte.

        Input:
            _ (Any, optional): Unbenutzter Event-Parameter für Callback-Aufrufe. Standard ist None.

        Was passiert:
            1. Prüfung: Validiert die Dialogeingaben via _build_download_dialog_state.
            2. Verzeichnisvorbereitung: Erstellt das Zielverzeichnis und speichert es in den App-Einstellungen.
            3. Start: Startet den Download-Prozess via _start_download_for_strategy und schließt den Dialog bei Erfolg.
            4. Live-Wiedergabe: Öffnet die Quelle parallel im Grid via _open_download_source_in_player().

        Output:
            None.
        """
        from src.runtime.settings import save_download_dir

        source = self.download_dialog_source
        if not source:
            self._close_dialog()
            return
        room_metadata = getattr(self, "download_dialog_room_metadata", None)
        room_key = (
            str(
                (room_metadata or {}).get("username")
                if isinstance(room_metadata, Mapping)
                else ""
            )
            .strip()
            .lower()
        )
        self._trace_player_flow(
            "download_start_from_dialog_requested",
            source=source,
            original_source=str(
                getattr(self, "download_dialog_original_source", None) or ""
            ).strip()
            or source,
            room_key=room_key,
        )
        state = self._build_download_dialog_state(
            source,
            self.download_target_dir_input.value or "",
            self.download_file_name_input.value or "",
        )
        self.download_dialog_error_text.value = state["error"] or ""
        if not state["can_start"]:
            self.page.update()
            return
        target_dir: Path = state["target_dir"]
        target_dir.mkdir(parents=True, exist_ok=True)
        self.download_dir = save_download_dir(target_dir)
        self.app_settings = load_app_settings()
        self._refresh_downloads_menu()
        started = self._start_download_for_strategy(
            source,
            state["strategy"],
            target_dir=target_dir,
            output_file=state["output_file"],
            room_metadata=getattr(self, "download_dialog_room_metadata", None),
            original_source=getattr(self, "download_dialog_original_source", None),
            auto_play_in_player=True,
        )
        opened_in_player = False
        if started:
            opened_in_player = self._open_download_source_in_player(
                source,
                room_metadata=getattr(self, "download_dialog_room_metadata", None),
                original_source=getattr(self, "download_dialog_original_source", None),
            )
            self._remember_source(source)
            self.status.value = state["report"]
            self._close_dialog()
        else:
            self.download_dialog_error_text.value = self.status.value
        self._trace_player_flow(
            "download_start_from_dialog_result",
            source=source,
            room_key=room_key,
            started=bool(started),
            opened_in_player=bool(opened_in_player),
            target_dir=str(target_dir),
            output_file=str(state["output_file"]) if state["output_file"] else None,
        )
        self.page.update()

    def start_download_for_source(self, source: str):
        """Initiiert den Download-Prozess für eine Quelle nach Prüfung auf bereits laufende Downloads.

        Input:
            source (str): Zu startende Quell-URL oder Medienadresse.

        Was passiert:
            1. Konfliktprüfung: Prüft Start-Guard-Keys und aktive Downloads auf Duplikate.
            2. Meldung: Zeigt bei aktivem Download eine Statusmeldung an.
            3. Dialoganzeige: Öffnet open_download_dialog(source) bei Konfliktfreiheit.

        Output:
            None.
        """
        from src.runtime.download_strategy import (format_strategy_report,
                                                        get_download_strategy,
                                                        missing_tools)

        strategy = get_download_strategy(source)
        report = format_strategy_report(strategy, missing_tools(strategy))
        start_key = self._start_guard_key(
            "download", source, original_source=source, mode="record"
        )
        with self._download_state_lock:
            duplicate_running = any(
                job.get("room") == source
                and job.get("returncode") is None
                and not job.get("is_live_cache")
                for job in list(self.active_downloads)
            )
        if self._start_key_in_use(start_key) or duplicate_running:
            self.status.value = f"Download bereits aktiv. {report}"
            self.page.update()
            return
        self.open_download_dialog(source)

    def _running_download_count(self) -> int:
        """Zählt die Anzahl aller aktuell laufenden regulären Downloads (ohne Live-Cache).

        Input:
            Keine.

        Was passiert:
            1. Abfrage: Filtert active_downloads unter Lock nach ungesetztem returncode und gesetztem is_live_cache == False.
            2. Zählung: Summiert die passenden Aufträge.

        Output:
            int: Anzahl aktuell aktiver regulärer Downloads.
        """
        with self._download_state_lock:
            return sum(
                1
                for job in list(self.active_downloads)
                if job.get("returncode") is None and not job.get("is_live_cache")
            )

    def _start_download_for_strategy(
        self,
        source: str,
        strategy,
        target_dir: Path,
        output_file: Path | None = None,
        room_metadata: Mapping[str, Any] | None = None,
        original_source: str | None = None,
        is_live_cache: bool = False,
        auto_play_in_player: bool = False,
    ) -> bool:
        """Startet einen Download-Job für die angegebene Strategie durch Weiterleitung an den Dispatcher.

        Input:
            source (str): Quell-URL oder Pfad.
            strategy (DownloadStrategy): Ausgewählte Download-Strategie.
            target_dir (Path): Zielverzeichnis.
            output_file (Path | None, optional): Geplanter Ausgabepfad. Standard ist None.
            room_metadata (Mapping[str, Any] | None, optional): Plattform-Metadaten. Standard ist None.
            original_source (str | None, optional): Ursprüngliche Quell-URL. Standard ist None.
            is_live_cache (bool, optional): Puffer-Flag. Standard ist False.
            auto_play_in_player (bool, optional): Auto-Play-Flag. Standard ist False.

        Was passiert:
            1. Weiterleitung: Übergibt alle Parameter an self._dispatch_download_strategy().

        Output:
            bool: True wenn der Prozess erfolgreich gestartet wurde, sonst False.
        """
        return self._dispatch_download_strategy(
            source,
            strategy,
            target_dir=target_dir,
            output_file=output_file,
            room_metadata=room_metadata,
            original_source=original_source,
            is_live_cache=is_live_cache,
            auto_play_in_player=auto_play_in_player,
        )

    def _check_download_queue(self):
        """Prüft die Download-Warteschlange und startet ausstehende Jobs unbegrenzt parallel.

        Input:
            Keine.

        Was passiert:
            1. Queue-Verarbeitung: Holt sequenziell Aufträge aus _download_queue und speichert die Warteschlange ab.
            2. Start: Startet jeden Auftrag via _dispatch_download_strategy().
            3. Tracing: Protokolliert die Entnahme aus der Queue.

        Output:
            None.
        """
        # Deaktiviertes Limit (früher: and self._running_download_count() < self.MAX_CONCURRENT_DOWNLOADS)
        while self._download_queue:
            queued = self._download_queue.pop(0)
            self._persist_download_queue()
            started = self._dispatch_download_strategy(
                queued["source"],
                queued["strategy"],
                target_dir=queued["target_dir"],
                output_file=queued["output_file"],
                room_metadata=queued["room_metadata"],
                original_source=queued["original_source"],
                auto_play_in_player=queued["auto_play_in_player"],
            )
            self._trace_player_flow(
                "download_dequeued",
                source=queued["source"],
                started=bool(started),
                queue_length=len(self._download_queue),
            )
        if self._download_queue:
            self.status.value = f"Warteschlange: {len(self._download_queue)} Job(s)"


    def _dispatch_download_strategy(
        self,
        source: str,
        strategy,
        target_dir: Path,
        output_file: Path | None = None,
        room_metadata: Mapping[str, Any] | None = None,
        original_source: str | None = None,
        is_live_cache: bool = False,
        auto_play_in_player: bool = False,
    ) -> bool:
        """Verteilt den Download-Auftrag an die zuständige Prozess-Startmethode (HLS, Video-DL oder Recorder).

        Input:
            source (str): Quell-URL oder Pfad.
            strategy (DownloadStrategy): Ausgewählte Download-Strategie.
            target_dir (Path): Zielordner.
            output_file (Path | None, optional): Geplanter Ausgabepfad. Standard ist None.
            room_metadata (Mapping[str, Any] | None, optional): Plattform-Metadaten des Raumes. Standard ist None.
            original_source (str | None, optional): Ursprüngliche Quell-URL. Standard ist None.
            is_live_cache (bool, optional): Ob der Download als temporärer Puffer dient. Standard ist False.
            auto_play_in_player (bool, optional): Ob die Datei nach Abschluss im Player gestartet werden soll. Standard ist False.

        Was passiert:
            1. Tracing: Protokolliert den Dispatch-Vorgang im Player-Flow.
            2. Verzweigung: Ruft _start_hls_download_process bei runner == 'hls_download' auf.
            3. Verzweigung: Ruft _start_video_dl_process bei runner == 'video_dl' auf.
            4. Fallback: Ruft andernfalls _start_recording_process auf.

        Output:
            bool: True bei erfolgreichem Prozessstart, andernfalls False.
        """
        self._trace_player_flow(
            "download_strategy_dispatch",
            source=source,
            runner=str(getattr(strategy, "runner", "") or ""),
            kind=str(getattr(strategy, "kind", "") or ""),
            target_dir=str(target_dir),
            output_file=str(output_file) if output_file else None,
            is_live_cache=bool(is_live_cache),
            auto_play_in_player=bool(auto_play_in_player),
        )
        if strategy.runner == "hls_download":
            return self._start_hls_download_process(
                source,
                target_dir=target_dir,
                output_file=output_file,
                room_metadata=room_metadata,
                original_source=original_source,
                is_live_cache=is_live_cache,
                auto_play_in_player=auto_play_in_player,
            )
        if strategy.runner == "video_dl":
            return self._start_video_dl_process(
                source,
                target_dir=target_dir,
                output_file=output_file,
                room_metadata=room_metadata,
                original_source=original_source,
                is_live_cache=is_live_cache,
                auto_play_in_player=auto_play_in_player,
            )
        return self._start_recording_process(
            source,
            target_dir=target_dir,
            room_metadata=room_metadata,
            original_source=original_source,
            is_live_cache=is_live_cache,
            auto_play_in_player=auto_play_in_player,
        )

    def _start_recording_process(
        self,
        room: str,
        target_dir: Path | None = None,
        room_metadata: Mapping[str, Any] | None = None,
        original_source: str | None = None,
        is_live_cache: bool = False,
        auto_play_in_player: bool = False,
        force_duplicate: bool = False,
    ) -> bool:
        """Startet den Aufnahme-Subprozess für einen Live-Stream mit Duplikatprüfung und Start-Guard.

        Input:
            room (str): URL oder Name des Live-Raumes.
            target_dir (Path | None, optional): Zielverzeichnis für Aufnahmen. Standard ist None.
            room_metadata (Mapping[str, Any] | None, optional): Raum-Metadaten. Standard ist None.
            original_source (str | None, optional): Ursprüngliche Quell-URL. Standard ist None.
            is_live_cache (bool, optional): Puffer-Modus. Standard ist False.
            auto_play_in_player (bool, optional): Auto-Play-Flag. Standard ist False.
            force_duplicate (bool, optional): Überschreibt Duplikatsperren. Standard ist False.

        Was passiert:
            1. Strategieprüfung: Validiert runner ('dl_cb') und fehlende Tools.
            2. Duplikatprüfung: Fragt bei bereits aktivem Download Bestätigung beim Benutzer an (on_choice Callback).
            3. Guard & Script: Registriert den Start-Guard-Key und prüft auf Existenz des Recorder-Skripts.
            4. Start: Delegiert die Prozesserstellung an _create_recorder_process().

        Output:
            bool: True wenn der Recorder erfolgreich gestartet wurde, sonst False.
        """
        from src.runtime.core import (
            RECORDER_SCRIPT,
            is_frozen_app,
        )
        from src.runtime.download_strategy import (format_strategy_report,
                                                        get_download_strategy,
                                                        missing_tools)

        strategy = get_download_strategy(room)
        missing = missing_tools(strategy)
        if strategy.runner != "dl_cb" or missing:
            self.status.value = format_strategy_report(strategy, missing)
            return False
        room_name = self._room_name_from_url(room)
        existing_active = self._find_active_download(
            original_source or room,
            include_live_cache=False,
            room_metadata=room_metadata,
        )
        if existing_active and not force_duplicate:
            def on_choice(proceed: bool):
                """Verarbeitet die Benutzerbestätigung bei Erkennung eines doppelten Downloads.

                Input:
                    proceed (bool): True wenn der Download trotz Duplikat gestartet werden soll, False bei Abbruch.

                Was passiert:
                    1. Verzweigung: Startet bei proceed=True _start_recording_process mit force_duplicate=True.
                    2. Status & UI: Setzt die Statusmeldung und aktualisiert das UI.

                Output:
                    None.
                """
                if proceed:
                    started = self._start_recording_process(
                        room,
                        target_dir=target_dir,
                        room_metadata=room_metadata,
                        original_source=original_source,
                        is_live_cache=is_live_cache,
                        auto_play_in_player=auto_play_in_player,
                        force_duplicate=True,
                    )
                    if started:
                        remember = getattr(self, "_remember_source", None)
                        if callable(remember):
                            remember(room)
                        self.status.value = f"Recorder gestartet: {room_name}"
                    else:
                        self.status.value = f"Recorder für {room_name} konnte nicht gestartet werden."
                    try:
                        self.page.update()
                    except Exception:
                        pass
                else:
                    self.status.value = f"Download für {room_name} abgebrochen."
                    try:
                        self.page.update()
                    except Exception:
                        pass

            confirm_method = getattr(self, "_confirm_duplicate", None)
            if callable(confirm_method):
                try:
                    res = confirm_method(room_name, on_choice=on_choice)
                except TypeError:
                    res = confirm_method(room_name)

                if res is False:
                    self.status.value = f"Download für {room_name} abgebrochen."
                    return False
                if res is True:
                    return self._start_recording_process(
                        room,
                        target_dir=target_dir,
                        room_metadata=room_metadata,
                        original_source=original_source,
                        is_live_cache=is_live_cache,
                        auto_play_in_player=auto_play_in_player,
                        force_duplicate=True,
                    )
                if res is None:
                    self.status.value = f"Download läuft bereits: Bestätigung erforderlich für {room_name}."
                    return False

            self._prompt_duplicate_download(room_name, on_choice)
            self.status.value = f"Download läuft bereits: Bestätigung erforderlich für {room_name}."
            return False
        start_key = self._start_guard_key(
            "download",
            room,
            room_metadata=room_metadata,
            original_source=original_source or room,
            mode="cache" if is_live_cache else "record",
        )
        if not force_duplicate and not self._register_start_key(start_key):
            self.status.value = (
                f"Download bereits aktiv: {room_name or self._display_label(room)}"
            )
            return False
        if force_duplicate:
            self._register_start_key(start_key)
        if not is_frozen_app() and not RECORDER_SCRIPT.exists():
            self.status.value = f"Recorder fehlt: {RECORDER_SCRIPT}"
            self._release_start_key(start_key)
            return False
        try:
            return self._create_recorder_process(
                room,
                target_dir=target_dir,
                room_metadata=room_metadata,
                original_source=original_source,
                is_live_cache=is_live_cache,
                auto_play_in_player=auto_play_in_player,
                start_key=start_key,
            )
        except Exception as exc:
            self.status.value = f"Startfehler: {exc}"
            self._release_start_key(start_key)
            return False
        finally:
            self._release_start_key(start_key)

    @property
    def _download_process_launcher(self):
        """Lazy-instanziierter DownloadProcessLauncher für diese Instanz."""
        launcher = self.__dict__.get("_download_proc_launcher_inst")
        if launcher is None:
            from src.downloader.download_process_launcher import DownloadProcessLauncher
            launcher = DownloadProcessLauncher(self)
            self._download_proc_launcher_inst = launcher
        return launcher

    def _create_recorder_process(
        self,
        room: str,
        target_dir: Path | None = None,
        room_metadata: Mapping[str, Any] | None = None,
        original_source: str | None = None,
        is_live_cache: bool = False,
        auto_play_in_player: bool = False,
        start_key: str = "",
    ) -> bool:
        """Erzeugt den Subprocess für den dl_cb Recorder und registriert den Job."""
        return self._download_process_launcher.create_recorder_process(
            room,
            target_dir=target_dir,
            room_metadata=room_metadata,
            original_source=original_source,
            is_live_cache=is_live_cache,
            auto_play_in_player=auto_play_in_player,
            start_key=start_key,
        )

    def _start_hls_download_process(
        self,
        source: str,
        target_dir: Path | None = None,
        output_file: Path | None = None,
        room_metadata: Mapping[str, Any] | None = None,
        original_source: str | None = None,
        is_live_cache: bool = False,
        auto_play_in_player: bool = False,
    ) -> bool:
        """Startet den HLS-Download-Worker-Prozess für direkte HLS-Streams (.mp4)."""
        return self._download_process_launcher.start_hls_download_process(
            source,
            target_dir=target_dir,
            output_file=output_file,
            room_metadata=room_metadata,
            original_source=original_source,
            is_live_cache=is_live_cache,
            auto_play_in_player=auto_play_in_player,
        )

    def _start_video_dl_process(
        self,
        source: str,
        target_dir: Path | None = None,
        output_file: Path | None = None,
        room_metadata=None,
        original_source: str | None = None,
        is_live_cache: bool = False,
        auto_play_in_player: bool = False,
    ) -> bool:
        """Startet den Video-DL-Worker-Prozess für On-Demand- und Video-Downloads (.mkv)."""
        return self._download_process_launcher.start_video_dl_process(
            source,
            target_dir=target_dir,
            output_file=output_file,
            room_metadata=room_metadata,
            original_source=original_source,
            is_live_cache=is_live_cache,
            auto_play_in_player=auto_play_in_player,
        )

    def show_download_panel(self):
        """Macht das Download-Panel sichtbar, klappt es auf und wählt den Reiter 'Aktiv'.

        Input:
            Keine.

        Was passiert:
            1. Statuswechsel: Setzt download_panel_collapsed auf False und download_tab auf 'active'.
            2. Persistenz: Speichert geänderte Panel-Einstellungen in die App-Settings.
            3. Layout & Render: Passt die Panel-Höhe via _update_download_panel_height() an und aktualisiert die Seite.

        Output:
            None.
        """
        changed = False
        if self.download_panel_collapsed:
            self.download_panel_collapsed = False
            changed = True
        if self.download_tab != "active":
            self.download_tab = "active"
            changed = True
        if changed:
            self._save_app_settings(
                download_panel_collapsed=self.download_panel_collapsed,
                download_tab=self.download_tab,
            )
        self._update_download_panel_height()
        self.page.update()

    def add_latest_recording(self, _=None):
        """Fügt die zeitlich neueste abgeschlossene Aufnahme als Kachel zum Player-Grid hinzu.

        Input:
            _ (Any, optional): Unbenutzter Event-Parameter für Callback-Aufrufe. Standard ist None.

        Was passiert:
            1. Verzeichnisprüfung: Prüft, ob download_dir existiert.
            2. Dateisuche: Holt die neueste Datei via _latest_completed_recording_files(limit=1).
            3. Hinzufügen: Übergibt den Dateipfad an self.add_sources().

        Output:
            None.
        """
        if not self.download_dir.exists():
            self.status.value = f"Ordner fehlt: {self.download_dir}"
            self.page.update()
            return
        files = self._latest_completed_recording_files(limit=1)
        if not files:
            self.status.value = "Keine abgeschlossene Aufnahme gefunden."
            self.page.update()
            return
        self.add_sources([str(files[0])])

    def load_latest_recordings(self, _=None, limit: int = 9):
        """Ersetzt alle aktuellen Grid-Kacheln durch die zuletzt abgeschlossenen Aufnahmen.

        Input:
            _ (Any, optional): Unbenutzter Event-Parameter für Callback-Aufrufe. Standard ist None.
            limit (int, optional): Maximale Anzahl zu ladender Aufnahmedateien. Standard ist 9.

        Was passiert:
            1. Validierung & Suche: Prüft das Downloadverzeichnis und sucht bis zu limit Aufnahmen.
            2. Grid-Bereinigung: Leert grid.controls, entries und sources.
            3. Neubefüllung: Passt die Grid-Höhe an und lädt die gefundenen Dateien via self.add_sources().

        Output:
            None.
        """
        if not self.download_dir.exists():
            self.status.value = f"Ordner fehlt: {self.download_dir}"
            self.page.update()
            return
        files = self._latest_completed_recording_files(limit=limit)
        if not files:
            self.status.value = "Keine abgeschlossene Aufnahme gefunden."
            self.page.update()
            return
        log_event = getattr(self, "_log_player_event", None)
        if callable(log_event):
            log_event(
                "latest_recordings_grid_replace_started",
                entry_count_before=len(self.entries),
                entry_ids_before=[
                    entry.get("id")
                    for entry in self.entries
                    if isinstance(entry, dict)
                ],
                recordings_found=len(files),
                requested_limit=limit,
            )
        self.entries.clear()
        self.sources.clear()
        sync_membership = getattr(self, "_sync_grid_membership", None)
        if callable(sync_membership):
            sync_membership()
        else:
            # Isolierte Mixin-Verwendung in Diagnosepfaden besitzt keinen
            # Window-Mixin; im Produktions-MRO ist der zentrale Owner aktiv.
            controls = getattr(getattr(self, "grid", None), "controls", None)
            if isinstance(controls, list):
                controls.clear()
        reflow = getattr(self, "_reflow_grid_layout", None)
        if callable(reflow):
            reflow(update_controls=True)
        else:
            update_height = getattr(self, "_update_grid_height", None)
            if callable(update_height):
                update_height()
        self.add_sources([str(p) for p in files])
        if callable(log_event):
            log_event(
                "latest_recordings_grid_replace_completed",
                entry_count_after=len(self.entries),
                entry_ids_after=[
                    entry.get("id")
                    for entry in self.entries
                    if isinstance(entry, dict)
                ],
            )

    def _latest_completed_recording_files(self, limit: int | None = None) -> list[Path]:
        """Liefert die zuletzt abgeschlossenen Aufnahmedateien sortiert nach Änderungsdatum.

        Input:
            limit (int | None, optional): Maximale Anzahl zurückzugebender Dateien. Standard ist None (alle).

        Was passiert:
            1. Ausschluss aktiver Pfade: Ermittelt alle Zieldateien momentan laufender Downloads.
            2. Scan: Durchsucht das Downloadverzeichnis nach Medienendungen (.mkv, .mp4, .ts) ohne aktive Sperre.
            3. Sortierung: Sortiert absteigend nach Dateimodifikationszeit (_safe_mtime).
            4. Begrenzung: Schneidet das Ergebnis auf das übergebene limit zu.

        Output:
            list[Path]: Liste von Dateipfaden, sortiert von neu nach alt.
        """
        with self._download_state_lock:
            active_jobs = list(self.active_downloads)
        active_paths = {
            output_file
            for output_file in (
                job.get("output_file")
                for job in active_jobs
                if job.get("returncode") is None
            )
            if isinstance(output_file, Path)
        }
        if not getattr(self, "download_dir", None) or not self.download_dir.exists():
            return []
        try:
            candidates = [
                p
                for p in self.download_dir.iterdir()
                if p.suffix.lower() in {".mkv", ".mp4", ".ts"} and p not in active_paths
            ]
        except OSError:
            return []

        def _safe_mtime(path: Path) -> float:
            """Ermittelt fehlertolerant den Änderungszeitstempel einer Datei.

            Input:
                path (Path): Zu prüfender Dateipfad.

            Was passiert:
                1. Systemabfrage: Liest path.stat().st_mtime aus.
                2. Fehlerbehandlung: Fängt OSError ab und liefert 0.0 als Fallback.

            Output:
                float: Zeitstempel der letzten Änderung in Sekunden oder 0.0.
            """
            try:
                return path.stat().st_mtime
            except OSError:
                return 0.0

        files = sorted(
            candidates,
            key=_safe_mtime,
            reverse=True,
        )
        if limit is None:
            return files
        return files[:limit]
