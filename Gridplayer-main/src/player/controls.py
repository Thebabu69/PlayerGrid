from __future__ import annotations

import inspect
from collections.abc import Callable
from typing import Any

import flet as ft


class PlayerControls:
    """Compact playback controls with grouped advanced options."""

    def __init__(self, actions: dict[str, Callable]):
        self.progress = ft.Slider(
            min=0,
            max=100,
            value=0,
            disabled=True,
            expand=True,
            height=18,
            on_change=actions["seek_preview"],
            on_change_end=actions["seek"],
        )
        self.time_label = ft.Text(
            "00:00 / LIVE",
            size=12,
            no_wrap=True,
            on_tap=self._event_handler(actions["toggle_time"]),
            tooltip="Anklicken: Restzeit anzeigen",
        )
        self.play_button = self._button(
            ft.Icons.PLAY_ARROW, "Abspielen (Leertaste)", actions["play_pause"]
        )
        self.seek_back_button = self._button(
            ft.Icons.REPLAY_10, "10 Sekunden zurück (←)", actions["seek_back"]
        )
        self.seek_forward_button = self._button(
            ft.Icons.FORWARD_10, "10 Sekunden vor (→)", actions["seek_forward"]
        )
        self.mute_button = self._button(
            ft.Icons.VOLUME_UP, "Stummschalten (M)", actions["mute"]
        )
        self.volume = ft.Slider(
            min=0,
            max=100,
            value=100,
            width=84,
            height=22,
            tooltip="Lautstärke",
            on_change=actions["volume"],
        )
        self.fullscreen_button = self._button(
            ft.Icons.FULLSCREEN, "Vollbild ein-/ausschalten", actions["fullscreen"]
        )

        self.speed_label = ft.Text("1.0×", size=12, no_wrap=True)
        self.speed_status_item = ft.MenuItemButton(
            content=ft.Row(
                tight=True,
                controls=[ft.Text("Wiedergabetempo:"), self.speed_label],
            ),
        )
        self.repeat_label = ft.Text("Wiederholen: Aus")
        self.repeat_item = ft.MenuItemButton(
            content=self.repeat_label,
            leading=ft.Icon(ft.Icons.REPEAT),
            on_click=self._event_handler(actions["repeat"]),
        )
        self.subtitle_label = ft.Text("Untertitel: Aus")
        self.subtitle_item = ft.MenuItemButton(
            content=self.subtitle_label,
            leading=ft.Icon(ft.Icons.SUBTITLES),
            on_click=self._event_handler(actions["subtitles"]),
        )
        self.more_icon = ft.Icon(ft.Icons.MORE_VERT, size=18)
        self.more_menu = ft.SubmenuButton(
            content=self.more_icon,
            on_open=lambda e: actions["menu_open"](True),
            on_close=lambda e: actions["menu_open"](False),
            width=30,
            height=30,
            style=ft.ButtonStyle(
                padding=0,
                visual_density=ft.VisualDensity.COMPACT,
            ),
            controls=[
                ft.SubmenuButton(
                    content="Wiedergabe",
                    leading=ft.Icon(ft.Icons.SLOW_MOTION_VIDEO),
                    controls=[
                        self.speed_status_item,
                        ft.MenuItemButton(
                            content="Tempo verringern",
                            leading=ft.Icon(ft.Icons.REMOVE),
                            on_click=self._event_handler(actions["speed_down"]),
                        ),
                        ft.MenuItemButton(
                            content="Tempo erhöhen",
                            leading=ft.Icon(ft.Icons.ADD),
                            on_click=self._event_handler(actions["speed_up"]),
                        ),
                        self.repeat_item,
                        ft.MenuItemButton(
                            content="Stream neu laden",
                            leading=ft.Icon(ft.Icons.REFRESH),
                            on_click=self._event_handler(actions["reload"]),
                        ),
                        ft.MenuItemButton(
                            content="Zum Live-Ende springen",
                            leading=ft.Icon(ft.Icons.LIVE_TV),
                            on_click=self._event_handler(actions["live"]),
                        ),
                    ],
                ),
                ft.SubmenuButton(
                    content="Untertitel",
                    leading=ft.Icon(ft.Icons.SUBTITLES),
                    controls=[self.subtitle_item],
                ),
            ],
        )

        self.buttons = [
            self.play_button,
            self.seek_back_button,
            self.seek_forward_button,
            self.mute_button,
            self.fullscreen_button,
        ]

        self.content = ft.Container(
            theme=self._slider_theme(1.0),
            content=ft.Column(
                spacing=0,
                controls=[
                    ft.Row(
                        spacing=4,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[self.progress, self.time_label],
                    ),
                    ft.Row(
                        spacing=2,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        scroll=ft.ScrollMode.AUTO,
                        controls=[
                            self.play_button,
                            self.seek_back_button,
                            self.seek_forward_button,
                            self.mute_button,
                            self.volume,
                            self.fullscreen_button,
                            self.more_menu,
                        ],
                    ),
                ],
            ),
        )

    def set_scale(self, tile_width: float) -> None:
        """Resize visible controls to suit their player tile."""
        scale = min(1.45, max(0.72, tile_width / 360.0))
        self.content.theme = self._slider_theme(scale)
        button_size = 30 * scale
        icon_size = 18 * scale
        constraints = ft.BoxConstraints(
            min_width=button_size,
            max_width=button_size,
            min_height=button_size,
            max_height=button_size,
        )
        for button in self.buttons:
            button.width = button_size
            button.height = button_size
            button.icon_size = icon_size
            button.size_constraints = constraints
        self.more_menu.width = button_size
        self.more_menu.height = button_size
        self.more_icon.size = icon_size
        self.volume.width = 84 * scale
        self.volume.height = 22 * scale
        self.progress.height = 18 * scale
        self.time_label.size = 12 * scale
        self.speed_label.size = 12 * scale

    @staticmethod
    def _slider_theme(scale: float) -> ft.Theme:
        return ft.Theme(
            slider_theme=ft.SliderTheme(
                track_height=4 * scale,
                thumb_size=ft.Size.square(16 * scale),
            )
        )

    @staticmethod
    def _event_handler(action: Callable):
        async def handle(_e):
            result = action()
            if inspect.isawaitable(result):
                await result

        return handle

    def _button(self, icon: Any, tooltip: str, on_click: Callable) -> ft.IconButton:
        size = 30
        return ft.IconButton(
            icon=icon,
            icon_size=18,
            width=size,
            height=size,
            padding=0,
            visual_density=ft.VisualDensity.COMPACT,
            size_constraints=ft.BoxConstraints(
                min_width=size,
                max_width=size,
                min_height=size,
                max_height=size,
            ),
            tooltip=tooltip,
            on_click=self._event_handler(on_click),
        )
