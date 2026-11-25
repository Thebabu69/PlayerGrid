from __future__ import annotations

import json
import tempfile
import types
from src.runtime import grid_types
from pathlib import Path
from typing import Any, Mapping, cast
import threading
import flet as ft

from src.roomcards.roomlist_client import fetch_roomlist_page
from src.runtime.core import is_frozen_app
from src.runtime.download_strategy import DownloadStrategy
from src.runtime.settings import (load_app_settings, load_download_dir,
                                       load_source_history, load_url_history, load_file_history)
from src.ui.player_dialogs_mixin import PlayerDialogsMixin
from .player_download_mixin import PlayerDownloadMixin
from .player_recording_mixin import PlayerRecordingMixin
from src.ui.player_render_mixin import PlayerRenderMixin
from .player_settings_mixin import PlayerSettingsMixin
from .player_sources_mixin import PlayerSourcesMixin
from .player_state_mixin import PlayerStateMixin
from src.ui.player_window_mixin import PlayerWindowMixin

PLAYER_LIVE_STALL_GRACE_SECONDS = 30
# INAKTIV: historischer Live-Cache-Pfad; normale Streams werden direkt
# aufgenommen und parallel abgespielt. Fuer eine spaetere Wiederverwendung
# bleibt die Konstante bewusst erhalten.
LIVE_CACHE_READY_BYTES = 1024 * 1024
GROWING_RECORDING_READY_BYTES = 8 * 1024 * 1024  # 8 MB Puffer (~8-10 s Video), bevor Growing-MKV im Player startet
PLAYER_GROWING_TIMELINE_REFRESH_SECONDS = (
    30  # interval for refreshing growing-file timeline
)
PLAYER_STREAM_STATUS_RECHECK_SECONDS = 60  # interval for rechecking stream status
PLAYER_RECONNECT_INTERVALS_SECONDS = (5, 10, 20)  # Reconnect intervals in seconds for attempts 1, 2, 3


LIVE_STREAM_MODE_LABELS = {
    "direct": "Direkt",
}


class PlayerGridFlet(
    PlayerStateMixin,
    PlayerSettingsMixin,
    PlayerWindowMixin,
    PlayerDialogsMixin,
    PlayerDownloadMixin,
    PlayerRecordingMixin,
    PlayerSourcesMixin,
    PlayerRenderMixin,
):
    """Zusammengesetzte Flet-Hauptansicht für Player, Downloads und Roomcards.

    Verbindet spezialisierte Mixins für State, Settings, Fensterverwaltung,
    Dialoge, Downloads, Aufnahmen, Quellverwaltung und UI-Rendering.
    """

    def __init__(
        self,
        page: ft.Page,
        initial_sources: list[str] | None = None,
        initial_cols: int = 3,
        player_only: bool = False,
        auto_record_enabled: bool = True,
        initial_download_source: str | None = None,
        initial_start_download_source: str | None = None,
        open_roomcards_on_start: bool = False,
        initial_roomcard_keywords: str = "",
        initial_roomcard_tags: str = "",
        initial_roomcard_tag_mode: str | None = None,
        initial_roomcard_feed_url: str | None = None,
    ):
        """Initialisiert die PlayerGrid-Flet-Oberfläche, Window-Dimensionen, Menüs und Event-Handler.

        Input:
            page (ft.Page): Flet-Seiteninstanz des Hauptfensters.
            initial_sources (list[str] | None): Optional vorab zu öffnende Video- oder Stream-Quellen.
            initial_cols (int): Anfängliche Spaltenanzahl im Spieler-Gitter.
            player_only (bool): Modus für kompaktes Fenster ohne Seitenleisten.
            auto_record_enabled (bool): Ob automatische Aufnahme für Live-Streams aktiviert ist.
            initial_download_source (str | None): Quelle zum Öffnen des Download-Dialogs beim Start.
            initial_start_download_source (str | None): Quelle für sofortigen Download-Start.
            open_roomcards_on_start (bool): Flag zum automatischen Öffnen des Roomcard-Browsers beim Start.
            initial_roomcard_keywords (str): Filter-Schlüsselwörter für Roomcards.
            initial_roomcard_tags (str): Filter-Tags für Roomcards.
            initial_roomcard_tag_mode (str | None): Filtermodus ('any' oder 'all') für Roomcards.
            initial_roomcard_feed_url (str | None): Benutzerdefinierte Feed-URL für Roomcards.

        Was passiert:
            1. Prüfung / Validierung: Lädt persistierte Einstellungen und berechnet Fensterabmessungen und Spaltenanzahl.
            2. Kernverarbeitung / Logik: Initialisiert alle Zustandsvariablen, Registrierungen, Steuerelemente,
               Tastatur-Handler und Menüs aller Mixins.
            3. Abschluss / Rückgabe: Startet Hintergrund-Dienste, öffnet optionale Quellen oder Dialoge
               und aktualisiert das Layout der Seite.

        Output:
            None.
        """
        self.page = page
        self.player_only_mode = player_only
        self.auto_record_enabled = auto_record_enabled
        self.app_settings = load_app_settings()

        self.page.title = "Player Grid (Flet)"
        self.page.theme_mode = ft.ThemeMode.DARK
        self.page.bgcolor = "#0F172A"
        self.page.padding = 0
        self.page.scroll = ft.ScrollMode.HIDDEN
        if not self.player_only_mode:
            _ui_scale = float(self.app_settings.get("ui_scale", 1.0) or 1.0)
            _base_w = int(self.app_settings.get("window_width") or 1700)
            _base_h = int(self.app_settings.get("window_height") or 1000)
            self.page.window.width = int(_base_w * _ui_scale)
            self.page.window.height = int(_base_h * _ui_scale)
        else:
            w = float(getattr(self.page, "width", 0) or getattr(self.page.window, "width", 0) or 0)
            h = float(getattr(self.page, "height", 0) or getattr(self.page.window, "height", 0) or 0)
            self.page.window.width = int(w) if w > 100 else 1024
            self.page.window.height = int(h) if h > 100 else 612
        self.page.on_resize = lambda _: self.on_page_resized()
        self.page.on_keyboard_event = self._on_keyboard_event


        self.sources: list[str] = []
        self.entries: list[dict] = []
        self.next_entry_id = 1
        self.active_player_id: int | None = None
        self.cols = self._resolve_initial_cols(initial_cols)
        self._active_dialog: ft.AlertDialog | None = None
        self._download_refresh_started = False
        self._player_runtime_refresh_started = False
        self._download_dialog_debounce_task = None
        self._shutdown_started = False
        self._page_session_destroyed = False
        self._roomcards_process = None
        # Runtime start keys to prevent duplicate starts (e.g. duplicate downloads)
        self._active_start_keys: set[str] = set()
        self._download_state_lock = threading.RLock()
        self._termination_threads: list[threading.Thread] = []

        self.active_downloads: list[dict] = []
        self.completed_downloads: list[dict] = []
        self.active_downloads = self._restore_download_queue()
        self.completed_downloads = self._restore_completed_downloads()
        self.next_download_id = self._next_download_id_from_history()
        self.download_dir = load_download_dir()
        self.source_history = load_source_history()
        # Historical per-type histories kept for mixins that access them directly
        self.url_history = load_url_history()
        self.file_history = load_file_history()
        self.download_tab = str(self.app_settings.get("download_tab") or "active")
        self.live_stream_mode = str(
            self.app_settings.get("live_stream_mode") or "direct"
        )

        self.download_footer_min_height = 72
        self.download_footer_base_height = 64
        self.download_row_height = 24
        self.download_footer_max_rows = 2
        self.download_panel_header_height = 20
        self.download_table_header_height = 0
        self.download_panel_body_padding = 4
        # Tabs liegen seit 2026-08-18 in einer eigenen Zeile unter der
        # Kopfzeile (Zieldesign). Diese Hoehe kommt daher zur Panelhoehe hinzu,
        # sonst verliert der Tabellenbereich eine Zeile.
        self.download_tabs_row_height = 26
        self.download_panel_expanded_height = self.download_footer_min_height
        self.header_bar_height = 42
        restored_active_downloads = bool(
            self._visible_download_jobs(self.active_downloads)
        )
        self.download_panel_collapsed = bool(
            self.app_settings.get("download_panel_collapsed", False)
        ) or not restored_active_downloads
        self.download_panel_total_height = self.download_footer_min_height

        # self.status bleibt ein Text-Control: rund 60 Stellen setzen .value.
        # Fuer das Zieldesign (docs/archive/player_grid_final.png) wird es nur
        # in eine Pille mit vorangestelltem Punkt gehuellt.
        self.status = ft.Text("Bereit", size=12, color=ft.Colors.GREEN_300)
        self.status_pill = ft.Container(
            padding=ft.Padding(10, 2, 10, 2),
            border_radius=999,
            bgcolor=ft.Colors.with_opacity(0.12, ft.Colors.GREEN_400),
            border=ft.Border.all(
                0.5, ft.Colors.with_opacity(0.35, ft.Colors.GREEN_400)
            ),
            content=ft.Row(
                spacing=6,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(
                        width=6,
                        height=6,
                        border_radius=999,
                        bgcolor=ft.Colors.GREEN_400,
                    ),
                    self.status,
                ],
            ),
        )
        self.grid = ft.GridView(
            expand=1,
            runs_count=self.cols,
            spacing=0 if self.player_only_mode else 10,
            run_spacing=0 if self.player_only_mode else 10,
            # Playerkarten enthalten unter dem 16:9-Video zwei Statuszeilen
            # und die Lautstärkesteuerung. 16:10 schneidet die zweite Zeile
            # je nach Fensterbreite ab.
            child_aspect_ratio=16 / 9 if self.player_only_mode else 16 / 9,
            scroll=ft.ScrollMode.ALWAYS,
        )

        self.link_input = ft.TextField(label="URL", width=700, autofocus=True)
        self.file_input = ft.TextField(label="Dateipfad", width=700, autofocus=True)
        self.multi_input = ft.TextField(
            label="Quellen (eine pro Zeile)",
            multiline=True,
            min_lines=8,
            max_lines=12,
            width=760,
        )
        self.record_input = ft.TextField(label="Chaturbate Room URL", width=700)
        self.download_target_dir_input = ft.TextField(
            label="Zielpfad",
            width=700,
            on_change=self._on_download_dialog_input_change,
        )
        self.download_file_name_input = ft.TextField(
            label="Dateiname (optional)",
            width=700,
            on_change=self._on_download_dialog_input_change,
        )
        self.download_dialog_source_text = ft.Text("", size=12, color=ft.Colors.OUTLINE)
        self.download_dialog_report_text = ft.Text("", size=12, selectable=True)
        self.download_dialog_hint_text = ft.Text("", size=11, color=ft.Colors.OUTLINE)
        self.download_dialog_target_dir_text = ft.Text("", size=11, color=ft.Colors.OUTLINE)
        self.download_dialog_error_text = ft.Text("", size=11, color=ft.Colors.RED_400)
        self.download_dialog_start_button = ft.Button(
            "Starten", on_click=self.start_download_from_dialog
        )
        self.download_dialog_source: str | None = None
        self.download_dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Download starten"),
            content=ft.Column(
                tight=True,
                spacing=8,
                controls=[
                    self.download_dialog_source_text,
                    self.download_dialog_report_text,
                    self.download_dialog_hint_text,
                    self.download_target_dir_input,
                    self.download_file_name_input,
                    self.download_dialog_target_dir_text,
                    self.download_dialog_error_text,
                ],
            ),
            actions=cast(
                list[ft.Control],
                [
                    ft.OutlinedButton(content=ft.Text("Abbrechen"), on_click=self._close_dialog),
                    self.download_dialog_start_button,
                ],
            ),
        )

        self._roomcards_web_port = 8001
        self.roomcards_browser = None
        self.initial_roomcard_keywords = initial_roomcard_keywords
        self.initial_roomcard_tags = initial_roomcard_tags
        self.initial_roomcard_tag_mode = initial_roomcard_tag_mode
        self.initial_roomcard_feed_url = initial_roomcard_feed_url

        self.file_menu_button = ft.PopupMenuButton(
            menu_position=ft.PopupMenuPosition.UNDER,
        )
        self.file_menu_button.content = ft.Container(
            content=ft.Text("Datei", size=12, weight=ft.FontWeight.W_500, color="#E2E8F0"),
            padding=ft.Padding.symmetric(horizontal=8, vertical=4),
            border_radius=4,
        )
        self.file_menu_button.items = []

        self.recordings_menu_button = ft.PopupMenuButton(
            menu_position=ft.PopupMenuPosition.UNDER,
        )
        self.recordings_menu_button.content = ft.Container(
            content=ft.Text("Aufnahmen", size=12, weight=ft.FontWeight.W_500, color="#E2E8F0"),
            padding=ft.Padding.symmetric(horizontal=8, vertical=4),
            border_radius=4,
        )
        self.recordings_menu_button.items = []

        self.downloads_menu_button = ft.PopupMenuButton(
            menu_position=ft.PopupMenuPosition.UNDER,
        )
        self.downloads_menu_button.content = ft.Container(
            content=ft.Text("Downloads", size=12, weight=ft.FontWeight.W_500, color="#E2E8F0"),
            padding=ft.Padding.symmetric(horizontal=8, vertical=4),
            border_radius=4,
        )
        self.downloads_menu_button.items = []

        self.roomcards_menu_button = ft.Container(
            content=ft.Text("Roomcards", size=12, weight=ft.FontWeight.W_500, color="#38BDF8"),
            on_click=self.open_roomcards_web,
            padding=ft.Padding.symmetric(horizontal=8, vertical=4),
            border_radius=4,
            tooltip="Roomcards Web-UI öffnen (Shortcut: R)",
        )
        # Invisible stub — mixins still populate .items via _refresh_source_button()
        self.add_source_button = ft.PopupMenuButton(
            visible=False,
            menu_position=ft.PopupMenuPosition.UNDER,
        )
        self.add_source_button.content = ft.Text("")
        self.add_source_button.items = []
        # Kompaktes Spalten-Menü (Option C gemäß spec_ui_playergrid_desktop.md)
        self.cols_val_text = ft.Text(
            f"⊞ {self.cols} Spalten", size=12, weight=ft.FontWeight.W_500, color="#E2E8F0"
        )
        self.cols_menu_button = ft.PopupMenuButton(
            content=ft.Container(
                content=ft.Row(
                    spacing=4,
                    tight=True,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        self.cols_val_text,
                        ft.Icon(ft.Icons.KEYBOARD_ARROW_DOWN, size=13, color="#94A3B8"),
                    ],
                ),
                padding=ft.Padding.symmetric(horizontal=8, vertical=4),
                bgcolor="#1E293B",
                border=ft.Border.all(1, "#334155"),
                border_radius=4,
                tooltip="Spaltenanzahl wählen (1-8)",
            ),
            items=[
                ft.PopupMenuItem(
                    content="1 Spalte (Einzelstream / Kino)",
                    on_click=lambda _: self.set_cols(1),
                ),
                ft.PopupMenuItem(
                    content="2 Spalten (Standard)",
                    on_click=lambda _: self.set_cols(2),
                ),
                ft.PopupMenuItem(
                    content="3 Spalten (Multi-Stream)",
                    on_click=lambda _: self.set_cols(3),
                ),
                ft.PopupMenuItem(
                    content="4 Spalten (Grid-Übersicht)",
                    on_click=lambda _: self.set_cols(4),
                ),
                ft.PopupMenuItem(
                    content="5 Spalten",
                    on_click=lambda _: self.set_cols(5),
                ),
                ft.PopupMenuItem(
                    content="6 Spalten",
                    on_click=lambda _: self.set_cols(6),
                ),
                ft.PopupMenuItem(
                    content="7 Spalten",
                    on_click=lambda _: self.set_cols(7),
                ),
                ft.PopupMenuItem(
                    content="8 Spalten",
                    on_click=lambda _: self.set_cols(8),
                ),
            ],
        )
        # Compatibility stubs for tests or legacy callers
        self.cols_dec_button = ft.Container(
            visible=False,
            on_click=lambda _: self.set_cols(max(1, self.cols - 1)),
        )
        self.cols_val_container = ft.Container(visible=False, content=self.cols_val_text)
        self.cols_inc_button = ft.Container(
            visible=False,
            on_click=lambda _: self.set_cols(min(8, self.cols + 1)),
        )
        # Invisible stub kept so set_cols() / on_cols_dropdown_change() still work
        self.cols_dropdown = ft.Dropdown(
            visible=False,
            value=str(self.cols),
            options=[ft.dropdown.Option(str(c)) for c in range(1, 9)],
            on_select=self.on_cols_dropdown_change,  # type: ignore[arg-type]
        )
        self.master_volume_slider = ft.Slider(
            min=0,
            max=100,
            value=100,
            width=120,
            height=20,
            tooltip="Master-Lautstärke",
            on_change_end=lambda e: self._set_master_volume(float(e.control.value or 0)),
        )
        self.master_volume_button = ft.IconButton(
            tooltip="Ton stummschalten / aktivieren (M)",
            width=24,
            height=24,
        )
        self.master_volume_button.icon = ft.Icons.VOLUME_UP
        self.master_volume_button.icon_size = 16
        self.master_volume_button.icon_color = "#94A3B8"
        self.master_volume_button.on_click = lambda _: self._toggle_global_mute()
        self.master_volume_button.padding = 0
        self.master_volume_row = ft.Row(
            spacing=4,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                self.master_volume_button,
                self.master_volume_slider,
            ],
        )
        self.clear_grid_button = ft.IconButton(
            tooltip="Alle Streams beenden",
        )
        self.clear_grid_button.icon = ft.Icons.DELETE_SWEEP
        self.clear_grid_button.icon_color = "#94A3B8"
        self.clear_grid_button.icon_size = 18
        self.clear_grid_button.on_click = self.stop_all
        self.clear_grid_button.padding = 0
        self.clear_grid_button.style = ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=4),
        )
        self.branding_pill = ft.Container(
            padding=ft.Padding.symmetric(horizontal=8, vertical=3),
            border_radius=999,
            bgcolor="#1E293B",
            border=ft.Border.all(1, "#334155"),
            content=ft.Row(
                spacing=6,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Container(
                        width=6,
                        height=6,
                        border_radius=999,
                        bgcolor="#10B981",
                    ),
                    ft.Text(
                        "PLAYERGRID",
                        size=11,
                        weight=ft.FontWeight.BOLD,
                        color="#F8FAFC",
                    ),
                ],
            ),
        )
        self.live_recording_badge = ft.Container(
            padding=ft.Padding.symmetric(horizontal=6, vertical=2),
            border_radius=4,
            bgcolor="#EF4444",
            visible=False,
            content=ft.Row(
                spacing=4,
                tight=True,
                controls=[
                    ft.Icon(ft.Icons.CIRCLE, size=8, color=ft.Colors.WHITE),
                    ft.Text("REC", size=10, weight=ft.FontWeight.BOLD, color=ft.Colors.WHITE),
                ]
            )
        )
        self.top_speed_text = ft.Text(
            "⚡ 0 B/s", size=11, color="#94A3B8", weight=ft.FontWeight.W_500
        )
        self.top_volume_text = ft.Text("📦 0 B", size=11, color="#94A3B8")
        self.top_streams_text = ft.Text("📺 0", size=11, color="#94A3B8")
        self.top_download_status_chip = ft.Container(
            content=ft.Row(
                spacing=6,
                tight=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    self.top_speed_text,
                    ft.Container(width=1, height=10, bgcolor="#475569"),
                    self.top_volume_text,
                    ft.Container(width=1, height=10, bgcolor="#475569"),
                    self.top_streams_text,
                    ft.Icon(ft.Icons.KEYBOARD_ARROW_DOWN, size=13, color="#94A3B8"),
                ],
            ),
            padding=ft.Padding.symmetric(horizontal=8, vertical=3),
            bgcolor="#1E293B",
            border=ft.Border.all(1, "#334155"),
            border_radius=4,
            on_click=self.toggle_download_panel,
            tooltip="Download- & Stream-Details ein-/ausblenden (D)",
        )
        self.menu_bar = ft.Container(
            bgcolor="#0F172A",
            border=ft.Border(bottom=ft.BorderSide(1, "#1E293B")),
            padding=ft.Padding.symmetric(horizontal=10, vertical=3),
            content=ft.Row(
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    self.branding_pill,
                    self.file_menu_button,
                    self.recordings_menu_button,
                    self.downloads_menu_button,
                    self.roomcards_menu_button,
                    ft.Container(
                        width=1,
                        height=16,
                        bgcolor="#334155",
                        margin=ft.Margin(4, 0, 4, 0),
                    ),
                    self.cols_menu_button,
                    ft.Container(
                        width=1,
                        height=16,
                        bgcolor="#334155",
                        margin=ft.Margin(4, 0, 4, 0),
                    ),
                    self.master_volume_row,
                    ft.Container(
                        width=1,
                        height=16,
                        bgcolor="#334155",
                        margin=ft.Margin(4, 0, 4, 0),
                    ),
                    self.top_download_status_chip,
                    ft.Container(expand=True),
                    self.live_recording_badge,
                    self.clear_grid_button,
                    self.status_pill,
                    self.add_source_button,
                    self.cols_dropdown,
                ],
            ),
        )

        # Kept as invisible stubs so download mixin still sets .value without errors
        self.download_summary = ft.Text(
            "", size=11, color=ft.Colors.OUTLINE, visible=False
        )
        self.download_metrics = ft.Text(
            "", size=11, color=ft.Colors.OUTLINE, visible=False
        )
        self.download_stats_text = ft.Text(
            "Aktiv 0 (0 B) / 0 (0 B) gesamt  ·  ↓ 0 B/s  ·  Geladen 0 B",
            size=11,
            color=ft.Colors.OUTLINE,
            no_wrap=True,
        )
        self.network_status_badge = ft.Text(
            "🌐 Standby",
            size=11,
            color="#38BDF8",
            weight=ft.FontWeight.W_500,
            no_wrap=True,
        )
        self.tab_active_text = ft.Text(
            "Aktiv (0)", size=10, weight=ft.FontWeight.W_600, color="#38BDF8"
        )
        self.tab_kept_text = ft.Text(
            "Fertig (0)", size=10, weight=ft.FontWeight.W_500, color=ft.Colors.ON_SURFACE_VARIANT
        )
        self.tab_deleted_text = ft.Text(
            "Gelöscht (0)", size=10, weight=ft.FontWeight.W_500, color=ft.Colors.ON_SURFACE_VARIANT
        )

        self.tab_active_button = ft.Container(
            content=self.tab_active_text,
            padding=ft.Padding(6, 2, 6, 2),
            border_radius=3,
            bgcolor=ft.Colors.with_opacity(0.15, "#38BDF8"),
            border=ft.Border.all(1, "#38BDF8"),
            on_click=lambda _: self._on_tab_click("active"),
        )
        self.tab_kept_button = ft.Container(
            content=self.tab_kept_text,
            padding=ft.Padding(6, 2, 6, 2),
            border_radius=3,
            bgcolor=ft.Colors.TRANSPARENT,
            border=ft.Border.all(1, ft.Colors.TRANSPARENT),
            on_click=lambda _: self._on_tab_click("kept"),
        )
        self.tab_deleted_button = ft.Container(
            content=self.tab_deleted_text,
            padding=ft.Padding(6, 2, 6, 2),
            border_radius=3,
            bgcolor=ft.Colors.TRANSPARENT,
            border=ft.Border.all(1, ft.Colors.TRANSPARENT),
            on_click=lambda _: self._on_tab_click("deleted"),
            visible=False,
        )

        self.download_tabs = ft.Row(
            spacing=4,
            controls=[
                self.tab_active_button,
                self.tab_kept_button,
                self.tab_deleted_button,
            ],
        )
        # Tab-Row für Abwärtskompatibilität leer / unsichtbar halten
        self.download_tabs_row = ft.Container(
            visible=False,
            height=0,
            content=ft.Row(),
        )
        self.download_list = ft.ListView(
            spacing=0,
            expand=True,
            scroll=ft.ScrollMode.ALWAYS,
            padding=ft.Padding(right=16),
        )
        # Invisible stub — setting moved to Downloads menu
        self.download_prompt_on_complete_checkbox = ft.Checkbox(
            label="Abfragen",
            value=self.app_settings.get("download_prompt_on_complete", False),
            on_change=lambda e: self.on_download_prompt_change(e),  # type: ignore[arg-type]
            visible=False,
        )
        self.download_panel_toggle_button = ft.OutlinedButton(
            content=ft.Row(
                spacing=2,
                tight=True,
                controls=[
                    ft.Text("Einklappen", size=10),
                    ft.Icon(ft.Icons.KEYBOARD_ARROW_DOWN, size=12),
                ],
            ),
            height=20,
            style=ft.ButtonStyle(padding=ft.Padding(4, 0, 4, 0)),
            on_click=self.toggle_download_panel,
        )
        # Fortschrittsbalken: zeigt Gesamtfortschritt aller aktiven Downloads
        self.download_progress_bar = ft.ProgressBar(
            value=0,
            visible=False,
            bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
            color=ft.Colors.BLUE_400,
            height=3,
        )
        self.download_panel_body = ft.Container(
            padding=ft.Padding.only(left=8, right=8, bottom=4),
            content=ft.Column(
                spacing=2,
                controls=[
                    self.download_list,
                ],
            ),
        )
        self.download_panel = ft.Container(
            bgcolor="#1E293B",
            border=ft.Border(top=ft.BorderSide(1, "#334155")),
            border_radius=0,
            padding=0,
            height=self.download_panel_total_height,
            visible=True,
            content=ft.Column(
                spacing=0,
                controls=[
                    ft.Container(
                        padding=ft.Padding.symmetric(horizontal=8, vertical=0),
                        height=20,
                        border=ft.Border(
                            bottom=ft.BorderSide(1, "#334155")
                        ),
                        content=ft.Row(
                            spacing=6,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            controls=[
                                ft.Text(
                                    "Downloads & Aufnahmen", size=11, weight=ft.FontWeight.W_600, color="#F8FAFC"
                                ),
                                self.download_tabs,
                                ft.Container(
                                    width=1,
                                    height=10,
                                    bgcolor=ft.Colors.OUTLINE_VARIANT,
                                ),
                                self.download_stats_text,
                                ft.Container(expand=True),
                                self.network_status_badge,
                                self.download_panel_toggle_button,
                                self.download_summary,
                                self.download_metrics,
                                self.download_prompt_on_complete_checkbox,
                            ],
                        ),
                    ),
                    self.download_tabs_row,
                    self.download_progress_bar,
                    self.download_panel_body,
                ],
            ),
        )

        self.header_bar = self.menu_bar

        self.grid_host = ft.Container(
            expand=True,
            content=ft.Stack([self.grid], expand=True),
        )
        if self.player_only_mode:
            self.content_area = ft.Container(
                expand=True, padding=0, content=self.grid_host
            )
        else:
            self.header_host = ft.Container(
                height=self.header_bar_height,
                content=self.header_bar,
            )
            self.grid_area = ft.Container(
                expand=True,
                padding=ft.Padding.only(left=10, top=10, right=10, bottom=10),
                content=self.grid_host,
            )
            self.main_content = ft.Column(
                expand=True,
                spacing=0,
                horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=[
                    self.header_host,
                    self.grid_area,
                    self.download_panel,
                ],
            )
            self.content_area = ft.Container(
                expand=True,
                padding=0,
                content=ft.Stack([self.main_content], expand=True), 
            )
            self._update_header_layout()

        self.page.appbar = None

        self.page.add(self.content_area)
        self.refresh_downloads()
        self._start_download_refresh_loop()
        self._refresh_file_menu()
        self._refresh_recordings_menu()
        self._refresh_downloads_menu()
        self._refresh_roomcards_menu()
        self._refresh_source_button()
        self._configure_window_close_handling()
        if initial_sources:
            self.add_sources(initial_sources)
        if initial_download_source:
            self.open_download_dialog(initial_download_source)
        if initial_start_download_source:
            self.start_download_for_source(initial_start_download_source)
        if open_roomcards_on_start:
            self.open_roomcards_web()
        self._update_download_panel_height()
        
    def _on_keyboard_event(self, e: ft.KeyboardEvent):
        """Behandelt Tastatur-Shortcuts (Keybindings) für Navigation, Steuerung und Dialoge.

        Input:
            e (ft.KeyboardEvent): Tastatur-Ereignis von Flet mit Taste und Modifikatoren (Ctrl, Shift, Alt).

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob ein Tastenschlüssel vorhanden ist; schließt bei Escape offene Dialoge.
            2. Kernverarbeitung / Logik: Wertet Strg-Kombinationen aus (Strg+O für Dateien, Strg+L für URLs,
               Strg+W zum Schließen von Kacheln, Strg+, für Einstellungen).
               Behandelt einfache Tasten wie 'M' (Stummschaltung) und Leertaste (Play/Pause) für aktive Kacheln oder global.
            3. Abschluss / Rückgabe: Führt die zugeordnete Aktion aus und aktualisiert die Benutzeroberfläche.

        Output:
            None.
        """
        key = (e.key or "").upper()
        ctrl = bool(getattr(e, "ctrl", False))
        shift = bool(getattr(e, "shift", False))
        alt = bool(getattr(e, "alt", False))
        if not key:
            return

        if getattr(self, "_active_dialog", None) is not None:
            if key == "ESCAPE":
                self._close_dialog()
            return

        # Strg-Shortcuts (Priorität vor einfachen Buchstaben)
        if ctrl:
            if key == "O":
                # Strg+O: Datei öffnen
                pick_fn = getattr(self, "pick_local_files", None)
                if callable(pick_fn):
                    pick_fn()
            elif key == "L":
                # Strg+L: URL-Dialog öffnen
                link_fn = getattr(self, "open_link_dialog", None)
                if callable(link_fn):
                    link_fn()
            elif key == "W":
                # Strg+W: Gehoverten Player oder letzten Player entfernen
                if self.entries:
                    hovered = getattr(self, "_hovered_entry", None)
                    target_id = None
                    if hovered and hovered in self.entries:
                        target_id = hovered.get("id")
                    elif self.entries:
                        target_id = self.entries[-1].get("id")
                    if target_id is not None:
                        remove_fn = getattr(self, "remove_source", None)
                        if callable(remove_fn):
                            remove_fn(target_id)
            elif key == ",":
                # Strg+, : Einstellungen öffnen
                settings_fn = getattr(self, "open_settings_dialog", None)
                if callable(settings_fn):
                    settings_fn()
            elif key in {"0", "DIGIT0", "NUMPAD0"}:
                # Strg+0: Standard-Spalten (2) und Lautstärke (100%) wiederherstellen
                if self.cols != 2:
                    self.set_cols(2)
                set_master = getattr(self, "_set_master_volume", None)
                if callable(set_master):
                    set_master(100.0)
                hovered = getattr(self, "_hovered_entry", None)
                if hovered and "id" in hovered:
                    set_slot_vol = getattr(self, "_set_player_volume", None)
                    if callable(set_slot_vol):
                        set_slot_vol(int(hovered["id"]), 100.0)
                if hasattr(self, "status") and self.status:
                    self.status.value = "Standard-Ansicht & 100% Lautstärke wiederhergestellt (Strg+0)."
                if hasattr(self, "page") and self.page:
                    self.page.update()
            return

        if alt:
            return

        if key == "M":
            hovered = getattr(self, "_hovered_entry", None)
            if shift or not hovered or "id" not in hovered:
                self._toggle_global_mute()
            else:
                self._toggle_player_mute(int(hovered["id"]))
        elif key in {" ", "SPACE"}:
            hovered = getattr(self, "_hovered_entry", None)
            if shift or not hovered or "id" not in hovered:
                self._toggle_global_play_pause()
            else:
                self._toggle_player_play_pause(int(hovered["id"]))
        elif key in {"1", "2", "3", "4", "5", "6", "7", "8", "9"}:
            target_cols = int(key)
            if target_cols != self.cols:
                self.set_cols(target_cols)
        elif key in {"F11", "F"}:
            self._toggle_window_fullscreen()
        elif key in {"F1", "?", "HELP"}:
            show_shortcuts = getattr(self, "open_shortcuts_dialog", None)
            if callable(show_shortcuts):
                show_shortcuts()
        # Pfeiltasten & J/K/L Seek-Shortcuts
        norm_key = key.replace(" ", "").replace("_", "")
        if norm_key in {"ARROWLEFT", "LEFT"}:
            hovered = getattr(self, "_hovered_entry", None) or (self.entries[0] if self.entries else None)
            if hovered and "id" in hovered:
                self._seek_player_relative(int(hovered["id"]), -5000)
        elif norm_key in {"ARROWRIGHT", "RIGHT"}:
            hovered = getattr(self, "_hovered_entry", None) or (self.entries[0] if self.entries else None)
            if hovered and "id" in hovered:
                self._seek_player_relative(int(hovered["id"]), 5000)
        elif norm_key in {"J"}:
            hovered = getattr(self, "_hovered_entry", None) or (self.entries[0] if self.entries else None)
            if hovered and "id" in hovered:
                self._seek_player_relative(int(hovered["id"]), -10000)
        elif norm_key in {"K"}:
            hovered = getattr(self, "_hovered_entry", None)
            if hovered and "id" in hovered:
                self._toggle_player_play_pause(int(hovered["id"]))
            else:
                self._toggle_global_play_pause()
        elif norm_key in {"L"}:
            hovered = getattr(self, "_hovered_entry", None) or (self.entries[0] if self.entries else None)
            if hovered and "id" in hovered:
                self._seek_player_relative(int(hovered["id"]), 10000)
        elif key in {"[", "BRACKETLEFT"}:
            hovered = getattr(self, "_hovered_entry", None) or (self.entries[0] if self.entries else None)
            if hovered and "id" in hovered:
                step_fn = getattr(self, "_step_player_speed", None)
                if callable(step_fn):
                    step_fn(int(hovered["id"]), -0.25)
        elif key in {"]", "BRACKETRIGHT"}:
            hovered = getattr(self, "_hovered_entry", None) or (self.entries[0] if self.entries else None)
            if hovered and "id" in hovered:
                step_fn = getattr(self, "_step_player_speed", None)
                if callable(step_fn):
                    step_fn(int(hovered["id"]), +0.25)
        elif key == "R":
            self.open_roomcards_web()
        elif key == "D":
            self.toggle_download_panel()
        elif key == "ESCAPE":
            window = getattr(self.page, "window", None)
            if getattr(window, "full_screen", None) is True or getattr(window, "fullscreen", None) is True:
                self._toggle_window_fullscreen()

    def _toggle_download_panel(self, _=None):
        """Schaltet das Download-Panel ein oder aus (Kompatibilitäts-Alias für toggle_download_panel).

        Input:
            _ (Any): Optionales UI-Event (wird ignoriert).

        Was passiert:
            1. Prüfung / Validierung: Nimmt optionale Event-Parameter entgegen.
            2. Kernverarbeitung / Logik: Delegiert den Aufruf an self.toggle_download_panel.
            3. Abschluss / Rückgabe: Liefert das Ergebnis der Zielmethode zurück.

        Output:
            Any: Rückgabewert von toggle_download_panel.
        """
        return self.toggle_download_panel(_)


    def _toggle_global_mute(self):
        """Schaltet die Stummschaltung aller aktiven Player global um.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob Grid-Einträge vorhanden sind; schaltet andernfalls nur das Master-Mute-Flag um.
            2. Kernverarbeitung / Logik: Ermittelt, ob aktuell alle Player stummgeschaltet sind, invertiert diesen Zustand
               und passt die Lautstärke aller Video-Controls entsprechend der Master- und Player-Lautstärke an.
            3. Abschluss / Rückgabe: Aktualisiert das Lautsprecher-Icon in der Menüleiste und zeigt den neuen Status im UI an.

        Output:
            None.
        """
        if not self.entries:
            self._global_muted = not getattr(self, "_global_muted", False)
            btn = getattr(self, "master_volume_button", None)
            if btn is not None:
                btn.icon = ft.Icons.VOLUME_OFF if self._global_muted else ft.Icons.VOLUME_UP
                btn.icon_color = "#EF4444" if self._global_muted else "#94A3B8"
            self.status.value = "Ton stumm geschaltet (Standard)." if self._global_muted else "Ton aktiviert (Standard)."
            self.page.update()
            return

        all_muted = all(
            bool(entry.get("player_state", {}).get("muted")) for entry in self.entries
        )
        target_muted = not all_muted
        self._global_muted = target_muted
        btn = getattr(self, "master_volume_button", None)
        if btn is not None:
            btn.icon = ft.Icons.VOLUME_OFF if target_muted else ft.Icons.VOLUME_UP
            btn.icon_color = "#EF4444" if target_muted else "#94A3B8"
        master_vol = float(getattr(self, "app_settings", {}).get("master_volume", 100.0) if hasattr(self, "app_settings") and isinstance(self.app_settings, dict) else 100.0)
        for entry in self.entries:
            video = entry.get("video")
            state = entry.get("player_state")
            if isinstance(state, dict):
                state["muted"] = target_muted
                player_vol = float(state.get("volume", 100.0) or 0.0)
            else:
                player_vol = 100.0
            if video is not None:
                try:
                    video.muted = target_muted
                    if not target_muted:
                        video.volume = (player_vol * master_vol) / 100.0
                    else:
                        video.volume = 0.0
                except Exception:
                    pass
            self._sync_player_mute_icon(entry)
        self.status.value = "Alle Player stumm geschaltet." if target_muted else "Ton für alle Player aktiviert."
        self.page.update()

    def _toggle_global_play_pause(self):
        """Schaltet Wiedergabe und Pause aller Player im Grid synchron um.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Bricht sofort ab, falls keine Player-Einträge im Grid existieren.
            2. Kernverarbeitung / Logik: Prüft, ob mindestens ein Player aktiv abspielt; pausiert in dem Fall alle,
               startet sie andernfalls alle synchron über non-blocking Tasks (_safe_video_play / _safe_video_pause).
            3. Abschluss / Rückgabe: Aktualisiert Steuerungsdetails der Kacheln und setzt den Status auf gestartet oder pausiert.

        Output:
            None.
        """
        if not self.entries:
            return

        any_playing = any(
            bool(entry.get("player_state", {}).get("playing", True)) for entry in self.entries
        )
        target_playing = not any_playing
        for entry in self.entries:
            session = self._get_player_session(entry) if hasattr(self, "_get_player_session") else None
            if session is not None:
                try:
                    if hasattr(self.page, "run_task"):
                        self.page.run_task(session.set_playing, target_playing)
                    else:
                        asyncio.create_task(session.set_playing(target_playing))
                except Exception:
                    pass
            else:
                video = entry.get("video")
                state = entry.get("player_state")
                if isinstance(state, dict):
                    state["playing"] = target_playing
                if video is not None:
                    try:
                        if target_playing:
                            self.page.run_task(self._safe_video_play, video)
                        else:
                            self.page.run_task(self._safe_video_pause, video)
                    except Exception:
                        pass
            if hasattr(self, "_refresh_player_detail_entry"):
                self._refresh_player_detail_entry(entry)
        self.status.value = "Alle Player gestartet." if target_playing else "Alle Player pausiert."
        self.page.update()

    def _open_roomcard_in_grid(self, playback_source: str, room: dict):
        """Öffnet einen ausgewählten Roomcard-Stream als neue Kachel im Grid.

        Input:
            playback_source (str): Aufgelöste HLS-Stream-URL oder Medien-Quelle.
            room (dict): Metadaten-Dictionary des Raums (z. B. Benutzername, Raum-URL).

        Was passiert:
            1. Prüfung / Validierung: Extrahiert und normalisiert Raumname und Raum-URL aus den Metadaten.
            2. Kernverarbeitung / Logik: Fügt die Quelle über add_sources als Kachel mit Raum-Metadaten zum Grid hinzu.
            3. Abschluss / Rückgabe: Schließt eventuell geöffnete Dialoge und aktualisiert den Status auf "Player gestartet".

        Output:
            None.
        """
        room_name = str(room.get("username") or "Room").strip() or "Room"
        room_url = str(
            room.get("room_url") or f"https://chaturbate.com/{room_name}/"
        ).strip()
        self.add_sources(
            [
                {
                    "source": playback_source,
                    "original_source": room_url,
                    "room": dict(room),
                }
            ]
        )
        self.status.value = f"Player gestartet: {room_name}"
        self._close_dialog()
        self.page.update()

    def _open_roomcard_download_dialog(self, room_url: str, room: dict):
        """Öffnet den Download-Dialog für einen ausgewählten Raum aus den Roomcards.

        Input:
            room_url (str): Raum-URL des Models / Streams.
            room (dict): Metadaten-Dictionary des Raums mit Benutzerinformationen.

        Was passiert:
            1. Prüfung / Validierung: Bereinigt den Benutzernamen aus dem übergebenen Metadaten-Dictionary.
            2. Kernverarbeitung / Logik: Öffnet das modale Download-Fenster via open_download_dialog für die übergebene URL.
            3. Abschluss / Rückgabe: Informiert über den vorbereiteten Download im Status und aktualisiert die Seite.

        Output:
            None.
        """
        room_name = str(room.get("username") or "Room").strip() or "Room"
        self.open_download_dialog(room_url)
        self.status.value = f"Download vorbereitet: {room_name}"
        self.page.update()


def _build_dist2_selftest_instance(download_dir: Path) -> Any:
    """Erzeugt eine isolierte Mock-Instanz von PlayerGridFlet für den internen DIST2-Selbsttest.

    Input:
        download_dir (Path): Temporärer Verzeichnispfad für Downloads während des Tests.

    Was passiert:
        1. Prüfung / Validierung: Initialisiert ein SimpleNamespace-Dummy für die Flet-Page mit Dummy-Callables.
        2. Kernverarbeitung / Logik: Instanziiert PlayerGridFlet ohne __init__ via __new__ und belegt alle erforderlichen
           Attribute (Listen, Dialog-Controls, Settings) mit isolierten Testwerten.
        3. Abschluss / Rückgabe: Gibt die vorbereitete Test-Instanz zurück.

    Output:
        Any: Vollständig initialisierte Mock-Instanz von PlayerGridFlet.
    """
    page = types.SimpleNamespace(
        width=1400,
        height=900,
        window=types.SimpleNamespace(),
        show_dialog=lambda dlg: None,
        pop_dialog=lambda: None,
        update=lambda: None,
        run_task=lambda *_args, **_kwargs: None,
    )
    instance: Any = PlayerGridFlet.__new__(PlayerGridFlet)
    instance.page = page
    instance.active_downloads = []
    instance.completed_downloads = []
    instance.entries = []
    instance.sources = []
    instance.url_history = []
    instance.file_history = []
    instance.next_entry_id = 1
    instance.next_download_id = 1
    instance.cols = 3
    instance.download_tab = "active"
    instance.grid = types.SimpleNamespace(controls=[])
    instance.download_panel_total_height = 100
    instance.status = types.SimpleNamespace(value="")
    instance.app_settings = {}
    instance.download_dir = download_dir
    instance.roomcards_browser = None
    instance._roomcards_web_port = 8001
    instance.download_dialog = types.SimpleNamespace(open=False)
    instance.download_dialog_source = None
    instance.download_dialog_room_metadata = None
    instance.download_dialog_original_source = None
    instance.download_target_dir_input = types.SimpleNamespace(value="", disabled=False)
    instance.download_file_name_input = types.SimpleNamespace(value="", disabled=False)
    instance.download_dialog_source_text = types.SimpleNamespace(value="")
    instance.download_dialog_report_text = types.SimpleNamespace(value="")
    instance.download_dialog_hint_text = types.SimpleNamespace(value="")
    instance.download_dialog_error_text = types.SimpleNamespace(value="")
    instance.download_dialog_start_button = types.SimpleNamespace(disabled=False)
    instance.player_only_mode = False
    instance._shutdown_started = False
    instance._active_start_keys = set()
    instance._active_dialog = None
    return instance


def run_dist2_selftest(roomlist_url: str, master_url: str, evidence_file: str | None = None) -> int:
    """Führt einen End-to-End-Diagnose-Selbsttest für Roomcards und Download-Handoff durch.

    Input:
        roomlist_url (str): URL zum Abrufen der Raumliste für den Test.
        master_url (str): URL einer HLS-Master-Playlist als Testquelle.
        evidence_file (str | None): Optionaler Pfad zum Speichern des Ergebnis-JSON-Protokolls.

    Was passiert:
        1. Prüfung / Validierung: Ruft die Raumliste ab und prüft die Rückgabe auf Gültigkeit.
        2. Kernverarbeitung / Logik: Initialisiert eine temporäre Testumgebung, testet Web-UI-Integration,
           simuliert Roomcard-Handoff ins Grid sowie den Start eines Downloads über den Download-Dialog.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Sammelt Fehlerindikatoren im Evidence-Dictionary, schreibt
           optional die Protokolldatei und liefert Exitcode 0 bei Erfolg bzw. 1 bei Fehlern zurück.

    Output:
        int: 0 bei erfolgreichem Selbsttest ohne Fehler, 1 bei Fehlern.
    """
    evidence: dict[str, Any] = {
        "roomlist_url": roomlist_url,
        "master_url": master_url,
        "packaged": is_frozen_app(),
    }
    failures: list[str] = []

    try:
        payload = fetch_roomlist_page(roomlist_url, limit=12)
        rooms = payload.get("rooms", [])
        room_count = len(rooms) if isinstance(rooms, list) else 0
        evidence["roomlist_fetch"] = {
            "ok": isinstance(rooms, list) and room_count > 0,
            "room_count": room_count,
        }
        if not evidence["roomlist_fetch"]["ok"]:
            failures.append("roomlist_fetch")
    except Exception as exc:
        evidence["roomlist_fetch"] = {"ok": False, "error": str(exc)}
        failures.append("roomlist_fetch")

    with tempfile.TemporaryDirectory(prefix="dist2-selftest-") as temp_root_raw:
        temp_root = Path(temp_root_raw)
        instance = _build_dist2_selftest_instance(temp_root / "downloads")

        # Web-UI ist der primaere Pfad fuer Roomcards (Menue-Button, --open-roomcards).
        # open_roomcards_web_ui() wird gemockt, damit der Selbsttest keinen echten Port
        # bindet und keinen echten Browser oeffnet.
        from src.roomcards import web_server as _web_server_mod

        web_ui_calls: list[dict[str, Any]] = []
        original_open_roomcards_web_ui = _web_server_mod.open_roomcards_web_ui

        def _fake_open_roomcards_web_ui(**kwargs):
            """Protokolliert den Aufruf der Roomcards-Web-UI im Selbsttest, ohne einen Server zu starten.

            Input:
                **kwargs: Parameter des Web-UI-Aufrufs (z. B. Callbacks, Port).

            Was passiert:
                1. Prüfung / Validierung: Nimmt die Aufrufparameter entgegen.
                2. Kernverarbeitung / Logik: Hängt die Keyword-Argumente an die Liste web_ui_calls an.
                3. Abschluss / Rückgabe: Schließt die Simulation ab.

            Output:
                None.
            """
            web_ui_calls.append(kwargs)

        _web_server_mod.open_roomcards_web_ui = _fake_open_roomcards_web_ui
        try:
            instance.open_roomcards_web()
            call = web_ui_calls[0] if web_ui_calls else {}
            evidence["roomcards_web_ui"] = {
                "ok": (
                    len(web_ui_calls) == 1
                    and callable(call.get("on_open_room"))
                    and callable(call.get("on_download_room"))
                ),
                "calls": len(web_ui_calls),
            }
            if not evidence["roomcards_web_ui"]["ok"]:
                failures.append("roomcards_web_ui")
        except Exception as exc:
            evidence["roomcards_web_ui"] = {"ok": False, "error": str(exc)}
            failures.append("roomcards_web_ui")
        finally:
            _web_server_mod.open_roomcards_web_ui = original_open_roomcards_web_ui

        added_sources: list[Any] = []
        instance.add_sources = lambda sources: added_sources.extend(sources)
        try:
            instance._open_roomcard_in_grid(master_url, {"username": "dist2-selftest"})
            evidence["roomcard_handoff"] = {
                "ok": added_sources
                == [
                    {
                        "source": master_url,
                        "original_source": "https://chaturbate.com/dist2-selftest/",
                        "room": {"username": "dist2-selftest"},
                    }
                ]
                and instance.status.value == "Player gestartet: dist2-selftest",
                "added_sources": added_sources,
                "status": instance.status.value,
            }
            if not evidence["roomcard_handoff"]["ok"]:
                failures.append("roomcard_handoff")
        except Exception as exc:
            evidence["roomcard_handoff"] = {"ok": False, "error": str(exc)}
            failures.append("roomcard_handoff")

        started_downloads: list[dict[str, Any]] = []

        def capture_started_download(
            source: str,
            strategy: DownloadStrategy,
            target_dir: Path,
            output_file: Path | None = None,
            room_metadata: Mapping[str, Any] | None = None,
            original_source: str | None = None,
            is_live_cache: bool = False,
            auto_play_in_player: bool = False,
        ) -> bool:
            """Fängt gestartete Download-Aufträge im Selbsttest ab und zeichnet Parameter auf.

            Input:
                source (str): Quell-URL des Downloads.
                strategy (DownloadStrategy): Gewählte Download-Strategie.
                target_dir (Path): Zielverzeichnis für den Download.
                output_file (Path | None): Optionaler Ausgabepfad.
                room_metadata (Mapping[str, Any] | None): Metadaten des Raums.
                original_source (str | None): Ursprüngliche Quell-URL.
                is_live_cache (bool): Kennzeichen für Live-Cache-Downloads.
                auto_play_in_player (bool): Kennzeichen für automatisches Abspielen nach Fertigstellung.

            Was passiert:
                1. Prüfung / Validierung: Registriert die übergebenen Download-Parameter.
                2. Kernverarbeitung / Logik: Erstellt einen Eintrag im started_downloads-Protokoll.
                3. Abschluss / Rückgabe: Signalisiert erfolgreichen Start mit True.

            Output:
                bool: Immer True zur Simulation eines erfolgreichen Starts.
            """
            started_downloads.append(
                {
                    "source": source,
                    "runner": strategy.runner,
                    "target_dir": str(target_dir),
                    "output_file": str(output_file) if output_file else None,
                }
            )
            return True

        instance._start_download_for_strategy = capture_started_download
        instance._remember_source = lambda src: None
        instance._refresh_downloads_menu = lambda: None
        instance._build_download_dialog_state = lambda source, target_dir_raw, requested_file_name_raw="": {
            "strategy": DownloadStrategy(kind="hls_master", runner="hls_download", required_tools=("ffmpeg",)),
            "missing": [],
            "report": "Downloadstrategie: hls_master | Tools: ffmpeg",
            "error": None,
            "target_dir": Path(target_dir_raw).expanduser().resolve(),
            "output_file": Path(target_dir_raw).expanduser().resolve()
            / f"{requested_file_name_raw or 'dist2-selftest'}.mp4",
            "supports_custom_name": True,
            "hint": "Optionaler Dateiname: leer = automatisch (.mp4).",
            "can_start": True,
        }
        import src.runtime.settings as _settings_module

        original_save_download_dir = _settings_module.save_download_dir
        _settings_module.save_download_dir = lambda path: Path(path).expanduser().resolve()
        try:
            instance.open_download_dialog(master_url)
            instance.download_target_dir_input.value = str(temp_root / "downloads")
            instance.download_file_name_input.value = "dist2-selftest"
            instance.start_download_from_dialog()
            download_entry = started_downloads[0] if started_downloads else {}
            evidence["download_dialog"] = {
                "ok": bool(started_downloads)
                and download_entry.get("source") == master_url
                and download_entry.get("runner") == "hls_download"
                and str(download_entry.get("output_file", "")).endswith("dist2-selftest.mp4"),
                "start_calls": started_downloads,
            }
            if not evidence["download_dialog"]["ok"]:
                failures.append("download_dialog")
        except Exception as exc:
            evidence["download_dialog"] = {"ok": False, "error": str(exc)}
            failures.append("download_dialog")
        finally:
            _settings_module.save_download_dir = original_save_download_dir

    evidence["ok"] = not failures
    evidence["failures"] = failures
    if evidence_file:
        target = Path(evidence_file).expanduser().resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(evidence, indent=2, ensure_ascii=True), encoding="utf-8")
    print(json.dumps(evidence, ensure_ascii=True))
    return 0 if evidence["ok"] else 1
