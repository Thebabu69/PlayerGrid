from __future__ import annotations

import asyncio
from pathlib import Path

import flet as ft

from media.backend import source_from_local_path
from media.downloads import (
    download_direct_vod,
    is_hls_url,
    is_hls_vod_url,
    suggested_download_name,
)
from media.recording import download_hls_vod


class DownloadManager:
    """Runs a direct-VOD download and exposes its progress in a dialog."""

    def __init__(self, page: ft.Page, file_picker: ft.FilePicker, add_player, preferences, on_status=None):
        self.page = page
        self.file_picker = file_picker
        self.add_player = add_player
        self.preferences = preferences
        self.on_status = on_status
        self._task: asyncio.Task | None = None
        self._destination: Path | None = None
        self._download_is_hls = False
        self._last_ui_update = 0.0

        self.status = ft.Text("Bereit zum Herunterladen.")
        self.progress = ft.ProgressBar(value=None)
        self.cancel_button = ft.TextButton(
            content="Abbrechen", on_click=self._cancel
        )
        self.open_button = ft.Button(
            content="Im Player öffnen", visible=False, on_click=self._open_download
        )
        self.close_button = ft.TextButton(
            content="Schließen", visible=False, on_click=self._close
        )
        self.dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Download"),
            content=ft.Column(
                tight=True,
                controls=[self.status, self.progress],
            ),
            actions=[self.cancel_button, self.open_button, self.close_button],
        )

    async def start(self, url: str) -> bool:
        if self.page.web:
            raise ValueError(
                "Downloads sind derzeit nur in der installierten Desktop-App verfügbar."
            )
        self._download_is_hls = is_hls_url(url)
        if self._download_is_hls and not await is_hls_vod_url(url):
            raise ValueError(
                "Das ist ein Live-HLS-Stream. Bitte über Aufnahme oder Ringspeicher sichern, "
                "nicht als endlichen Download."
            )
        if self._task is not None and not self._task.done():
            raise ValueError("Es läuft bereits ein Download.")

        folder_path = await self.resolve_download_folder()
        if folder_path is None:
            return False
        filename = suggested_download_name(url)
        if self._download_is_hls:
            filename = f"{Path(filename).stem}.mkv"
        self._destination = _available_destination(folder_path, filename)
        self.status.value = "Verbinde mit dem Server…"
        self._notify_status("läuft")
        self.progress.value = None
        self.cancel_button.visible = True
        self.open_button.visible = False
        self.close_button.visible = False
        self.page.pop_dialog()
        self.page.show_dialog(self.dialog)
        self.page.update()
        self._task = asyncio.create_task(self._run(url, self._destination))
        return True

    async def resolve_download_folder(self) -> Path | None:
        saved = await self.preferences.get("player_grid.download_folder")
        if isinstance(saved, str) and Path(saved).is_dir():
            return Path(saved)

        folder = await self.file_picker.get_directory_path(
            dialog_title="Download-Ordner festlegen (wird künftig wiederverwendet)"
        )
        if not folder:
            return None
        selected = Path(folder)
        await self.preferences.set("player_grid.download_folder", str(selected))
        return selected

    async def set_download_folder(self, folder: str) -> None:
        await self.preferences.set("player_grid.download_folder", folder)

    async def _run(self, url: str, destination: Path) -> None:
        try:
            if self._download_is_hls:
                self.status.value = "HLS-VOD wird mit FFmpeg gespeichert …"
                self.progress.value = None
                self.page.update()
                await download_hls_vod(url, destination)
            else:
                await download_direct_vod(url, destination, self._report_progress)
        except asyncio.CancelledError:
            self.status.value = "Download abgebrochen."
            self.progress.value = None
            self._notify_status("abgebrochen")
        except Exception as exc:
            self.status.value = f"Download fehlgeschlagen: {exc}"
            self.progress.value = None
            self._notify_status("Fehler")
        else:
            self.status.value = f"Gespeichert: {destination.name}"
            self.progress.value = 1.0
            self.open_button.visible = True
            self._notify_status("fertig")
        self.cancel_button.visible = False
        self.close_button.visible = True
        self.page.update()

    def _notify_status(self, value: str) -> None:
        if self.on_status is not None:
            self.on_status(value)

    def _report_progress(self, received: int, total: int | None) -> None:
        now = asyncio.get_running_loop().time()
        if total is not None:
            self.progress.value = min(1.0, received / total)
            self.status.value = f"{_format_bytes(received)} von {_format_bytes(total)}"
            compact_status = f"{received / total:.0%}"
        else:
            self.progress.value = None
            self.status.value = f"{_format_bytes(received)} heruntergeladen"
            compact_status = _format_bytes(received)
        if total is not None and received >= total or now - self._last_ui_update >= 0.25:
            self._last_ui_update = now
            self._notify_status(compact_status)
            self.page.update()

    async def _cancel(self) -> None:
        task = self._task
        if task is not None and not task.done():
            task.cancel()
            await task

    def _open_download(self) -> None:
        if self._destination is None or not self._destination.is_file():
            return
        self.page.pop_dialog()
        self.add_player(source_from_local_path(str(self._destination)))
        self.page.update()

    def _close(self) -> None:
        self.page.pop_dialog()


def _available_destination(folder: Path, name: str) -> Path:
    destination = folder / name
    if not destination.exists():
        return destination
    stem, suffix = destination.stem, destination.suffix
    index = 1
    while True:
        candidate = folder / f"{stem} ({index}){suffix}"
        if not candidate.exists():
            return candidate
        index += 1


def _format_bytes(value: int) -> str:
    amount = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if amount < 1024 or unit == "TB":
            return f"{amount:.1f} {unit}"
        amount /= 1024
    return f"{amount:.1f} TB"
