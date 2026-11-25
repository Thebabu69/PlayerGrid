from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path

import flet as ft
import flet_video as ftv

from diagnostics import monitor_event_loop_lag
from media.backend import normalize_http_url, source_from_local_path
from media.streams import HlsVariant, inspect_stream_url
from ui.downloads import DownloadManager
from ui.grid import PlayerGrid
from ui.layout_options import LayoutOptions
from ui.recording import RecordingManager
from ui.storage import PlayerGridStorage

log = logging.getLogger("app.player_window")
DEFAULT_MEDIA_SOURCE = "https://daserste-live.ard-mcdn.de/daserste/live/hls/de/master.m3u8"
INITIAL_WINDOW_WIDTH = 1280
INITIAL_WINDOW_HEIGHT = 768
MENU_BAR_HEIGHT = 44


class PlayerWindow:
    """Window-level UI: menu, dialogs, keyboard shortcuts and responsive grid."""

    def __init__(self, page: ft.Page):
        self.page = page
        self.grid = PlayerGrid(page)
        self.file_picker = ft.FilePicker()
        self.preferences = ft.SharedPreferences()
        self.storage = PlayerGridStorage(self.preferences)
        self._restoring_state = True
        self._state_save_task: asyncio.Task | None = None
        self._event_loop_monitor_task: asyncio.Task | None = None
        self.download_manager = DownloadManager(
            page, self.file_picker, self.grid.add_player, self.preferences, self._set_download_status
        )
        self._recording_status = "aus"
        self.recording_manager = RecordingManager(
            page,
            self._active_source,
            self.download_manager.resolve_download_folder,
            self._set_recording_status,
        )
        self._url_dialog_open = False
        self._inspected_variants: list[HlsVariant] = []
        self._inspected_source: str | None = None

        page.title = "Player Grid"
        page.theme_mode = ft.ThemeMode.DARK
        page.bgcolor = "#0F172A"
        page.padding = 0
        page.scroll = ft.ScrollMode.HIDDEN

        self.url_input = ft.TextField(
            label="Stream- oder Video-URL",
            keyboard_type=ft.KeyboardType.URL,
            autofocus=True,
            on_change=self._on_url_change,
            on_submit=lambda e: self._submit_url(),
        )
        self.url_error = ft.Text("", color=ft.Colors.RED_400)
        self.url_inspection = ft.Text("HLS-Qualitätsstufen und HTTP-Metadaten können geprüft werden.")
        self.resolution_dropdown = ft.Dropdown(
            label="HLS-Qualität",
            options=[],
            visible=False,
            on_select=self._on_resolution_select,
        )
        self.url_dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("URL öffnen"),
            content=ft.Column(
                tight=True,
                controls=[self.url_input, self.url_inspection, self.resolution_dropdown, self.url_error],
            ),
            actions=[
                ft.TextButton(
                    content=ft.Text("Abbrechen"),
                    on_click=lambda e: page.pop_dialog(),
                ),
                ft.TextButton(
                    content="Stream prüfen",
                    on_click=self._inspect_url,
                ),
                ft.TextButton(
                    content=ft.Text("Herunterladen"),
                    on_click=self._download_url,
                ),
                ft.Button(
                    content=ft.Text("Öffnen"),
                    on_click=lambda e: self._submit_url(),
                ),
            ],
            on_dismiss=self._on_url_dialog_dismiss,
        )
        self.file_menu = self._menu_button(
            "Datei",
            [
                ft.PopupMenuItem(
                    content="Lokale Videodateien öffnen…",
                    icon=ft.Icons.FOLDER_OPEN,
                    on_click=lambda e: asyncio.create_task(self._pick_files()),
                ),
                ft.PopupMenuItem(
                    content="URL öffnen…",
                    icon=ft.Icons.LINK,
                    on_click=lambda e: self._open_url_dialog(),
                ),
                ft.PopupMenuItem(
                    content="Download-Ordner festlegen…",
                    icon=ft.Icons.FOLDER,
                    on_click=lambda e: asyncio.create_task(self._choose_download_folder()),
                    visible=not page.web,
                ),
                ft.PopupMenuItem(
                    content="Alle Player schließen",
                    icon=ft.Icons.CLOSE,
                    on_click=lambda e: self.grid.remove_all_players(),
                ),
                ft.PopupMenuItem(
                    content="Beenden",
                    icon=ft.Icons.EXIT_TO_APP,
                    on_click=lambda e: asyncio.create_task(self._exit_app()),
                    visible=not page.web,
                ),
            ],
        )
        self.playback_menu = self._menu_button(
            "Wiedergabe",
            [
                ft.PopupMenuItem(
                    content="Alle Player abspielen",
                    icon=ft.Icons.PLAY_ARROW,
                    on_click=lambda e: asyncio.create_task(self.grid.set_all_playing(True)),
                ),
                ft.PopupMenuItem(
                    content="Alle Player pausieren",
                    icon=ft.Icons.PAUSE,
                    on_click=lambda e: asyncio.create_task(self.grid.set_all_playing(False)),
                ),
                ft.PopupMenuItem(
                    content="Alle Player stumm/laut schalten",
                    icon=ft.Icons.VOLUME_OFF,
                    on_click=lambda e: self.grid.toggle_all_muted(),
                ),
            ],
        )
        self.recording_menu = self._menu_button("Aufnahme", self.recording_manager.menu_items)
        self.pause_inactive_item = ft.PopupMenuItem(
            content="Nur aktiven Player abspielen",
            checked=self.grid.pause_inactive,
            on_click=lambda e: self._toggle_pause_inactive(),
        )
        self.layout_options = LayoutOptions(page, self.grid)
        self.view_menu = self._menu_button(
            "Ansicht",
            [
                ft.PopupMenuItem(
                    content="Aktiven Player Vollbild",
                    icon=ft.Icons.FULLSCREEN,
                    on_click=lambda e: self._toggle_active_fullscreen(),
                ),
                self.pause_inactive_item,
                *self.layout_options.menu_items,
            ],
        )
        self.help_menu = self._menu_button(
            "Hilfe",
            [
                ft.PopupMenuItem(
                    content="Tastenkürzel",
                    icon=ft.Icons.KEYBOARD,
                    on_click=lambda e: self._show_shortcuts(),
                ),
            ],
        )
        page.appbar = ft.AppBar(
            title=ft.Text("Player Grid"),
            toolbar_height=MENU_BAR_HEIGHT,
            actions=[
                self.file_menu,
                self.playback_menu,
                self.recording_menu,
                self.view_menu,
                self.help_menu,
            ],
        )
        self.grid.on_change = self._refresh_window_status
        self.grid.on_state_change = self._schedule_state_save
        self.window_status = ft.Text("Player: 0 · LIVE: 0 · Downloads: bereit")
        page.appbar.actions.append(self.window_status)
        self._pressed_modifiers: set[str] = set()

        window = getattr(page, "window", None)
        if not page.web and window is not None:
            window.width = INITIAL_WINDOW_WIDTH + 40
            window.height = INITIAL_WINDOW_HEIGHT + 140
            window.on_event = self._on_window_event
        page.on_resize = self._on_page_resize
        page.on_error = self._on_page_error

        page.add(
            ft.KeyboardListener(
                autofocus=True,
                on_key_down=self._on_keyboard_event,
                on_key_up=self._on_keyboard_up,
                content=ft.SafeArea(
                    expand=True,
                    avoid_intrusions_top=False,
                    content=self.grid.scroll_view,
                ),
            )
        )
        self._resize_grid()
        self._refresh_window_status()
        self._event_loop_monitor_task = asyncio.create_task(
            monitor_event_loop_lag(self._log_event_loop_lag)
        )
        asyncio.create_task(self._restore_state())

    def _log_event_loop_lag(self, lag_seconds: float) -> None:
        playing_players = [
            f"{player.player_id}:{player.status_summary()}@"
            f"{player.playback['position']:.1f}s"
            for player in self.grid.players.values()
            if player.playback["playing"]
        ]
        log.warning(
            "Python event loop delayed by %.3fs; playing_players=%s",
            lag_seconds,
            ", ".join(playing_players) if playing_players else "none",
        )

    def _on_page_error(self, event) -> None:
        details = re.sub(r"https?://\S+", "<url>", str(event.data))
        log.error("Unhandled Flet page error: %s", details)

    def _stop_event_loop_monitor(self) -> None:
        if (
            self._event_loop_monitor_task is not None
            and not self._event_loop_monitor_task.done()
        ):
            self._event_loop_monitor_task.cancel()

    async def _restore_state(self) -> None:
        try:
            state = await self.storage.load()
        except Exception:
            log.exception("Could not load saved player-grid state")
            state = None
        if state is None:
            entries = [{"source": DEFAULT_MEDIA_SOURCE}, {"source": DEFAULT_MEDIA_SOURCE}]
        else:
            entries = [
                item
                for item in state.get("players", [])
                if isinstance(item, dict) and isinstance(item.get("source"), str)
            ]
            columns = state.get("columns_per_row")
            if isinstance(columns, int) and columns > 0:
                self.grid.columns_per_row = columns
            else:
                self.grid.columns_per_row = None
            self.grid.pause_inactive = bool(state.get("pause_inactive", False))

        for entry in entries:
            source = entry["source"].strip()
            if not source:
                continue
            player = self.grid.add_player(source)
            self._restore_player_settings(player, entry)

        if self.grid.players and state is not None:
            index = state.get("active_index", 0)
            if isinstance(index, int):
                player_ids = list(self.grid.players)
                self.grid.active_player_id = player_ids[min(max(index, 0), len(player_ids) - 1)]
        self.grid._refresh_active_badges()
        self.grid.layout()
        self.pause_inactive_item.checked = self.grid.pause_inactive
        self.layout_options._refresh_checks()
        self._restoring_state = False
        self.page.update()
        self._refresh_window_status()

    @staticmethod
    def _restore_player_settings(player, settings: dict) -> None:
        playback = player.playback
        try:
            volume = float(settings.get("volume", 100.0))
        except (TypeError, ValueError):
            volume = 100.0
        try:
            speed = float(settings.get("speed", 1.0))
        except (TypeError, ValueError):
            speed = 1.0
        playback["muted"] = bool(settings.get("muted", False))
        playback["volume"] = min(100.0, max(0.0, volume))
        playback["speed"] = min(3.0, max(0.25, speed))
        playback["repeat"] = bool(settings.get("repeat", False))
        playback["subtitles"] = bool(settings.get("subtitles", False))
        playback["show_remaining"] = bool(settings.get("show_remaining", False))
        player.video.muted = playback["muted"]
        player.video.volume = 0.0 if playback["muted"] else playback["volume"]
        player.video.playback_rate = playback["speed"]
        player.controls.volume.value = playback["volume"]
        player.video.playlist_mode = (
            ftv.PlaylistMode.SINGLE if playback["repeat"] else ftv.PlaylistMode.NONE
        )
        player.video.subtitle_track = (
            ftv.VideoSubtitleTrack.auto()
            if playback["subtitles"]
            else ftv.VideoSubtitleTrack.none()
        )
        player.refresh_progress(update_page=False)

    def _schedule_state_save(self) -> None:
        if self._restoring_state:
            return
        if self._state_save_task is not None and not self._state_save_task.done():
            self._state_save_task.cancel()
        self._state_save_task = asyncio.create_task(self._save_state_after_change())

    async def _save_state_after_change(self) -> None:
        try:
            await asyncio.sleep(0.35)
            await self.storage.save(self.grid)
        except asyncio.CancelledError:
            return
        except Exception:
            log.exception("Could not persist player-grid state")

    async def _flush_saved_state(self) -> None:
        if self._state_save_task is not None and not self._state_save_task.done():
            self._state_save_task.cancel()
        try:
            await self.storage.save(self.grid)
        except Exception:
            log.exception("Could not flush player-grid state")

    @staticmethod
    def _menu_button(label: str, items: list[ft.PopupMenuItem]) -> ft.PopupMenuButton:
        return ft.PopupMenuButton(
            content=ft.Container(
                width=96,
                alignment=ft.Alignment.CENTER,
                content=ft.Text(label),
            ),
            items=items,
        )

    def _toggle_pause_inactive(self) -> None:
        self.grid.toggle_pause_inactive()
        self.pause_inactive_item.checked = self.grid.pause_inactive
        self.page.update()

    def _toggle_active_fullscreen(self) -> None:
        player = self.grid.active_player
        if player is not None:
            player.toggle_fullscreen()

    async def _exit_app(self) -> None:
        await self._flush_saved_state()
        try:
            await self.recording_manager.stop_all()
        except Exception:
            log.exception("Could not stop recordings cleanly before exit")
        self._stop_event_loop_monitor()
        window = getattr(self.page, "window", None)
        if window is not None:
            await window.close()

    def _show_shortcuts(self) -> None:
        dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Tastenkürzel"),
            content=ft.Column(
                tight=True,
                controls=[
                    ft.Text("Leertaste: aktiven Player abspielen oder pausieren"),
                    ft.Text("← / →: aktiven Player 10 Sekunden springen"),
                    ft.Text("M: aktiven Player stummschalten"),
                    ft.Text("Strg + Leertaste: alle Player abspielen/pausieren"),
                    ft.Text("Strg + M: alle Player stumm/laut schalten"),
                ],
            ),
            actions=[ft.TextButton(content="Schließen", on_click=lambda e: self.page.pop_dialog())],
        )
        self.page.show_dialog(dialog)

    def _resize_grid(self) -> None:
        width = float(getattr(self.page, "width", 0) or 0)
        height = float(getattr(self.page, "height", 0) or 0)
        window = getattr(self.page, "window", None)
        if width <= 0 and window is not None:
            width = float(getattr(window, "width", INITIAL_WINDOW_WIDTH) or INITIAL_WINDOW_WIDTH)
        if height <= 0 and window is not None:
            height = float(getattr(window, "height", INITIAL_WINDOW_HEIGHT) or INITIAL_WINDOW_HEIGHT) - 56
        # Page height includes the app bar; reserve only the space below it for tiles.
        content_height = height - MENU_BAR_HEIGHT
        self.grid.resize(max(240.0, width), max(180.0, content_height))

    def _on_page_resize(self, _event) -> None:
        self._resize_grid()
        self.page.update()

    async def _on_window_event(self, event) -> None:
        if event.type == ft.WindowEventType.CLOSE:
            await self._flush_saved_state()
            try:
                await self.recording_manager.stop_all()
            except Exception:
                log.exception("Could not stop recordings cleanly when window closed")
            self._stop_event_loop_monitor()
            return
        if event.type != ft.WindowEventType.RESIZED:
            return
        self._resize_grid()
        self.page.update()

    async def _pick_files(self) -> None:
        picked_files = await self.file_picker.pick_files(
            dialog_title="Videodateien öffnen",
            file_type=ft.FilePickerFileType.VIDEO,
            allow_multiple=True,
        )
        sources = []
        for item in picked_files:
            if item.path:
                try:
                    sources.append(source_from_local_path(item.path))
                except (OSError, ValueError) as error:
                    log.warning(
                        "Could not normalize picked file path (%s)",
                        type(error).__name__,
                    )
        if sources:
            self._add_sources(sources)
        elif picked_files:
            message = (
                "Die Browser-Vorschau darf lokale Dateipfade nicht an den Player weitergeben. "
                "Bitte die installierte Desktop-App verwenden, um lokale Videos abzuspielen."
                if self.page.web
                else "Für die ausgewählte Datei wurde kein lokaler Pfad bereitgestellt."
            )
            self.page.show_dialog(
                ft.AlertDialog(
                    modal=True,
                    title=ft.Text("Lokale Datei kann nicht geöffnet werden"),
                    content=ft.Text(message),
                    actions=[
                        ft.TextButton(
                            content="Schließen",
                            on_click=lambda e: self.page.pop_dialog(),
                        )
                    ],
                )
            )

    def _open_url_dialog(self) -> None:
        self.url_input.value = ""
        self.url_error.value = ""
        self.url_inspection.value = "HLS-Qualitätsstufen und HTTP-Metadaten können geprüft werden."
        self.resolution_dropdown.options = []
        self.resolution_dropdown.value = None
        self.resolution_dropdown.visible = False
        self._inspected_variants = []
        self._inspected_source = None
        self._url_dialog_open = True
        self.page.show_dialog(self.url_dialog)

    def _on_url_dialog_dismiss(self) -> None:
        self._url_dialog_open = False

    def _on_url_change(self) -> None:
        self._inspected_variants = []
        self._inspected_source = None
        self.resolution_dropdown.options = []
        self.resolution_dropdown.value = None
        self.resolution_dropdown.visible = False

    def _source_from_input(self, raw: str) -> str:
        value = raw.strip()
        if value.lower().startswith("file://"):
            return value
        local_path = Path(value).expanduser()
        if value and local_path.is_file():
            return source_from_local_path(str(local_path))
        looks_like_windows_path = (
            len(value) > 2 and value[1] == ":" and value[2] in {"\\", "/"}
        )
        if looks_like_windows_path or value.startswith(("/", "\\\\")):
            raise ValueError("Die angegebene lokale Datei wurde nicht gefunden.")
        return normalize_http_url(value)

    def _submit_url(self) -> None:
        try:
            source = self._source_from_input(self.url_input.value or "")
        except ValueError as exc:
            self.url_error.value = str(exc)
            self.page.update()
            return
        variant = next(
            (
                item
                for item in self._inspected_variants
                if self._inspected_source == source
                and item.url == self.resolution_dropdown.value
            ),
            None,
        )
        if variant is not None:
            source = variant.url
        self.grid.add_player(source, resolution_label=variant.resolution if variant else None)
        self.page.pop_dialog()
        self.page.update()

    def _on_resolution_select(self, event) -> None:
        self.resolution_dropdown.value = event.control.value

    async def _inspect_url(self) -> None:
        try:
            source = self._source_from_input(self.url_input.value or "")
            if source.lower().startswith("file://"):
                raise ValueError("Lokale Dateien werden direkt geöffnet und müssen nicht geprüft werden.")
            inspection = await inspect_stream_url(source)
        except Exception as exc:
            self.url_error.value = f"Streamprüfung fehlgeschlagen: {exc}"
            self.page.update()
            return
        self._inspected_source = source
        self._inspected_variants = inspection.variants
        self.url_inspection.value = inspection.summary
        self.resolution_dropdown.options = [
            ft.DropdownOption(key=variant.url, text=variant.label)
            for variant in inspection.variants
        ]
        selectable_variants = bool(inspection.variants) and not any(
            variant.has_external_audio for variant in inspection.variants
        )
        self.resolution_dropdown.visible = selectable_variants
        self.resolution_dropdown.value = None
        self.url_error.value = ""
        self.page.update()

    async def _choose_download_folder(self) -> None:
        folder = await self.file_picker.get_directory_path(
            dialog_title="Globalen Download-Ordner festlegen"
        )
        if not folder:
            return
        await self.download_manager.set_download_folder(folder)
        self._set_download_status("Ordner festgelegt")

    async def _download_url(self) -> None:
        try:
            source = self._source_from_input(self.url_input.value or "")
            if source.lower().startswith("file://"):
                self.grid.add_player(source)
                self.page.pop_dialog()
                self.page.update()
                return
            await self.download_manager.start(source)
        except Exception as exc:
            self.url_error.value = f"Download fehlgeschlagen: {exc}"
            self.page.update()

    def _download_status_text(self) -> str:
        return getattr(self, "_download_status", "bereit")

    def _active_source(self) -> str | None:
        player = self.grid.active_player
        return player.source if player is not None else None

    def _set_download_status(self, value: str) -> None:
        self._download_status = value
        self._refresh_window_status()

    def _set_recording_status(self, value: str) -> None:
        self._recording_status = value
        self._refresh_window_status()

    def _refresh_window_status(self) -> None:
        active_id = self.grid.active_player_id
        active_text = f"Aktiv: {active_id + 1}" if active_id is not None else "Aktiv: –"
        self.window_status.value = (
            f"{len(self.grid.players)} Player · {active_text} · "
            f"DL {self._download_status_text()} · REC {self._recording_status}"
        )
        if self.page.controls:
            self.page.update()

    def _add_sources(self, sources: list[str]) -> None:
        for source in sources:
            self.grid.add_player(source)
        if sources:
            self.page.update()

    def _on_keyboard_event(self, event: ft.KeyDownEvent) -> None:
        raw_key = str(event.key or "").upper()
        normalized = raw_key.replace(" ", "")
        modifier = {
            "CTRL": "CTRL",
            "CONTROL": "CTRL",
            "CONTROLLEFT": "CTRL",
            "CONTROLRIGHT": "CTRL",
            "ALT": "ALT",
            "ALTLEFT": "ALT",
            "ALTRIGHT": "ALT",
            "META": "META",
            "COMMAND": "META",
            "SHIFT": "SHIFT",
            "SHIFTLEFT": "SHIFT",
            "SHIFTRIGHT": "SHIFT",
        }.get(normalized)
        if modifier:
            self._pressed_modifiers.add(modifier)
            return
        if (
            self._url_dialog_open
            or self.layout_options.dialog_open
            or "ALT" in self._pressed_modifiers
            or "META" in self._pressed_modifiers
        ):
            return
        if "CTRL" in self._pressed_modifiers:
            if raw_key in {" ", "SPACE", "SPACEBAR"}:
                playing = any(p.playback["playing"] for p in self.grid.players.values())
                asyncio.create_task(self.grid.set_all_playing(not playing))
            elif raw_key == "M":
                self.grid.toggle_all_muted()
            return
        player = self.grid.active_player
        if player is None:
            return
        if raw_key in {" ", "SPACE", "SPACEBAR"}:
            asyncio.create_task(player.toggle_play_pause())
        elif raw_key in {"ARROWLEFT", "LEFT"}:
            asyncio.create_task(player.seek_by(-10))
        elif raw_key in {"ARROWRIGHT", "RIGHT"}:
            asyncio.create_task(player.seek_by(10))
        elif raw_key == "M":
            player.toggle_mute()

    def _on_keyboard_up(self, event: ft.KeyUpEvent) -> None:
        normalized = str(event.key or "").upper().replace(" ", "")
        modifier = {
            "CTRL": "CTRL",
            "CONTROL": "CTRL",
            "CONTROLLEFT": "CTRL",
            "CONTROLRIGHT": "CTRL",
            "ALT": "ALT",
            "ALTLEFT": "ALT",
            "ALTRIGHT": "ALT",
            "META": "META",
            "COMMAND": "META",
            "SHIFT": "SHIFT",
            "SHIFTLEFT": "SHIFT",
            "SHIFTRIGHT": "SHIFT",
        }.get(normalized)
        if modifier:
            self._pressed_modifiers.discard(modifier)
