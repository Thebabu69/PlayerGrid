from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from pathlib import Path
from urllib.parse import urlparse

import flet as ft

from media.recording import (
    RING_BUFFER_MINUTES,
    RecordingService,
    timestamped_recording_path,
)


class RecordingManager:
    """Menu actions for desktop stream recording and its rolling buffer."""

    def __init__(
        self,
        page: ft.Page,
        get_active_source: Callable[[], str | None],
        resolve_folder: Callable[[], Awaitable[Path | None]],
        on_status: Callable[[str], None],
    ):
        self.page = page
        self.get_active_source = get_active_source
        self.resolve_folder = resolve_folder
        self.on_status = on_status
        self.service = RecordingService()
        self.record_item = ft.PopupMenuItem(
            content="Aktiven Stream aufnehmen…",
            on_click=lambda e: asyncio.create_task(self._run(self.start_recording())),
        )
        self.stop_record_item = ft.PopupMenuItem(
            content="Aufnahme stoppen",
            on_click=lambda e: asyncio.create_task(self._run(self.stop_recording())),
        )
        self.start_buffer_item = ft.PopupMenuItem(
            content=f"Ringspeicher starten ({RING_BUFFER_MINUTES} Min.)",
            on_click=lambda e: asyncio.create_task(self._run(self.start_ring_buffer())),
        )
        self.stop_buffer_item = ft.PopupMenuItem(
            content="Ringspeicher stoppen",
            on_click=lambda e: asyncio.create_task(self._run(self.stop_ring_buffer())),
        )
        self.save_buffer_item = ft.PopupMenuItem(
            content=f"Letzte {RING_BUFFER_MINUTES} Minuten speichern…",
            on_click=lambda e: asyncio.create_task(self._run(self.save_ring_buffer())),
        )
        self.menu_items = [
            self.record_item,
            self.stop_record_item,
            ft.PopupMenuItem(content="Ringspeicher", disabled=True),
            self.start_buffer_item,
            self.stop_buffer_item,
            self.save_buffer_item,
        ]
        self._refresh_items()

    async def start_recording(self) -> None:
        self._ensure_desktop()
        if self.service.is_recording:
            raise ValueError("Es läuft bereits eine Aufnahme.")
        source = self._require_stream_source()
        folder = await self._get_folder()
        if folder is None:
            return
        destination = timestamped_recording_path(folder, "Aufnahme")
        await self.service.start_recording(source, destination)
        self.on_status("Aufnahme läuft")
        self._refresh_items()

    async def stop_recording(self) -> None:
        try:
            saved = await self.service.stop_recording()
            if saved is not None:
                self.on_status("Aufnahme gespeichert")
                self._show_message("Aufnahme gespeichert", str(saved))
        finally:
            self._refresh_items()

    async def start_ring_buffer(self) -> None:
        self._ensure_desktop()
        if self.service.is_buffering:
            raise ValueError("Der Ringspeicher läuft bereits.")
        source = self._require_stream_source()
        folder = await self._get_folder()
        if folder is None:
            return
        buffer_directory = folder / ".player-grid-ringbuffer"
        await self.service.start_ring_buffer(source, buffer_directory)
        self.on_status(f"Ringspeicher läuft · {RING_BUFFER_MINUTES} Min.")
        self._refresh_items()

    async def stop_ring_buffer(self) -> None:
        try:
            await self.service.stop_ring_buffer()
            self.on_status("Ringspeicher aus")
        finally:
            self._refresh_items()

    async def save_ring_buffer(self) -> None:
        self._ensure_desktop()
        folder = await self._get_folder()
        if folder is None:
            return
        destination = timestamped_recording_path(folder, "Ringspeicher")
        saved = await self.service.save_ring_buffer(destination)
        self.on_status("Ringspeicher gespeichert")
        self._show_message("Rückblick gespeichert", str(saved))

    async def stop_all(self) -> None:
        await self.service.stop_all()
        self._refresh_items()

    def _require_stream_source(self) -> str:
        source = self.get_active_source()
        if not source:
            raise ValueError("Bitte zuerst einen Player mit einem Stream öffnen.")
        if urlparse(source).scheme.lower() not in {"http", "https"}:
            raise ValueError("Aufnahme und Ringspeicher unterstützen derzeit HTTP-/HLS-Streams.")
        return source

    def _ensure_desktop(self) -> None:
        if self.page.web:
            raise ValueError(
                "Aufnahme und Ringspeicher funktionieren nur in der installierten Desktop-App."
            )

    async def _get_folder(self) -> Path | None:
        folder = await self.resolve_folder()
        return Path(folder) if folder else None

    async def _run(self, operation: Awaitable[None]) -> None:
        try:
            await operation
        except Exception as exc:
            self._show_message("Aufnahme", str(exc))

    def _refresh_items(self) -> None:
        self.stop_record_item.visible = self.service.is_recording
        self.record_item.visible = not self.service.is_recording
        self.stop_buffer_item.visible = self.service.is_buffering
        self.start_buffer_item.visible = not self.service.is_buffering
        self.save_buffer_item.disabled = self.service.ring_directory is None
        if self.page.controls:
            self.page.update()

    def _show_message(self, title: str, message: str) -> None:
        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text(title),
                content=ft.Text(message),
                actions=[
                    ft.TextButton(
                        content="Schließen",
                        on_click=lambda e: self.page.pop_dialog(),
                    )
                ],
            )
        )
