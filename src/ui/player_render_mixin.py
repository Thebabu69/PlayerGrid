from __future__ import annotations

import asyncio
import inspect
import os
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, cast  # cast hier sauber zusammengefasst
from urllib.parse import urlparse

import flet as ft
import flet_video as fv
import logging
from src.runtime.core import append_runtime_log
from src.player.stream_reconnect_manager import (
    claim_player_reconnect_task,
    release_player_reconnect_task,
)

logger = logging.getLogger(__name__)

# ==============================================================================
# HIER: Typ-Sicherheit für Pylance herstellen, ohne Zirkel-Bezüge zur Laufzeit!
# ==============================================================================
if TYPE_CHECKING:
    from src.player.player_grid import PlayerGridFlet


class PlayerRenderMixin:
    """Baut und verwaltet Playerkarten, Statusanzeigen, Overlays und Video-Aktionen.

    Aufgabe / Verantwortung:
        Stellt Methoden zur Konstruktion der Flet-Videokarten, Playback-Steuerung (Play/Pause/Mute/Seek),
        Auto-Recording- und Download-Aktionen, Status-Badges, Vollbild, Favoriten sowie
        Menü-Delegationen an den PlayerMenuBuilder bereit.
    """


    if TYPE_CHECKING:
        _capture_player_control_state: Any
        _coerce_position_ms: Any
        _display_download_dir: Any
        _download_status_text: Any
        _ensure_entry_player_state: Any
        _entry_needs_runtime_restore: Any
        _find_active_download: Any
        _find_download_job_for_path: Any
        _find_entry: Any
        _is_playback_only_source: Any
        _new_player_state: Any
        _normalize_player_volume: Any
        _on_player_card_hover: Any
        _on_player_video_load: Any
        _on_volume_slider_change: Any
        _open_roomcard_download_dialog: Any
        _open_roomcard_in_grid: Any
        _roomcards_process: Any
        _roomcards_web_port: Any
        _safe_video_pause: Any
        _safe_video_play: Any
        _save_app_settings: Any
        _stream_status_display: Any
        _update_grid_height: Any
        active_job: Any
        add_latest_recording: Any
        add_source_button: Any
        add_sources: Any
        app_settings: Any
        choose_download_directory: Any
        clear_completed_downloads: Any
        close_window: Any
        download_panel: Any
        download_prompt_on_complete_checkbox: Any
        downloads_menu_button: Any
        entries: Any
        file_menu_button: Any
        grid:Any
        grid_area:Any
        header_host: Any
        keep_auto_recording_now: Any
        load_latest_recordings: Any
        mute_all: Any
        open_file_dialog: Any
        open_file_history_dialog: Any
        open_history_dialog: Any
        open_link_dialog: Any
        open_multi_dialog: Any
        open_record_dialog: Any
        open_source_in_separate_window: Any
        page: Any
        pick_local_files: Any
        player_only_mode: Any
        recordings_menu_button: Any
        remove_source: Any
        roomcards_browser: Any
        roomcards_menu_button: Any
        source_history: Any
        url_history: Any
        file_history: Any
        set_cols: Any
        start_download_for_source: Any
        status: Any
        stop_all: Any
        stop_all_downloads: Any




    def _player_action_button(self, icon: Any, tooltip: str, on_click, icon_size: int = 18):
        """Erstellt eine einheitlich formatierte Aktionsschaltfläche für Player-Overlays.

        Input:
            icon (Any): Flet-Icon-Konstante für den Button.
            tooltip (str): Hilfetext für den Tooltip beim Hovern.
            on_click (Callable): Klick-Handler-Funktion.
            icon_size (int, optional): Größe des Icons in Pixeln. Standard ist 18.

        Was passiert:
            1. Erzeugt einen ft.IconButton mit abgerundetem Halbtransparent-Hintergrund.
            2. Weist Icon, Tooltip, Icongröße und Farbe zu.
            3. Bindet das on_click-Event an die übergebene Funktion.

        Output:
            ft.IconButton: Konfigurierter Flet-Icon-Button.
        """
        btn = ft.IconButton(
            tooltip=tooltip,
        )
        btn.icon = icon
        btn.icon_size = icon_size
        btn.icon_color = ft.Colors.WHITE
        btn.style = ft.ButtonStyle(
            padding=0,
            bgcolor=ft.Colors.with_opacity(0.45, ft.Colors.BLACK),
            shape=ft.RoundedRectangleBorder(radius=999),
        )
        btn.on_click = on_click
        return btn

    def _toggle_player_mute(self, entry_id: int):
        """Schaltet die Stummschaltung für einen spezifischen Player um.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.

        Was passiert:
            1. Sucht den Eintrag über entry_id und prüft das Video-Objekt.
            2. Invertiert den aktuellen Muted-Zustand im player_state.
            3. Setzt video.muted und passt video.volume unter Berücksichtigung der Master-Lautstärke an.
            4. Aktualisiert Lautsprecher-Icon, Detailansicht und führt page.update() aus.

        Output:
            None: Ändert den Tonstatus des Players direkt.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        video = entry.get("video")
        if video is None:
            return
        session = self._get_player_session(entry)
        player_state = self._capture_player_control_state(entry)
        new_muted = not bool(player_state.get("muted", False))
        label = entry.get("label") or "Quelle"
        self.status.value = f"{label}: {'stumm' if new_muted else 'Ton an'}."
        session.set_muted(new_muted)
        if not new_muted:
            saved_vol = float(player_state.get("saved_volume", 0.0) or 0.0)
            if saved_vol <= 0:
                saved_vol = float(player_state.get("volume", 100.0) or 100.0)
            card_slider = getattr(entry.get("card"), "player_volume_slider", None)
            if card_slider is not None:
                slider_ctrl = getattr(card_slider, "content", card_slider)
                slider_ctrl.value = saved_vol

        self._sync_player_mute_icon(entry)
        self._refresh_player_detail_entry(entry)
        self.page.update()

    def _audio_solo_player(self, entry_id: int) -> None:
        """Schaltet die Audio-Ausgabe exklusiv für diese Kachel an und alle anderen Kacheln stumm (Audio Solo).

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.

        Was passiert:
            1. Durchläuft alle aktiven Player-Einträge.
            2. Wenn ein Eintrag nicht entry_id entspricht: Stummschalten (video.muted = True, video.volume = 0.0).
            3. Der gewählte Eintrag (entry_id) wird lautgeschaltet (muted = False, Lautstärke wiederhergestellt).
            4. Synchronisiert alle Lautsprecher- und Audio-Indikatoren und führt page.update() aus.

        Output:
            None: Setzt die Audio-Führung im Grid neu.
        """
        target_entry = self._find_entry(entry_id)
        if not target_entry:
            return

        entries = getattr(self, "entries", None) or getattr(self, "player_entries", [])
        for e in entries:
            eid = e.get("id")
            video = e.get("video")
            st = self._ensure_entry_player_state(e)
            if eid == entry_id:
                # Gewählte Kachel: Entstummen
                st["muted"] = False
                saved_vol = float(st.get("saved_volume", 0.0) or 0.0)
                if saved_vol <= 0:
                    current_vol = float(st.get("volume", 0.0) or 0.0)
                    saved_vol = current_vol if current_vol > 0 else 100.0
                st["volume"] = saved_vol
                st["saved_volume"] = saved_vol
                if video is not None:
                    video.muted = False
                    master_vol = float(getattr(self, "app_settings", {}).get("master_volume", 100.0) if hasattr(self, "app_settings") and isinstance(self.app_settings, dict) else 100.0)
                    video.volume = (saved_vol * master_vol) / 100.0
                card_slider = getattr(e.get("card"), "player_volume_slider", None)
                if card_slider is not None:
                    slider_ctrl = getattr(card_slider, "content", card_slider)
                    slider_ctrl.value = saved_vol
            else:
                # Andere Kacheln: Stummschalten
                cur_vol = float(st.get("volume", 0.0) or 0.0)
                if cur_vol > 0:
                    st["saved_volume"] = cur_vol
                st["muted"] = True
                if video is not None:
                    video.muted = True
                    video.volume = 0.0

            self._sync_player_mute_icon(e)
            self._refresh_player_detail_entry(e)

        lbl = target_entry.get("label") or "Quelle"
        self.status.value = f"Audio-Solo: {lbl} aktiv (alle anderen stumm)."
        if hasattr(self, "page") and self.page:
            self.page.update()

    def _toggle_player_play_pause(self, entry_id: int):
        """Schaltet Wiedergabe und Pause für einen einzelnen Player um.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.

        Was passiert:
            1. Ermittelt den Player-Eintrag und dessen Video-Control.
            2. Invertiert das 'playing'-Flag im player_state und setzt 'user_paused'.
            3. Ruft nicht-blockierend _safe_video_play() bzw. _safe_video_pause() auf (via run_task).
            4. Aktualisiert Play/Pause-Icon, Detailstatus und stößt page.update() an.

        Output:
            None: Startet oder pausiert das Video.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        video = entry.get("video")
        if video is None:
            return
        session = self._get_player_session(entry)
        player_state = session.state()
        currently_playing = bool(player_state.get("playing", True))
        new_playing = not currently_playing
        player_state["playing"] = new_playing
        player_state["user_paused"] = not new_playing
        label = entry.get("label") or "Quelle"
        self.status.value = f"{label}: {'Wiedergabe gestartet' if new_playing else 'pausiert'}."
        try:
            if new_playing:
                if hasattr(self.page, "run_task"):
                    self.page.run_task(session.set_playing, True)
                else:
                    asyncio.get_running_loop().create_task(session.set_playing(True))
            else:
                if hasattr(self.page, "run_task"):
                    self.page.run_task(session.set_playing, False)
                else:
                    asyncio.get_running_loop().create_task(session.set_playing(False))
        except Exception:
            pass
        self._sync_player_play_pause_icon(entry)
        self._refresh_player_detail_entry(entry)
        self.page.update()

    def _on_player_video_ready(self, entry_id: int):
        """Wird aufgerufen, sobald das Video-Control initial geladen und wiedergabebereit ist.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.

        Was passiert:
            1. Löst den Callback _on_player_video_load() der Host-Instanz aus.
            2. Stellt sicher, dass Lautstärke- und Stummschaltungsstatus mit player_state übereinstimmen.
            3. Startet die Wiedergabe über _safe_video_play(), sofern playing auf True steht.
            4. Startet asynchron den Task _fetch_and_apply_video_duration() zur Laufzeit-Ermittlung.

        Output:
            None: Initialisiert den Wiedergabezustand des geladenen Videos.
        """
        self._on_player_video_load(entry_id)
        entry = self._find_entry(entry_id)
        if not entry:
            return
        video = entry.get("video")
        if video is None:
            return
        player_state = self._ensure_entry_player_state(entry)
        session = self._get_player_session(entry) if hasattr(self, "_get_player_session") else None
        if session is not None:
            if player_state.get("muted"):
                session.set_muted(True)
            else:
                session.set_volume(player_state.get("volume", 100.0))
            if player_state.get("playing", True):
                try:
                    if hasattr(self.page, "run_task"):
                        self.page.run_task(session.set_playing, True)
                    else:
                        asyncio.create_task(session.set_playing(True))
                except Exception:
                    pass
        else:
            if player_state.get("muted"):
                video.muted = True
                video.volume = 0.0
            else:
                video.muted = False
                video.volume = player_state.get("volume", 100.0)

            if player_state.get("playing", True):
                try:
                    if hasattr(self.page, "run_task"):
                        self.page.run_task(self._safe_video_play, video)
                    else:
                        self._safe_video_play(video)
                except Exception:
                    pass

        if hasattr(self.page, "run_task"):
            try:
                self.page.run_task(self._fetch_and_apply_video_duration, entry_id)
            except Exception:
                pass

    async def _fetch_and_apply_video_duration(self, entry_id: int):
        """Liest beim Start der Datei die Videodauer asynchron aus und aktualisiert die UI.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.

        Was passiert:
            1. Ermittelt den lokalen Dateipfad oder file://-Pfad des Eintrags.
            2. Versucht höchstens 3 Mal mit 1,5-Sekunden-Pausen die Dauer über
               video.get_duration() abzufragen.
            3. Nutzt bei Bedarf ffprobe (probe_duration) als Fallback für lokale Mediendateien.
            4. Aktualisiert duration_ms im player_state und passt die Zeitleiste via _update_player_card_progress_ui() an.

        Output:
            None: Trägt die Videolaufzeit in den Player-Status ein.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        player_state = self._ensure_entry_player_state(entry)
        dur_ms = self._coerce_position_ms(player_state.get("duration_ms", 0))
        if dur_ms > 0:
            return
        
        file_path = entry.get("file_path")
        if file_path and not isinstance(file_path, Path):
            try:
                file_path = Path(str(file_path))
            except Exception:
                file_path = None

        if not file_path:
            from src.runtime.sources import media_src_to_path
            src_val = str(entry.get("src") or entry.get("original_src") or "").strip()
            if src_val.startswith("file://"):
                file_path = media_src_to_path(src_val)
            else:
                try:
                    p_cand = Path(src_val)
                    if p_cand.exists() and p_cand.is_file():
                        file_path = p_cand
                except Exception:
                    pass
            if file_path:
                entry["file_path"] = file_path

        video = entry.get("video")
        is_local = bool(file_path) or str(entry.get("src", "")).startswith("file://")
        
        is_growing = False
        if isinstance(file_path, Path):
            if ".part" in file_path.name:
                is_growing = True
            else:
                find_job = getattr(self, "_find_download_job_for_path", None)
                if callable(find_job) and find_job(file_path) is not None:
                    is_growing = True

        # Für lokale Dateien: höchstens drei Versuche, danach genau ein ffprobe-Fallback.
        max_attempts = 3 if is_local else 1
        for attempt in range(max_attempts):
            if attempt > 0:
                await asyncio.sleep(1.5)
                entry = self._find_entry(entry_id)
                if not entry:
                    return
                player_state = self._ensure_entry_player_state(entry)
                dur_ms = self._coerce_position_ms(player_state.get("duration_ms", 0))
                if not is_growing and dur_ms > 0:
                    self._update_player_card_progress_ui(entry)
                    return
                video = entry.get("video")
            
            if video:
                try:
                    get_dur = getattr(video, "get_duration", None)
                    if callable(get_dur):
                        res = get_dur()
                        if inspect.isawaitable(res):
                            dur = await res
                        else:
                            dur = res
                        dur_ms = self._coerce_position_ms(dur)
                        if dur_ms > 0:
                            break
                except Exception:
                    pass

        # Fallback: ffprobe für lokale Datei
        if dur_ms <= 0 and isinstance(file_path, Path) and file_path.is_file():
            try:
                from src.runtime.video_trim import probe_duration
                sec = await asyncio.to_thread(probe_duration, file_path)
                if sec > 0:
                    dur_ms = int(sec * 1000)
            except Exception:
                pass

        if dur_ms > 0:
            entry = self._find_entry(entry_id)
            if not entry:
                return
            player_state = self._ensure_entry_player_state(entry)
            prev_dur = player_state.get("duration_ms", 0)
            if dur_ms >= prev_dur:
                player_state["duration_ms"] = dur_ms
            self._update_player_card_progress_ui(entry)

    def _refresh_growing_entry_duration(self, entry: dict[str, Any], file_path: Path) -> None:
        """Startet einmalig pro Slot den Duration-Monitor für eine aktiv wachsende Aufnahmedatei.

        Input:
            entry (dict[str, Any]): Player-Eintrags-Dictionary.
            file_path (Path): Dateipfad zur aktuell geschriebenen Datei (.part oder fertige Zieldatei).

        Was passiert:
            1. Prüft, ob bereits ein aktiver Monitor-Task läuft, und bricht bei aktivem Task ab.
            2. Startet über page.run_task die asynchrone Schleife _monitor_growing_duration().
            3. Speichert das Task-Handle in entry['_growing_monitor_task'].

        Output:
            None: Registriert den Hintergrundtask zur Laufzeitüberwachung.
        """
        task = entry.get("_growing_monitor_task")
        if task is not None:
            try:
                if not task.done():
                    return
            except Exception:
                return
        run_task = getattr(self.page, "run_task", None)
        if not callable(run_task):
            return
        try:
            task = run_task(
                self._monitor_growing_duration, entry.get("id")
            )
            entry["_growing_monitor_task"] = task
            session = self._get_player_session(entry)
            own_task = getattr(session, "own_task", None)
            if callable(own_task):
                own_task(task)
        except Exception:
            entry["_growing_monitor_task"] = None

    def _on_player_video_complete(self, entry_id: int) -> None:
        """Wird aufgerufen, wenn libmpv das vorläufige Dateiende (EOF) erreicht.

        Falls es sich um eine aktiv wachsende Aufnahmedatei (.partN oder aktiver Job) handelt
        und der Nutzer nicht manuell pausiert hat, wird das transiente EOF automatisch durch
        einen kurzen Re-Seek + Play überwunden.
        """
        entry = self._find_entry(entry_id)
        if not entry or entry.get("stream_ended"):
            return
        player_state = self._ensure_entry_player_state(entry)
        if bool(player_state.get("user_paused", False)):
            return
        file_path = entry.get("file_path")
        find_job = getattr(self, "_find_download_job_for_path", None)
        dl_job = find_job(file_path) if (callable(find_job) and isinstance(file_path, Path)) else None
        active_dl_running = bool(entry.get("active_download_id")) or (
            dl_job is not None and dl_job.get("returncode") is None and not dl_job.get("stop_requested")
        )

        # Wenn der Stream offline ist oder Download beendet: Prüfen, ob noch ein Folgesegment (.part(N+1)) existiert
        if not active_dl_running and isinstance(file_path, Path):
            next_part_fn = getattr(self, "_next_part_file", None)
            if callable(next_part_fn):
                next_part = next_part_fn(file_path)
                if next_part is not None and next_part.exists():
                    try:
                        if next_part.stat().st_size > 0:
                            entry["file_path"] = next_part
                            entry["src"] = next_part.as_uri()
                            entry["playback_src"] = next_part.as_uri()
                            player_state["position_ms"] = 0
                            player_state["duration_ms"] = 0
                            video = entry.get("video")
                            if video is not None:
                                import flet_video as fv
                                video.autoplay = True
                                video.playlist = [fv.VideoMedia(next_part.as_uri())]
                            return
                    except OSError:
                        pass

            stream_status = self._ensure_entry_stream_status(entry)
            current_state = str(stream_status.get("state") or "").strip().lower()
            is_stream_dead = bool(entry.get("stream_offline")) or current_state in {"ended", "offline", "private", "password", "interrupted"}

            if is_stream_dead:
                # Keine weiteren Parts und Stream offline/beendet: Aufnahme ist komplett bis zum Ende abgespielt
                player_state["playing"] = False
                player_state["user_paused"] = True
                entry["stream_ended"] = True
                cancel_mon = getattr(self, "_cancel_growing_monitor", None)
                if callable(cancel_mon):
                    cancel_mon(entry)
                self._sync_player_play_pause_icon(entry)
                self._refresh_player_detail_entry(entry)
                status_overlay = entry.get("status_overlay")
                status_overlay_text = entry.get("status_overlay_text")
                if status_overlay is not None and status_overlay_text is not None:
                    import flet as ft
                    status_overlay_text.value = "STREAM BEENDET"
                    status_overlay.visible = True
                    status_overlay.bgcolor = ft.Colors.with_opacity(0.80, ft.Colors.BLACK)
                if hasattr(self, "page") and self.page and getattr(self, "_active_dialog", None) is None:
                    try:
                        self.page.update()
                    except Exception:
                        pass
                return

        still_growing = active_dl_running
        if not still_growing:
            stream_status = self._ensure_entry_stream_status(entry)
            current_state = str(stream_status.get("state") or "").strip().lower()
            is_stream_dead = bool(entry.get("stream_offline")) or current_state in {"ended", "offline", "private", "password", "interrupted"}
            if is_stream_dead:
                # Aufnahme-Dateiende erreicht und Stream ist bereits offline: Wiedergabe geordnet beenden
                if entry.get("_stream_end_event_handled"):
                    return
                entry["_stream_end_event_handled"] = True
                player_state["playing"] = False
                player_state["user_paused"] = True
                entry["stream_ended"] = True
                cancel_mon = getattr(self, "_cancel_growing_monitor", None)
                if callable(cancel_mon):
                    cancel_mon(entry)
                session = self._get_player_session(entry) if hasattr(self, "_get_player_session") else None
                if session is not None:
                    run_task = getattr(getattr(self, "page", None), "run_task", None)
                    if callable(run_task):
                        run_task(session.stop)
                    else:
                        try:
                            import asyncio
                            asyncio.create_task(session.stop())
                        except (RuntimeError, TypeError):
                            pass
                else:
                    video = entry.get("video")
                    if video is not None:
                        run_task = getattr(getattr(self, "page", None), "run_task", None)
                        if callable(run_task):
                            run_task(self._safe_video_stop, video)
                        else:
                            try:
                                import asyncio
                                asyncio.create_task(self._safe_video_stop(video))
                            except (RuntimeError, TypeError):
                                pass
                self._sync_player_play_pause_icon(entry)
                self._refresh_player_detail_entry(entry)
                status_overlay = entry.get("status_overlay")
                status_overlay_text = entry.get("status_overlay_text")
                if status_overlay is not None and status_overlay_text is not None:
                    import flet as ft
                    status_overlay_text.value = "STREAM BEENDET"
                    status_overlay.visible = True
                    status_overlay.bgcolor = ft.Colors.with_opacity(0.80, ft.Colors.BLACK)
                if hasattr(self, "page") and self.page and getattr(self, "_active_dialog", None) is None:
                    try:
                        self.page.update()
                    except Exception:
                        pass
            return
        run_task = getattr(self.page, "run_task", None) if hasattr(self, "page") and self.page else None
        if callable(run_task):
            try:
                run_task(self._resume_growing_video_after_eof, entry_id)
            except Exception:
                pass

    async def _resume_growing_video_after_eof(self, entry_id: int) -> None:
        """Überwindet ein transientes Demuxer-EOF einer wachsenden Datei durch Seek auf die aktuelle Position + Play."""
        entry = self._find_entry(entry_id)
        if not entry or entry.get("stream_ended"):
            return
        player_state = self._ensure_entry_player_state(entry)
        if bool(player_state.get("user_paused", False)) or bool(player_state.get("is_seeking", False)):
            return
        video = entry.get("video")
        if video is None:
            return
        pos_ms = max(0, int(player_state.get("position_ms", 0) or 0))
        try:
            seek_fn = getattr(video, "seek", None)
            if callable(seek_fn) and pos_ms > 0:
                res = seek_fn(pos_ms)
                if inspect.isawaitable(res):
                    await res
        except Exception:
            pass
        play_succeeded = False
        try:
            res = self._safe_video_play(video)
            if inspect.isawaitable(res):
                res = await res
            play_succeeded = res is not False
        except Exception:
            play_succeeded = False
        now_dt = datetime.now()
        player_state["playing"] = play_succeeded
        if play_succeeded:
            player_state["stalled_since"] = None
            player_state["last_progress_at"] = now_dt
        self._sync_player_play_pause_icon(entry)

    async def _monitor_growing_duration(self, entry_id: int, interval: float = 2.0):
        """Fragt periodisch die Dauer der wachsenden Aufnahme ab, solange der Download läuft.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.
            interval (float, optional): Abfrageintervall in Sekunden. Standard ist 2.0.

        Was passiert:
            1. Überprüft in einer Schleife, ob der Download noch aktiv wächst (.part-Datei oder aktiver Job).
            2. Fragt die Dauer über get_duration() oder ffprobe (probe_growing_duration) ab.
            3. Schreibt steigende Laufzeiten in player_state['duration_ms'] und aktualisiert den Progress-Slider.
            4. Überwindet bei Bedarf ein transientes Demuxer-EOF der wachsenden Datei automatisch.
            5. Beendet die Schleife bei Shutdown, geschlossener Kachel oder beendetem Download.

        Output:
            None: Aktualisiert fortlaufend die Timeline der Aufnahme.
        """
        from src.player.media_utils import probe_growing_duration

        while not getattr(self, "_shutdown_started", False):
            entry = self._find_entry(entry_id)
            if not entry:
                return
            file_path = entry.get("file_path")
            if not isinstance(file_path, Path):
                return
            find_job = getattr(self, "_find_download_job_for_path", None)
            still_growing = ".part" in file_path.name or (
                callable(find_job) and find_job(file_path) is not None
            )
            dur_ms = 0
            video = entry.get("video")
            get_dur = getattr(video, "get_duration", None) if video else None
            if callable(get_dur):
                try:
                    res = get_dur()
                    if inspect.isawaitable(res):
                        res = await asyncio.wait_for(res, timeout=0.5)
                    dur_ms = self._coerce_position_ms(res)
                except Exception:
                    dur_ms = 0
            player_state = self._ensure_entry_player_state(entry)
            if dur_ms <= int(player_state.get("duration_ms", 0) or 0):
                # Schnelle Dauer-Ermittlung: aktive Jobs haben started_at / duration_seconds
                active_job = find_job(file_path) if callable(find_job) else None
                if active_job and active_job.get("started_at"):
                    elapsed = max(0.0, (datetime.now() - active_job["started_at"]).total_seconds())
                    if elapsed > 0:
                        dur_ms = int(elapsed * 1000)
                else:
                    sec = await asyncio.to_thread(probe_growing_duration, file_path)
                    if sec > 0:
                        dur_ms = int(sec * 1000)
            entry = self._find_entry(entry_id)
            if not entry:
                return
            player_state = self._ensure_entry_player_state(entry)
            if dur_ms > int(player_state.get("duration_ms", 0) or 0):
                player_state["duration_ms"] = dur_ms
                self._update_player_card_progress_ui(entry)
            if (
                still_growing
                and not entry.get("stream_ended")
                and not bool(player_state.get("user_paused", False))
                and not bool(player_state.get("is_seeking", False))
            ):
                pos_ms = int(player_state.get("position_ms", 0) or 0)
                cur_dur_ms = int(player_state.get("duration_ms", 0) or 0)
                needs_eof_resume = not bool(player_state.get("playing", True))
                if not needs_eof_resume and video is not None:
                    is_comp = getattr(video, "is_completed", None)
                    if callable(is_comp):
                        try:
                            comp_res = is_comp()
                            if inspect.isawaitable(comp_res):
                                comp_res = await asyncio.wait_for(comp_res, timeout=1.0)
                            if bool(comp_res):
                                needs_eof_resume = True
                        except Exception:
                            pass
                if needs_eof_resume and (cur_dur_ms <= 0 or cur_dur_ms > pos_ms + 500):
                    await self._resume_growing_video_after_eof(entry_id)
            if not still_growing:
                return
            await asyncio.sleep(interval)

    def _on_player_video_duration_change(self, entry_id: int, data: Any):
        """Event-Handler für Daueränderungen des Video-Controls.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.
            data (Any): Rohdaten der Dauer vom flet_video Control.

        Was passiert:
            1. Sucht den betroffenen Player-Eintrag.
            2. Wandelt data mittels _coerce_position_ms() in Millisekunden um.
            3. Schreibt positive Werte in player_state['duration_ms'].
            4. Aktualisiert die Zeitleiste über _update_player_card_progress_ui().

        Output:
            None: Aktualisiert die Zeitanzeige der Playerkarte.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        dur_ms = self._coerce_position_ms(data)
        if dur_ms > 0:
            player_state = self._ensure_entry_player_state(entry)
            player_state["duration_ms"] = dur_ms
            self._update_player_card_progress_ui(entry)

    def _on_player_video_position_change(self, entry_id: int, data: Any):
        """Event-Handler für Positionsänderungen während der Videowiedergabe.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.
            data (Any): Rohdaten der aktuellen Position vom Video-Control.

        Was passiert:
            1. Konvertiert data in Millisekunden und validiert den Wert.
            2. Aktualisiert player_state['position_ms'] und setzt Zeitstempel für Fortschritt (Stall-Erkennung).
            3. Liest gegebenenfalls eingebettete Dauerinformationen aus JSON-Payloads aus.
            4. Ruft _update_player_card_progress_ui() auf, sofern der Nutzer nicht aktiv spult.

        Output:
            None: Hält Fortschritt und Position aktuell.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        pos_ms = self._coerce_position_ms(data)
        if pos_ms >= 0:
            player_state = self._ensure_entry_player_state(entry)
            if not player_state.get("is_seeking"):
                prev_pos = player_state.get("position_ms", 0)
                player_state["position_ms"] = pos_ms
                if pos_ms > prev_pos:
                    from datetime import datetime
                    player_state["last_progress_at"] = datetime.now()
                    player_state["stalled_since"] = None
                if isinstance(data, (dict, str)):
                    parsed_data = data
                    if isinstance(data, str) and data.startswith("{") and data.endswith("}"):
                        try:
                            import json
                            parsed_data = json.loads(data)
                        except Exception:
                            pass
                    if isinstance(parsed_data, dict):
                        dur_val = parsed_data.get("duration") or parsed_data.get("duration_ms") or parsed_data.get("dur")
                        if dur_val is not None:
                            dur_ms = self._coerce_position_ms(dur_val)
                            if dur_ms > 0:
                                player_state["duration_ms"] = dur_ms
                self._update_player_card_progress_ui(entry)

    def _reload_player_source(self, entry_id: int):
        """Lädt die Quelle neu (inklusive Re-Resolution frischer Master-Playlists).

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.

        Was passiert:
            1. Ruft _reconnect_player_source(entry_id, is_reload=True) auf.

        Output:
            None: Stößt das Neuladen an.
        """
        if self._player_reconnect_in_progress(entry_id):
            return
        entry = self._find_entry(entry_id)
        if entry is not None:
            session = self._get_player_session(entry)
            request_reload = getattr(session, "request_reload", None)
            if callable(request_reload) and request_reload():
                return
        self._reconnect_player_source(entry_id, is_reload=True)

    def _player_reconnect_in_progress(self, entry_id: int) -> bool:
        entry = self._find_entry(entry_id)
        if entry is None:
            return False
        stream_status = entry.get("stream_status")
        if isinstance(stream_status, dict) and stream_status.get("check_running"):
            return True
        task = self.__dict__.get("_player_reconnect_tasks", {}).get(entry_id)
        return task is not None and not task.done()

    def _cancel_player_reconnect_tasks(self, entry_id: int) -> None:
        """Bricht Reloads und Reconnects ab, bevor die zugehörige Kachel entfernt wird."""
        for task_group in ("_player_source_reload_tasks", "_stream_reconnect_tasks"):
            task = self.__dict__.get(task_group, {}).get(entry_id)
            if task is not None and not task.done():
                task.cancel()

    def _reconnect_player_source(self, entry_id: int, is_reload: bool = False):
        """Löst den Stream asynchron im Hintergrund neu auf und verbindet den Player ohne GUI-Freeze.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.
            is_reload (bool, optional): Kennzeichnet, ob es sich um einen Reload handelt. Standard ist False.

        Was passiert:
            1. Prüft die Verfügbarkeit von page.run_task.
            2. Übergibt bei vorhandener Task-Queue an _async_reconnect_source_task().
            3. Fällt andernfalls synchron auf _sync_reconnect_player_source() zurück.

        Output:
            None: Startet den Neuverbindungsvorgang.
        """
        if self._player_reconnect_in_progress(entry_id):
            return
        entry = self._find_entry(entry_id)
        if entry is not None:
            entry.pop("_stream_end_event_handled", None)
        run_task = getattr(self.page, "run_task", None) if hasattr(self, "page") else None
        if callable(run_task):
            try:
                run_task(self._async_reconnect_source_task, entry_id, is_reload)
                return
            except Exception:
                pass
        self._sync_reconnect_player_source(entry_id, is_reload)

    async def _async_reconnect_source_task(self, entry_id: int, is_reload: bool = False):
        """Asynchroner Reconnect-/Reload-Task auf dem Flet-Eventloop mit Concurrency-Limiter.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.
            is_reload (bool, optional): Unterscheidet zwischen Reload und Reconnect. Standard ist False.

        Was passiert:
            1. Setzt Statusmeldung und Stream-Status auf 'checking'.
            2. Löst bei Web-Streams über den Semaphore resolve_room_playback_source() mit 8s Timeout auf.
            3. Aktualisiert Playback-Quelle, setzt Position auf 0 und weist video.playlist neu zu.
            4. Aktualisiert Statusmeldung und Detailansicht auf der Page.

        Output:
            None: Aktualisiert das Video-Control mit der frischen Playlist.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        video = entry.get("video")
        if video is None:
            return

        if self._player_reconnect_in_progress(entry_id):
            return
        tasks = self.__dict__.setdefault("_player_source_reload_tasks", {})
        current_task = asyncio.current_task()
        existing_task = tasks.get(entry_id)
        if existing_task is not None and not existing_task.done():
            return
        if current_task is not None and not claim_player_reconnect_task(
            self, entry_id, current_task
        ):
            return
        if current_task is not None:
            tasks[entry_id] = current_task

        label = entry.get("label") or "Quelle"
        action_name = "Lade neu..." if is_reload else "Verbinde neu..."
        done_name = "Player neu geladen." if is_reload else "Neu verbunden."
        stream_status = entry.get("stream_status")

        try:
            if current_task is not None:
                get_session = getattr(self, "_get_player_session", None)
                if callable(get_session):
                    session = get_session(entry)
                    own_task = getattr(session, "own_task", None)
                    if callable(own_task):
                        own_task(current_task)
            if hasattr(self, "status") and self.status:
                self.status.value = f"{label}: {action_name}"
            if isinstance(stream_status, dict):
                stream_status["state"] = "checking"
                stream_status["check_running"] = True
            self._refresh_player_detail_entry(entry)
            if hasattr(self, "page") and self.page:
                try:
                    self.page.update()
                except Exception:
                    pass

            orig_src = entry.get("original_src") or entry.get("src")
            fresh_src = orig_src
            if isinstance(orig_src, str) and orig_src.startswith(("http://", "https://")):
                sem = self._get_reconnect_semaphore()
                async with sem:
                    try:
                        from src.player.room_playback import resolve_room_playback_source

                        fresh_src = await asyncio.wait_for(
                            asyncio.to_thread(resolve_room_playback_source, orig_src),
                            timeout=8.0,
                        )
                    except Exception as exc:
                        logger.warning(
                            "Reconnect-Resolution fehlgeschlagen fuer %s: %s",
                            label,
                            exc,
                        )
                        fresh_src = orig_src

            if self._find_entry(entry_id) is not entry or entry.get("video") is not video:
                return

            entry["src"] = fresh_src
            entry["playback_src"] = fresh_src
            entry["last_playlist_refresh_size"] = None
            player_state = self._ensure_entry_player_state(entry)
            player_state["position_ms"] = 0
            player_state["duration_ms"] = 0
            player_state["playing"] = False
            player_state["stalled_since"] = None
            from datetime import datetime

            player_state["last_progress_at"] = datetime.now()
            try:
                video.autoplay = True
                video.playlist = [fv.VideoMedia(fresh_src)]
                # Flet Video does not reliably push a playlist replacement
                # to the native client after a failed/ended live session.
                # Explicitly update before play so the bridge receives the
                # new HLS source instead of continuing to render the old
                # black/spinner session.
                update_video = getattr(video, "update", None)
                if callable(update_video):
                    update_video()
                play_fn = getattr(self, "_safe_video_play", None)
                if callable(play_fn):
                    play_result = await play_fn(video)
                    if play_result is False:
                        raise RuntimeError("video.play() failed after source reload")
                else:
                    raise RuntimeError("Video-Control does not expose safe play")
                player_state["playing"] = True
            except Exception as e:
                logger.warning("Video-Playlist-Update fehlgeschlagen fuer %s: %s", label, e)
                player_state["playing"] = False
                player_state["user_paused"] = True

            if self._find_entry(entry_id) is not entry or entry.get("video") is not video:
                return
            if hasattr(self, "status") and self.status:
                self.status.value = f"{label}: {done_name}"
            self._refresh_player_detail_entry(entry)
            if hasattr(self, "page") and self.page:
                try:
                    self.page.update()
                except Exception:
                    pass
        finally:
            if current_task is not None and tasks.get(entry_id) is current_task:
                tasks.pop(entry_id, None)
            if isinstance(stream_status, dict):
                stream_status["check_running"] = False
            if current_task is not None:
                release_player_reconnect_task(self, entry_id, current_task)

    def _sync_reconnect_player_source(self, entry_id: int, is_reload: bool = False):
        """Synchroner Fallback für Reconnect/Reload (z. B. in Unit-Tests).

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.
            is_reload (bool, optional): Kennzeichnet Neuladen vs. Wiederverbinden. Standard ist False.

        Was passiert:
            1. Löst die Stream-Quelle synchron via resolve_room_playback_source() auf.
            2. Weist die aufgelöste URL der Playlist des Video-Controls zu und aktiviert autoplay.
            3. Setzt Position auf 0 und playing auf True.
            4. Aktualisiert Status und Details in der Benutzeroberfläche.

        Output:
            None: Synchroner Neuverbindungsablauf.
        """
        if self._player_reconnect_in_progress(entry_id):
            return
        entry = self._find_entry(entry_id)
        if not entry:
            return
        video = entry.get("video")
        if video is None:
            return
        append_runtime_log(
            "player",
            "sync_reload_started",
            entry_id=entry_id,
            label=entry.get("label") or "Quelle",
            is_reload=is_reload,
        )
        orig_src = entry.get("original_src") or entry.get("src")
        fresh_src = orig_src
        if isinstance(orig_src, str) and orig_src.startswith(("http://", "https://")):
            try:
                from src.player.room_playback import resolve_room_playback_source
                fresh_src = resolve_room_playback_source(orig_src)
            except Exception:
                fresh_src = orig_src

        entry["src"] = fresh_src
        entry["playback_src"] = fresh_src
        entry["last_playlist_refresh_size"] = None
        player_state = self._ensure_entry_player_state(entry)
        player_state["position_ms"] = 0
        player_state["duration_ms"] = 0
        player_state["playing"] = False
        try:
            video.autoplay = True
            video.playlist = [fv.VideoMedia(fresh_src)]
            update_video = getattr(video, "update", None)
            if callable(update_video):
                update_video()
            play_result = video.play()
            play_completed = True
            if inspect.isawaitable(play_result):
                try:
                    asyncio.get_running_loop()
                except RuntimeError:
                    asyncio.run(play_result)
                else:
                    # This fallback is called synchronously, so an async
                    # bridge cannot be confirmed before returning.
                    asyncio.create_task(play_result)
                    play_completed = False
            player_state["playing"] = play_completed
            if not play_completed:
                player_state["user_paused"] = True
            append_runtime_log(
                "player",
                "sync_reload_playlist_played",
                entry_id=entry_id,
                label=entry.get("label") or "Quelle",
                source_reset=True,
            )
        except Exception as e:
            logger.warning("Video-Playlist-Update fehlgeschlagen: %s", e)
            append_runtime_log(
                "player",
                "sync_reload_playlist_failed",
                entry_id=entry_id,
                label=entry.get("label") or "Quelle",
                error_type=type(e).__name__,
                error=str(e),
            )
            player_state["playing"] = False
            player_state["user_paused"] = True

        label = entry.get("label") or "Quelle"
        done_name = "Player neu geladen." if is_reload else "Neu verbunden."
        if hasattr(self, "status") and self.status:
            self.status.value = f"{label}: {done_name}"
        self._refresh_player_detail_entry(entry)
        if hasattr(self, "page") and self.page:
            try:
                self.page.update()
            except Exception:
                pass

    def _duplicate_player_source(self, entry_id: int):
        """Erstellt eine Kopie der Quelle des gewählten Players und fügt sie als neue Karte hinzu.

        Input:
            entry_id (int): Eindeutige ID des zu duplizierenden Player-Eintrags.

        Was passiert:
            1. Sucht den Player-Eintrag über entry_id.
            2. Liest die ursprüngliche Quelle (original_src oder src) aus.
            3. Übergibt die gefundene Quelle an self.add_sources().

        Output:
            None: Erzeugt eine neue Playerkarte mit derselben Quelle.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        source = entry.get("original_src") or entry.get("src")
        if not isinstance(source, str) or not source:
            return
        self.add_sources([source])

    def _entry_open_folder_path(self, entry: dict[str, Any]) -> Path | None:
        """Ermittelt das übergeordnete Verzeichnis einer Quelldatei oder einer aktiven Aufnahme.

        Input:
            entry (dict[str, Any]): Player-Eintrags-Dictionary.

        Was passiert:
            1. Prüft 'file_path' auf ein vorhandenes Path-Objekt und gibt dessen Ordner zurück.
            2. Prüft 'original_src' und 'src' auf file://-URIs und konvertiert sie zu Dateipfaden.
            3. Sucht alternativ nach aktiven Download-Jobs und liest output_file.parent aus.

        Output:
            Path | None: Übergeordneter Ordnerpfad oder None, wenn kein lokaler Pfad ermittelbar ist.
        """
        from src.player.media_utils import media_src_to_path

        file_path = entry.get("file_path")
        if isinstance(file_path, Path):
            return file_path.parent
        original_src = entry.get("original_src")
        if isinstance(original_src, str) and original_src.startswith("file:///"):
            p = media_src_to_path(original_src)
            if p is not None:
                return p.parent
        source = entry.get("src")
        if isinstance(source, str) and source.startswith("file:///"):
            p = media_src_to_path(source)
            if p is not None:
                return p.parent
        active_job = self._find_active_download(str(original_src or source or ""))
        output_file = active_job.get("output_file") if active_job else None
        if isinstance(output_file, Path):
            return output_file.parent
        return None

    def _open_player_source_folder(self, entry_id: int):
        """Öffnet den Speicherordner der Quelle im System-Dateimanager.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.

        Was passiert:
            1. Ermittelt den Zielordner über _entry_open_folder_path().
            2. Öffnet den Ordner unter Windows mittels os.startfile().
            3. Fängt Zugriffsfehler ab und setzt die Statusmeldung der Benutzeroberfläche.

        Output:
            None: Öffnet den Windows-Explorer und aktualisiert die Statuszeile.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        folder = self._entry_open_folder_path(entry)
        if folder is None:
            self.status.value = "Kein Ordner für diese Quelle verfügbar."
            self.page.update()
            return
        try:
            os.startfile(str(folder))  # type: ignore[attr-defined]
        except (AttributeError, OSError) as exc:
            self.status.value = f"Ordner konnte nicht geöffnet werden: {exc}"
            self.page.update()
            return
        self.status.value = f"Ordner geöffnet: {folder}"
        self.page.update()

    def _on_player_card_scroll(self, event: Any, entry_id: int) -> None:
        """Regelt die Lautstärke per Mausrad über der Player-Karte in 5%-Schritten.

        Input:
            event (Any): Flet-Scroll-Event mit scroll_delta_y.
            entry_id (int): Eindeutige ID des Player-Eintrags.

        Was passiert:
            1. Liest scroll_delta_y aus dem Event aus (bricht bei 0 ab).
            2. Bestimmt die Schrittweite (-5% beim Scrollen nach unten, +5% nach oben).
            3. Ruft _adjust_player_volume() mit der errechneten Änderung auf.

        Output:
            None: Passt die Einzellautstärke des Slots an.
        """
        scroll_delta = getattr(event, "scroll_delta_y", 0.0) or 0.0
        if scroll_delta == 0.0:
            return
        delta = -5.0 if scroll_delta > 0 else 5.0
        adjust_vol = getattr(self, "_adjust_player_volume", None)
        if callable(adjust_vol):
            adjust_vol(entry_id, delta)

    def _step_player_speed(self, entry_id: int, step: float) -> None:
        """Erhöht oder verringert das Wiedergabetempo in Schritten (z.B. +0.25x oder -0.25x).

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.
            step (float): Geschwindigkeitsänderung (z.B. +0.25 oder -0.25).
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        state = self._ensure_entry_player_state(entry)
        curr_speed = float(state.get("playback_rate", 1.0) or 1.0)
        new_speed = round(max(0.25, min(3.0, curr_speed + step)), 2)
        self._set_player_speed(entry_id, new_speed)

    def _cycle_player_speed(self, entry_id: int) -> None:
        """Schaltet das Wiedergabetempo zyklisch durch: 1.0x -> 1.25x -> 1.5x -> 2.0x -> 0.5x -> 1.0x."""
        entry = self._find_entry(entry_id)
        if not entry:
            return
        state = self._ensure_entry_player_state(entry)
        curr_speed = float(state.get("playback_rate", 1.0) or 1.0)
        speeds = [1.0, 1.25, 1.5, 2.0, 0.5]
        # Finde den am nächsten liegenden Index oder Standard 0
        try:
            curr_idx = speeds.index(curr_speed)
            next_idx = (curr_idx + 1) % len(speeds)
        except ValueError:
            next_idx = 0
        next_speed = speeds[next_idx]
        self._set_player_speed(entry_id, next_speed)

    def _set_player_speed(self, entry_id: int, speed: float) -> None:
        """Setzt die Wiedergabegeschwindigkeit für einen einzelnen Player.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.
            speed (float): Geschwindigkeitsfaktor (z. B. 0.5, 1.0, 1.5, 2.0).

        Was passiert:
            1. Setzt playback_rate auf dem Video-Control.
            2. Aktualisiert playback_rate im player_state.
            3. Passt die Anzeige des Tempo-Badges auf der Player-Karte an (sichtbar bei != 1.0x).
            4. Aktualisiert Statusmeldung und führt page.update() aus.

        Output:
            None: Modifiziert das Wiedergabetempo des Players.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        video = entry.get("video")
        if video is None:
            return
        try:
            video.playback_rate = float(speed)
            try:
                video.update()
            except Exception:
                pass
        except Exception as exc:
            logger.warning("playback_rate set failed: %s", exc)
        player_state = self._ensure_entry_player_state(entry)
        player_state["playback_rate"] = speed
        label = entry.get("label") or "Quelle"
        self.status.value = f"{label}: Tempo {speed}x"
        card = entry.get("card")
        if card:
            speed_ctrl = getattr(card, "player_speed_badge", None)
            if speed_ctrl is not None:
                speed_text = getattr(card, "player_speed_text", None)
                if speed_text is not None:
                    speed_text.value = f"{speed:g}x"
            # Menü-Einträge im "..." Popup aktualisieren, damit die Tempoanzeige aktuell ist
            more_actions_btn = getattr(card, "player_more_actions_button", None)
            if more_actions_btn is not None:
                more_actions_btn.items = self._build_player_action_menu_items(
                    entry_id, source=entry.get("src"), original_src=entry.get("original_src")
                )
                try:
                    more_actions_btn.update()
                except Exception:
                    pass
        self._refresh_player_detail_entry(entry)
        self.page.update()

    def _jump_player_to_live(self, entry_id: int) -> None:
        """Springt an das aktuelle Ende der Datei oder des Streams ohne Quellwechsel.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.

        Was passiert:
            1. Sucht den Player-Eintrag.
            2. Startet die Ausführung von _jump_player_to_live_task über page.run_task.
            3. Setzt eine vorläufige Statusmeldung.

        Output:
            None: Delegiert das Live-Springen an den asynchronen Task.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        run_task = getattr(self.page, "run_task", None)
        if callable(run_task):
            try:
                run_task(self._jump_player_to_live_task, entry_id)
                return
            except Exception:
                pass
        label = entry.get("label") or "Quelle"
        self.status.value = f"{label}: Zu Live springen..."
        self.page.update()

    async def _jump_player_to_live_task(self, entry_id: int) -> None:
        """Ermittelt das Ende der Datei bzw. des Streams und führt einen Ziel-Seek durch.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.

        Was passiert:
            1. Ermittelt die aktuelle maximale Dauer (über ffprobe bei wachsenden Dateien oder get_duration).
            2. Setzt die Zielposition auf 1 Sekunde vor Dateiende (target_ms = dur_ms - 1000).
            3. Führt video.seek(target_ms) oder video.play() mit Timeout aus.
            4. Aktualisiert Position und Statusmeldung.

        Output:
            None: Positioniert den Player am Live-Punkt.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        video = entry.get("video")
        if video is None:
            return
        player_state = self._ensure_entry_player_state(entry)
        dur_ms = self._coerce_position_ms(player_state.get("duration_ms", 0))

        file_path = entry.get("file_path")
        if isinstance(file_path, Path) and file_path.is_file():
            try:
                from src.runtime.video_trim import probe_duration
                sec = await asyncio.to_thread(probe_duration, file_path)
                if sec > 0:
                    dur_ms = max(dur_ms, int(sec * 1000))
            except Exception:
                pass

        if dur_ms <= 0:
            try:
                res = video.get_duration()
                if inspect.isawaitable(res):
                    dur_val = await asyncio.wait_for(res, timeout=2.0)
                else:
                    dur_val = res
                dur_ms = self._coerce_position_ms(dur_val)
            except Exception:
                pass

        if dur_ms > 0:
            target_ms = max(0, dur_ms - 1000)
            player_state["duration_ms"] = dur_ms
            try:
                res = video.seek(target_ms)
                if inspect.isawaitable(res):
                    await asyncio.wait_for(res, timeout=2.0)
                player_state["position_ms"] = target_ms
            except Exception:
                logger.warning(
                    "Could not seek player %s to the live edge", entry_id, exc_info=True
                )
                label = entry.get("label") or "Quelle"
                self.status.value = f"{label}: Live-Sprung fehlgeschlagen."
                self.page.update()
                return

        if not bool(player_state.get("user_paused", False)):
            try:
                play = getattr(video, "play", None)
                if not callable(play):
                    raise AttributeError("Video-Control does not expose play()")
                res = play()
                if inspect.isawaitable(res):
                    await asyncio.wait_for(res, timeout=3.0)
            except Exception:
                logger.warning(
                    "Could not resume player %s at the live edge",
                    entry_id,
                    exc_info=True,
                )
                label = entry.get("label") or "Quelle"
                self.status.value = (
                    f"{label}: Wiedergabe am Live-Punkt konnte nicht fortgesetzt werden."
                )
                self.page.update()
                return
            player_state["playing"] = True
            player_state["last_progress_at"] = datetime.now()
            player_state["stalled_since"] = None
        else:
            player_state["playing"] = False

        card = entry.get("card")
        if card:
            live_dot = getattr(card, "player_live_dot", None)
            live_text = getattr(card, "player_live_text", None)
            live_btn = getattr(card, "player_live_button", None)
            if live_dot:
                live_dot.bgcolor = ft.Colors.RED_400
            if live_text:
                live_text.value = "LIVE"
                live_text.color = ft.Colors.WHITE
            if live_btn:
                live_btn.bgcolor = ft.Colors.with_opacity(0.4, ft.Colors.RED_900)
                live_btn.tooltip = "Am Live-Ende (<3s Versatz)"

        if hasattr(self, "_update_player_card_progress_ui"):
            try:
                self._update_player_card_progress_ui(entry)
            except Exception:
                pass
        label = entry.get("label") or "Quelle"
        self.status.value = f"{label}: Zu Live gesprungen."
        self.page.update()

    def _toggle_window_fullscreen(self, entry_id: int | None = None) -> None:
        """Schaltet den Vollbildmodus der Anwendung und der Player-Karten um.

        Input:
            entry_id (int | None, optional): Optional die ID des zu fokussierenden Players beim Eintritt in den Vollbildmodus. Standard ist None.

        Was passiert:
            1. Invertiert den aktuellen Zustand von window.full_screen und synchronisiert OS-Fenster-Attribute.
            2. Blendet Header-Leiste und Download-Panel im Vollbild aus (und stellt sie beim Verlassen wieder her).
            3. Passt Padding des Grid-Bereichs an (0 im Vollbild, sonst 4).
            4. Schaltet bei übergebenem entry_id auf 1 Spalte um und stellt vorherige Spalten beim Verlassen wieder her.
            5. Aktualisiert Vollbild-Icons und stößt page.update() an.

        Output:
            None: Schaltet die Vollbild-Darstellung um.
        """
        window = getattr(self.page, "window", None)
        if window is None:
            return
        is_fullscreen = (
            getattr(window, "full_screen", None) is True
            or getattr(window, "fullscreen", None) is True
        )
        new_fullscreen = not is_fullscreen
        try:
            window.full_screen = new_fullscreen
        except Exception:
            try:
                window.fullscreen = new_fullscreen
            except Exception:
                try:
                    setattr(self.page, "window_fullscreen", new_fullscreen)
                except Exception:
                    pass
        # Für Test-Doubles und Abwärtskompatibilität auch window.fullscreen synchronisieren
        try:
            window.fullscreen = new_fullscreen
        except Exception:
            pass
        # Titelleiste im Vollbildmodus ausblenden, bei Rückkehr wieder anzeigen
        try:
            window.title_bar_hidden = new_fullscreen
        except Exception:
            pass
        # Native Flet Window-Update aufrufen, um das OS-Fenster in den Vollbildmodus zu versetzen
        try:
            if hasattr(window, "update") and callable(window.update):
                window.update()
        except Exception:
            pass
        self.status.value = (
            "Vollbildmodus aktiviert." if new_fullscreen else "Vollbildmodus beendet."
        )

        if hasattr(self, "header_host") and self.header_host:
            self.header_host.visible = not new_fullscreen
            try:
                self.header_host.update()
            except Exception:
                pass

        if hasattr(self, "grid_area") and self.grid_area:
            # FIX HIER: Direkte Nutzung der Padding-Klasse aus dem padding-Modul.
            # Das verhindert jegliche Namenskonflikte im Pylance-Typechecker!
            self.grid_area.padding = (
                ft.padding.Padding(0, 0, 0, 0)
                if new_fullscreen 
                else ft.padding.Padding(10, 10, 10, 10)
            )
            try:
                self.grid_area.update()
            except Exception:
                pass
            try:
                self.grid_area.update()
            except Exception:
                pass

        if hasattr(self, "download_panel") and self.download_panel:
            if new_fullscreen:
                self.download_panel.visible = False
            else:
                self.download_panel.visible = not getattr(self, "download_panel_collapsed", True)
            
            try:
                # Das Panel isoliert aktualisieren
                self.download_panel.update()
            except Exception:
                pass


        if hasattr(self, "set_cols"):
            if entry_id is not None and new_fullscreen:
                self._pre_fullscreen_cols = getattr(self, "cols", 3)
                self.set_cols(1)
            elif not new_fullscreen and hasattr(self, "_pre_fullscreen_cols"):
                self.set_cols(getattr(self, "_pre_fullscreen_cols", 3))
                try:
                    delattr(self, "_pre_fullscreen_cols")
                except Exception:
                    pass

        for entry in self.entries:
            card = entry.get("card")
            if card:
                btn = getattr(card, "player_fullscreen_button", None)
                if btn:
                    icon_ctrl = getattr(btn, "content", None)
                    if icon_ctrl and hasattr(icon_ctrl, "controls") and icon_ctrl.controls:
                        icon_ctrl.controls[0].icon = (
                            ft.Icons.FULLSCREEN_EXIT if new_fullscreen else ft.Icons.FULLSCREEN
                        )

        if hasattr(self, "_reflow_grid_layout"):
            try:
                self._reflow_grid_layout(update_controls=True)
            except Exception:
                pass

        try:
            self.page.update()
        except Exception:
            pass

    def _focus_slot(self, entry_id: int) -> None:
        """Fokussiert einen einzelnen Player (1 Spalte) und rückt ihn an die erste Position im Grid.

        Input:
            entry_id (int): Eindeutige ID des zu fokussierenden Player-Eintrags.

        Was passiert:
            1. Sucht den Eintrag über entry_id.
            2. Verschiebt den Eintrag an Index 0 in self.entries und ordnet self.grid.controls neu an.
            3. Schaltet das Raster über set_cols(1) auf Einspaltenansicht.
            4. Setzt die Statusmeldung auf 'Fokus aktiviert' und führt page.update() aus.

        Output:
            None: Setzt den Player in den Fokus.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        
        # An die erste Position verschieben
        if entry in self.entries:
            self.entries.remove(entry)
            self.entries.insert(0, entry)
            self._sync_grid_membership()
            
        if hasattr(self, "set_cols"):
            self.set_cols(1)
        
        label = entry.get("label") or "Quelle"
        self.status.value = f"{label}: Fokus aktiviert."
        self.page.update()

    def _build_player_action_menu_items(
        self,
        entry_id: int,
        source: str | None = None,
        original_src: str | None = None,
    ) -> list[ft.PopupMenuItem]:
        """Erstellt die Menüeinträge des Kontextmenüs ('Weitere Aktionen') einer Player-Karte.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.
            source (str | None, optional): Fallback-Quell-URL oder -Pfad.
            original_src (str | None, optional): Fallback-Originalquell-URL.

        Was passiert:
            1. Prüft, ob es sich um einen Web-Stream handelt (ergänzt bei Bedarf 'Neu verbinden').
            2. Ergänzt Aktionen für 'Tempo umschalten', 'In separatem Fenster öffnen' und 'Ordner öffnen'.
            3. Deaktiviert 'Ordner öffnen', falls kein lokaler Ordnerpfad existiert.

        Output:
            list[ft.PopupMenuItem]: Liste von Flet-Popup-Menüeinträgen für die Karte.
        """
        entry = self._find_entry(entry_id)
        effective_src = (
            entry.get("src") if entry else source
        ) or ""
        effective_original_src = (
            entry.get("original_src") if entry else original_src
        ) or ""
        target_src = effective_original_src or effective_src

        folder_path = self._entry_open_folder_path(entry) if entry else None
        if folder_path is None and target_src:
            if str(target_src).startswith("file:///"):
                from src.player.media_utils import media_src_to_path
                p = media_src_to_path(str(target_src))
                if p is not None:
                    folder_path = p.parent
            else:
                find_active = getattr(self, "_find_active_download", None)
                if callable(find_active):
                    active_job = find_active(str(target_src))
                    out_file = active_job.get("output_file") if active_job else None
                    if isinstance(out_file, Path):
                        folder_path = out_file.parent

        is_stream = bool(
            str(target_src).startswith(("http://", "https://"))
        )
        items = []
        if is_stream:
            items.append(
                ft.PopupMenuItem(
                    content=ft.Row(
                        spacing=8,
                        controls=[
                            ft.Icon(ft.Icons.REFRESH, size=15),
                            ft.Text("Neu verbinden"),
                        ],
                    ),
                    on_click=lambda _e, eid=entry_id: self._reconnect_player_source(eid),
                )
            )
        rec_file = None
        if entry:
            rec_file = entry.get("recording_file") or (entry.get("auto_record") if isinstance(entry.get("auto_record"), (str, Path)) else None)
            if not rec_file:
                find_active = getattr(self, "_find_active_download", None)
                if callable(find_active):
                    active_job = find_active(str(target_src))
                    rec_file = active_job.get("output_file") if active_job else None

        can_trim = not is_stream or (rec_file and Path(str(rec_file)).is_file())
        trim_target = str(rec_file) if (rec_file and Path(str(rec_file)).is_file()) else effective_src

        if can_trim:
            items.append(
                ft.PopupMenuItem(
                    content=ft.Row(
                        spacing=8,
                        controls=[
                            ft.Icon(ft.Icons.CONTENT_CUT, size=15, color=ft.Colors.AMBER_400),
                            ft.Text("Video manuell trimmen"),
                        ],
                    ),
                    on_click=lambda _e, eid=entry_id, tgt=trim_target: getattr(self, "open_manual_trim_dialog", lambda *a: None)(
                        tgt, eid
                    ),
                )
            )

        # Aktuelles Tempo ermitteln und per Klick durchschalten / Schnellstufen anbieten
        curr_speed = 1.0
        if entry:
            p_state = entry.get("player_state") or {}
            curr_speed = float(p_state.get("playback_rate", 1.0) or 1.0)

        speed_chips = []
        for sp in [0.5, 1.0, 1.25, 1.5, 2.0]:
            is_active = abs(curr_speed - sp) < 0.05
            speed_chips.append(
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=4, vertical=1),
                    border_radius=3,
                    bgcolor=ft.Colors.BLUE_GREY_700 if is_active else ft.Colors.TRANSPARENT,
                    border=ft.Border.all(1, ft.Colors.BLUE_400 if is_active else ft.Colors.OUTLINE_VARIANT),
                    content=ft.Text(f"{sp:g}x", size=10, weight=ft.FontWeight.BOLD if is_active else ft.FontWeight.NORMAL),
                    on_click=lambda _e, eid=entry_id, s=sp: self._set_player_speed(eid, s),
                )
            )

        items.append(
            ft.PopupMenuItem(
                content=ft.Column(
                    spacing=3,
                    tight=True,
                    controls=[
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Row(
                                    spacing=6,
                                    tight=True,
                                    controls=[
                                        ft.Icon(ft.Icons.SPEED, size=15),
                                        ft.Text(f"Tempo: {curr_speed:g}x"),
                                    ],
                                ),
                                ft.Row(
                                    spacing=2,
                                    tight=True,
                                    controls=[
                                        ft.IconButton(
                                            icon=ft.Icons.REMOVE,
                                            tooltip="Langsamer (-0.25x)",
                                            icon_size=14,
                                            width=24,
                                            height=24,
                                            padding=0,
                                            on_click=lambda _e, eid=entry_id: self._step_player_speed(eid, -0.25),
                                        ),
                                        ft.IconButton(
                                            icon=ft.Icons.ADD,
                                            tooltip="Schneller (+0.25x)",
                                            icon_size=14,
                                            width=24,
                                            height=24,
                                            padding=0,
                                            on_click=lambda _e, eid=entry_id: self._step_player_speed(eid, +0.25),
                                        ),
                                    ],
                                ),
                            ],
                        ),
                        ft.Row(
                            spacing=4,
                            tight=True,
                            controls=speed_chips,
                        ),
                    ],
                ),
                tooltip="Tempo anpassen (+/- 0.25x oder Preset wählen)",
                on_click=lambda _e, eid=entry_id: self._cycle_player_speed(eid),
            )
        )

        if target_src:
            items.append(
                ft.PopupMenuItem(
                    content=ft.Row(
                        spacing=8,
                        controls=[
                            ft.Icon(ft.Icons.OPEN_IN_NEW, size=15),
                            ft.Text("In separatem Fenster öffnen"),
                        ],
                    ),
                    on_click=lambda _e, s=target_src: self.open_source_in_separate_window(s),
                )
            )

        items.append(
            ft.PopupMenuItem(
                content=ft.Row(
                    spacing=8,
                    controls=[
                        ft.Icon(ft.Icons.FOLDER_OPEN, size=15),
                        ft.Text("Ordner öffnen"),
                    ],
                ),
                on_click=lambda _e, eid=entry_id: self._open_player_source_folder(eid),
                disabled=folder_path is None,
            )
        )
        return items

    def _entry_download_job(self, entry: dict[str, Any]) -> dict | None:
        """Findet den aktiven Download-Job, der mit der Quelle oder Datei des Players verknüpft ist.

        Input:
            entry (dict[str, Any]): Player-Eintrags-Dictionary.

        Was passiert:
            1. Prüft active_download_id im Eintrag und gleicht sie mit active_downloads ab.
            2. Sucht bei lokalen Dateien via _find_download_job_for_path().
            3. Sucht bei URLs via _find_active_download() über original_src und src.
            4. Cacht die gefundene Job-ID im Eintrag für nachfolgende Zugriffe.

        Output:
            dict | None: Gefundenes Job-Dictionary oder None.
        """
        active_id = entry.get("active_download_id")
        if active_id is not None:
            with (self.__dict__.get("_download_state_lock") or self.__dict__.setdefault("_download_state_lock", threading.RLock())):
                active_snapshot = list(getattr(self, "active_downloads", []))
            for job in active_snapshot:
                if job.get("id") == active_id:
                    return job
        file_path = entry.get("file_path")
        if isinstance(file_path, Path):
            matched = self._find_download_job_for_path(file_path)
            if matched:
                entry["active_download_id"] = matched.get("id")
                return matched
        for candidate in (entry.get("original_src"), entry.get("src")):
            if isinstance(candidate, str) and candidate:
                matched = self._find_active_download(candidate)
                if matched:
                    entry["active_download_id"] = matched.get("id")
                    return matched
        return None

    def _entry_source_host_text(self, entry: dict[str, Any]) -> str:
        """Ermittelt eine kurze Quellenbezeichnung ('Lokal', 'Stream' oder 'NN') für die Infoleiste.

        Input:
            entry (dict[str, Any]): Player-Eintrags-Dictionary.

        Was passiert:
            1. Durchsucht original_src und src nach dem Präfix file:// (liefert 'Lokal').
            2. Durchsucht nach http:// oder https:// (liefert 'Stream').
            3. Liefert 'NN' als Fallback bei unbekanntem Quellentyp.

        Output:
            str: Kurzer Quellenbezeichner.
        """
        for candidate in (entry.get("original_src"), entry.get("src")):
            if not isinstance(candidate, str) or not candidate:
                continue
            if candidate.startswith("file:///"):
                return "Lokal"
            if candidate.startswith("http://") or candidate.startswith("https://"):
                return "Stream"
        return "NN"

    def _player_favorite_key(self, source: str) -> str:
        """Ermittelt den eindeutigen Room-Schlüssel für den Favoriten-Button einer Quelle.

        Input:
            source (str): URL oder Pfad der Quelle.

        Was passiert:
            1. Prüft auf Web-Protokolle (http/https) und Hostnamen chaturbate.com.
            2. Extrahiert den Raumnamen über _room_name_from_url().
            3. Gibt den bereinigten Kleinbuchstaben-Raumnamen zurück.

        Output:
            str: Eindeutiger Raumschlüssel oder leerer String.
        """
        if not source.startswith(("http://", "https://")):
            return ""
        host = urlparse(source).netloc.lower().split(":", 1)[0]
        if host != "chaturbate.com" and not host.endswith(".chaturbate.com"):
            return ""
        room_name_from_url = getattr(self, "_room_name_from_url", None)
        if not callable(room_name_from_url):
            return ""
        return str(room_name_from_url(source) or "").strip().lower()

    def _toggle_player_favorite(self, source: str, _=None) -> None:
        """Schaltet den Favoritenstatus einer Playerkarte um und speichert ihn persistent.

        Input:
            source (str): URL der Quelle.
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Ermittelt den Favoritenschlüssel über _player_favorite_key().
            2. Fügt den Schlüssel zur Favoritenliste hinzu oder entfernt ihn.
            3. Speichert die Liste via _save_app_settings(roomcard_favorites=...).
            4. Synchronisiert die Stern-Icons auf allen betroffenen Playerkarten und stößt page.update() an.

        Output:
            None: Aktualisiert die Favoriteneinstellung.
        """
        favorite_key = self._player_favorite_key(source)
        if not favorite_key:
            self.status.value = "Für diese Quelle ist kein Room-Favorit verfügbar."
            self.page.update()
            return
        favorites = list(self.app_settings.get("roomcard_favorites", []) or [])
        thumbnails = dict(self.app_settings.get("roomcard_favorite_thumbnails", {}) or {})
        if favorite_key in favorites:
            favorites = [value for value in favorites if value != favorite_key]
            thumbnails.pop(favorite_key, None)
            status = f"Favorit entfernt: {favorite_key}"
        else:
            favorites.append(favorite_key)
            status = f"Favorit gespeichert: {favorite_key}"
        self._save_app_settings(roomcard_favorites=favorites, roomcard_favorite_thumbnails=thumbnails)
        self.status.value = status
        # Der Button zeigte den alten Zustand weiter an, da sein Icon/Farbe
        # bisher nur einmal beim Kartenbau gesetzt wurde. Jede Karte mit
        # demselben Favoriten-Key (auch mehrfach geoeffnete Rooms) muss hier
        # aktualisiert werden.
        for entry in self.entries:
            self._sync_player_favorite_icon(entry)
        self.page.update()

    def _sync_player_favorite_icon(self, entry: dict[str, Any]) -> None:
        """Synchronisiert das Stern-Icon des Favoriten-Buttons mit den gespeicherten Favoriten.

        Input:
            entry (dict[str, Any]): Player-Eintrags-Dictionary.

        Was passiert:
            1. Prüft auf player_favorite_button an der zugehörigen Karte.
            2. Gleicht den Schlüssel der Quelle mit roomcard_favorites in app_settings ab.
            3. Setzt Icon (STAR / STAR_BORDER), Farbe (AMBER / WHITE) und Tooltip entsprechend.

        Output:
            None: Aktualisiert das Icon des Favoriten-Buttons.
        """
        card = entry.get("card")
        favorite_btn = getattr(card, "player_favorite_button", None) if card else None
        if favorite_btn is None:
            return
        download_src = entry.get("original_src") or entry.get("src") or ""
        favorite_key = self._player_favorite_key(str(download_src))
        if not favorite_key:
            return
        favorites = list(self.app_settings.get("roomcard_favorites", []) or [])
        is_favorite = favorite_key in favorites
        favorite_btn.icon = ft.Icons.STAR if is_favorite else ft.Icons.STAR_BORDER
        favorite_btn.icon_color = ft.Colors.AMBER if is_favorite else ft.Colors.WHITE
        favorite_btn.tooltip = (
            "Favorit entfernen" if is_favorite else "Als Favorit markieren"
        )

    def _sync_player_mute_icon(self, entry: dict[str, Any]) -> None:
        """Hält das Lautsprecher-Icon und den Header-Audio-Indikator mit dem Tonstatus synchron.

        Input:
            entry (dict[str, Any]): Player-Eintrags-Dictionary.

        Was passiert:
            1. Sucht den player_mute_button auf der Player-Karte.
            2. Liest 'muted' und 'volume' aus dem player_state aus.
            3. Setzt das Icon auf VOLUME_OFF (stumm) bzw. VOLUME_UP (Ton an).
            4. Aktualisiert den Header-Audio-Indikator (grüner Akzent, wenn Ton aktiv ist).

        Output:
            None: Aktualisiert Mute-Icon und Header-Audio-Indikator.
        """
        card = entry.get("card")
        if card is None:
            return
        import flet as ft
        player_state = self._ensure_entry_player_state(entry)
        muted = bool(player_state.get("muted"))
        vol = float(player_state.get("volume", 0) or 0)
        is_audio_active = (not muted) and (vol > 0)

        mute_btn = getattr(card, "player_mute_button", None)
        if mute_btn is not None:
            mute_btn.icon = ft.Icons.VOLUME_OFF if muted else ft.Icons.VOLUME_UP

        # Synchronisiere Header-Audio-Indikator
        audio_icon = getattr(card, "player_audio_indicator_icon", None)
        audio_badge = getattr(card, "player_audio_indicator_badge", None)
        if audio_icon is not None and audio_badge is not None:
            if is_audio_active:
                audio_icon.icon = ft.Icons.VOLUME_UP
                audio_icon.color = ft.Colors.GREEN_400
                audio_badge.bgcolor = ft.Colors.with_opacity(0.25, ft.Colors.GREEN_900)
                audio_badge.tooltip = f"Ton aktiv ({int(vol)}%) • Klick für Audio-Solo"
            else:
                audio_icon.icon = ft.Icons.VOLUME_OFF
                audio_icon.color = ft.Colors.with_opacity(0.35, ft.Colors.WHITE)
                audio_badge.bgcolor = ft.Colors.TRANSPARENT
                audio_badge.tooltip = "Stumm • Klick für Audio-Solo"

        # Audio-Fokus Kachelrahmen (Smaragd-Glow #10B981 wenn Audio aktiv)
        if hasattr(self, "_sync_player_card_border"):
            self._sync_player_card_border(entry)

    def _sync_player_play_pause_icon(self, entry: dict[str, Any]) -> None:
        """Hält das Play/Pause-Icon auf der Player-Karte mit dem Wiedergabestatus synchron.

        Input:
            entry (dict[str, Any]): Player-Eintrags-Dictionary.

        Was passiert:
            1. Sucht den player_play_pause_button auf der Karte.
            2. Prüft das Flag 'playing' im player_state.
            3. Weist PAUSE_ROUNDED (bei Wiedergabe) oder PLAY_ARROW_ROUNDED (bei Pause) zu.

        Output:
            None: Aktualisiert das Play/Pause-Icon und den Tooltip.
        """
        card = entry.get("card")
        play_pause_btn = getattr(card, "player_play_pause_button", None) if card else None
        if play_pause_btn is None:
            return
        player_state = self._ensure_entry_player_state(entry)
        is_playing = bool(player_state.get("playing", True))
        new_icon = (
            ft.Icons.PAUSE_ROUNDED
            if is_playing
            else ft.Icons.PLAY_ARROW_ROUNDED
        )
        new_tooltip = "Pause" if is_playing else "Abspielen"
        if play_pause_btn.icon != new_icon or play_pause_btn.tooltip != new_tooltip:
            play_pause_btn.icon = new_icon
            play_pause_btn.tooltip = new_tooltip

    def _sync_player_stream_health(self, entry: dict[str, Any]) -> None:
        """Aktualisiert den visuellen Stream-Health-Indikator (Grün / Gelb / Rot) push-/zustandsgesteuert.

        Input:
            entry (dict[str, Any]): Player-Eintrags-Dictionary.

        Was passiert:
            1. Liest player_state, stalled_since, stream_ended und Reconnect-Status aus.
            2. Bestimmt den Gesundheitsstatus:
               - ROT: Stream unterbrochen / Stall > 8s / Offline
               - GELB: Pufferung / Reconnect / Stall im Grace-Intervall
               - GRÜN: Daten fließen / Wiedergabe aktiv
            3. Setzt Farbe und Tooltip des health_indicator_dot und health_indicator_badge.

        Output:
            None: Modifiziert UI-Eigenschaften der Kachel.
        """
        card = entry.get("card")
        if not card:
            return
        dot = getattr(card, "player_health_indicator_dot", None)
        badge = getattr(card, "player_health_indicator_badge", None)
        if dot is None or badge is None:
            return

        session = self._get_player_session(entry)
        status_summary = getattr(session, "status_summary", None)
        status = status_summary() if callable(status_summary) else self._derive_player_status(entry)
        key = status["key"]

        if key in {"ended", "stalled", "offline"}:
            dot.bgcolor = ft.Colors.RED_500
            badge.tooltip = "Stream-Zustand: Signal unterbrochen (Klick für Neuverbindung)"
        elif key in {"buffering", "away", "private"}:
            dot.bgcolor = ft.Colors.AMBER_400
            badge.tooltip = "Stream-Zustand: Pufferung / Signal verzögert"
        elif key == "paused":
            dot.bgcolor = ft.Colors.BLUE_GREY_400
            badge.tooltip = "Stream-Zustand: Pausiert"
        else:
            dot.bgcolor = ft.Colors.GREEN_400
            badge.tooltip = "Stream-Zustand: Signal stabil (Daten fließen)"

    def _entry_player_status_text(self, entry: dict[str, Any]) -> str:
        """Liefert einen kompakten Statustext (z. B. 'Wiedergabe • stumm' oder 'Pausiert').

        Input:
            entry (dict[str, Any]): Player-Eintrags-Dictionary.

        Was passiert:
            1. Liest 'playing' und 'muted' aus dem player_state.
            2. Erstellt Statusbausteine ('Wiedergabe' / 'Pausiert', optional 'stumm').
            3. Verbindet die Teile mit einem Trennzeichen.

        Output:
            str: Formatierter kompakter Statustext.
        """
        player_state = self._ensure_entry_player_state(entry)
        session = self._get_player_session(entry)
        status_summary = getattr(session, "status_summary", None)
        status = status_summary() if callable(status_summary) else None
        parts = [
            str(status.get("detail") or "Angehalten")
            if isinstance(status, dict)
            else ("Pausiert" if player_state.get("playing") is False else "Wiedergabe")
        ]
        if player_state.get("muted"):
            parts.append("stumm")
        return " • ".join(parts)

    def _entry_player_meta_text(self, entry: dict[str, Any]) -> str:
        """Kombiniert Quellenherkunft und eventuelle Download-Fortschritte zu einem Infotext.

        Input:
            entry (dict[str, Any]): Player-Eintrags-Dictionary.

        Was passiert:
            1. Ermittelt die Quellenart über _entry_source_host_text().
            2. Prüft auf verknüpfte Download-Jobs via _entry_download_job().
            3. Ergänzt bei aktivem Download den Fortschrittsstatus.

        Output:
            str: Kombinierter Metadaten-String für die Player-Karte.
        """
        details = [self._entry_source_host_text(entry)]
        active_download = self._entry_download_job(entry)
        if active_download:
            details.append(f"DL: {self._download_status_text(active_download)}")
        return " • ".join(details)

    def _sync_player_action_visibility(self, entry: dict[str, Any]) -> None:
        """Steuert die exklusive Sichtbarkeit von Download- und Aufnahme-Behalten-Buttons.

        Input:
            entry (dict[str, Any]): Player-Eintrags-Dictionary.

        Was passiert:
            1. Ermittelt, ob für den Slot aktuell eine Aufnahme oder ein Download läuft.
            2. Zeigt während aktiver Aufnahme nur den 'Behalten'-Button (keep_btn).
            3. Zeigt ohne aktive Aufnahme nur den 'Download starten'-Button (download_btn).

        Output:
            None: Passt die Sichtbarkeit der Buttons auf der Karte an.
        """
        card = entry.get("card")
        if card is None:
            return
        keep_btn = getattr(card, "player_record_toggle_button", None)
        download_btn = getattr(card, "player_download_button", None)
        if keep_btn is None and download_btn is None:
            return
        is_recording = bool(entry.get("auto_record"))
        if keep_btn is not None:
            keep_btn.visible = is_recording
            if is_recording and entry.get("auto_keep_confirmed"):
                keep_btn.tooltip = "Aufnahme wird am Ende behalten"
                keep_btn.icon = ft.Icons.CHECK
            elif is_recording:
                keep_btn.tooltip = "Aufnahme am Ende behalten (läuft weiter)"
                keep_btn.icon = ft.Icons.SAVE_ALT
        if download_btn is not None:
            download_btn.visible = not is_recording

    def _sync_player_card_border(self, entry: dict[str, Any]):
        """Aktualisiert den dynamischen Farbrand der Kachel (Rot=Aufnahme, Grün=Aktiv, Orange=Pausiert/Buffer).

        Input:
            entry (dict[str, Any]): Player-Eintrags-Dictionary.

        Was passiert:
            1. Bricht ab, wenn der Player-Only-Modus aktiv ist oder keine Karte vorliegt.
            2. Prüft auf laufende Aufnahmen und setzt roten Rahmen (#EF4444).
            3. Prüft auf aktive Wiedergabe ohne Stall und setzt grünen Rahmen (#22C55E).
            4. Setzt andernfalls orangen Rahmen (#F97316) für Pausiert oder Puffernd.

        Output:
            None: Setzt die Rahmenfarbe des Karten-Containers.
        """
        card = entry.get("card")
        if card is None or bool(getattr(self, "player_only_mode", False)):
            return

        is_recording = bool(entry.get("auto_record")) or (
            self._entry_download_job(entry) is not None
        )
        player_state = entry.get("player_state", {})
        is_playing = bool(player_state.get("playing", True))
        stream_status = entry.get("stream_status", {})
        is_stalled = stream_status.get("state") in ("stalled", "paused", "interrupted")
        muted = bool(player_state.get("muted"))
        vol = float(player_state.get("volume", 0) or 0)
        is_audio_active = (not muted) and (vol > 0)

        try:
            if is_audio_active:
                card.border = ft.Border.all(2, "#10B981")
            elif is_recording:
                card.border = ft.Border.all(2, "#EF4444")
            elif is_stalled:
                card.border = ft.Border.all(2, "#F97316")
            elif is_playing:
                card.border = ft.Border.all(1, "#334155")
            else:
                card.border = ft.Border.all(1, "#1E293B")
        except Exception:
            pass

    def _format_time_ms(self, ms: int | float | None) -> str:
        """Formatiert Millisekunden in eine Zeitanzeige im Format MM:SS oder HH:MM:SS.

        Input:
            ms (int | float | None): Zeitwert in Millisekunden.

        Was passiert:
            1. Fängt None oder negative Werte ab und gibt '00:00' zurück.
            2. Konvertiert Millisekunden in Stunden, Minuten und Sekunden.
            3. Formatiert mit führenden Nullen (HH:MM:SS ab einer Stunde, sonst MM:SS).

        Output:
            str: Formatierter Zeit-String.
        """
        if ms is None or ms < 0:
            return "00:00"
        total_sec = int(ms // 1000)
        hours = total_sec // 3600
        minutes = (total_sec % 3600) // 60
        secs = total_sec % 60
        if hours > 0:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        return f"{minutes:02d}:{secs:02d}"

    def _update_player_card_progress_ui(self, entry: dict[str, Any]):
        """Aktualisiert Fortschrittsslider, Spulposition und Zeit-Labels auf der Player-Karte.

        Input:
            entry (dict[str, Any]): Player-Eintrags-Dictionary.

        Was passiert:
            1. Liest Position und Dauer aus dem player_state aus.
            2. Berechnet Prozentwert für den Slider und formatiert die Zeitanzeige (z. B. '01:23 / 10:00' oder 'LIVE').
            3. Stößt bei lokalen Dateien ohne bekannte Dauer eine einmalige ffprobe-Prüfung an.
            4. Aktualisiert Slider, Text-Control und Play/Pause-Button gezielt.

        Output:
            None: Aktualisiert die Zeitleiste auf der Karte.
        """
        card = entry.get("card")
        if not card:
            return
        slider = getattr(card, "player_progress_slider", None)
        time_text = getattr(card, "player_time_text", None)
        if not slider and not time_text:
            return

        player_state = self._ensure_entry_player_state(entry)
        pos_ms = self._coerce_position_ms(player_state.get("position_ms", 0))
        dur_ms = self._coerce_position_ms(player_state.get("duration_ms", 0))
        is_seeking = bool(player_state.get("is_seeking", False))

        if dur_ms > 0:
            pos_str = self._format_time_ms(pos_ms)
            dur_str = self._format_time_ms(dur_ms)
            time_label = f"{pos_str} / {dur_str}"

            if slider and not is_seeking:
                pct = min(100.0, max(0.0, (pos_ms / dur_ms) * 100.0))
                slider.value = pct
        else:
            is_local_file = bool(entry.get("file_path")) or str(entry.get("src", "")).startswith("file://")
            if is_local_file and not player_state.get("_duration_probe_dispatched"):
                player_state["_duration_probe_dispatched"] = True
                if hasattr(self.page, "run_task"):
                    try:
                        self.page.run_task(self._fetch_and_apply_video_duration, entry.get("id"))
                    except Exception:
                        pass
            pos_str = self._format_time_ms(pos_ms)
            if is_local_file:
                time_label = pos_str if pos_ms > 0 else "00:00"
            else:
                time_label = f"LIVE ({pos_str})" if pos_ms > 0 else "LIVE"
            if slider and not is_seeking:
                slider.value = 0.0

        if time_text and time_text.value != time_label:
            time_text.value = time_label

        self._sync_player_play_pause_icon(entry)
        self._sync_player_stream_health(entry)

        # LIVE-Badge & DVR-Puffer Handoff Indikator
        live_btn = getattr(card, "player_live_button", None)
        live_dot = getattr(card, "player_live_dot", None)
        live_text = getattr(card, "player_live_text", None)
        if live_btn is not None and live_dot is not None and live_text is not None:
            is_local = bool(entry.get("file_path")) or str(entry.get("src", "")).startswith("file://")
            is_live_source = bool(entry.get("is_live_cache") or entry.get("is_live") or (not is_local))
            if dur_ms > 0 and is_live_source:
                delay_ms = max(0, dur_ms - pos_ms)
                if delay_ms <= 3000:
                    live_dot.bgcolor = ft.Colors.RED_400
                    live_text.value = "LIVE"
                    live_text.color = ft.Colors.WHITE
                    live_btn.bgcolor = ft.Colors.with_opacity(0.4, ft.Colors.RED_900)
                    live_btn.tooltip = "Am Live-Ende (<3s Versatz)"
                else:
                    delay_str = self._format_time_ms(delay_ms)
                    live_dot.bgcolor = ft.Colors.GREY_400
                    live_text.value = f"-{delay_str}"
                    live_text.color = ft.Colors.GREY_200
                    live_btn.bgcolor = ft.Colors.with_opacity(0.3, ft.Colors.BLACK)
                    live_btn.tooltip = f"{delay_str} hinter Live – Klicken um zum Live-Ende zu springen"

        try:
            updates = []
            if slider:
                updates.append(slider)
            if time_text:
                updates.append(time_text)
            play_pause_btn = getattr(card, "player_play_pause_button", None)
            if play_pause_btn:
                updates.append(play_pause_btn)
            health_dot = getattr(card, "player_health_indicator_dot", None)
            if health_dot:
                updates.append(health_dot)
            if live_btn:
                updates.append(live_btn)
            if updates:
                for ctrl in updates:
                    try:
                        ctrl.update()
                    except Exception:
                        pass
        except Exception:
            pass

    def _on_progress_slider_change_start(self, entry_id: int):
        """Wird ausgelöst, sobald der Benutzer beginnt, den Fortschrittsslider zu ziehen.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.

        Was passiert:
            1. Sucht den Player-Eintrag über entry_id.
            2. Setzt 'is_seeking' im player_state auf True, um automatische Positionsüberschreibungen zu sperren.

        Output:
            None: Sperrt die automatische Slider-Aktualisierung während des Ziehens.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        player_state = self._ensure_entry_player_state(entry)
        player_state["is_seeking"] = True

    def _on_progress_slider_change(self, entry_id: int, pct_value: float | None):
        """Wird während des Ziehens des Sliders ausgelöst, um die Zeitanzeige live anzupassen.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.
            pct_value (float | None): Aktueller Prozentwert des Sliders (0.0 bis 100.0).

        Was passiert:
            1. Bricht ab, wenn pct_value None ist oder der Eintrag nicht existiert.
            2. Berechnet die Ziel-Millisekunden basierend auf der Gesamtdauer.
            3. Aktualisiert den angezeigten Zeit-Text isoliert ohne Re-Rendering des gesamten Grids.

        Output:
            None: Passt die temporäre Zeitanzeige während des Spulens an.
        """
        if pct_value is None:
            return
        entry = self._find_entry(entry_id)
        if not entry:
            return
        player_state = self._ensure_entry_player_state(entry)
        player_state["is_seeking"] = True
        dur_ms = self._coerce_position_ms(player_state.get("duration_ms", 0))
        if dur_ms > 0:
            target_ms = int((pct_value / 100.0) * dur_ms)
            card = entry.get("card")
            time_text = getattr(card, "player_time_text", None)
            if time_text:
                time_text.value = f"{self._format_time_ms(target_ms)} / {self._format_time_ms(dur_ms)}"
                try:
                    time_text.update()
                except Exception:
                    pass

    def _on_progress_slider_seek(self, entry_id: int, pct_value: float | None):
        """Reagiert auf das Loslassen des Fortschrittssliders und leitet den Seek-Befehl ein.

        Input:
            entry_id (int): Eindeutige ID des Player-Eintrags.
            pct_value (float | None): Zielposition in Prozent (0 bis 100).

        Was passiert:
            1. Berechnet die Zielzeit in Millisekunden aus pct_value und duration_ms.
            2. Schreibt die neue Position in den player_state.
            3. Startet die asynchrone Seek-Ausführung über page.run_task(_do_video_seek).

        Output:
            None: Weist das Video an, an die gewünschte Position zu springen.
        """
        if pct_value is None:
            entry = self._find_entry(entry_id)
            if entry:
                self._ensure_entry_player_state(entry)["is_seeking"] = False
            return
        entry = self._find_entry(entry_id)
        if not entry:
            return
        video = entry.get("video")
        if video is None:
            self._ensure_entry_player_state(entry)["is_seeking"] = False
            return
        player_state = self._ensure_entry_player_state(entry)
        dur_ms = self._coerce_position_ms(player_state.get("duration_ms", 0))
        if dur_ms > 0:
            target_ms = int((pct_value / 100.0) * dur_ms)
        else:
            target_ms = int(pct_value * 1000)
        player_state["position_ms"] = target_ms
        player_state["is_seeking"] = True
        seek_started_at = time.monotonic()
        player_state["seek_started_at"] = seek_started_at
        self._update_player_card_progress_ui(entry)
        if hasattr(self.page, "run_task"):
            try:
                self.page.run_task(
                    self._do_video_seek,
                    video,
                    target_ms,
                    player_state,
                    entry,
                    seek_started_at,
                )
            except Exception:
                player_state["is_seeking"] = False
                player_state.pop("seek_started_at", None)
        else:
            player_state["is_seeking"] = False
            player_state.pop("seek_started_at", None)
        seek_watchdog = threading.Timer(
            5.0,
            self._reset_stuck_seek_state,
            args=(entry_id, player_state, seek_started_at),
        )
        seek_watchdog.daemon = True
        seek_watchdog.start()

    def _reset_stuck_seek_state(
        self,
        entry_id: int,
        player_state: dict[str, Any],
        seek_started_at: float,
    ) -> None:
        """Löst einen Seek-Schutz, falls der Flet-Task nicht zurückkehrt."""
        if (
            not player_state.get("is_seeking")
            or player_state.get("seek_started_at") != seek_started_at
        ):
            return
        player_state["is_seeking"] = False
        player_state.pop("seek_started_at", None)
        entry = self._find_entry(entry_id)
        self._log_player_event("seek_watchdog_reset", entry, position_ms=player_state.get("position_ms"))
        if entry is not None:
            page = getattr(self, "page", None)
            run_task = getattr(page, "run_task", None)
            if callable(run_task):
                try:
                    run_task(self._update_player_card_progress_ui, entry)
                except Exception:
                    pass

    async def _do_video_seek(
        self,
        video: Any,
        target_ms: int,
        player_state: dict[str, Any],
        entry: dict[str, Any] | None = None,
        seek_started_at: float | None = None,
    ):
        """Führt den eigentlichen Seek-Befehl auf dem Video-Control mit Fallback-Typen aus.

        Input:
            video (Any): Flet-Video-Control-Instanz.
            target_ms (int): Zielposition in Millisekunden.
            player_state (dict[str, Any]): Player-Status-Dictionary.
            entry (dict[str, Any] | None, optional): Player-Eintrags-Dictionary. Standard ist None.
            seek_started_at (float | None, optional): Token des Seek-Auftrags, dessen Abschluss den Status
                zurücksetzen darf. Standard ist der aktuelle Token im Player-Status.

        Was passiert:
            1. Versucht video.seek() sowohl mit ft.Duration als auch mit int-Millisekunden.
            2. Wartet bis zu 2 Sekunden auf die Beendigung asynchroner Aufrufe.
            3. Setzt den Seek-Status nur zurück, wenn dieser Auftrag weiterhin der aktuelle ist.
            4. Aktualisiert die Progress-UI des Eintrags.

        Output:
            None: Vollendet den Spulvorgang.
        """
        import inspect
        if seek_started_at is None:
            seek_started_at = player_state.get("seek_started_at")
        target_ms = max(0, int(target_ms))
        seek_succeeded = False
        try:
            if entry is not None and hasattr(self, "_get_player_session"):
                session = self._get_player_session(entry)
                seek_succeeded = await session.seek_to(target_ms)
            else:
                target_duration = ft.Duration(milliseconds=target_ms)
                for seek_arg in (target_duration, target_ms):
                    try:
                        res = video.seek(seek_arg)
                        if inspect.isawaitable(res):
                            await asyncio.wait_for(res, timeout=2.0)
                        seek_succeeded = True
                        break
                    except Exception:
                        continue
            if not seek_succeeded:
                self._log_player_event(
                    "seek_failed",
                    entry,
                    position_ms=target_ms,
                )
            await asyncio.sleep(0.4)
        finally:
            if player_state.get("seek_started_at") == seek_started_at:
                player_state["is_seeking"] = False
                player_state.pop("seek_started_at", None)
            if entry:
                self._update_player_card_progress_ui(entry)

    def _refresh_player_detail_entry(self, entry: dict[str, Any]):
        """Aktualisiert alle Detail-, Status- und Overlay-Controls einer einzelnen Player-Karte.

        Input:
            entry (dict[str, Any]): Player-Eintrags-Dictionary.

        Was passiert:
            1. Aktualisiert Statustexte (detail_status, detail_meta, status_overlay).
            2. Passt die Sichtbarkeit von Aktions-Buttons an (_sync_player_action_visibility).
            3. Synchronisiert Mute-, Play/Pause- und Favoriten-Icons.
            4. Aktualisiert Rahmenfarbe (_sync_player_card_border) und Zeitleiste.

        Output:
            None: Hält alle Oberflächenelemente des Player-Slots aktuell.
        """
        detail_status = entry.get("detail_status")
        if detail_status is not None:
            detail_status.value = self._entry_player_status_text(entry)
        detail_meta = entry.get("detail_meta")
        if detail_meta is not None:
            detail_meta.value = self._entry_player_meta_text(entry)
        status_overlay_text = entry.get("status_overlay_text")
        status_overlay = entry.get("status_overlay")
        if status_overlay_text is not None or status_overlay is not None:
            status_display = self._stream_status_display(entry)
            if status_overlay_text is not None:
                status_overlay_text.value = status_display["overlay"]
            if status_overlay is not None:
                status_overlay.visible = bool(status_display["visible"])
                status_overlay.bgcolor = status_display["overlay_bgcolor"]

        badge_text_ctrl = entry.get("media_type_text")
        badge_dot_ctrl = entry.get("media_type_dot")
        badge_container = entry.get("media_type_badge")
        if badge_text_ctrl is not None and badge_dot_ctrl is not None:
            player_state = self._ensure_entry_player_state(entry)
            stream_status = self._ensure_entry_stream_status(entry)
            is_playing = player_state.get("playing") is True
            state = str(stream_status.get("state") or "").strip().lower()
            is_stream_offline = bool(entry.get("stream_offline") or state in ("offline", "ended"))
            is_private = state == "private"

            if is_playing and is_private:
                badge_text_ctrl.value = "LIVE ➔ PRIVATE"
                badge_text_ctrl.color = ft.Colors.AMBER_400
                badge_dot_ctrl.bgcolor = ft.Colors.AMBER_400
                if badge_container:
                    badge_container.bgcolor = ft.Colors.with_opacity(0.35, "#78350F")
                    badge_container.tooltip = "Live-Stream wechselte zu Private Show. Wiedergabe läuft aus dem Puffer."
            elif is_playing and is_stream_offline:
                badge_text_ctrl.value = "LIVE ➔ OFFLINE"
                badge_text_ctrl.color = ft.Colors.AMBER_400
                badge_dot_ctrl.bgcolor = ft.Colors.AMBER_400
                if badge_container:
                    badge_container.bgcolor = ft.Colors.with_opacity(0.35, "#78350F")
                    badge_container.tooltip = "Live-Stream offline. Wiedergabe läuft aus dem Aufnahme-Puffer."

        self._sync_player_action_visibility(entry)
        self._sync_player_mute_icon(entry)
        self._sync_player_play_pause_icon(entry)
        self._sync_player_favorite_icon(entry)
        self._sync_player_card_border(entry)
        self._update_player_card_progress_ui(entry)

    def _refresh_player_detail_controls(self):
        """Aktualisiert die Detail-Controls aller aktiven Player-Karten im Grid.

        Input:
            Keine (außer self).

        Was passiert:
            1. Iteriert über alle Einträge in self.entries.
            2. Ruft _refresh_player_detail_entry() für jeden Eintrag auf.

        Output:
            None: Synchronisiert die Oberfläche aller Player-Slots.
        """
        for entry in self.entries:
            self._refresh_player_detail_entry(entry)

    def _build_player_card(
        self,
        entry_id: int,
        src: str,
        label: str,
        original_src: str | None = None,
        source_type: str | None = None,
        player_state: dict[str, Any] | None = None,
        detail_status: ft.Text | None = None,
        detail_meta: ft.Text | None = None,
        is_live_cache: bool = False,
    ):
        """Konstruiert das vollständige Flet-UI-Karten-Control für eine Video-Player-Instanz via PlayerCardBuilder.

        Input:
            entry_id (int): Eindeutige ID des neuen Player-Eintrags.
            src (str): Wiedergabe-URL oder lokaler Dateipfad.
            label (str): Beschriftung des Players (z. B. Raumname oder Dateiname).
            original_src (str | None, optional): Ursprüngliche Quell-URL. Standard ist None.
            source_type (str | None, optional): Optionaler Quellentyp. Standard ist None.
            player_state (dict[str, Any] | None, optional): Optionaler vorheriger Player-Status. Standard ist None.
            detail_status (ft.Text | None, optional): Text-Control für den Status. Standard ist None.
            detail_meta (ft.Text | None, optional): Text-Control für Metadaten. Standard ist None.
            is_live_cache (bool, optional): Kennzeichnet Live-Cache-Wiedergabe. Standard ist False.

        Output:
            tuple[ft.Container, fv.Video]: Tupel aus dem fertigen Karten-Container und dem Video-Control.
        """
        return self._card_builder.build_player_card(
            entry_id=entry_id,
            src=src,
            label=label,
            original_src=original_src,
            source_type=source_type,
            player_state=player_state,
            detail_status=detail_status,
            detail_meta=detail_meta,
            is_live_cache=is_live_cache,
        )

    def _scale_player_card_controls(self, card: ft.Container, tile_width: float) -> None:
        """Skaliert Steuerleisten-Buttons, SliderTheme und Reglerknöpfe responsiv zur Kachelbreite via PlayerCardBuilder.

        Input:
            card (ft.Container): Kachel-Container des Players.
            tile_width (float): Aktuelle oder berechnete Breite der Kachel in Pixeln.

        Output:
            None: Modifiziert die Control-Eigenschaften der Kachel direkt im UI-Graph.
        """
        self._card_builder.scale_card_controls(card, tile_width)

    @property
    def _menu_builder(self):
        """Liefert den lazy-instanziierten Menü-Builder für alle Menüleisten.

        Input:
            Keine (außer self).

        Was passiert:
            1. Prüft, ob bereits eine Instanz von PlayerMenuBuilder in _cached_menu_builder existiert.
            2. Erstellt bei Bedarf eine neue PlayerMenuBuilder-Instanz mit Typ-Cast.
            3. Speichert und liefert die Menü-Builder-Instanz zurück.

        Output:
            PlayerMenuBuilder: Menü-Builder-Instanz zur Menüverwaltung.
        """
        from src.ui.player_menu_builder import PlayerMenuBuilder

        if not hasattr(self, "_cached_menu_builder") or self._cached_menu_builder is None:
            # HIER: cast() teilt Pylance mit, dass self zur Laufzeit das Hauptfenster ist.
            # Ein String-Literal "PlayerGridFlet" verhindert zirkuläre Importe im Type-Check.
            safe_host = cast("PlayerGridFlet", self) # <--- Mit Anführungszeichen als String!
            self._cached_menu_builder = PlayerMenuBuilder(safe_host)
            
        return self._cached_menu_builder

    @property
    def _card_builder(self):
        """Liefert den lazy-instanziierten Kachel-Builder für Player-Karten.

        Input:
            Keine (außer self).

        Was passiert:
            1. Prüft, ob bereits eine Instanz von PlayerCardBuilder in _cached_card_builder existiert.
            2. Erstellt bei Bedarf eine neue PlayerCardBuilder-Instanz mit Typ-Cast.
            3. Speichert und liefert die Card-Builder-Instanz zurück.

        Output:
            PlayerCardBuilder: Card-Builder-Instanz zur Erstellung und Skalierung von Player-Karten.
        """
        from src.ui.player_card_builder import PlayerCardBuilder

        if not hasattr(self, "_cached_card_builder") or self._cached_card_builder is None:
            safe_host = cast("PlayerGridFlet", self)
            self._cached_card_builder = PlayerCardBuilder(safe_host)

        return self._cached_card_builder

    def _refresh_file_menu(self):
        """Aktualisiert das Datei-Menü über den Menü-Builder.

        Input:
            Keine (außer self).

        Was passiert:
            1. Delegiert den Aufruf an self._menu_builder.refresh_file_menu().

        Output:
            None: Aktualisiert das Datei-Menü.
        """
        return self._menu_builder.refresh_file_menu()

    def _clear_file_history(self) -> None:
        """Leert den Dateiverlauf über den Menü-Builder.

        Input:
            Keine (außer self).

        Was passiert:
            1. Delegiert an self._menu_builder.clear_file_history().

        Output:
            None: Leert den Verlauf und aktualisiert die UI.
        """
        return self._menu_builder.clear_file_history()

    def _clear_url_history(self) -> None:
        """Leert den URL-Verlauf über den Menü-Builder.

        Input:
            Keine (außer self).

        Was passiert:
            1. Delegiert an self._menu_builder.clear_url_history().

        Output:
            None: Setzt den URL-Verlauf zurück.
        """
        return self._menu_builder.clear_url_history()

    def _build_file_action_items(self) -> list[ft.PopupMenuItem]:
        """Erstellt die Menüeinträge für dateibezogene Aktionen über den Menü-Builder.

        Input:
            Keine (außer self).

        Was passiert:
            1. Ruft self._menu_builder.build_file_action_items() auf.

        Output:
            list[ft.PopupMenuItem]: Liste von Flet-PopupMenuItem-Objekten.
        """
        return self._menu_builder.build_file_action_items()

    def _build_recording_action_items(self) -> list[ft.PopupMenuItem]:
        """Erstellt die aufnahme- und streambezogenen Menüeinträge über den Menü-Builder.

        Input:
            Keine (außer self).

        Was passiert:
            1. Ruft self._menu_builder.build_recording_action_items() auf.

        Output:
            list[ft.PopupMenuItem]: Liste von Menüeinträgen für URLs und Streams.
        """
        return self._menu_builder.build_recording_action_items()

    def _refresh_source_button(self):
        """Aktualisiert die Menüeinträge des Plus-Buttons über den Menü-Builder.

        Input:
            Keine (außer self).

        Was passiert:
            1. Delegiert an self._menu_builder.refresh_source_button().

        Output:
            None: Aktualisiert die Items des Flet-Buttons.
        """
        return self._menu_builder.refresh_source_button()

    def _refresh_recordings_menu(self):
        """Aktualisiert das Verlauf-/Aufnahmen-Menü über den Menü-Builder.

        Input:
            Keine (außer self).

        Was passiert:
            1. Delegiert an self._menu_builder.refresh_recordings_menu().

        Output:
            None: Aktualisiert das Menü in der Kopfzeile.
        """
        return self._menu_builder.refresh_recordings_menu()

    def _refresh_downloads_menu(self):
        """Aktualisiert das Download-Popup-Menü über den Menü-Builder.

        Input:
            Keine (außer self).

        Was passiert:
            1. Delegiert an self._menu_builder.refresh_downloads_menu().

        Output:
            None: Aktualisiert die Menüeinträge des Download-Buttons.
        """
        return self._menu_builder.refresh_downloads_menu()

    def _refresh_roomcards_menu(self):
        """Aktualisiert das Menü für die Roomcards-Web-Verbindung über den Menü-Builder.

        Input:
            Keine (außer self).

        Was passiert:
            1. Delegiert an self._menu_builder.refresh_roomcards_menu().

        Output:
            None: Konfiguriert den Roomcards-Menübutton.
        """
        return self._menu_builder.refresh_roomcards_menu()

    def open_roomcards_web(self, _=None):
        """Öffnet die gestaltete Roomcards-Web-UI im privaten Standardbrowser.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Liest Filterparameter (Feed-URL, Keywords, Tags, Match-Modus) aus app_settings.
            2. Baut die Ziel-URL auf dem lokalen Server-Port auf.
            3. Startet die Web-UI idempotent über open_roomcards_web_ui() im privaten Modus.
            4. Aktualisiert den UI-Status bei Erfolg oder Fehlern.

        Output:
            None: Startet den eingebetteten Server und öffnet den Webbrowser.
        """
        from urllib.parse import quote

        from src.roomcards.web_server import open_roomcards_web_ui

        self.status.value = "Starte Roomcards-Web-UI..."
        self.page.update()
        try:
            feed_url = self.app_settings.get("roomcard_feed_url") or getattr(self, "initial_roomcard_feed_url", None)
            keywords = self.app_settings.get("roomcard_keywords") or getattr(self, "initial_roomcard_keywords", "")
            tags = self.app_settings.get("roomcard_tags") or getattr(self, "initial_roomcard_tags", "")
            tag_mode = self.app_settings.get("roomcard_tag_match_mode") or getattr(self, "initial_roomcard_tag_mode", None)

            url = f"http://localhost:{self._roomcards_web_port}"
            query_params = []
            if feed_url:
                query_params.append(f"feed_url={quote(str(feed_url))}")
            if keywords:
                query_params.append(f"keywords={quote(str(keywords))}")
            if tags:
                query_params.append(f"tags={quote(str(tags))}")
            if tag_mode:
                query_params.append(f"tag_mode={quote(str(tag_mode))}")
            if query_params:
                url += "?" + "&".join(query_params)
            open_roomcards_web_ui(
                port=self._roomcards_web_port,
                on_open_room=lambda source, room: self._dispatch_roomcards_player_callback(
                    self._open_roomcard_in_grid, source, room
                ),
                on_download_room=lambda source, room: self._dispatch_roomcards_player_callback(
                    self._open_roomcard_download_dialog, source, room
                ),
                url=url,
                private=True,
            )
            self.status.value = "Roomcards-Web-UI geoeffnet."
        except Exception as exc:
            self.status.value = f"Roomcards-Web-UI konnte nicht gestartet werden: {exc}"
        self.page.update()

    def _dispatch_roomcards_player_callback(
        self, callback: Callable[..., None], *args: Any
    ) -> None:
        """Führt Web-UI-Aktionen im Event-Loop des Flet-Players aus."""

        async def invoke_callback() -> None:
            """Führt den Callback aus und protokolliert Fehler für den Aufrufer."""
            if getattr(self, "_shutdown_started", False):
                return
            try:
                callback(*args)
            except Exception as exc:
                append_runtime_log(
                    "system_resilience",
                    "roomcards_player_callback_failed",
                    callback=getattr(callback, "__name__", type(callback).__name__),
                    error=str(exc),
                )
                raise

        try:
            self.page.run_task(invoke_callback)
        except Exception as exc:
            append_runtime_log(
                "system_resilience",
                "roomcards_player_callback_dispatch_failed",
                callback=getattr(callback, "__name__", type(callback).__name__),
                error=str(exc),
            )
            raise

    def open_roomcards_window(self, _=None):
        """Startet die Roomcards-Web-UI in einem eigenständigen überwachten Prozess.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Liest Filterkonfigurationen aus app_settings aus.
            2. Erstellt die Prozessargumente (--roomcards-only, --roomcards-web).
            3. Startet den Subprozess über spawn_supervised_process() mit Prozessgruppe.
            4. Setzt die Statusmeldung der Benutzeroberfläche.

        Output:
            None: Startet den Subprozess und aktualisiert den Status.
        """
        import subprocess

        from src.runtime.core import build_main_entry_command, spawn_supervised_process

        self.status.value = "Starte Roomcards..."
        self.page.update()
        try:
            feed_url = self.app_settings.get("roomcard_feed_url") or getattr(self, "initial_roomcard_feed_url", None)
            keywords = self.app_settings.get("roomcard_keywords") or getattr(self, "initial_roomcard_keywords", "")
            tags = self.app_settings.get("roomcard_tags") or getattr(self, "initial_roomcard_tags", "")
            tag_mode = self.app_settings.get("roomcard_tag_match_mode") or getattr(self, "initial_roomcard_tag_mode", None)

            args = ["--roomcards-only", "--roomcards-web"]
            if feed_url:
                args.extend(["--roomcard-feed-url", str(feed_url)])
            if keywords:
                args.extend(["--roomcard-keywords", str(keywords)])
            if tags:
                args.extend(["--roomcard-tags", str(tags)])
            if tag_mode:
                args.extend(["--roomcard-tag-mode", str(tag_mode)])
            self._roomcards_process = spawn_supervised_process(
                build_main_entry_command(*args),
                creationflags=(
                    subprocess.CREATE_NEW_PROCESS_GROUP
                    if os.name == "nt"
                    else 0
                ),
            )
            self.status.value = "Roomcards gestartet."
        except Exception as exc:
            self.status.value = f"Roomcards konnten nicht gestartet werden: {exc}"
        self.page.update()
