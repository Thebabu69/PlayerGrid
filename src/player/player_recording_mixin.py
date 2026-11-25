import os
import shutil
import subprocess
import asyncio
import inspect
from pathlib import Path
import re
import threading
from typing import TYPE_CHECKING, Any, cast
import flet as ft

from src.runtime.download_strategy import (
    get_download_strategy,
    is_live_recordable_source,
    missing_tools,
)
from src.runtime.settings import load_app_settings, save_download_dir


class PlayerRecordingMixin:
    """Steuert automatische Live-Aufnahmen und Keep-/Delete-Entscheidungen im PlayerGrid.

    Verantwortlichkeiten:
        - Starten und Überwachen automatischer Aufnahmen bei Live-Streams.
        - Bereitstellung von Keep-/Delete-Dialogen nach Beendigung von Streams oder Schließen des Fensters.
        - Asynchrones Bereinigen, Umbenennen oder Löschen von Aufnahmedateien.
        - Automatische Erkennung und Konvertierung von 4K-Aufnahmen zu 2K.
        - Auswahl und Persistierung des Download-Verzeichnisses.
    """

    if TYPE_CHECKING:
        page: ft.Page
        status: Any
        download_dir: Path
        entries: list[dict[str, Any]]
        active_downloads: list[dict[str, Any]]
        completed_downloads: list[dict[str, Any]]
        def _find_active_download(self, source: str, *args: Any, **kwargs: Any) -> dict[str, Any] | None: ...
        def _start_download_for_strategy(self, *args: Any, **kwargs: Any) -> bool: ...
        def _warn_if_low_disk_space(self) -> None: ...
        def _close_dialog(self) -> None: ...
        def _show_dialog(self, dlg: Any) -> None: ...
        def _find_entry(self, entry_id: int) -> dict[str, Any] | None: ...
        def _latest_completed_recording_files(self, *args: Any, **kwargs: Any) -> list[Path]: ...
        def _start_recording_process(self, *args: Any, **kwargs: Any) -> Any: ...
        def _remember_source(self, *args: Any, **kwargs: Any) -> None: ...
        def _refresh_downloads_menu(self) -> None: ...
        def _terminate_process_tree(self, proc: Any) -> None: ...
        def _unlink_path_with_retries(self, path: Path) -> None: ...
        def refresh_downloads(self, *args: Any, **kwargs: Any) -> None: ...
        def _update_download_states(self) -> None: ...
        def _sync_player_record_toggle_icon(self, entry: dict[str, Any]) -> None: ...
        def _sync_player_action_visibility(self, entry: dict[str, Any]) -> None: ...
        def _refresh_player_detail_entry(self, entry: dict[str, Any]) -> None: ...
        def stop_download(self, download_id: int) -> Any: ...
        def _finish_closing_window(self) -> Any: ...
        def _format_size(self, size_bytes: int) -> str: ...
        def _cancel_growing_monitor(self, entry: dict[str, Any]) -> None: ...
        async def _safe_video_stop(self, video: Any) -> None: ...
        async def _unlink_path_with_retries_async(self, path: Path, timeout_seconds: float = 1.5) -> None: ...
        def _rename_path_with_retries(self, source: Path, target: Path, timeout_seconds: float = 1.5) -> None: ...
        async def _rename_path_with_retries_async(self, source: Path, target: Path, timeout_seconds: float = 1.5) -> None: ...
        async def _stop_players_for_files_async(self, file_paths: list[Path]) -> list[dict[str, Any]]: ...
        def _stop_players_for_files_sync(self, file_paths: list[Path]) -> list[dict[str, Any]]: ...
        async def _stop_players_for_file_async(self, file_path: Path) -> dict[str, Any] | None: ...
        def _stop_players_for_file_sync(self, file_path: Path) -> dict[str, Any] | None: ...
        def _find_recording_files(self, output_file: Path | str | None) -> list[Path]: ...
        def _entry_matches_file(self, entry: dict[str, Any], target_file: Path | str) -> bool: ...


    # Aktiver Pfad fuer "Stream ueber Roomcards oeffnen -> automatisch in
    # Downloadpfad aufnehmen -> beim Schliessen Behalten/Loeschen-Abfrage":
    # wird von add_sources() (player_sources_mixin.py) fuer JEDE hinzugefuegte
    # Quelle automatisch aufgerufen. Kein UI-Umschalter noetig/vorhanden.
    # Ersetzt den nie verdrahteten Live-Cache-Modus (siehe _start_live_cache_source
    # weiter unten und docs/active/TODO_COPILOT_RUNBOOK.md, Punkt "live-cache-modus").
    def auto_record_source(
        self, source: str, resolved_url: str | None = None, entry: dict | None = None
    ) -> bool:
        """Startet eine automatische Aufnahme im Download-Pfad, sobald ein Live-Stream im Grid geöffnet wird.

        Input:
            source (str): Quell-URL oder Bezeichner des Live-Streams.
            resolved_url (str | None): Bereits aufgelöste Stream-URL (z. B. HLS-Master-Playlist) oder None.
            entry (dict | None): Optionales Dictionary des Player-Eintrags im Grid.

        Was passiert:
            1. Prüfung / Validierung: Prüft über is_live_recordable_source, ob die Quelle aufnehmbar ist,
               und schließt bereits aktive Downloads über _find_active_download aus.
            2. Kernverarbeitung / Logik: Ermittelt die Download-Strategie, prüft auf benötigte CLI-Tools (z. B. ffmpeg/yt-dlp)
               und überwacht den freien Festplattenspeicher via _warn_if_low_disk_space.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Startet den Download via _start_download_for_strategy,
               verknüpft die Job-ID mit dem Grid-Eintrag und gibt den Erfolgsstatus zurück (fängt Exceptions ab).

        Output:
            bool: True, falls die Auto-Aufnahme erfolgreich gestartet wurde, sonst False.
        """
        if not is_live_recordable_source(source, resolved_url=resolved_url):
            return False
        if self._find_active_download(source):
            return False
        strategy = get_download_strategy(source)
        if strategy.runner is None:
            return False
        missing = missing_tools(strategy)
        if missing:
            # Vorher komplett stumm: add_sources() ueberschrieb self.status.value
            # direkt danach unconditional mit der "X Player geladen"-Zusammenfassung,
            # bevor je ein page.update() lief -> Nutzer sah nie, warum keine
            # Aufnahme startete (Stream lief live weiter, da Wiedergabe kein
            # ffmpeg/yt-dlp braucht). Jetzt sichtbar + von add_sources() erhalten
            # (siehe dort). Review 2026-08-19, gemeldet vom Nutzer.
            self.status.value = (
                f"Auto-Aufnahme nicht gestartet — Tool fehlt: {', '.join(missing)}."
            )
            return False
        self._warn_if_low_disk_space()
        try:
            started = self._start_download_for_strategy(
                source, strategy, target_dir=self.download_dir
            )
            if started and entry is not None:
                job = self._find_active_download(source, include_live_cache=False)
                if job is not None:
                    entry["active_download_id"] = job.get("id")
                    job["entry_id"] = entry.get("id")
            return started
        except Exception as exc:
            self.status.value = f"Auto-Aufnahme fehlgeschlagen: {exc}"
            return False

    def _find_auto_record_job(self, entry: dict) -> dict | None:
        """Findet den aktiven oder abgeschlossenen Download-Job, der einer automatischen Aufnahme eines Players zugeordnet ist.

        Input:
            entry (dict): Dictionary des Player-Eintrags mit Metadaten und Quellen.

        Was passiert:
            1. Prüfung / Validierung: Bricht sofort mit None ab, falls für den Eintrag 'auto_record' nicht gesetzt ist.
            2. Kernverarbeitung / Logik: Sucht thread-sicher anhand von 'active_download_id' oder Quell-URLs
               ('original_src', 'src') in den aktiven Downloads.
            3. Abschluss / Rückgabe: Durchsucht hilfsweise die Liste abgeschlossener Downloads (completed_downloads)
               und gibt den passenden Job oder None zurück.

        Output:
            dict | None: Gefundenes Download-Job-Dictionary oder None.
        """
        # Nicht-mutierende Suche: im Gegensatz zu _stop_auto_record_for_entry()
        # weder auto_record-Flag noch Prozess veraendert. Grundlage fuer die
        # Sammel-Abfrage beim Schliessen (_active_auto_record_entries) UND fuer
        # das eigentliche Stoppen (dort einmal aufgerufen, s.u.) - eine Suche,
        # zwei Verwendungen.
        if not entry.get("auto_record"):
            return None
        active_id = entry.get("active_download_id")
        with (self.__dict__.get("_download_state_lock") or self.__dict__.setdefault("_download_state_lock", threading.RLock())):
            active_snapshot = list(getattr(self, "active_downloads", []))
            completed_snapshot = list(getattr(self, "completed_downloads", []))
        if active_id is not None:
            for job in active_snapshot:
                if job.get("id") == active_id:
                    return job
        for candidate in (entry.get("original_src"), entry.get("src")):
            if not (isinstance(candidate, str) and candidate):
                continue
            job = self._find_active_download(candidate, include_live_cache=False)
            if job is not None:
                entry["active_download_id"] = job.get("id")
                return job
        # Fallback: Falls der Download-Prozess kurz vorher beendet wurde, auch in completed_downloads suchen
        if active_id is not None:
            for job in completed_snapshot:
                if job.get("id") == active_id:
                    return job
        for candidate in (entry.get("original_src"), entry.get("src")):
            if not (isinstance(candidate, str) and candidate):
                continue
            for job in completed_snapshot:
                if job.get("room") == candidate or job.get("original_source") == candidate:
                    return job
        return None

    def _stop_auto_record_for_entry(self, entry: dict) -> dict | None:
        """Stoppt die automatische Aufnahme eines Players und setzt das auto_record-Flag zurück.

        Input:
            entry (dict): Dictionary des zu stoppenden Player-Eintrags.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob 'auto_record' für den Eintrag aktiv ist; bricht sonst mit None ab.
            2. Kernverarbeitung / Logik: Bricht den Growing-File-Monitor ab, deaktiviert Autoplay des Video-Elements
               und ermittelt den zugehörigen Download-Job via _find_auto_record_job.
            3. Abschluss / Rückgabe: Setzt Flags im Eintrag zurück ('auto_record' = False, 'active_download_id' = None),
               stoppt den aktiven Download-Job über stop_download und gibt das Job-Dictionary zurück.

        Output:
            dict | None: Der gestoppte Download-Job oder None.
        """
        if not entry.get("auto_record"):
            return None
        cancel_monitor = getattr(self, "_cancel_growing_monitor", None)
        if callable(cancel_monitor):
            cancel_monitor(entry)
        video = entry.get("video")
        if video is not None:
            try:
                video.autoplay = False
            except Exception:
                pass
        job = self._find_auto_record_job(entry)
        entry["auto_record"] = False
        entry["active_download_id"] = None
        if job is not None:
            job["stop_requested"] = True
            with (self.__dict__.get("_download_state_lock") or self.__dict__.setdefault("_download_state_lock", threading.RLock())):
                is_active = any(j.get("id") == job.get("id") for j in list(getattr(self, "active_downloads", [])))
            if is_active:
                self.stop_download(int(job["id"]))
            return job
        return None

    def _active_auto_record_entries(self) -> list[tuple[dict, dict]]:
        """Sammelt alle aktiven Auto-Aufnahmen im Grid für den Schließen-Dialog.

        Input:
            Keine (greift auf self.entries zu).

        Was passiert:
            1. Prüfung / Validierung: Iteriert über alle vorhandenen Player-Einträge in self.entries.
            2. Kernverarbeitung / Logik: Sucht über _find_auto_record_job den zugehörigen Job und prüft,
               ob der Prozess noch aktiv läuft (returncode is None).
            3. Abschluss / Rückgabe: Sammelt gefundene Tupel aus (entry, job) in einer Liste und gibt diese zurück.

        Output:
            list[tuple[dict, dict]]: Liste von (Eintrag, Download-Job)-Tupeln mit aktiver Aufnahme.
        """
        pending: list[tuple[dict, dict]] = []
        for entry in self.entries:
            job = self._find_auto_record_job(entry)
            if job is not None and job.get("returncode") is None:
                pending.append((entry, job))
            elif entry.get("pending_recording_job"):
                pending.append((entry, entry["pending_recording_job"]))
        return pending

    def _schedule_close_continuation(self) -> None:
        """Führt den Abschluss des Fenster-Schließvorgangs asynchron oder synchron ohne blockierende Coroutinen aus.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Bestimmt die Fortsetzungsfunktion _finish_closing_window und page.run_task.
            2. Kernverarbeitung / Logik: Plant das Schließen über page.run_task oder erzeugt einen Task auf dem Event-Loop.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Führt bei synchronem Kontext die Funktion direkt aus
               und fängt Ausnahmen sauber ab.

        Output:
            None.
        """
        run_task = getattr(self.page, "run_task", None)
        finish = self._finish_closing_window

        def _schedule(awaitable):
            """Sichert das Scheduling eines Awaitables ab (Coroutinen, Tasks und Callables).

            Input:
                awaitable (Any): Ein beliebiges Awaitable-Objekt (Coroutine oder Task).

            Was passiert:
                1. Prüfung / Validierung: Prüft per inspect.isawaitable, ob das Objekt gewartet werden kann.
                2. Kernverarbeitung / Logik: Holt die laufende Event-Schleife oder führt es über asyncio.run() aus.
                3. Abschluss / Rückgabe / Fehlerbehandlung: Registriert den Task auf dem Loop und fängt Fehler ab.

            Output:
                None.
            """
            if not inspect.isawaitable(awaitable):
                return
            try:
                try:
                    loop = asyncio.get_running_loop()
                except RuntimeError:
                    try:
                        asyncio.run(cast(Any, awaitable))
                    except RuntimeError:
                        pass
                    return
                loop.create_task(cast(Any, awaitable))
            except Exception:
                pass

        try:
            if callable(run_task):
                try:
                    maybe = run_task(finish)
                    if maybe is not None:
                        _schedule(maybe)
                    return
                except Exception:
                    pass

            if inspect.iscoroutinefunction(finish):
                try:
                    _schedule(finish())
                    return
                except Exception:
                    pass

            try:
                res = finish()
                if inspect.isawaitable(res):
                    _schedule(res)
            except Exception:
                pass
        except Exception:
            pass

    def _keep_or_delete_pending_recording(
        self, entry: dict, job: dict, action: str
    ) -> None:
        """Stoppt eine laufende Auto-Aufnahme und führt sofort die gewünschte Behalten-/Löschen-Aktion aus.

        Input:
            entry (dict): Dictionary des Player-Eintrags.
            job (dict): Dictionary des zugehörigen Download-Auftrags.
            action (str): Auszuführende Aktion ('keep' oder 'delete').

        Was passiert:
            1. Prüfung / Validierung: Stoppt die Aufnahme über _stop_auto_record_for_entry.
            2. Kernverarbeitung / Logik: Ermittelt den Ausgabepfad der Datei (output_file).
            3. Abschluss / Rückgabe: Führt bei existierender Datei _finish_recording_keep_action mit der übergebenen Aktion aus.

        Output:
            None.
        """
        stopped_job = self._stop_auto_record_for_entry(entry)
        target_job = stopped_job or job
        output_file = target_job.get("output_file") if target_job else None
        if isinstance(output_file, str):
            output_file = Path(output_file)
        if isinstance(output_file, Path) and output_file.exists():
            self._finish_recording_keep_action(action, output_file)

    async def _keep_or_delete_pending_recording_async(
        self, entry: dict, job: dict, action: str
    ) -> bool:
        """Schließt eine Aufnahme erst nach abgeschlossener Dateiaktion ab."""
        stopped_job = await asyncio.to_thread(self._stop_auto_record_for_entry, entry)
        target_job = stopped_job or job
        output_file = target_job.get("output_file") if target_job else None
        if isinstance(output_file, str):
            output_file = Path(output_file)
        if not isinstance(output_file, Path):
            self.status.value = "Aufnahme konnte nicht gefunden werden."
            return False
        if not output_file.exists() and not self._find_recording_files(output_file):
            self.status.value = f"Aufnahme nicht gefunden: {output_file.name}"
            return False
        await self._finish_recording_keep_action_async(action, output_file)
        return True

    async def _process_pending_recordings_and_close(
        self, pending: list[tuple[dict, dict]], action: str
    ) -> None:
        """Verarbeitet Sammelaktionen sequenziell und schließt erst danach."""
        all_succeeded = True
        for entry, job in pending:
            if not await self._keep_or_delete_pending_recording_async(
                entry, job, action
            ):
                all_succeeded = False
        if all_succeeded:
            await self._finish_closing_window()
        else:
            setattr(self, "_shutdown_started", False)

    def _find_recording_files(self, output_file: Path | str | None) -> list[Path]:
        """Findet alle zu einer Aufnahme gehörenden Dateien (finale Datei, .part-Teildateien und temporäre Dateien)."""
        from src.player.media_utils import find_recording_parts

        found = find_recording_parts(output_file)
        if output_file:
            p = Path(output_file) if isinstance(output_file, str) else output_file
            if isinstance(p, Path):
                for suffix in [".part", ".ytdl"]:
                    try:
                        pf = p.with_suffix(p.suffix + suffix)
                        if pf.exists() and pf not in found:
                            found.append(pf)
                    except OSError:
                        pass
        return found

    def _prompt_each_pending_recording(self, remaining: list[tuple[dict, dict]]):
        """Fragt unentschiedene Aufnahmen sequentiell nacheinander im Dialog ab.

        Input:
            remaining (list[tuple[dict, dict]]): Liste verbleibender (entry, job)-Tupel.

        Was passiert:
            1. Prüfung / Validierung: Sind keine Einträge mehr übrig, wird _schedule_close_continuation ausgelöst.
            2. Kernverarbeitung / Logik: Stoppt die aktuelle Aufnahme, ermittelt die zugehörigen Dateien und berechnet die Gesamtgröße.
            3. Abschluss / Rückgabe: Zeigt den modalen Keep-/Delete-Dialog an; nach der Benutzerauswahl wird rekursiv
               der nächste Eintrag abgefragt.

        Output:
            None.
        """
        if not remaining:
            self._schedule_close_continuation()
            return
        entry, job = remaining[0]
        rest = remaining[1:]
        stopped_job = self._stop_auto_record_for_entry(entry)
        target_job = stopped_job or job
        output_file = target_job.get("output_file") if target_job else None
        if isinstance(output_file, str):
            output_file = Path(output_file)
        existing_files = self._find_recording_files(output_file)
        if not existing_files or not isinstance(output_file, Path):
            self._prompt_each_pending_recording(rest)
            return
        label = str(entry.get("label") or output_file.name)
        try:
            total_size = sum(f.stat().st_size for f in existing_files if f.exists())
            size_text = self._format_size(total_size)
        except OSError:
            size_text = "unbekannt"

        def on_choice(action: str):
            """Reagiert auf die Auswahl im Einzelabfrage-Dialog.

            Input:
                action (str): Gewählte Aktion ('keep' oder 'delete').

            Was passiert:
                1. Prüfung / Validierung: Nimmt den Aktions-String entgegen.
                2. Kernverarbeitung / Logik: Führt _finish_recording_keep_action für die betroffenen Dateien aus.
                3. Abschluss / Rückgabe: Ruft _prompt_each_pending_recording für die verbleibende Liste auf.

            Output:
                None.
            """
            async def finish_choice() -> None:
                """Führt die gewählte Dateiaktion aus und setzt den Dialog fort."""
                await self._finish_recording_keep_action_async(
                    action, output_file, related_parts=existing_files
                )
                self._prompt_each_pending_recording(rest)

            run_task = getattr(self.page, "run_task", None)
            if not callable(run_task):
                self.status.value = (
                    "Aufnahmeaktion konnte nicht gestartet werden: "
                    "kein asynchroner Dispatcher verfügbar."
                )
                setattr(self, "_shutdown_started", False)
                return
            try:
                run_task(finish_choice)
            except Exception as exc:
                self.status.value = f"Aufnahmeaktion fehlgeschlagen: {exc}"
                setattr(self, "_shutdown_started", False)

        self._show_dialog(
            self._build_keep_or_delete_dialog(label, output_file, size_text, on_choice)
        )

    def _prepare_keep_or_delete_prompt_data(
        self, entry: dict, job: dict
    ) -> tuple[str, Path, str, list[Path]] | None:
        """Ermittelt Dateiliste und Gesamtgröße für den Keep-/Delete-Dialog (M-1)."""
        if threading.current_thread() is threading.main_thread():
            self._update_download_states()
        output_file = job.get("output_file")
        if isinstance(output_file, str):
            output_file = Path(output_file)
        if not isinstance(output_file, Path):
            # Versuche output_file über guess_output_file zu ermitteln (sofern started_at vorhanden ist)
            guess_fn = getattr(self, "_guess_output_file", None)
            if callable(guess_fn) and "started_at" in job:
                try:
                    guessed = guess_fn(job, set())
                    if guessed:
                        job["output_file"] = guessed
                        output_file = guessed
                except Exception:
                    pass
        if not isinstance(output_file, Path):
            # Fallback: Konstruiere Pfad aus target_dir und room_name
            t_dir = job.get("target_dir")
            r_name = job.get("room_name") or job.get("room") or "stream"
            if t_dir:
                output_file = Path(t_dir) / f"{r_name}.mkv"

        if not isinstance(output_file, Path):
            return None

        existing_files = self._find_recording_files(output_file)
        if not existing_files:
            # Schnelle Nachprüfung im target_dir nach kürzlich erstellten MKV/Part-Dateien
            t_dir = job.get("target_dir") or output_file.parent
            if isinstance(t_dir, (str, Path)) and Path(t_dir).exists():
                try:
                    for f in Path(t_dir).iterdir():
                        if f.is_file() and (f.suffix.lower() in {".mkv", ".mp4", ".part", ".ts"}):
                            if (output_file.stem in f.stem or (job.get("room_name") and str(job.get("room_name")) in f.stem)):
                                if f not in existing_files:
                                    existing_files.append(f)
                except OSError:
                    pass

        if not existing_files:
            return None
        label = str(entry.get("label") or output_file.name)
        try:
            total_size = sum(f.stat().st_size for f in existing_files if f.exists())
            size_text = self._format_size(total_size)
        except OSError:
            size_text = "unbekannt"
        return label, output_file, size_text, existing_files

    def _prompt_keep_or_delete_recording(self, entry: dict, job: dict) -> None:
        """Öffnet den Keep-/Delete-Dialog für eine beendete Aufnahme eines Stream-Eintrags.

        Input:
            entry (dict): Dictionary des betroffenen Player-Eintrags.
            job (dict): Dictionary des Download-Jobs.

        Was passiert:
            1. Prüfung / Validierung: Aktualisiert die Download-Zustände und prüft, ob die Ausgabedatei existiert.
            2. Kernverarbeitung / Logik: Ermittelt alle Part-Dateien und berechnet die summierte Dateigröße.
            3. Abschluss / Rückgabe: Öffnet den Bestätigungsdialog über _prompt_recording_keep_action.

        Output:
            None.
        """
        prepared = self._prepare_keep_or_delete_prompt_data(entry, job)
        if prepared is None:
            return
        label, output_file, size_text, existing_files = prepared
        self._prompt_recording_keep_action(label, output_file, size_text, related_parts=existing_files)

    async def _prompt_keep_or_delete_recording_async(self, entry: dict, job: dict) -> None:
        """Bereitet Dateisuche und Größenberechnung via asyncio.to_thread vor und öffnet dann den Dialog (M-1)."""
        prepared = await asyncio.to_thread(self._prepare_keep_or_delete_prompt_data, entry, job)
        if prepared is None:
            return
        label, output_file, size_text, existing_files = prepared
        self._prompt_recording_keep_action(label, output_file, size_text, related_parts=existing_files)

    def _trigger_4k_downscale_if_needed(self, output_file: Path) -> None:
        """Konvertiert eine 4K-Aufnahme im Hintergrund in 2K (1440p) via GPU/NVENC.

        Input:
            output_file (Path): Dateipfad zur fertiggestellten Aufnahme.

        Was passiert:
            1. Prüfung / Validierung: Prüft Existenz der Datei und schließt kleine Dateien (< 5 MB) aus.
            2. Kernverarbeitung / Logik: Startet einen Daemon-Thread, der offene Player-Handles via _stop_players_for_file_sync
               schließt und convert_4k_to_2k aufruft.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt Konvertierungsfehler ab und protokolliert sie im Runtime-Log.

        Output:
            None.
        """
        if not output_file or not output_file.exists():
            return
        try:
            if output_file.stat().st_size < 5_000_000:
                return
        except OSError:
            return

        def _convert_job():
            """Konvertiert 4K-Dateien im Hintergrund zu 2K nach Freigabe von Player-Handles.

            Input:
                Keine.

            Was passiert:
                1. Prüfung / Validierung: Stoppt Player-Wiedergabe für die Zieldatei synchron.
                2. Kernverarbeitung / Logik: Ruft convert_4k_to_2k auf.
                3. Abschluss / Rückgabe / Fehlerbehandlung: Protokolliert Fehler im Ausfallschutz-Log.

            Output:
                None.
            """
            try:
                stop_sync = getattr(self, "_stop_players_for_file_sync", None)
                if callable(stop_sync):
                    stop_sync(output_file)
                from src.runtime.video_converter import convert_4k_to_2k
                convert_4k_to_2k(output_file)
            except Exception as exc:
                from src.runtime.core import append_runtime_log
                append_runtime_log(
                    "system_resilience",
                    "convert_4k_downscale_failed",
                    output_file=str(output_file),
                    error=str(exc),
                )

        import threading
        threading.Thread(target=_convert_job, daemon=True).start()

    async def _finish_recording_keep_action_async(
        self, action: str, output_file: Path, related_parts: list[Path] | None = None
    ) -> None:
        """Führt das Behalten (optionales Umbenennen/Downscaling) oder Löschen der Aufnahmedateien asynchron non-blocking aus.

        Input:
            action (str): Gewählte Aktion ('keep' oder 'delete').
            output_file (Path): Ziel-Dateipfad der Aufnahme.
            related_parts (list[Path] | None): Liste bekannter Teildateien oder None zur automatischen Ermittlung.

        Was passiert:
            1. Prüfung / Validierung: Sammelt alle zugehörigen Dateien und stoppt mpv-Player-Instanzen asynchron,
               um gesperrte Datei-Handles freizugeben.
            2. Kernverarbeitung / Logik: Bei 'keep': Benennt einzelne Part-Dateien bei Bedarf in die Zieldatei um
               und stößt ggf. das 4K-Downscaling an. Bei 'delete': Löscht alle Part-Dateien und die Hauptdatei asynchron.
            3. Abschluss / Rückgabe: Aktualisiert Player-Kachel-Referenzen, setzt Statusmeldungen und aktualisiert die Flet-Page.

        Output:
            None.
        """
        parts = list(related_parts or [])
        if not parts:
            for found_file in self._find_recording_files(output_file):
                if found_file not in parts:
                    parts.append(found_file)
        elif action == "delete":
            for found_file in self._find_recording_files(output_file):
                if found_file not in parts:
                    parts.append(found_file)
        if output_file.exists() and output_file not in parts:
            parts.append(output_file)

        all_targets = list(parts)
        if output_file not in all_targets:
            all_targets.append(output_file)

        # H2: mpv Safe-Stop vor Dateilöschung & Part-Rename
        try:
            await self._stop_players_for_files_async(all_targets)
        except Exception as exc:
            from src.runtime.core import append_runtime_log

            append_runtime_log(
                "system_resilience",
                "stop_players_for_files_failed",
                output_file=str(output_file),
                error=str(exc),
            )

        if action == "concat":
            # Teile verlustfrei via Concat-Demuxer (-c copy) zusammenfügen
            from src.runtime.video_trim import concat_video_parts
            try:
                self.status.value = f"Füge {len(parts)} Aufnahmeteile zusammen... Bitte warten..."
                if hasattr(self, "page") and self.page:
                    try:
                        self.page.update()
                    except Exception:
                        pass
                await asyncio.to_thread(concat_video_parts, parts, output_file)
                # Nach erfolgreichem Concat die Teildateien bereinigen, sofern output_file existiert
                if output_file.exists() and output_file.stat().st_size > 0:
                    for p in parts:
                        if p.resolve() != output_file.resolve() and p.exists():
                            try:
                                await self._unlink_path_with_retries_async(p)
                            except Exception:
                                pass
                    self.status.value = f"Teile zusammengefügt: {output_file.name}"
                    self._trigger_4k_downscale_if_needed(output_file)
                    for entry in getattr(self, "entries", []):
                        if any(self._entry_matches_file(entry, p) for p in parts) or self._entry_matches_file(entry, output_file):
                            entry["file_path"] = output_file
                            entry["src"] = output_file.as_uri()
                            entry["playback_src"] = output_file.as_uri()
                else:
                    self.status.value = f"Zusammenfügen ergab keine gültige Datei: {output_file.name}"
            except Exception as ex:
                self.status.value = f"Fehler beim Zusammenfügen der Teile: {ex}"
        elif action != "delete":
            rename_failed = False
            if not output_file.exists() and len(parts) == 1 and parts[0].exists():
                try:
                    await self._rename_path_with_retries_async(parts[0], output_file)
                    # Aktualisiere Kacheln, die parts[0] referenziert haben
                    for entry in getattr(self, "entries", []):
                        if self._entry_matches_file(entry, parts[0]) or self._entry_matches_file(entry, output_file):
                            entry["file_path"] = output_file
                            entry["src"] = output_file.as_uri()
                            entry["playback_src"] = output_file.as_uri()
                except (RuntimeError, OSError) as exc:
                    rename_failed = True
                    self.status.value = f"Konnte Teilaufnahme nicht umbenennen: Datei gesperrt ({exc})"
            if not rename_failed:
                if output_file.exists():
                    self.status.value = f"Aufnahme behalten: {output_file.name}"
                    self._trigger_4k_downscale_if_needed(output_file)
                elif any(p.exists() for p in parts):
                    self.status.value = f"Aufnahme behalten ({len(parts)} Teile): {output_file.stem}"
                else:
                    self.status.value = f"Aufnahme nicht gefunden: {output_file.name}"
        else:
            deleted_any = False
            for p in parts:
                try:
                    if p.exists():
                        await self._unlink_path_with_retries_async(p)
                        deleted_any = True
                except (RuntimeError, OSError) as exc:
                    self.status.value = str(exc)
            if output_file.exists():
                try:
                    await self._unlink_path_with_retries_async(output_file)
                    deleted_any = True
                except (RuntimeError, OSError) as exc:
                    self.status.value = str(exc)
            # Setze file_path auf None für Kacheln, die gelöschte Dateien referenziert haben
            for entry in getattr(self, "entries", []):
                for target_p in all_targets:
                    if self._entry_matches_file(entry, target_p):
                        entry["file_path"] = None
            if deleted_any:
                self.status.value = f"Aufnahme gelöscht: {output_file.name}"
            else:
                self.status.value = f"Aufnahme nicht gefunden: {output_file.name}"
        try:
            self.page.update()
        except Exception:
            pass

    def _finish_recording_keep_action_sync(
        self, action: str, output_file: Path, related_parts: list[Path] | None = None
    ) -> None:
        """Führt das Behalten oder Löschen der Aufnahmedateien synchron aus (Fallback/Tests).

        Input:
            action (str): Gewählte Aktion ('keep' oder 'delete').
            output_file (Path): Ziel-Dateipfad der Aufnahme.
            related_parts (list[Path] | None): Optionale Liste von Teildateien.

        Was passiert:
            1. Prüfung / Validierung: Identifiziert alle zugehörigen Part-Dateien und schließt mpv-Player-Handles synchron.
            2. Kernverarbeitung / Logik: Benennt bei 'keep' Part-Dateien um und stößt 4K-Downscaling an;
               entfernt bei 'delete' alle Teildateien über synchrone Lösch-Routinen.
            3. Abschluss / Rückgabe: Aktualisiert Grid-Kacheln und setzt die Statusmeldung der Benutzeroberfläche.

        Output:
            None.
        """
        parts = list(related_parts or [])
        if not parts:
            for found_file in self._find_recording_files(output_file):
                if found_file not in parts:
                    parts.append(found_file)
        elif action == "delete":
            for found_file in self._find_recording_files(output_file):
                if found_file not in parts:
                    parts.append(found_file)
        if output_file.exists() and output_file not in parts:
            parts.append(output_file)

        all_targets = list(parts)
        if output_file not in all_targets:
            all_targets.append(output_file)

        # H2: mpv Safe-Stop vor Dateilöschung & Part-Rename (sync)
        try:
            self._stop_players_for_files_sync(all_targets)
        except Exception:
            pass

        if action == "concat":
            from src.runtime.video_trim import concat_video_parts
            try:
                self.status.value = f"Füge {len(parts)} Aufnahmeteile zusammen... Bitte warten..."
                try:
                    self.page.update()
                except Exception:
                    pass
                concat_video_parts(parts, output_file)
                if output_file.exists() and output_file.stat().st_size > 0:
                    for p in parts:
                        if p.resolve() != output_file.resolve() and p.exists():
                            try:
                                self._unlink_path_with_retries(p)
                            except Exception:
                                pass
                    self.status.value = f"Teile zusammengefügt: {output_file.name}"
                    self._trigger_4k_downscale_if_needed(output_file)
                    for entry in getattr(self, "entries", []):
                        if any(self._entry_matches_file(entry, p) for p in parts) or self._entry_matches_file(entry, output_file):
                            entry["file_path"] = output_file
                            entry["src"] = output_file.as_uri()
                            entry["playback_src"] = output_file.as_uri()
                else:
                    self.status.value = f"Zusammenfügen ergab keine gültige Datei: {output_file.name}"
            except Exception as ex:
                self.status.value = f"Fehler beim Zusammenfügen der Teile: {ex}"
        elif action != "delete":
            rename_failed = False
            if not output_file.exists() and len(parts) == 1 and parts[0].exists():
                try:
                    self._rename_path_with_retries(parts[0], output_file)
                    for entry in getattr(self, "entries", []):
                        if self._entry_matches_file(entry, parts[0]) or self._entry_matches_file(entry, output_file):
                            entry["file_path"] = output_file
                            entry["src"] = output_file.as_uri()
                            entry["playback_src"] = output_file.as_uri()
                except (RuntimeError, OSError) as exc:
                    rename_failed = True
                    self.status.value = f"Konnte Teilaufnahme nicht umbenennen: Datei gesperrt ({exc})"
            if not rename_failed:
                if output_file.exists():
                    self.status.value = f"Aufnahme behalten: {output_file.name}"
                    self._trigger_4k_downscale_if_needed(output_file)
                elif any(p.exists() for p in parts):
                    self.status.value = f"Aufnahme behalten ({len(parts)} Teile): {output_file.stem}"
                else:
                    self.status.value = f"Aufnahme nicht gefunden: {output_file.name}"
        else:
            deleted_any = False
            for p in parts:
                try:
                    if p.exists():
                        self._unlink_path_with_retries(p)
                        deleted_any = True
                except (RuntimeError, OSError) as exc:
                    self.status.value = str(exc)
            if output_file.exists():
                try:
                    self._unlink_path_with_retries(output_file)
                    deleted_any = True
                except (RuntimeError, OSError) as exc:
                    self.status.value = str(exc)
            for entry in getattr(self, "entries", []):
                for target_p in all_targets:
                    if self._entry_matches_file(entry, target_p):
                        entry["file_path"] = None
            if deleted_any:
                self.status.value = f"Aufnahme gelöscht: {output_file.name}"
            else:
                self.status.value = f"Aufnahme nicht gefunden: {output_file.name}"
        try:
            self.page.update()
        except Exception:
            pass

    def _finish_recording_keep_action(
        self, action: str, output_file: Path, related_parts: list[Path] | None = None
    ) -> None:
        """Führt das Behalten (optionales Umbenennen/Downscaling) oder Löschen der Aufnahmedateien aus.

        Input:
            action (str): Gewählte Aktion ('keep' oder 'delete').
            output_file (Path): Haupt-Dateipfad der Aufnahme.
            related_parts (list[Path] | None): Optionale Teildateien.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob page.run_task verfügbar ist, um die asynchrone Bearbeitung einzuplanen.
            2. Kernverarbeitung / Logik: Übergibt den Auftrag bevorzugt an _finish_recording_keep_action_async via run_task
               oder plant ihn im laufenden asyncio-Event-Loop.
            3. Abschluss / Rückgabe: Fällt andernfalls synchron auf _finish_recording_keep_action_sync zurück.

        Output:
            None.
        """
        run_task = getattr(self.page, "run_task", None) if hasattr(self, "page") else None
        if callable(run_task):
            try:
                run_task(
                    self._finish_recording_keep_action_async,
                    action,
                    output_file,
                    related_parts,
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
                self._finish_recording_keep_action_async(
                    action, output_file, related_parts
                )
            )
            return

        self._finish_recording_keep_action_sync(action, output_file, related_parts)

    def _build_keep_or_delete_dialog(
        self, label: str, output_file: Path, size_text: str, on_choice, related_parts: list[Path] | None = None
    ):
        """Erstellt den modalen Bestätigungsdialog für das Behalten oder Löschen einer Aufnahme.

        Input:
            label (str): Anzeigename des Streams oder der Datei.
            output_file (Path): Dateipfad der Aufnahme.
            size_text (str): Formatierte Dateigröße als Text.
            on_choice (Callable[[str], None]): Callback-Funktion bei Benutzerauswahl ('keep', 'delete' oder 'concat').
            related_parts (list[Path] | None): Optionale Liste von Teildateien.

        Output:
            ft.AlertDialog: Modaler Flet-Dialog zur Entscheidung.
        """

        def choose(action: str):
            """Erzeugt einen Click-Handler für eine Dialog-Aktion."""
            def handler(_=None):
                """Führt die Dialog-Schließung und die gewählte Aktion aus."""
                self._close_dialog()
                on_choice(action)

            return handler

        parts = [p for p in (related_parts or []) if p.exists() and p.stat().st_size > 0]
        has_multiple_parts = len(parts) > 1

        actions_list: list[ft.Control] = []
        if has_multiple_parts:
            actions_list.append(
                ft.Button(
                    content=ft.Row(
                        spacing=4,
                        tight=True,
                        controls=[
                            ft.Icon(ft.Icons.MERGE_TYPE, size=16),
                            ft.Text(f"{len(parts)} Teile zusammenfügen", size=11),
                        ],
                    ),
                    tooltip="Fügt alle Teildateien verlustfrei ohne Neukodierung zusammen",
                    on_click=choose("concat"),
                )
            )

        actions_list.append(ft.OutlinedButton(content=ft.Text("Speichern"), on_click=choose("keep")))
        actions_list.append(ft.Button("Löschen", on_click=choose("delete")))

        msg = (
            f'Der Stream "{label}" ist beendet.\n'
            f"Aufnahme: {output_file.name} ({size_text})\n"
        )
        if has_multiple_parts:
            msg += f"Aufnahme besteht aus {len(parts)} Teildateien.\n"
        msg += "Soll die Aufnahme behalten oder gelöscht werden?"

        return ft.AlertDialog(
            modal=True,
            title=ft.Text("Aufnahme behalten?"),
            content=ft.Text(msg, size=12),
            actions=cast(list[ft.Control], actions_list),
        )

    def _prompt_recording_keep_action(
        self, label: str, output_file: Path, size_text: str, related_parts: list[Path] | None = None
    ) -> None:
        """Zeigt den Behalten-/Löschen-Dialog für eine Aufnahme an.

        Input:
            label (str): Beschriftung des Streams.
            output_file (Path): Pfad zur Ausgabedatei.
            size_text (str): Formatierte Dateigröße.
            related_parts (list[Path] | None): Optionale zugehörige Part-Dateien.

        Was passiert:
            1. Prüfung / Validierung: Baut den modalen Dialog über _build_keep_or_delete_dialog auf.
            2. Kernverarbeitung / Logik: Verknüpft die Auswahl mit _finish_recording_keep_action.
            3. Abschluss / Rückgabe: Öffnet das Dialogfenster über _show_dialog.

        Output:
            None.
        """
        self._show_dialog(
            self._build_keep_or_delete_dialog(
                label,
                output_file,
                size_text,
                lambda action: self._finish_recording_keep_action(
                    action, output_file, related_parts=related_parts
                ),
                related_parts=related_parts,
            )
        )

    def keep_auto_recording_now(self, entry_id: int) -> None:
        """Markiert eine laufende automatische Aufnahme vorab als zu behalten.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.

        Was passiert:
            1. Prüfung / Validierung: Sucht den Eintrag via _find_entry und bricht ab, falls er nicht existiert.
            2. Kernverarbeitung / Logik: Ermittelt den zugehörigen Download-Job via _find_auto_record_job.
               Ist kein Job aktiv, wird eine entsprechende Statusmeldung ausgegeben.
            3. Abschluss / Rückgabe: Setzt das Flag 'auto_keep_confirmed' = True im Eintrag,
               sodass bei Stream-Ende oder App-Schließen keine Rückfrage mehr erfolgt.

        Output:
            None.
        """
        entry = self._find_entry(entry_id)
        if entry is None:
            return
        job = self._find_auto_record_job(entry)
        if job is None:
            self.status.value = "Keine laufende Aufnahme für diesen Stream."
            self.page.update()
            return
        entry["auto_keep_confirmed"] = True
        self._sync_player_action_visibility(entry)
        label = entry.get("label") or "Stream"
        self.status.value = (
            f"Aufnahme wird behalten: {label} (läuft weiter, bis Stream oder "
            "App endet)."
        )
        self.page.update()

    def _finalize_or_prompt_recording(self, entry: dict, job: dict) -> None:
        """Entscheidet nach Aufnahme-Ende, ob die Datei still behalten oder ein Dialog angezeigt wird.

        Input:
            entry (dict): Dictionary des Player-Eintrags.
            job (dict): Dictionary des Download-Jobs.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob 'auto_keep_confirmed' für den Eintrag bereits gesetzt ist.
            2. Kernverarbeitung / Logik: Ist die Bestätigung vorhanden, wird die Aufnahme direkt via _finish_recording_keep_action("keep", ...) behalten.
            3. Abschluss / Rückgabe: War die Aufnahme unbestätigt, wird über _prompt_keep_or_delete_recording der Dialog geöffnet.

        Output:
            None.
        """
        if entry.get("auto_keep_confirmed"):
            output_file = job.get("output_file")
            if isinstance(output_file, str):
                output_file = Path(output_file)
            if isinstance(output_file, Path) and output_file.exists():
                self._finish_recording_keep_action("keep", output_file)
            return
        self._prompt_keep_or_delete_recording(entry, job)

    def _finalize_confirmed_and_return_undecided(
        self, pending: list[tuple[dict, dict]]
    ) -> list[tuple[dict, dict]]:
        """Teilt aktive Auto-Aufnahmen beim Schließen in bereits bestätigte und unentschiedene auf.

        Input:
            pending (list[tuple[dict, dict]]): Liste aller aktiven (entry, job)-Tupel.

        Was passiert:
            1. Prüfung / Validierung: Iteriert über alle anstehenden Aufnahme-Paare.
            2. Kernverarbeitung / Logik: Bereits bestätigte Einträge ('auto_keep_confirmed') werden sofort
               über _keep_or_delete_pending_recording(..., "keep") still gesichert und beendet.
            3. Abschluss / Rückgabe: Nicht bestätigte Einträge werden gesammelt und als unentschiedene Liste zurückgegeben.

        Output:
            list[tuple[dict, dict]]: Liste unentschiedener Aufnahmen, die einen Dialog erfordern.
        """
        undecided: list[tuple[dict, dict]] = []
        for entry, job in pending:
            if entry.get("auto_keep_confirmed"):
                self._keep_or_delete_pending_recording(entry, job, "keep")
            else:
                undecided.append((entry, job))
        return undecided

    LOW_DISK_SPACE_THRESHOLD_BYTES = 5 * 1024**3

    def trim_latest_recording(self, _=None) -> None:
        """Erstellt eine getrimmte Kopie der letzten abgeschlossenen Aufnahme.

        Input:
            _ (Any): Optionales UI-Event (wird ignoriert).

        Was passiert:
            1. Prüfung / Validierung: Ermittelt die letzte fertige Aufnahme via _latest_completed_recording_files;
               bricht ab, falls keine vorhanden ist oder die Ziel-Trim-Datei bereits existiert.
            2. Kernverarbeitung / Logik: Plant die Ausführung des Trim-Tasks (_trim_recording_task) asynchron
               über page.run_task oder die Event-Schleife ein.
            3. Abschluss / Rückgabe: Informiert den Benutzer über den Start des Trim-Vorgangs via Statusmeldung.

        Output:
            None.
        """
        files = self._latest_completed_recording_files(limit=1)
        if not files:
            self.status.value = "Keine abgeschlossene Aufnahme zum Trimmen gefunden."
            self.page.update()
            return
        input_path = files[0]
        output_path = input_path.with_name(f"{input_path.stem}_trimmed{input_path.suffix}")
        if output_path.exists():
            self.status.value = f"Trim-Ausgabe existiert bereits: {output_path.name}"
            self.page.update()
            return
        self.status.value = f"Trimme {input_path.name} …"
        self.page.update()
        run_task = getattr(self.page, "run_task", None)
        if callable(run_task):
            run_task(self._trim_recording_task, input_path, output_path)
            return
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self._trim_recording_task(input_path, output_path))
        except RuntimeError:
            pass

    async def _trim_recording_task(self, input_path: Path, output_path: Path) -> None:
        """Führt den Trim-Auftrag außerhalb des UI-Threads aus.

        Input:
            input_path (Path): Pfad zur Original-Aufnahmedatei.
            output_path (Path): Zielpfad für die getrimmte Videodatei.

        Was passiert:
            1. Prüfung / Validierung: Analysiert Freeze- und Stille-Intervalle aus dem Fehler-Log mittels events_to_remove_intervals.
            2. Kernverarbeitung / Logik: Schneidet erkannte Stillstand-Phasen über trim_video in einem separaten Thread heraus.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Aktualisiert den Status bei Erfolg oder fängt Ausnahmen ab.

        Output:
            None.
        """
        from src.runtime.core import app_path
        from src.runtime.video_trim import events_to_remove_intervals, trim_video

        log_path = app_path("data", "download_errors.log")
        try:
            intervals = await asyncio.to_thread(
                events_to_remove_intervals, log_path, input_path
            )
            if not intervals:
                self.status.value = (
                    f"Keine langen Silence-/Freeze-Intervalle in {input_path.name} gefunden."
                )
            else:
                await asyncio.to_thread(trim_video, input_path, output_path, intervals)
                self.status.value = f"Getrimmte Kopie erstellt: {output_path.name}"
        except Exception as exc:
            self.status.value = f"Trimmen fehlgeschlagen: {exc}"
        try:
            self.page.update()
        except Exception:
            pass

    def _warn_if_low_disk_space(self):
        """Prüft den freien Speicherplatz im Download-Ordner und zeigt bei Knappheit eine Statuswarnung an.

        Input:
            Keine (prüft self.download_dir).

        Was passiert:
            1. Prüfung / Validierung: Fragt über shutil.disk_usage den freien Speicherplatz des Download-Verzeichnisses ab.
            2. Kernverarbeitung / Logik: Gleicht den Wert mit LOW_DISK_SPACE_THRESHOLD_BYTES (5 GB) ab.
            3. Abschluss / Rückgabe: Setzt bei Unterschreitung eine Warnung im UI-Status und aktualisiert die Seite.

        Output:
            None.
        """
        import shutil

        try:
            free_bytes = shutil.disk_usage(str(self.download_dir)).free
        except OSError:
            return
        if free_bytes >= self.LOW_DISK_SPACE_THRESHOLD_BYTES:
            return
        free_gb = free_bytes / 1024**3
        self.status.value = (
            f"Achtung: Wenig Speicherplatz im Download-Verzeichnis "
            f"({free_gb:.1f} GB frei). Aufnahme startet trotzdem."
        )
        try:
            self.page.update()
        except Exception:
            pass

    def start_recording(self, room: str):
        """Validiert die Raum-URL und startet den Aufnahmeprozess über den zuständigen Runner.

        Input:
            room (str): Eingegebene Raum-URL oder Stream-Adresse.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob eine URL eingegeben wurde und validiert sie mit _is_valid_room_url.
            2. Kernverarbeitung / Logik: Startet den Aufnahmeprozess via _start_recording_process und merkt sich die Quelle in der Historie.
            3. Abschluss / Rückgabe: Setzt den Status auf "Recorder gestartet" oder meldet Fehler im UI.

        Output:
            None.
        """
        if not room:
            self.status.value = "Bitte eine Room-URL eingeben."
            self.page.update()
            return
        if not self._is_valid_room_url(room):
            self.status.value = "Bitte gültige Room-URL verwenden."
            self.page.update()
            return
        if self._start_recording_process(room):
            self._remember_source(room)
            self.status.value = "Recorder gestartet."
        else:
            if not self.status.value or self.status.value == "Bereit":
                self.status.value = "Recorder konnte nicht gestartet werden."
        self.page.update()

    def _is_valid_room_url(self, room: str) -> bool:
        """Prüft, ob die angegebene URL ein unterstützter Live-Room (Chaturbate, Stripchat, xHamsterLive) ist.

        Input:
            room (str): Zu prüfende URL als String.

        Was passiert:
            1. Prüfung / Validierung: Übergibt die URL an die Validierungsfunktion is_live_room_url.
            2. Kernverarbeitung / Logik: Gleicht die Domain und das Pfadmuster gegen unterstützte Plattformen ab.
            3. Abschluss / Rückgabe: Gibt True zurück, wenn es sich um einen gültigen Live-Room handelt, sonst False.

        Output:
            bool: True bei gültiger Live-Room-URL, sonst False.
        """
        from src.runtime.core import is_live_room_url
        return is_live_room_url(room)

    async def choose_download_directory(self, _=None):
        """Öffnet den System-Ordnerauswahldialog und speichert das gewählte Verzeichnis als Standard-Downloadpfad.

        Input:
            _ (Any): Optionales UI-Event (wird ignoriert).

        Was passiert:
            1. Prüfung / Validierung: Initialisiert bei Bedarf den FilePicker-Service von Flet.
            2. Kernverarbeitung / Logik: Öffnet den Verzeichnis-Auswahldialog und wartet asynchron auf die Benutzerinteraktion.
            3. Abschluss / Rückgabe: Speichert den gewählten Pfad via save_download_dir, lädt die App-Settings neu
               und aktualisiert das Download-Menü.

        Output:
            None.
        """
        import flet as ft

        picker = getattr(self, "_download_dir_picker", None)
        if picker is None:
            picker = ft.FilePicker()
            self.page.services.append(picker)
            self._download_dir_picker = picker
            self.page.update()
        path = await picker.get_directory_path(
            dialog_title="Downloadpfad auswählen",
            initial_directory=str(self.download_dir),
        )
        if not path:
            return
        chosen_dir = Path(path).expanduser().resolve()
        chosen_dir.mkdir(parents=True, exist_ok=True)
        self.download_dir = save_download_dir(chosen_dir)
        self.app_settings = load_app_settings()
        self.status.value = f"Downloadpfad gesetzt: {self.download_dir}"
        self._refresh_downloads_menu()
        self.page.update()

    # Live-Cache-Methoden entfernt (2026-10-01).
    # Archiv: alt/unused_src_20261001/player/live_cache_methods.py

    def _build_live_cache_output_path(self, label: str, suffix: str):
        """Erzeugt einen normalisierten Ausgabepfad für temporäre Cache-Dateien (Test- und Legacy-Kompatibilität).

        Input:
            label (str): Beschriftung oder Raumname zur Ableitung des Dateinamens.
            suffix (str): Dateiendung inklusive Punkt (z. B. '.mp4').

        Was passiert:
            1. Prüfung / Validierung: Bereinigt ungültige Zeichen im Namen via Regex.
            2. Kernverarbeitung / Logik: Bestimmt das Cache-Verzeichnis (Download-Ordner oder Benutzer-Cache) und erstellt es.
            3. Abschluss / Rückgabe: Liefert ein Tupel aus Cache-Verzeichnis und zusammengesetztem Zieldateipfad zurück.

        Output:
            tuple[Path, Path]: Tupel aus (cache_dir, output_file_path).
        """
        text = re.sub(r'[<>:"/\\|?*]+', "_", str(label or "").strip())
        text = re.sub(r"\s+", " ", text).strip().strip(".")
        stem = text or "live_cache"
        cache_dir = self.download_dir or Path.home() / ".cache" / "playergrid-livecache"
        cache_dir = Path(cache_dir).resolve()
        cache_dir.mkdir(parents=True, exist_ok=True)
        return cache_dir, cache_dir / f"{stem}{suffix}"

    def open_manual_trim_dialog(self, file_path: Path | str, entry_id: int | None = None) -> None:
        """Öffnet ein modales Dialogfenster zum manuellen Trimmen/Zuschneiden einer Videodatei.

        Input:
            file_path (Path | str): Pfad zur Quell-Videodatei.
            entry_id (int | None): Optionale ID des zugehörigen Players für Playhead-Positionsübernahme.
        """
        source_path = Path(file_path).resolve()
        if not source_path.is_file():
            self.status.value = f"Datei zum Trimmen nicht gefunden: {source_path.name}"
            self.page.update()
            return

        from src.runtime.video_trim import probe_duration, _trim_video_impl, calculate_remove_intervals

        try:
            total_duration = probe_duration(source_path)
        except Exception:
            total_duration = 0.0

        def _fmt_time(seconds: float) -> str:
            """Formatiert Sekunden in MM:SS."""
            m = int(seconds // 60)
            s = int(seconds % 60)
            return f"{m:02d}:{s:02d}"

        def _parse_time(val: str) -> float:
            """Parst einen Zeit-String (Sekunden oder MM:SS oder HH:MM:SS) in Sekunden."""
            val = val.strip()
            if ":" in val:
                parts = val.split(":")
                if len(parts) == 2:
                    return float(parts[0]) * 60 + float(parts[1])
                elif len(parts) == 3:
                    return float(parts[0]) * 3600 + float(parts[1]) * 60 + float(parts[2])
            return float(val)

        trim_status_text = ft.Text(
            f"Gesamtdauer: {_fmt_time(total_duration)} ({int(total_duration)}s)",
            size=11,
            color=ft.Colors.OUTLINE,
        )

        mode_radio = ft.RadioGroup(
            content=ft.Row(
                spacing=12,
                controls=[
                    ft.Radio(value="keep", label="Nur Abschnitte behalten"),
                    ft.Radio(value="remove", label="Abschnitte entfernen"),
                ],
            ),
            value="keep",
            on_change=lambda _e: _update_timeline_visual(),
        )

        interval_rows_container = ft.Column(spacing=6, tight=True)
        # Liste interner Zeilendaten: dict(start_tf, end_tf, row_control)
        interval_data: list[dict[str, Any]] = []

        # Avidemux-Style Trimmer Zustandsvariablen:
        # cut_history: Stack für Undo (speichert Kopien von Schnittintervallen [(s, e), ...])
        cut_history: list[tuple[str, list[tuple[str, str]]]] = []

        # Playhead-Tracking und Marker A / B
        mark_a_sec: list[float | None] = [None]
        mark_b_sec: list[float | None] = [None]

        # PiP Videoplayer für die visuelle Schnittvorschau (Spalte links)
        import flet_video as fv

        pip_video = fv.Video(
            playlist=[fv.VideoMedia(str(source_path))],
            autoplay=False,
            muted=False,
            volume=80.0,
            fill_color=ft.Colors.BLACK,
            aspect_ratio=16 / 9,
        )

        def _on_pip_position_change(e: Any) -> None:
            """Trackt die aktuelle Playhead-Position des PiP-Players."""
            try:
                # position in milliseconds or seconds depending on event
                val = getattr(e, "position", None)
                if val is not None:
                    sec = float(val) / 1000.0 if float(val) > 300 else float(val)
                    pip_current_sec[0] = sec
                    pip_time_display.value = _fmt_time(sec)
                    _update_timeline_visual()
                    try:
                        self.page.update()
                    except Exception:
                        pass
            except Exception:
                pass

        pip_video.on_position_change = _on_pip_position_change

        # Geändert zu async def, damit await hier erlaubt ist
        async def _pip_seek_relative(offset: float) -> None:
            """Springt im PiP-Video relativ um den angegebenen Sekundenbetrag vor oder zurück."""
            try:
                cur = pip_current_sec[0]
                target = max(0.0, min(total_duration if total_duration > 0 else 999999.0, cur + offset))
                pip_current_sec[0] = target
                pip_time_display.value = _fmt_time(target)
                if hasattr(pip_video, "jump_to"):
                    await pip_video.jump_to(int(target * 1000))
                elif hasattr(pip_video, "seek"):
                    pip_video.seek(int(target * 1000))
                _update_timeline_visual()
                self.page.update()
            except Exception:
                pass

        # Geändert zu async def, damit await hier erlaubt ist
        async def _pip_toggle_play(_e: Any) -> None:
            """Schaltet Wiedergabe/Pause für das PiP-Vorschauvideo um."""
            try:
                if hasattr(pip_video, "play_or_pause"):
                    await pip_video.play_or_pause()
                else:
                    pip_video.play()
            except Exception:
                pass


        pip_controls_row = ft.Row(
            spacing=6,
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.IconButton(
                    icon=ft.Icons.PLAY_CIRCLE_FILL_OUTLINED,
                    tooltip="Wiedergabe umschalten (⏯)",
                    icon_size=22,
                    icon_color="#38BDF8",
                    on_click=_pip_toggle_play,
                ),
                ft.IconButton(
                    icon=ft.Icons.FAST_REWIND,
                    tooltip="5 Sekunden zurück (⏪ -5s)",
                    icon_size=20,
                    on_click=lambda _: self.page.run_task(_pip_seek_relative(-5.0)),
                ),
                ft.IconButton(
                    icon=ft.Icons.SKIP_PREVIOUS,
                    tooltip="1 Sekunde zurück (⏮ -1s)",
                    icon_size=20,
                    on_click=lambda _: self.page.run_task(_pip_seek_relative(-1.0)),
                ),
                ft.IconButton(
                    icon=ft.Icons.PLAY_ARROW,
                    tooltip="Vorschau Abspielen / Pause (▶ Play)",
                    icon_size=22,
                    on_click=_pip_toggle_play,
                ),
                ft.IconButton(
                    icon=ft.Icons.SKIP_NEXT,
                    tooltip="1 Sekunde vor (⏭ +1s)",
                    icon_size=20,
                    on_click=lambda _: self.page.run_task(_pip_seek_relative(1.0)),
                ),
                ft.IconButton(
                    icon=ft.Icons.FAST_FORWARD,
                    tooltip="5 Sekunden vor (⏩ +5s)",
                    icon_size=20,
                    on_click=lambda _: self.page.run_task(_pip_seek_relative(5.0)),
                ),
                ft.Container(width=16),
                ft.Icon(ft.Icons.ACCESS_TIME, size=16, color="#94A3B8"),
                pip_time_display,
                ft.Text(f"/ {_fmt_time(total_duration)}", size=12, color="#64748B"),
            ],
        )

        def _get_current_player_sec() -> float:
            """Ermittelt die aktuelle Abspielposition des PiP-Videos bzw. des Host-Players in Sekunden."""
            if pip_current_sec[0] > 0.0:
                return pip_current_sec[0]
            if entry_id is None:
                return 0.0
            entry = self._find_entry(entry_id)
            if not entry:
                return 0.0
            state = getattr(self, "_ensure_entry_player_state", lambda _ent: {})(entry)
            pos_ms = state.get("position_ms", 0)
            return float(pos_ms) / 1000.0

        def _save_history_snapshot() -> None:
            """Sichert den aktuellen Zustand der Schnittliste im Undo-Stack."""
            current_mode = str(mode_radio.value or "keep")
            snapshot: list[tuple[str, str]] = []
            for item in interval_data:
                snapshot.append((item["start_tf"].value, item["end_tf"].value))
            cut_history.append((current_mode, snapshot))
            undo_btn.disabled = len(cut_history) <= 1
            try:
                self.page.update()
            except Exception:
                pass

        def _undo_cut(_e: Any) -> None:
            """Stellt den vorherigen Zustand der Schnittliste aus dem Undo-Stack wieder her."""
            if len(cut_history) <= 1:
                trim_status_text.value = "Kein weiterer Schritt zum Rückgängigmachen."
                trim_status_text.color = ft.Colors.AMBER_400
                self.page.update()
                return
            cut_history.pop()
            prev_mode, prev_snapshot = cut_history[-1]
            mode_radio.value = prev_mode
            interval_data.clear()
            interval_rows_container.controls.clear()
            for s_val, e_val in prev_snapshot:
                _add_interval_row(s_val, e_val, push_history=False)
            if not interval_data:
                _add_interval_row("00:00", _fmt_time(total_duration) if total_duration > 0 else "00:00", push_history=False)
            undo_btn.disabled = len(cut_history) <= 1
            trim_status_text.value = "Letzter Schnitt-Schritt rückgängig gemacht."
            trim_status_text.color = ft.Colors.BLUE_400
            _update_timeline_visual()
            self.page.update()

        undo_btn = ft.OutlinedButton(
            content=ft.Row(
                spacing=4,
                tight=True,
                controls=[
                    ft.Icon(ft.Icons.UNDO, size=15, color="#F59E0B"),
                    ft.Text("[ ↶ Rückgängig (Undo) ]", size=11, color="#F59E0B", weight=ft.FontWeight.W_600),
                ],
            ),
            tooltip="Letzten Schnitt-Schritt rückgängig machen (Undo)",
            disabled=True,
            on_click=_undo_cut,
        )

        def _take_pos_for_active(field: str) -> None:
            """Übernimmt die aktuelle Abspielposition in das angegebene Feld (A/start oder B/end)."""
            sec = _get_current_player_sec()
            if not interval_data:
                _add_interval_row("00:00", _fmt_time(total_duration) if total_duration > 0 else "00:00")
            target_item = interval_data[-1]
            if field in ("start", "A"):
                mark_a_sec[0] = sec
                target_item["start_tf"].value = _fmt_time(sec)
                mark_a_text.value = f"A: {_fmt_time(sec)}"
                trim_status_text.value = f"Marke [A] (In-Point) gesetzt auf {_fmt_time(sec)}"
                trim_status_text.color = ft.Colors.BLUE_400
            else:
                mark_b_sec[0] = sec
                target_item["end_tf"].value = _fmt_time(sec)
                mark_b_text.value = f"B: {_fmt_time(sec)}"
                trim_status_text.value = f"Marke [B] (Out-Point) gesetzt auf {_fmt_time(sec)}"
                trim_status_text.color = ft.Colors.BLUE_400
            _update_timeline_visual()
            try:
                self.page.update()
            except Exception:
                pass

        mark_a_text = ft.Text("A: 00:00.000", size=11, weight=ft.FontWeight.BOLD, color="#38BDF8")
        mark_b_text = ft.Text("B: 00:00.000", size=11, weight=ft.FontWeight.BOLD, color="#F43F5E")

        mark_a_btn = ft.Button(
            content=ft.Row(
                spacing=5,
                tight=True,
                controls=[
                    ft.Icon(ft.Icons.START, size=16, color="#FFFFFF"),
                    ft.Text("[A] Start (I)", size=11, weight=ft.FontWeight.BOLD, color="#FFFFFF"),
                ],
            ),
            bgcolor="#0284C7",
            tooltip="Marke A (In-Point / Start) an aktueller Playhead-Position setzen",
            on_click=lambda _: _take_pos_for_active("A"),
        )

        mark_b_btn = ft.Button(
            content=ft.Row(
                spacing=5,
                tight=True,
                controls=[
                    ft.Icon(ft.Icons.STOP, size=16, color="#FFFFFF"),
                    ft.Text("[B] Ende (O)", size=11, weight=ft.FontWeight.BOLD, color="#FFFFFF"),
                ],
            ),
            bgcolor="#E11D48",
            tooltip="Marke B (Out-Point / Ende) an aktueller Playhead-Position setzen",
            on_click=lambda _: _take_pos_for_active("B"),
        )

        def _perform_instant_ab_cut(_e: Any) -> None:
            """Aktion 1: Schneidet exakt das Intervall A-B sofort als eigenständige Clip-Datei heraus."""
            if not interval_data:
                trim_status_text.value = "Keine Schnittmarken vorhanden."
                trim_status_text.color = ft.Colors.AMBER_400
                self.page.update()
                return
            target_item = interval_data[-1]
            try:
                s = _parse_time(target_item["start_tf"].value)
                e = _parse_time(target_item["end_tf"].value)
            except Exception as err:
                trim_status_text.value = f"Ungültige Zeitmarken: {err}"
                trim_status_text.color = ft.Colors.RED_400
                self.page.update()
                return

            if s >= e or s < 0:
                trim_status_text.value = "Marke A muss vor Marke B liegen (Dauer > 0)."
                trim_status_text.color = ft.Colors.RED_400
                self.page.update()
                return

            s_label = _fmt_time(s).replace(":", "m") + "s"
            e_label = _fmt_time(e).replace(":", "m") + "s"
            output_name = f"{source_path.stem}_clip_A_B_{s_label}_{e_label}{source_path.suffix}"
            output_file = source_path.parent / output_name
            counter = 1
            while output_file.exists():
                output_file = source_path.parent / f"{source_path.stem}_clip_A_B_{s_label}_{e_label}_{counter}{source_path.suffix}"
                counter += 1

            trim_status_text.value = f"Erstelle Sofort-Clip ({_fmt_time(s)} bis {_fmt_time(e)})... Bitte warten..."
            trim_status_text.color = ft.Colors.BLUE_400
            self.page.update()

            def _clip_worker() -> None:
                """FFmpeg-Stream-Copy für das einzelne A-B Intervall."""
                try:
                    ffmpeg_cmd = [
                        resolve_command("ffmpeg"),
                        "-y",
                        "-hide_banner",
                        "-loglevel", "error",
                        "-ss", f"{s:.3f}",
                        "-to", f"{e:.3f}",
                        "-i", str(source_path),
                        "-c", "copy",
                        str(output_file),
                    ]
                    res = run_supervised_process(ffmpeg_cmd, capture_output=True, text=True, timeout=60.0)
                    if res.returncode != 0 or not output_file.is_file() or output_file.stat().st_size <= 0:
                        raise RuntimeError(f"FFmpeg-Fehler ({res.returncode}): {res.stderr}")
                    trim_status_text.value = f"Sofort-Clip fertig! Gespeichert: {output_file.name}"
                    trim_status_text.color = ft.Colors.GREEN_400
                except Exception as ex:
                    trim_status_text.value = f"Fehler beim Erstellen des Clips: {ex}"
                    trim_status_text.color = ft.Colors.RED_400
                finally:
                    try:
                        self.page.update()
                    except Exception:
                        pass

            import threading
            threading.Thread(target=_clip_worker, daemon=True).start()

        def _add_ab_as_removal(_e: Any) -> None:
            """Aktion 2: Nimmt das aktuelle A-B Intervall als Ausschlussbereich in die Liste auf."""
            if not interval_data:
                return
            target_item = interval_data[-1]
            try:
                s = _parse_time(target_item["start_tf"].value)
                e = _parse_time(target_item["end_tf"].value)
            except Exception as err:
                trim_status_text.value = f"Ungültige Marken für Entfernen: {err}"
                trim_status_text.color = ft.Colors.RED_400
                self.page.update()
                return

            if s >= e or s < 0:
                trim_status_text.value = "Marke A muss vor Marke B liegen."
                trim_status_text.color = ft.Colors.RED_400
                self.page.update()
                return

            # Modus auf 'remove' setzen
            mode_radio.value = "remove"
            _save_history_snapshot()

            # Füge neue Zeile für den nächsten Schnittpunkt an
            _add_interval_row("00:00", _fmt_time(total_duration) if total_duration > 0 else "00:00", push_history=False)
            mark_a_sec[0] = None
            mark_b_sec[0] = None
            mark_a_text.value = "A: --:--"
            mark_b_text.value = "B: --:--"

            trim_status_text.value = f"Abschnitt {_fmt_time(s)} - {_fmt_time(e)} zur Entfernungsliste hinzugefügt. Bereit für nächsten Schnitt."
            trim_status_text.color = ft.Colors.GREEN_400
            _update_timeline_visual()
            self.page.update()

        instant_clip_btn = ft.Button(
            content=ft.Row(
                spacing=5,
                tight=True,
                controls=[
                    ft.Icon(ft.Icons.CONTENT_CUT, size=15, color="#FFFFFF"),
                    ft.Text("[ ✂ A-B Ausschneiden & Behalten (Sofort-Clip) ]", size=11, weight=ft.FontWeight.W_600, color="#FFFFFF"),
                ],
            ),
            bgcolor="#059669",
            tooltip="Speichert genau den Bereich von A bis B sofort als eigene Videodatei",
            on_click=_perform_instant_ab_cut,
        )

        remove_ab_btn = ft.Button(
            content=ft.Row(
                spacing=5,
                tight=True,
                controls=[
                    ft.Icon(ft.Icons.DELETE_SWEEP, size=15, color="#FFFFFF"),
                    ft.Text("[ ✖ A-B Löschen / Entfernen ]", size=11, weight=ft.FontWeight.W_600, color="#FFFFFF"),
                ],
            ),
            bgcolor="#DC2626",
            tooltip="Löscht den Bereich A-B aus dem Video (speichert Schnittliste im Hintergrund)",
            on_click=_add_ab_as_removal,
        )

        avidemux_control_row = ft.Row(
            spacing=8,
            alignment=ft.MainAxisAlignment.CENTER,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            wrap=True,
            controls=[
                mark_a_btn,
                mark_a_text,
                ft.Container(width=4),
                mark_b_btn,
                mark_b_text,
                ft.Container(width=10),
                instant_clip_btn,
                remove_ab_btn,
                undo_btn,
            ],
        )

        def _add_interval_row(init_start: str = "00:00", init_end: str | None = None, push_history: bool = True) -> None:
            """Fügt dem Schnittdialog eine neue Intervall-Eingabezeile hinzu."""
            if init_end is None:
                init_end = _fmt_time(total_duration) if total_duration > 0 else "00:00"

            start_tf = ft.TextField(
                label="Start (A)",
                value=init_start,
                dense=True,
                text_size=11,
                width=85,
            )
            end_tf = ft.TextField(
                label="Ende (B)",
                value=init_end,
                dense=True,
                text_size=11,
                width=85,
            )

            row_item: dict[str, Any] = {"start_tf": start_tf, "end_tf": end_tf}

            def _take_pos_start(_e: Any) -> None:
                """Übernimmt die aktuelle Abspielposition als Intervall-Start."""
                sec = _get_current_player_sec()
                start_tf.value = _fmt_time(sec)
                mark_a_sec[0] = sec
                mark_a_text.value = f"A: {_fmt_time(sec)}"
                _update_timeline_visual()
                self.page.update()

            def _take_pos_end(_e: Any) -> None:
                """Übernimmt die aktuelle Abspielposition als Intervall-Ende."""
                sec = _get_current_player_sec()
                end_tf.value = _fmt_time(sec)
                mark_b_sec[0] = sec
                mark_b_text.value = f"B: {_fmt_time(sec)}"
                _update_timeline_visual()
                self.page.update()

            def _remove_this_row(_e: Any) -> None:
                """Entfernt die ausgewählte Intervallzeile aus dem Dialog."""
                if len(interval_data) <= 1:
                    trim_status_text.value = "Mindestens ein Intervall muss vorhanden sein."
                    trim_status_text.color = ft.Colors.AMBER_400
                    self.page.update()
                    return
                _save_history_snapshot()
                interval_data.remove(row_item)
                interval_rows_container.controls.remove(row_ctrl)
                _update_timeline_visual()
                self.page.update()

            start_btn = ft.IconButton(
                icon=ft.Icons.START,
                tooltip="Start (A): Playhead-Position übernehmen",
                icon_size=16,
                icon_color="#38BDF8",
                on_click=_take_pos_start,
            )
            end_btn = ft.IconButton(
                icon=ft.Icons.STOP,
                tooltip="Ende (B): Playhead-Position übernehmen",
                icon_size=16,
                icon_color="#F43F5E",
                on_click=_take_pos_end,
            )
            delete_btn = ft.IconButton(
                icon=ft.Icons.DELETE_OUTLINE,
                tooltip="Dieses Intervall entfernen",
                icon_size=16,
                icon_color=ft.Colors.RED_400,
                on_click=_remove_this_row,
            )

            row_ctrl = ft.Row(
                spacing=4,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    start_tf,
                    start_btn,
                    end_tf,
                    end_btn,
                    delete_btn,
                ],
            )
            row_item["row_control"] = row_ctrl
            interval_data.append(row_item)
            interval_rows_container.controls.append(row_ctrl)
            if push_history:
                _save_history_snapshot()

        # Initial eine Zeile erzeugen und im Undo-Stack registrieren
        _add_interval_row(push_history=False)
        _save_history_snapshot()

        def _on_add_row_click(_e: Any) -> None:
            """Klick-Handler zum dynamischen Hinzufügen einer weiteren Schnittzeile."""
            _add_interval_row("00:00", _fmt_time(total_duration) if total_duration > 0 else "00:00")
            self.page.update()

        add_interval_btn = ft.OutlinedButton(
            content=ft.Row(
                spacing=4,
                tight=True,
                controls=[
                    ft.Icon(ft.Icons.ADD, size=14),
                    ft.Text("Weiteres Intervall hinzufügen", size=11),
                ],
            ),
            on_click=_on_add_row_click,
        )

        def _start_trim(_e: Any) -> None:
            """Validiert alle Schnittpunkte und startet den Trim-Worker-Thread."""
            raw_intervals: list[tuple[float, float]] = []
            for idx, item in enumerate(interval_data, start=1):
                try:
                    s = _parse_time(item["start_tf"].value)
                    e = _parse_time(item["end_tf"].value)
                except Exception as err:
                    trim_status_text.value = f"Intervall {idx}: Ungültige Zeitangabe ({err})"
                    trim_status_text.color = ft.Colors.RED_400
                    self.page.update()
                    return

                if s >= e or s < 0:
                    trim_status_text.value = f"Intervall {idx}: Anfang muss vor Ende liegen und >= 0 sein."
                    trim_status_text.color = ft.Colors.RED_400
                    self.page.update()
                    return
                raw_intervals.append((s, e))

            selected_mode = str(mode_radio.value or "keep")
            remove_intervals = calculate_remove_intervals(total_duration, raw_intervals, mode=selected_mode)

            if not remove_intervals and selected_mode == "keep" and raw_intervals:
                # Kein Abschnitt wird entfernt -> Alles behalten
                trim_status_text.value = "Die gewählten Abschnitte decken das gesamte Video ab."
                trim_status_text.color = ft.Colors.AMBER_400
                self.page.update()
                return

            output_name = f"{source_path.stem}_trimmed{source_path.suffix}"
            output_file = source_path.parent / output_name
            counter = 1
            while output_file.exists():
                output_file = source_path.parent / f"{source_path.stem}_trimmed_{counter}{source_path.suffix}"
                counter += 1

            trim_status_text.value = "Schneide Video verlustfrei (ffmpeg copy)... Bitte warten..."
            trim_status_text.color = ft.Colors.BLUE_400
            self.page.update()

            def _worker() -> None:
                """Führt das verlustfreie Schneiden via ffmpeg im Hintergrund aus."""
                try:
                    _trim_video_impl(source_path, output_file, remove_intervals)
                    trim_status_text.value = f"Fertig! Gespeichert: {output_file.name}"
                    trim_status_text.color = ft.Colors.GREEN_400
                except Exception as ex:
                    trim_status_text.value = f"Fehler beim Trimmen: {ex}"
                    trim_status_text.color = ft.Colors.RED_400
                finally:
                    try:
                        self.page.update()
                    except Exception:
                        pass

            import threading
            threading.Thread(target=_worker, daemon=True).start()

        # Visueller Timeline-Fortschrittsbalken mit Avidemux Farbbalken (Grün = behalten, Rot = entfernt, Breite 960 px)
        timeline_bar = ft.Container(
            width=960,
            height=18,
            bgcolor="#1E293B",
            border_radius=4,
            border=ft.Border.all(1, "#334155"),
            content=ft.Stack(controls=[]),
        )

        def _update_timeline_visual() -> None:
            """Aktualisiert die visuelle Darstellung der Schnittbereiche auf der Timeline (Avidemux Farbbalken)."""
            if total_duration <= 0:
                return
            markers: list[ft.Control] = []
            bar_w = 960.0
            cur_mode = str(mode_radio.value or "keep")

            # Hintergrundbalken: Bei "remove" ist standardmäßig alles grün (behalten), bei "keep" grau
            base_bg = "#065F46" if cur_mode == "remove" else "#334155"
            markers.append(
                ft.Container(
                    left=0,
                    top=0,
                    width=bar_w,
                    height=16,
                    border_radius=2,
                    bgcolor=base_bg,
                )
            )

            # Segmente zeichnen
            for item in interval_data:
                try:
                    s = _parse_time(item["start_tf"].value)
                    e = _parse_time(item["end_tf"].value)
                    s_pct = max(0.0, min(1.0, s / total_duration))
                    e_pct = max(0.0, min(1.0, e / total_duration))
                    if e_pct > s_pct:
                        left_pos = s_pct * bar_w
                        width_pos = max(3.0, (e_pct - s_pct) * bar_w)
                        # Im Modus "remove" sind die Intervalle rot (Ausschnitt), im Modus "keep" grün
                        segment_color = "#E11D48" if cur_mode == "remove" else "#10B981"
                        markers.append(
                            ft.Container(
                                left=left_pos,
                                top=1,
                                width=width_pos,
                                height=14,
                                border_radius=2,
                                bgcolor=segment_color,
                                tooltip=f"{'Entfernen' if cur_mode == 'remove' else 'Behalten'}: {_fmt_time(s)} - {_fmt_time(e)}",
                            )
                        )
                except Exception:
                    pass

            # Playhead-Nadel (weißer Strich)
            cur_head = pip_current_sec[0]
            if cur_head > 0:
                head_pct = max(0.0, min(1.0, cur_head / total_duration))
                markers.append(
                    ft.Container(
                        left=max(0.0, min(bar_w - 2.0, head_pct * bar_w)),
                        top=0,
                        width=2,
                        height=16,
                        bgcolor="#FFFFFF",
                    )
                )

            timeline_bar.content = ft.Stack(controls=markers)
            try:
                self.page.update()
            except Exception:
                pass

        def _open_in_avidemux(_e: Any) -> None:
            """Sucht nach installierten Avidemux-Pfaden auf Windows und startet das Video darin."""
            candidates = [
                Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "Avidemux 2.8 VC++ 64bits" / "avidemux.exe",
                Path(os.environ.get("ProgramFiles", "C:\\Program Files")) / "Avidemux" / "avidemux.exe",
                Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Avidemux" / "avidemux.exe",
            ]
            exe_path: Path | None = None
            for cand in candidates:
                if cand.is_file():
                    exe_path = cand
                    break
            if not exe_path:
                which_exe = shutil.which("avidemux") or shutil.which("avidemux.exe")
                if which_exe:
                    exe_path = Path(which_exe)

            actual_path = source_path
            if exe_path and exe_path.exists():
                try:
                    subprocess.Popen([str(exe_path), str(actual_path)])
                    self.status.value = f"In Avidemux geöffnet: {actual_path.name}"
                except Exception as ex:
                    self.status.value = f"Fehler beim Starten von Avidemux: {ex}"
            else:
                self.status.value = "Avidemux nicht gefunden. Bitte unter C:\\Program Files installieren."

            try:
                self.page.update()
            except Exception:
                pass

        # Manuelle Zeitkorrektur (kompakte Eingabezeile)
        manual_time_header = ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Row(
                    spacing=8,
                    controls=[
                        ft.Text("Manuelle Zeitkorrektur & Schnittintervalle:", size=11, weight=ft.FontWeight.BOLD, color="#94A3B8"),
                        mode_radio,
                    ],
                ),
                add_interval_btn,
            ],
        )

        manual_time_section = ft.Container(
            padding=ft.Padding.symmetric(horizontal=8, vertical=6),
            bgcolor="#0B132B",
            border_radius=6,
            border=ft.Border.all(1, "#1E293B"),
            content=ft.Column(
                spacing=6,
                tight=True,
                controls=[
                    manual_time_header,
                    interval_rows_container,
                ],
            ),
        )

        # Großes 960 px Videofenster mit 16:9 Aspect Ratio
        pip_video_container = ft.Container(
            content=pip_video,
            width=960,
            border_radius=6,
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            aspect_ratio=16 / 9,
            bgcolor=ft.Colors.BLACK,
        )

        # Rein vertikales Layout (Breite 980 px)
        dialog_content = ft.Container(
            width=980,
            content=ft.Column(
                tight=True,
                spacing=10,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text(f"Quelle: {source_path.name}", size=12, weight=ft.FontWeight.BOLD, no_wrap=True),
                            ft.Text(f"Gesamtdauer: {_fmt_time(total_duration)}", size=11, color="#94A3B8"),
                        ],
                    ),
                    pip_video_container,
                    pip_controls_row,
                    ft.Divider(height=1, color="#1E293B"),
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Text("Zeitleiste (Grün = behalten, Rot = entfernt, Weiß = Playhead):", size=10, weight=ft.FontWeight.BOLD, color="#94A3B8"),
                            ft.Text(f"{_fmt_time(total_duration)}", size=10, color="#64748B"),
                        ],
                    ),
                    timeline_bar,
                    avidemux_control_row,
                    manual_time_section,
                    trim_status_text,
                ],
            ),
        )

        trim_dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Avidemux-Style Video-Trimmer"),
            content=dialog_content,
            actions=[
                ft.TextButton("In Avidemux öffnen", icon=ft.Icons.OPEN_IN_NEW, on_click=_open_in_avidemux),
                ft.TextButton("Schließen", on_click=lambda _e: self._close_dialog()),
                ft.Button(
                    "Fertigstellen & Exportieren (Stream-Copy)",
                    on_click=_start_trim,
                    bgcolor="#059669",
                ),
            ],
        )
        _update_timeline_visual()
        self._show_dialog(trim_dialog)



