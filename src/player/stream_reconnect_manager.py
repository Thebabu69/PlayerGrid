"""Stream Reconnect Manager für PlayerGrid.

Kapselt das asynchrone Wiederverbinden von getrennten oder offline gehenden Streams,
die Begrenzung gleichzeitiger Anfragen über ein Semaphor, das Dispatching an die Flet Page
sowie die Fehler-Klassifizierung und Reconnect-Countdowns.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import inspect
import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

from src.runtime.core import append_runtime_log

if TYPE_CHECKING:
    from src.player.player_grid import PlayerGridFlet

logger = logging.getLogger(__name__)


def claim_player_reconnect_task(
    host: Any, entry_id: int, task: asyncio.Task[Any]
) -> bool:
    """Belegt den gemeinsamen Reconnect-Slot pro Player."""
    tasks = host.__dict__.setdefault("_player_reconnect_tasks", {})
    existing_task = tasks.get(entry_id)
    if existing_task is not None and not existing_task.done():
        return False
    tasks[entry_id] = task
    return True


def release_player_reconnect_task(
    host: Any, entry_id: int, task: asyncio.Task[Any]
) -> None:
    tasks = host.__dict__.get("_player_reconnect_tasks", {})
    if tasks.get(entry_id) is task:
        tasks.pop(entry_id, None)


class StreamReconnectManager:
    """Verwaltet Wiederverbindungsversuche und Offline-Zustände von Video-Streams."""

    def __init__(self, host: PlayerGridFlet | Any) -> None:
        """Initialisiert den StreamReconnectManager mit einer Host-Instanz."""
        self.host = host

    def get_reconnect_semaphore(self) -> asyncio.Semaphore:
        """Liefert das Semaphor zur Begrenzung gleichzeitiger Reconnect-Auflösungen (maximal 2)."""
        sem = getattr(self.host, "_reconnect_semaphore_obj", None)
        if sem is None:
            sem = asyncio.Semaphore(2)
            self.host._reconnect_semaphore_obj = sem
        return sem

    @staticmethod
    def _find_recording_playback_path(job: dict[str, Any] | None) -> Path | None:
        """Findet eine vorhandene Haupt- oder Part-Datei für die lokale Wiedergabe."""
        if not isinstance(job, dict):
            return None
        output_file = job.get("output_file")
        if not isinstance(output_file, (Path, str)) or not output_file:
            return None

        from src.player.media_utils import find_recording_parts, parse_part_number

        output_path = Path(output_file)
        candidates = find_recording_parts(output_path)
        usable: list[Path] = []
        for candidate in candidates:
            try:
                if candidate.is_file() and candidate.stat().st_size > 0:
                    usable.append(candidate)
            except OSError:
                continue
        if output_path in usable:
            return output_path
        part_candidates = [
            candidate
            for candidate in usable
            if parse_part_number(candidate) is not None
        ]
        if part_candidates:
            return max(
                part_candidates,
                key=lambda candidate: parse_part_number(candidate) or 0,
            )
        return usable[-1] if usable else None

    async def _seek_recording_to_position(
        self, video: Any, position_ms: int
    ) -> tuple[int, int] | None:
        """Setzt die lokale Aufnahme nach dem Quellenwechsel auf die bisherige Position."""
        if position_ms <= 0:
            return None
        get_duration = getattr(video, "get_duration", None)
        seek = getattr(video, "seek", None)
        if not callable(get_duration) or not callable(seek):
            return None

        duration_ms = 0
        for attempt in range(3):
            try:
                duration = get_duration()
                if inspect.isawaitable(duration):
                    duration = await asyncio.wait_for(duration, timeout=0.5)
                coerce_position = getattr(self.host, "_coerce_position_ms", None)
                duration_ms = (
                    coerce_position(duration)
                    if callable(coerce_position)
                    else max(0, int(duration or 0))
                )
                if duration_ms > 0:
                    break
            except Exception:
                if attempt == 2:
                    logger.warning(
                        "Could not read local recording duration for position handoff",
                        exc_info=True,
                    )
            if attempt < 2:
                await asyncio.sleep(0.1)
        if duration_ms <= 0:
            return None

        target_ms = max(0, min(position_ms, duration_ms - 1000))
        try:
            seek_result = seek(target_ms)
            if inspect.isawaitable(seek_result):
                await asyncio.wait_for(seek_result, timeout=2.0)
        except Exception:
            logger.warning(
                "Could not seek local recording to %s ms", target_ms, exc_info=True
            )
            return None
        return target_ms, duration_ms

    def dispatch_stream_reconnect_task(
        self, entry: dict[str, Any], room_url: str, reconnect_count: int
    ) -> None:
        """Startet den Reconnect-Task asynchron im Hintergrund ohne Blockierung der Hauptschleife."""
        entry_id = int(entry.get("id") or 0)
        run_task = getattr(self.host.page, "run_task", None) if hasattr(self.host, "page") else None
        page_dispatch_error = None
        if callable(run_task):
            try:
                run_task(
                    self.async_reconnect_stream_task,
                    entry_id,
                    room_url,
                    reconnect_count,
                )
                return
            except Exception as exc:
                page_dispatch_error = exc
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(
                self.async_reconnect_stream_task(entry_id, room_url, reconnect_count)
            )
        except Exception as exc:
            find_entry = getattr(self.host, "_find_entry", None)
            current_entry = find_entry(entry_id) if callable(find_entry) else None
            if current_entry is not None:
                stream_status = current_entry.get("stream_status")
                if isinstance(stream_status, dict):
                    stream_status["check_running"] = False
            append_runtime_log(
                "system_resilience",
                "stream_reconnect_dispatch_failed",
                entry_id=entry_id,
                error_type=type(exc).__name__,
                error=str(exc),
                page_dispatch_error=(
                    str(page_dispatch_error) if page_dispatch_error else None
                ),
            )
        else:
            if page_dispatch_error is not None:
                append_runtime_log(
                    "system_resilience",
                    "stream_reconnect_page_dispatch_failed",
                    entry_id=entry_id,
                    error_type=type(page_dispatch_error).__name__,
                    error=str(page_dispatch_error),
                    fallback="asyncio",
                )

    async def async_reconnect_stream_task(
        self, entry_id: int, room_url: str, reconnect_count: int
    ) -> None:
        """Registriert den Reconnect-Task, damit das Schließen der Kachel ihn abbrechen kann."""
        tasks = self.host.__dict__.setdefault("_stream_reconnect_tasks", {})
        current_task = asyncio.current_task()
        if current_task is not None:
            if not claim_player_reconnect_task(
                self.host, entry_id, current_task
            ):
                return
            tasks[entry_id] = current_task
        try:
            if current_task is not None:
                find_entry = getattr(self.host, "_find_entry", None)
                get_session = getattr(self.host, "_get_player_session", None)
                entry = find_entry(entry_id) if callable(find_entry) else None
                if entry is not None and callable(get_session):
                    session = get_session(entry)
                    own_task = getattr(session, "own_task", None)
                    if callable(own_task):
                        own_task(current_task)
            await self._async_reconnect_stream_task_impl(
                entry_id, room_url, reconnect_count
            )
        finally:
            if current_task is not None and tasks.get(entry_id) is current_task:
                tasks.pop(entry_id, None)
            if current_task is not None:
                release_player_reconnect_task(
                    self.host, entry_id, current_task
                )
            find_entry = getattr(self.host, "_find_entry", None)
            entry = find_entry(entry_id) if callable(find_entry) else None
            if entry is not None:
                stream_status = entry.get("stream_status")
                if isinstance(stream_status, dict):
                    stream_status["check_running"] = False

    async def _async_reconnect_stream_task_impl(
        self, entry_id: int, room_url: str, reconnect_count: int
    ) -> None:
        """Führt die Netzwerk-Auflösung und Wiederverbindung off-thread im Hintergrund durch."""
        entry = self.host._find_entry(entry_id)
        if not entry:
            return
        label = entry.get("label") or "Stream"
        append_runtime_log(
            "player",
            "reconnect_started",
            entry_id=entry_id,
            label=label,
            attempt=reconnect_count + 1,
        )

        from src.player.player_grid import PLAYER_RECONNECT_INTERVALS_SECONDS

        sem = self.get_reconnect_semaphore()
        resolve_err = ""
        new_source = None
        try:
            async with sem:
                from src.player.room_playback import resolve_room_playback_source

                new_source = await asyncio.wait_for(
                    asyncio.to_thread(resolve_room_playback_source, room_url),
                    timeout=8.0,
                )
        except Exception as exc:
            resolve_err = str(exc)
            append_runtime_log(
                "player",
                "reconnect_resolution_failed",
                entry_id=entry_id,
                label=label,
                attempt=reconnect_count + 1,
                error_type=type(exc).__name__,
                error=resolve_err,
            )

        # Entry könnte während des asynchronen Wartens aus dem Grid entfernt worden sein
        entry = self.host._find_entry(entry_id)
        if not entry:
            return
        stream_status = self.host._ensure_entry_stream_status(entry)

        if new_source:
            append_runtime_log(
                "player",
                "reconnect_resolution_succeeded",
                entry_id=entry_id,
                label=label,
                attempt=reconnect_count + 1,
            )
            entry["src"] = new_source
            entry["playback_src"] = new_source
            entry["last_playlist_refresh_size"] = None
            player_state = self.host._ensure_entry_player_state(entry)
            player_state["position_ms"] = 0
            player_state["duration_ms"] = 0
            player_state["playing"] = False
            player_state["user_paused"] = False

            video = entry.get("video")
            play_result = False
            if video is not None:
                try:
                    import flet_video as fv

                    video.autoplay = True
                    video.playlist = [fv.VideoMedia(new_source)]
                    update_video = getattr(video, "update", None)
                    if callable(update_video):
                        update_video()
                    play_result = await self.host._safe_video_play(video)
                    if play_result is False:
                        raise RuntimeError("video.play() failed after reconnect")
                    player_state["playing"] = True
                except Exception:
                    append_runtime_log(
                        "player",
                        "reconnect_playlist_or_play_failed",
                        entry_id=entry_id,
                        label=label,
                        error_type="PlaybackBridgeError",
                    )
            else:
                # Without a video control there is no evidence that playback
                # was actually restarted.
                play_result = False

            if play_result is False:
                player_state["playing"] = False
                player_state["user_paused"] = True
                self.host._set_entry_stream_status(
                    entry, "checking", "Quelle gefunden, Wiedergabe konnte nicht gestartet werden."
                )
                self.host._refresh_player_detail_entry(entry)
                return

            append_runtime_log(
                "player",
                "reconnect_marked_playing",
                entry_id=entry_id,
                label=label,
                position_ms=player_state.get("position_ms"),
            )

            stream_status["reconnect_attempts"] = 0
            stream_status["next_reconnect_at"] = None
            self.host._set_entry_stream_status(
                entry, "playing", "Wiederverbindung erfolgreich."
            )
            self.host._refresh_player_detail_entry(entry)
            if hasattr(self.host, "status") and self.host.status:
                self.host.status.value = f"{label}: Wiederverbindung erfolgreich."
            if hasattr(self.host, "page") and self.host.page:
                try:
                    self.host.page.update()
                except Exception:
                    pass
        else:
            classified_state, classified_reason = self.host._classify_room_probe_failure(resolve_err)
            is_terminal = classified_state in {"ended", "offline", "private", "password"}

            next_attempt = reconnect_count + 1
            if not is_terminal and next_attempt <= len(PLAYER_RECONNECT_INTERVALS_SECONDS):
                delay = PLAYER_RECONNECT_INTERVALS_SECONDS[next_attempt - 1]
                stream_status["reconnect_attempts"] = next_attempt
                stream_status["next_reconnect_at"] = datetime.now() + timedelta(seconds=delay)
                self.host._set_entry_stream_status(
                    entry,
                    "checking",
                    f"Verbindung verloren. Reconnect {next_attempt}/3 in {delay}s...",
                )
                self.host._refresh_player_detail_entry(entry)
                if hasattr(self.host, "page") and self.host.page:
                    try:
                        self.host.page.update()
                    except Exception:
                        pass
            else:
                stream_status["reconnect_attempts"] = 0
                stream_status["next_reconnect_at"] = None
                self.host._set_entry_stream_status(entry, classified_state, classified_reason)

                # Bei aktiver lokaler Aufnahme/Datei: Download stoppen, aber Wiedergabe bis zum echten Ende laufen lassen.
                # Dialog "Aufnahme behalten oder löschen?" erst beim Schließen der Kachel anzeigen!
                has_local_playback = False
                file_path = entry.get("file_path")
                if isinstance(file_path, Path) and file_path.exists():
                    has_local_playback = True
                elif str(entry.get("src", "")).startswith("file://"):
                    has_local_playback = True

                stopped_job = self.host._stop_auto_record_for_entry(entry)
                if stopped_job is not None:
                    entry["pending_recording_job"] = stopped_job
                    recording_path = self._find_recording_playback_path(stopped_job)
                    if recording_path is not None:
                        file_path = recording_path
                        has_local_playback = True

                if has_local_playback and isinstance(file_path, Path):
                    local_source = file_path.as_uri()
                    if entry.get("src") != local_source:
                        entry["file_path"] = file_path
                        entry["src"] = local_source
                        entry["playback_src"] = local_source
                        entry["last_playlist_refresh_size"] = None
                        player_state = self.host._ensure_entry_player_state(entry)
                        user_paused = bool(player_state.get("user_paused", False))
                        try:
                            resume_position_ms = max(
                                0, int(player_state.get("position_ms") or 0)
                            )
                        except (TypeError, ValueError):
                            resume_position_ms = 0
                        player_state["position_ms"] = 0
                        player_state["duration_ms"] = 0
                        if not user_paused:
                            player_state["playing"] = False
                        video = entry.get("video")
                        if video is not None:
                            try:
                                import flet_video as fv

                                video.autoplay = not user_paused
                                video.playlist = [fv.VideoMedia(local_source)]
                                # Flet übernimmt einen Playlist-Wechsel nicht
                                # zuverlässig in das native Control, solange
                                # kein Update ausgelöst wurde. Ohne diesen
                                # Flush kann die native Uhr weiterlaufen,
                                # während noch das alte Streambild angezeigt
                                # wird.
                                update_video = getattr(video, "update", None)
                                if callable(update_video):
                                    update_video()
                                if not user_paused:
                                    play_result = await self.host._safe_video_play(video)
                                    if play_result is not False:
                                        player_state["playing"] = True
                                        seek_result = await self._seek_recording_to_position(
                                            video, resume_position_ms
                                        )
                                        if seek_result is not None:
                                            (
                                                player_state["position_ms"],
                                                player_state["duration_ms"],
                                            ) = seek_result
                                    else:
                                        player_state["user_paused"] = True
                                logger.info(
                                    "Reconnect terminal: switched entry %s to recording %s",
                                    entry_id,
                                    file_path,
                                )
                            except Exception:
                                logger.exception(
                                    "Could not switch entry %s to local recording %s",
                                    entry_id,
                                    file_path,
                                )
                                has_local_playback = False

                if has_local_playback:
                    entry["stream_offline"] = True
                    cancel_mon = getattr(self.host, "_cancel_growing_monitor", None)
                    if callable(cancel_mon):
                        cancel_mon(entry)
                    self.host._refresh_player_detail_entry(entry)
                else:
                    player_state = self.host._ensure_entry_player_state(entry)
                    player_state["playing"] = False
                    player_state["user_paused"] = True
                    entry["stream_ended"] = True
                    cancel_mon = getattr(self.host, "_cancel_growing_monitor", None)
                    if callable(cancel_mon):
                        cancel_mon(entry)
                    video = entry.get("video")
                    if video is not None:
                        await self.host._safe_video_stop(video)
                    self.host._refresh_player_detail_entry(entry)

                if hasattr(self.host, "page") and self.host.page and getattr(self.host, "_active_dialog", None) is None:
                    try:
                        self.host.page.update()
                    except Exception:
                        pass
