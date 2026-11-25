from __future__ import annotations

from collections.abc import Callable

import flet as ft


class PlayerTile:
    """Visual player card with controls revealed only while hovered."""

    def __init__(
        self,
        page: ft.Page,
        player_id: int,
        video: ft.Control,
        controls: ft.Control,
        *,
        on_activate: Callable[[int], None],
        on_remove: Callable[[int], None],
        on_retry: Callable[[], None],
    ):
        self.page = page
        self.player_id = player_id
        self.on_activate = on_activate
        self.on_retry = on_retry
        self._hovering = False
        self._menu_open = False
        self.controls_overlay = ft.Container(
            left=0,
            right=0,
            bottom=0,
            visible=False,
            bgcolor=ft.Colors.with_opacity(0.82, ft.Colors.BLACK),
            padding=ft.Padding.symmetric(horizontal=8, vertical=4),
            content=controls,
        )
        self.info_badge = ft.Container(
            left=8,
            top=8,
            padding=ft.Padding.symmetric(horizontal=8, vertical=4),
            bgcolor=ft.Colors.with_opacity(0.78, ft.Colors.BLACK),
            content=ft.Text("LIVE · lädt", size=12, color=ft.Colors.WHITE),
        )
        self.status_text = ft.Text("Lade Video …")
        self.status_overlay = ft.Container(
            left=0,
            top=0,
            right=0,
            bottom=0,
            alignment=ft.Alignment.CENTER,
            bgcolor=ft.Colors.with_opacity(0.72, ft.Colors.BLACK),
            visible=True,
            content=ft.Column(
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[ft.ProgressRing(), self.status_text],
            ),
        )
        self.close_overlay = ft.Container(
            top=4,
            right=4,
            visible=False,
            content=ft.IconButton(
                icon=ft.Icons.CLOSE,
                tooltip="Player schließen",
                on_click=lambda e: on_remove(player_id),
            ),
        )
        self.container = ft.Container(
            key=f"player-{player_id}",
            on_hover=self._on_hover,
            content=ft.Stack(
                expand=True,
                controls=[video, self.status_overlay, self.controls_overlay, self.info_badge, self.close_overlay],
            ),
        )

    def set_info(self, message: str, *, active: bool) -> None:
        self.info_badge.content.value = ("● " if active else "") + message
        self.info_badge.bgcolor = ft.Colors.with_opacity(
            0.88 if active else 0.68,
            ft.Colors.BLUE_GREY_900 if active else ft.Colors.BLACK,
        )

    def set_status(self, message: str | None, *, error: bool = False) -> None:
        self.status_overlay.visible = message is not None
        if message is not None:
            self.status_text.value = message
            self.status_text.color = ft.Colors.RED_300 if error else ft.Colors.WHITE
            icon = ft.Icon(ft.Icons.ERROR_OUTLINE) if error else ft.ProgressRing()
            controls = [icon, self.status_text]
            if error:
                controls.append(
                    ft.TextButton(content="Erneut versuchen", on_click=self.on_retry)
                )
            self.status_overlay.content = ft.Column(
                tight=True,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=controls,
            )
        if self.page.controls:
            self.page.update()

    def set_menu_open(self, is_open: bool) -> None:
        self._menu_open = is_open
        self._refresh_hover_controls()

    def _on_hover(self, event) -> None:
        self._hovering = bool(event.data)
        if self._hovering:
            self.on_activate(self.player_id)
        self._refresh_hover_controls()

    def _refresh_hover_controls(self) -> None:
        visible = self._hovering or self._menu_open
        changed = self.controls_overlay.visible != visible
        self.controls_overlay.visible = visible
        self.close_overlay.visible = visible
        if changed:
            self.page.update()
