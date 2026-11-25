from __future__ import annotations

import flet as ft

from ui.grid import MAX_AUTO_COLUMNS, PlayerGrid


class LayoutOptions:
    """Menu controls for automatic or fixed player-grid columns."""

    def __init__(self, page: ft.Page, grid: PlayerGrid):
        self.page = page
        self.grid = grid
        self.dialog_open = False
        self.columns_input = ft.TextField(
            label="Spalten pro Zeile",
            keyboard_type=ft.KeyboardType.NUMBER,
            autofocus=True,
            on_submit=lambda e: self._submit_columns(),
        )
        self.error_text = ft.Text("", color=ft.Colors.RED_400)
        self.dialog = ft.AlertDialog(
            modal=True,
            title=ft.Text("Feste Spaltenzahl"),
            content=ft.Column(
                tight=True,
                controls=[
                    self.columns_input,
                    self.error_text,
                    ft.Text("Gib eine positive Zahl ein."),
                ],
            ),
            actions=[
                ft.TextButton(
                    content=ft.Text("Abbrechen"),
                    on_click=lambda e: self.page.pop_dialog(),
                ),
                ft.Button(
                    content=ft.Text("Übernehmen"),
                    on_click=lambda e: self._submit_columns(),
                ),
            ],
            on_dismiss=self._on_dialog_dismiss,
        )
        self.auto_item = ft.PopupMenuItem(
            content=f"Automatisch (max. {MAX_AUTO_COLUMNS})",
            checked=self.grid.columns_per_row is None,
            on_click=lambda e: self._select_columns(None),
        )
        self.fixed_item = ft.PopupMenuItem(
            content="Feste Spaltenzahl…",
            checked=self.grid.columns_per_row is not None,
            on_click=lambda e: self._open_dialog(),
        )
        self.menu_items = [
            ft.PopupMenuItem(content="Spalten pro Zeile", disabled=True),
            self.auto_item,
            self.fixed_item,
        ]

    def _select_columns(self, columns: int | None) -> None:
        self.grid.set_columns_per_row(columns)
        self._refresh_checks()
        self.page.update()

    def _open_dialog(self) -> None:
        current = self.grid.columns_per_row
        self.columns_input.value = str(current) if current is not None else ""
        self.error_text.value = ""
        self.dialog_open = True
        self.page.show_dialog(self.dialog)

    def _submit_columns(self) -> None:
        try:
            columns = int((self.columns_input.value or "").strip())
            if columns < 1:
                raise ValueError
        except ValueError:
            self.error_text.value = "Bitte eine positive ganze Zahl eingeben."
            self.page.update()
            return

        self.grid.set_columns_per_row(columns)
        self._refresh_checks()
        self.page.pop_dialog()
        self.page.update()

    def _refresh_checks(self) -> None:
        self.auto_item.checked = self.grid.columns_per_row is None
        self.fixed_item.checked = self.grid.columns_per_row is not None

    def _on_dialog_dismiss(self, _event) -> None:
        self.dialog_open = False
