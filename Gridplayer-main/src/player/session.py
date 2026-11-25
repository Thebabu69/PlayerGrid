from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Callable
from urllib.parse import urlparse
from typing import Any

import flet as ft
import flet_video as ftv

from media.backend import (
    is_growing_mkv_source,
    is_hls_url,
    monitor_growing_media_duration,
)
from player.controls import PlayerControls
from ui.tile import PlayerTile

log = logging.getLogger("app.player")
PLAYBACK_PROGRESS_CHECK_INTERVAL_SECONDS = 3.0
PLAYBACK_STALL_THRESHOLD_SECONDS = 15.0


def format_time(seconds: float) -> str:
    total_seconds = max(0, int(seconds))
    hours, remainder = divmod(total_seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours:02}:{minutes:02}:{secs:02}"
    return f"{minutes:02}:{secs:02}"


class PlayerSession:
    """One media source: its Flet video, playback state and controls."""

    def __init__(
        self,
        page: ft.Page,
        player_id: int,
        source: str,
        *,
        on_activate: Callable[[int], None],
        on_remove: Callable[[int], None],
        is_active: Callable[[], bool],
        is_selected: Callable[[], bool],
        on_status_change: Callable[[], None],
        on_state_change: Callable[[], None],
        resolution_label: str | None = None,
    ):
        self.page = page
        self.player_id = player_id
        self.source = source
        self.resolution_label = resolution_label
        self.on_activate = on_activate
        self.on_remove = on_remove
        self.is_active = is_active
        self.is_selected = is_selected
        self.on_status_change = on_status_change
        self.on_state_change = on_state_change
        self.playback: dict[str, Any] = {
            "position": 0.0,
            "duration": 0.0,
            "playing": True,
            "muted": False,
            "volume": 100.0,
            "speed": 1.0,
            "repeat": False,
            "subtitles": False,
            "show_remaining": False,
        }
        self._duration_task: asyncio.Task | None = None
        self._playback_watchdog_task: asyncio.Task | None = None
        self._last_progress_at: float | None = None
        self._playback_stall_reported = False
        self._menu_open = False
        self._video_ready = False
        self._playback_observed = False
        self._last_position: float | None = None
        self._playback_lock = asyncio.Lock()
        self._retry_count = 0
        self._media_failed = False
        self._resume_after_error = False
        self.controls = PlayerControls(self._build_actions())
        self.video = self._make_video()
        self.tile_component = PlayerTile(
            page,
            player_id,
            self.video,
            self.controls.content,
            on_activate=on_activate,
            on_remove=on_remove,
            on_retry=self.retry,
        )
        self.tile = self.tile_component.container

    def _make_video(self) -> ftv.Video:
        return ftv.Video(
            key=f"video-{self.player_id}-{self._retry_count}",
            expand=True,
            autoplay=True,
            fit=ft.BoxFit.COVER,
            controls={
                ftv.VideoControlsMode.NORMAL: None,
                ftv.VideoControlsMode.FULLSCREEN: None,
                ftv.VideoControlsMode.DEFAULT: None,
            },
            playlist=[ftv.VideoMedia(self.source)],
            subtitle_track=ftv.VideoSubtitleTrack.none(),
            on_load=self._on_video_load,
            on_error=self._on_video_error,
            on_position_change=self._on_position_change,
            on_duration_change=self._on_duration_change,
        )

    def retry(self) -> None:
        if self._media_failed:
            self.playback["playing"] = self._resume_after_error
            self._media_failed = False
            self._resume_after_error = False
        self._retry_count += 1
        self._video_ready = False
        self._playback_observed = False
        self._last_position = None
        self._last_progress_at = None
        self._playback_stall_reported = False
        if self._playback_watchdog_task is not None and not self._playback_watchdog_task.done():
            self._playback_watchdog_task.cancel()
        self._playback_watchdog_task = None
        if self._duration_task is not None and not self._duration_task.done():
            self._duration_task.cancel()
        self._duration_task = None
        self.video = self._make_video()
        self.video.muted = self.playback["muted"]
        self.video.volume = 0.0 if self.playback["muted"] else self.playback["volume"]
        self.video.playback_rate = self.playback["speed"]
        stack = self.tile_component.container.content
        stack.controls[0] = self.video
        self.tile_component.set_status("Lade Stream erneut …")
        self.page.update()

    def _build_actions(self) -> dict[str, Callable]:
        return {
            "play_pause": self.toggle_play_pause,
            "seek_back": lambda: self.seek_by(-10),
            "seek_forward": lambda: self.seek_by(10),
            "seek_preview": self._on_seek_preview,
            "seek": self._on_seek,
            "toggle_time": self.toggle_time_display,
            "mute": self.toggle_mute,
            "volume": self._on_volume_change,
            "speed_down": lambda: self.change_speed(-0.25),
            "speed_up": lambda: self.change_speed(0.25),
            "repeat": self.toggle_repeat,
            "subtitles": self.toggle_subtitles,
            "live": self.jump_to_live,
            "reload": self.retry,
            "fullscreen": self.toggle_fullscreen,
            "menu_open": self.set_menu_open,
        }

    def set_size(self, width: float) -> None:
        self.controls.set_scale(width)

    def set_menu_open(self, is_open: bool) -> None:
        self._menu_open = is_open
        self.tile_component.set_menu_open(is_open)

    def _update_time(self, position: float | None = None) -> None:
        duration = self.playback["duration"]
        current = self.playback["position"] if position is None else position
        if duration > 0:
            if self.playback["show_remaining"]:
                remaining = max(0.0, duration - current)
                self.controls.time_label.value = (
                    f"{format_time(current)} / -{format_time(remaining)}"
                )
            else:
                self.controls.time_label.value = (
                    f"{format_time(current)} / {format_time(duration)}"
                )
            self.controls.progress.disabled = False
            self.controls.progress.value = min(
                100.0, max(0.0, current / duration * 100.0)
            )
        else:
            self.controls.time_label.value = f"{format_time(current)} / LIVE"
            self.controls.progress.value = 0.0
            self.controls.progress.disabled = True

    def refresh_progress(
        self, *, update_page: bool = True, schedule_update: bool = False
    ) -> None:
        self._update_time()
        self.tile_component.set_info(self.status_summary(), active=self.is_selected())
        self.controls.play_button.icon = (
            ft.Icons.PAUSE if self.playback["playing"] else ft.Icons.PLAY_ARROW
        )
        self.controls.mute_button.icon = (
            ft.Icons.VOLUME_OFF if self.playback["muted"] else ft.Icons.VOLUME_UP
        )
        self.controls.repeat_label.value = (
            "Wiederholen: Ein" if self.playback["repeat"] else "Wiederholen: Aus"
        )
        self.controls.subtitle_label.value = (
            "Untertitel: Ein" if self.playback["subtitles"] else "Untertitel: Aus"
        )
        self.controls.speed_label.value = f"{self.playback['speed']:.2g}×"
        if update_page:
            if schedule_update:
                self.page.schedule_update()
            else:
                self.page.update()

    async def set_playing(self, playing: bool, *, update_page: bool = True) -> None:
        async with self._playback_lock:
            if self._media_failed:
                if playing:
                    self._resume_after_error = True
                    self.retry()
                else:
                    self._resume_after_error = False
                    self.playback["playing"] = False
                    self.refresh_progress(update_page=update_page)
                return
            if not self._video_ready:
                # Keep the requested state; apply it as soon as the media loads.
                self.playback["playing"] = playing
                self.refresh_progress(update_page=update_page)
                return
            try:
                if playing:
                    await self.video.play()
                else:
                    await self.video.pause()
            except Exception:
                log.warning(
                    "Player %s could not change playback state to %s",
                    self.player_id,
                    "playing" if playing else "paused",
                    exc_info=True,
                )
                return
            self.playback["playing"] = playing
            if playing:
                self._last_progress_at = time.monotonic()
                self._playback_stall_reported = False
            elif self._playback_stall_reported:
                self._playback_stall_reported = False
                self.tile_component.set_status(None)
            self.refresh_progress(update_page=update_page)
            self.on_status_change()

    def set_muted(self, muted: bool, *, update_page: bool = True) -> None:
        self.playback["muted"] = muted
        self.video.muted = muted
        self.video.volume = 0.0 if muted else self.playback["volume"]
        self.refresh_progress(update_page=update_page)
        self.on_state_change()

    async def seek_to(self, seconds: float) -> None:
        target = max(0.0, seconds)
        duration = self.playback["duration"]
        if duration > 0:
            target = min(target, duration)
        target_ms = int(target * 1000)
        try:
            await self.video.seek(ft.Duration(milliseconds=target_ms))
        except Exception:
            try:
                await self.video.seek(target_ms)
            except Exception:
                log.debug("Seek failed", exc_info=True)
                return
        self.playback["position"] = target
        self.refresh_progress()

    async def seek_by(self, delta_seconds: float) -> None:
        position = self.playback["position"]
        try:
            current = await self.video.get_current_position()
            position = current.in_microseconds / 1_000_000
        except Exception:
            pass
        await self.seek_to(position + delta_seconds)

    async def toggle_play_pause(self) -> None:
        await self.set_playing(not self.playback["playing"])

    def _on_seek_preview(self, e) -> None:
        duration = self.playback["duration"]
        if duration <= 0:
            return
        preview_position = duration * float(e.control.value or 0) / 100.0
        self._update_time(preview_position)
        self.page.update()

    async def _on_seek(self, e) -> None:
        duration = self.playback["duration"]
        if duration > 0:
            await self.seek_to(duration * float(e.control.value or 0) / 100.0)

    def toggle_time_display(self) -> None:
        self.playback["show_remaining"] = not self.playback["show_remaining"]
        self.refresh_progress()
        self.on_state_change()

    def toggle_mute(self) -> None:
        self.playback["muted"] = not self.playback["muted"]
        if not self.playback["muted"] and self.playback["volume"] <= 0:
            self.playback["volume"] = 50.0
            self.controls.volume.value = 50.0
        self.video.muted = self.playback["muted"]
        self.video.volume = 0.0 if self.playback["muted"] else self.playback["volume"]
        self.refresh_progress()
        self.on_state_change()

    def _on_volume_change(self, e) -> None:
        volume = min(100.0, max(0.0, float(e.control.value or 0)))
        self.playback["volume"] = volume
        self.playback["muted"] = volume <= 0
        self.video.volume = volume
        self.video.muted = self.playback["muted"]
        self.refresh_progress()
        self.on_state_change()

    def change_speed(self, delta: float) -> None:
        speed = min(3.0, max(0.25, self.playback["speed"] + delta))
        self.playback["speed"] = round(speed, 2)
        self.video.playback_rate = self.playback["speed"]
        self.refresh_progress()
        self.on_state_change()

    def toggle_repeat(self) -> None:
        self.playback["repeat"] = not self.playback["repeat"]
        self.video.playlist_mode = (
            ftv.PlaylistMode.SINGLE
            if self.playback["repeat"]
            else ftv.PlaylistMode.NONE
        )
        self.refresh_progress()
        self.on_state_change()

    def toggle_subtitles(self) -> None:
        self.playback["subtitles"] = not self.playback["subtitles"]
        self.video.subtitle_track = (
            ftv.VideoSubtitleTrack.auto()
            if self.playback["subtitles"]
            else ftv.VideoSubtitleTrack.none()
        )
        self.refresh_progress()
        self.on_state_change()

    async def jump_to_live(self) -> None:
        duration = self.playback["duration"]
        if duration <= 0:
            try:
                current_duration = await self.video.get_duration()
                duration = current_duration.in_microseconds / 1_000_000
            except Exception:
                return
        if duration > 0:
            await self.seek_to(max(0.0, duration - 1.0))

    def toggle_fullscreen(self) -> None:
        self.video.fullscreen = not self.video.fullscreen
        self.controls.fullscreen_button.icon = (
            ft.Icons.FULLSCREEN_EXIT
            if self.video.fullscreen
            else ft.Icons.FULLSCREEN
        )
        self.page.update()

    def _on_position_change(self, e) -> None:
        position = e.data.in_microseconds / 1_000_000
        self.playback["position"] = position
        previous_position = self._last_position
        if (
            self.playback["playing"]
            and previous_position is not None
            and position > previous_position + 0.05
        ):
            self._playback_observed = True
            self._last_progress_at = time.monotonic()
            if self._playback_stall_reported:
                log.info(
                    "Player %s playback resumed at %.2fs",
                    self.player_id,
                    position,
                )
                self._playback_stall_reported = False
                self.tile_component.set_status(None)
        self._last_position = position
        self.refresh_progress(schedule_update=True)

    def _on_duration_change(self, e) -> None:
        seconds = e.data.in_microseconds / 1_000_000
        self._set_duration(seconds)

    def _apply_polled_duration(self, seconds: float) -> None:
        self._set_duration(seconds)

    def _set_duration(self, seconds: float) -> None:
        if seconds > self.playback["duration"]:
            self.playback["duration"] = seconds
            self.refresh_progress(schedule_update=True)
            self.on_status_change()

    def status_summary(self) -> str:
        parsed = urlparse(self.source)
        if is_growing_mkv_source(self.source):
            source_kind = "MKV · wächst"
        elif parsed.scheme == "file":
            source_kind = "DATEI"
        elif is_hls_url(self.source):
            source_kind = "HLS"
        elif parsed.scheme in {"http", "https"}:
            source_kind = "URL"
        else:
            source_kind = "VIDEO"
        if self.playback["duration"] > 0 and source_kind in {"DATEI", "VIDEO"}:
            source_kind = "VOD"
        if not self._video_ready:
            playback = "lädt"
        elif not self.playback["playing"]:
            playback = "pausiert"
        elif self._playback_observed:
            playback = "läuft"
        else:
            playback = "bereit"
        detail = f"{source_kind} · {playback}"
        if self.resolution_label:
            detail += f" · {self.resolution_label}"
        return detail

    def _on_video_load(self, _e) -> None:
        self._video_ready = True
        self._playback_observed = False
        self._last_position = None
        self._last_progress_at = time.monotonic()
        self._playback_stall_reported = False
        self.tile_component.set_status(None)
        self.tile_component.set_info(self.status_summary(), active=self.is_selected())
        self.on_status_change()
        if (
            self._playback_watchdog_task is None
            or self._playback_watchdog_task.done()
        ):
            self._playback_watchdog_task = asyncio.create_task(
                self._monitor_playback_progress()
            )
        if not self.playback["playing"]:
            asyncio.create_task(self.set_playing(False))
        if not is_growing_mkv_source(self.source):
            return
        if self._duration_task is not None and not self._duration_task.done():
            return
        self._duration_task = asyncio.create_task(
            monitor_growing_media_duration(
                self.video,
                source=self.source,
                is_active=self.is_active,
                on_duration=self._apply_polled_duration,
                enable_ffprobe=not self.page.web,
            )
        )

    async def _monitor_playback_progress(self) -> None:
        try:
            while self.is_active():
                await asyncio.sleep(PLAYBACK_PROGRESS_CHECK_INTERVAL_SECONDS)
                if (
                    not self._video_ready
                    or not self.playback["playing"]
                    or self._last_progress_at is None
                    or self._is_at_end()
                ):
                    continue
                stalled_for = time.monotonic() - self._last_progress_at
                if (
                    stalled_for < PLAYBACK_STALL_THRESHOLD_SECONDS
                    or self._playback_stall_reported
                ):
                    continue
                self._playback_stall_reported = True
                log.warning(
                    "Player %s made no playback progress for %.1fs "
                    "(position=%.2fs, duration=%.2fs)",
                    self.player_id,
                    stalled_for,
                    self.playback["position"],
                    self.playback["duration"],
                )
                self.tile_component.set_status(
                    "Keine Wiedergabe seit "
                    f"{stalled_for:.0f} Sekunden. Quelle oder Netzwerk prüfen.",
                    error=True,
                )
        except asyncio.CancelledError:
            return

    def _is_at_end(self) -> bool:
        duration = self.playback["duration"]
        parsed = urlparse(self.source)
        is_hls = parsed.path.lower().endswith((".m3u8", ".m3u"))
        return (
            not is_hls
            and not is_growing_mkv_source(self.source)
            and duration > 0
            and self.playback["position"] >= duration - 1.0
        )

    def _on_video_error(self, e) -> None:
        if self._playback_watchdog_task is not None and not self._playback_watchdog_task.done():
            self._playback_watchdog_task.cancel()
        self._playback_watchdog_task = None
        self._resume_after_error = self.playback["playing"]
        self._media_failed = True
        self._video_ready = False
        self._playback_observed = False
        self._playback_stall_reported = False
        error_detail = str(e.data or "Unbekannter Fehler").strip()
        safe_error_detail = re.sub(r"https?://\S+", "<url>", error_detail)
        safe_error_detail = safe_error_detail.replace(self.source, "<source>")
        log.error("Player %s playback error: %s", self.player_id, safe_error_detail)
        self.tile_component.set_status(
            f"Streamfehler: {error_detail[:180]}", error=True
        )
        self.playback["playing"] = False
        self.refresh_progress()
        self.on_status_change()

    def dispose(self) -> None:
        if self._duration_task is not None and not self._duration_task.done():
            self._duration_task.cancel()
        if self._playback_watchdog_task is not None and not self._playback_watchdog_task.done():
            self._playback_watchdog_task.cancel()
