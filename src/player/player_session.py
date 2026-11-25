"""Kapselt Laufzeit-, Video- und Task-Ownership fuer einen einzelnen Player-Slot."""

from __future__ import annotations

import asyncio
import inspect
import uuid
from typing import Any

import flet as ft


class PlayerSession:
    """Fassade fuer die nativen Befehle und den Zustand eines Player-Eintrags."""

    def __init__(self, host: Any, entry: dict[str, Any]) -> None:
        self.host = host
        self.entry = entry
        self.entry_id = int(entry.get("id") or 0)
        self.session_id = str(entry.setdefault("session_id", uuid.uuid4().hex))
        self.video = entry.get("video")
        self.lock = asyncio.Lock()
        self.disposed = False
        self._owned_tasks: set[Any] = set()
        log_event = getattr(host, "_log_player_event", None)
        if callable(log_event):
            log_event("session_started", entry, session_id=self.session_id)

    def own_task(self, task: Any) -> Any:
        """Bindet eine playerbezogene Hintergrundaufgabe an diese Session."""
        if task is None:
            return task
        if self.disposed:
            cancel = getattr(task, "cancel", None)
            if callable(cancel):
                cancel()
            return task
        self._owned_tasks.add(task)
        add_done_callback = getattr(task, "add_done_callback", None)
        if callable(add_done_callback):
            add_done_callback(lambda completed: self._owned_tasks.discard(completed))
        return task

    def state(self) -> dict[str, Any]:
        ensure = getattr(self.host, "_ensure_entry_player_state", None)
        if callable(ensure):
            return ensure(self.entry)
        return self.entry.setdefault("player_state", {})

    def status_summary(self) -> dict[str, Any]:
        """Liefert den kanonischen sichtbaren Status dieses Players."""
        derive = getattr(self.host, "_derive_player_status", None)
        if callable(derive):
            return derive(self.entry)
        return {
            "key": "stopped",
            "detail": "Angehalten",
            "entry_id": self.entry_id,
            "session_id": self.session_id,
        }

    def request_reload(self) -> bool:
        """Fordert einen Reload über den zentralen Host-Reconnect an."""
        if self.disposed:
            return False
        reconnect = getattr(self.host, "_reconnect_player_source", None)
        if not callable(reconnect):
            return False
        reconnect(self.entry_id, is_reload=True)
        return True

    async def set_playing(self, playing: bool) -> bool:
        """Seriell Wiedergabe oder Pause auf dem nativen Video-Control ausfuehren."""
        if self.disposed:
            return False
        async with self.lock:
            player_state = self.state()
            player_state["playing"] = bool(playing)
            player_state["user_paused"] = not playing
            if playing:
                safe_play = getattr(self.host, "_safe_video_play", None)
                result = await safe_play(self.video) if callable(safe_play) else False
            else:
                safe_pause = getattr(self.host, "_safe_video_pause", None)
                pause_result = (
                    await safe_pause(self.video) if callable(safe_pause) else None
                )
                result = pause_result is not False
            player_state["playing"] = bool(result and playing)
            if not player_state["playing"]:
                player_state["user_paused"] = True
            return bool(result)

    def set_muted(self, muted: bool) -> None:
        """Muted-Zustand und nativen Lautstaerke-Wert gemeinsam setzen."""
        if self.disposed:
            return
        player_state = self.state()
        muted = bool(muted)
        player_state["muted"] = muted
        if muted:
            current_volume = float(player_state.get("volume", 100.0) or 0.0)
            if current_volume > 0:
                player_state["saved_volume"] = current_volume
            self.video.muted = True
            self.video.volume = 0.0
            return
        saved_volume = float(player_state.get("saved_volume", 0.0) or 0.0)
        if saved_volume <= 0:
            saved_volume = float(player_state.get("volume", 100.0) or 100.0)
        self.set_volume(saved_volume)

    def set_volume(self, volume: float) -> None:
        """Eine Player-Lautstaerke mit Master-Volume und Muted-Status synchronisieren."""
        if self.disposed:
            return
        normalize = getattr(self.host, "_normalize_player_volume", None)
        volume = normalize(volume) if callable(normalize) else max(0.0, min(100.0, float(volume)))
        player_state = self.state()
        master_volume = 100.0
        master_slider = getattr(self.host, "master_volume_slider", None)
        if master_slider is not None:
            master_volume = max(
                0.0,
                min(100.0, float(getattr(master_slider, "value", 100.0) or 100.0)),
            )
        else:
            app_settings = getattr(self.host, "app_settings", None)
            if isinstance(app_settings, dict):
                master_volume = max(
                    0.0,
                    min(100.0, float(app_settings.get("master_volume", 100.0) or 100.0)),
                )
        player_state["volume"] = volume
        player_state["muted"] = volume == 0 or master_volume == 0
        if volume > 0:
            player_state["saved_volume"] = volume
        self.video.volume = max(0.0, min(100.0, volume * master_volume / 100.0))
        self.video.muted = bool(player_state["muted"])

    async def seek_to(self, target_ms: int) -> bool:
        """Seriell zum Ziel springen und asynchrone/native Fallback-Typen tragen."""
        if self.disposed:
            return False
        async with self.lock:
            player_state = self.state()
            player_state["is_seeking"] = True
            log_event = getattr(self.host, "_log_player_event", None)
            if callable(log_event):
                log_event("seek_started", self.entry, session_id=self.session_id, target_pos_ms=max(0, int(target_ms)))
            succeeded = False
            try:
                for seek_arg in (ft.Duration(milliseconds=max(0, int(target_ms))), max(0, int(target_ms))):
                    try:
                        result = self.video.seek(seek_arg)
                        if inspect.isawaitable(result):
                            await asyncio.wait_for(result, timeout=2.0)
                        succeeded = True
                        break
                    except Exception:
                        continue
                if succeeded:
                    player_state["position_ms"] = max(0, int(target_ms))
                if callable(log_event):
                    log_event(
                        "seek_completed" if succeeded else "seek_failed",
                        self.entry,
                        session_id=self.session_id,
                        target_pos_ms=max(0, int(target_ms)),
                        position_ms=player_state.get("position_ms", 0),
                    )
                return succeeded
            finally:
                player_state["is_seeking"] = False
                player_state.pop("seek_started_at", None)

    async def stop(self) -> None:
        """Stoppt die Wiedergabe sicher, leert die Playlist und gibt Dateihandles frei."""
        if self.disposed:
            return
        async with self.lock:
            safe_stop = getattr(self.host, "_safe_video_stop", None)
            if callable(safe_stop) and self.video is not None:
                await safe_stop(self.video)
            else:
                try:
                    if self.video is not None:
                        self.video.autoplay = False
                        self.video.playlist = []
                except Exception:
                    pass
            player_state = self.state()
            player_state["playing"] = False
            player_state["user_paused"] = True

    def dispose(self) -> None:
        """Stoppt Folgeaktionen und entsperrt native Befehle fuer entfernte Player."""
        if self.disposed:
            return
        self.disposed = True
        legacy_task = self.entry.pop("_growing_monitor_task", None)
        if legacy_task is not None:
            self._owned_tasks.add(legacy_task)
        for task in tuple(self._owned_tasks):
            cancel = getattr(task, "cancel", None)
            if callable(cancel):
                cancel()
        self._owned_tasks.clear()
        log_event = getattr(self.host, "_log_player_event", None)
        if callable(log_event):
            log_event("session_disposed", self.entry, session_id=self.session_id)
        cancel = getattr(self.host, "_cancel_player_reconnect_tasks", None)
        if callable(cancel):
            cancel(self.entry_id)
        try:
            self.video.autoplay = False
            self.video.playlist = []
        except Exception:
            pass
