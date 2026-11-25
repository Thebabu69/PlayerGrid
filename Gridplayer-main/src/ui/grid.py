from __future__ import annotations

import asyncio
import math

import flet as ft

from player.session import PlayerSession

GRID_GAP = 0
MIN_TILE_WIDTH = 420
MAX_AUTO_COLUMNS = 5
VIDEO_ASPECT_RATIO = 16 / 9


class PlayerGrid:
    """Owns player sessions and lays them out responsively in the window."""

    def __init__(self, page: ft.Page):
        self.page = page
        self.viewport_width = float(getattr(page, "width", 0) or 1280)
        self.viewport_height = float(getattr(page, "height", 0) or 768)
        self._next_player_id = 0
        self.active_player_id: int | None = None
        self.players: dict[int, PlayerSession] = {}
        self.pause_inactive = False
        self.columns_per_row: int | None = None  # None means automatic.
        self.on_change = None
        self.on_state_change = None
        self.frame = ft.Stack(width=self.viewport_width, height=self.viewport_height, controls=[])
        self.scroll_view = ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            controls=[
                ft.Row(
                    expand=True,
                    scroll=ft.ScrollMode.AUTO,
                    controls=[
                        ft.Column(
                            expand=True,
                            scroll=ft.ScrollMode.AUTO,
                            controls=[self.frame],
                        )
                    ],
                )
            ],
        )

    @property
    def active_player(self) -> PlayerSession | None:
        if self.active_player_id is None:
            return None
        return self.players.get(self.active_player_id)

    def add_player(self, source: str, resolution_label: str | None = None) -> PlayerSession:
        player_id = self._next_player_id
        self._next_player_id += 1
        player = PlayerSession(
            self.page,
            player_id,
            source,
            on_activate=self.activate_player,
            on_remove=self.remove_player,
            is_active=lambda pid=player_id: pid in self.players,
            is_selected=lambda pid=player_id: pid == self.active_player_id,
            on_status_change=self._notify_change,
            on_state_change=self._notify_state_change,
            resolution_label=resolution_label,
        )
        self.players[player_id] = player
        self.frame.controls.append(player.tile)
        if self.active_player_id is None:
            self.active_player_id = player_id
        self._refresh_active_badges()
        self.layout()
        self._notify_change()
        self._notify_state_change()
        return player

    def activate_player(self, player_id: int) -> None:
        if player_id in self.players:
            changed = self.active_player_id != player_id
            self.active_player_id = player_id
            self._refresh_active_badges()
            if changed:
                self._notify_change()
                self._notify_state_change()
            if self.pause_inactive:
                asyncio.create_task(self._pause_inactive_players())

    async def _pause_inactive_players(self) -> None:
        await asyncio.gather(
            *(
                player.set_playing(False, update_page=False)
                for player_id, player in self.players.items()
                if player_id != self.active_player_id and player.playback["playing"]
            )
        )
        self._notify_change()
        self.page.update()

    async def set_all_playing(self, playing: bool) -> None:
        # Serialize native video commands; several simultaneous method-channel
        # calls can race in the embedded player backend.
        for player in list(self.players.values()):
            await player.set_playing(playing, update_page=False)
        self._notify_change()
        self.page.update()

    def set_all_muted(self, muted: bool) -> None:
        for player in self.players.values():
            player.set_muted(muted, update_page=False)
        self._notify_change()
        self.page.update()

    def toggle_all_muted(self) -> None:
        if self.players:
            self.set_all_muted(not all(p.playback["muted"] for p in self.players.values()))

    def toggle_pause_inactive(self) -> None:
        self.pause_inactive = not self.pause_inactive
        self._notify_state_change()
        if self.pause_inactive:
            asyncio.create_task(self._pause_inactive_players())

    def remove_all_players(self) -> None:
        players = list(self.players.values())
        self.players.clear()
        for player in players:
            player.dispose()
        self.frame.controls.clear()
        self.active_player_id = None
        self.layout()
        self._notify_change()
        self._notify_state_change()
        self.page.update()

    def remove_player(self, player_id: int) -> None:
        player = self.players.pop(player_id, None)
        if player is None:
            return
        player.dispose()
        self.frame.controls.remove(player.tile)
        if self.active_player_id == player_id:
            self.active_player_id = next(iter(self.players), None)
        self._refresh_active_badges()
        self.layout()
        self._notify_change()
        self._notify_state_change()
        self.page.update()

    def _refresh_active_badges(self) -> None:
        for player_id, player in self.players.items():
            player.tile_component.set_info(
                player.status_summary(), active=player_id == self.active_player_id
            )

    def _notify_change(self) -> None:
        if self.on_change is not None:
            self.on_change()

    def _notify_state_change(self) -> None:
        if self.on_state_change is not None:
            self.on_state_change()

    def resize(self, width: float, height: float) -> None:
        self.viewport_width = max(240.0, width)
        self.viewport_height = max(180.0, height)
        self.layout()

    def set_columns_per_row(self, columns: int | None) -> None:
        if columns is not None and columns < 1:
            raise ValueError("columns must be a positive integer")
        self.columns_per_row = columns
        self.layout()
        self._notify_state_change()

    def layout(self) -> None:
        player_count = len(self.players)
        auto_columns = min(
            MAX_AUTO_COLUMNS,
            max(1, int((self.viewport_width + GRID_GAP) // (MIN_TILE_WIDTH + GRID_GAP))),
        )
        if self.columns_per_row is None:
            columns = max(1, min(player_count, auto_columns))
        else:
            # Keep empty slots in a fixed-column layout so adding players up to
            # this count does not resize the tiles.
            columns = self.columns_per_row
        rows = math.ceil(player_count / columns) if player_count else 0
        horizontal_gaps = GRID_GAP * max(0, columns - 1)
        vertical_gaps = GRID_GAP * max(0, rows - 1)
        width_per_tile = max(
            1.0, (self.viewport_width - horizontal_gaps) / columns
        )
        height_per_tile = (
            max(1.0, (self.viewport_height - vertical_gaps) / rows)
            if rows
            else self.viewport_height
        )
        minimum_cell_width = min(MIN_TILE_WIDTH, width_per_tile)
        cell_width = max(
            minimum_cell_width,
            min(width_per_tile, height_per_tile * VIDEO_ASPECT_RATIO),
        )
        cell_height = cell_width / VIDEO_ASPECT_RATIO
        columns_width = columns * cell_width + horizontal_gaps
        rows_height = rows * cell_height + vertical_gaps
        self.frame.width = max(self.viewport_width, columns_width)
        self.frame.height = max(self.viewport_height, rows_height)
        left_offset = (self.frame.width - columns_width) / 2
        top_offset = (self.frame.height - rows_height) / 2

        for index, player in enumerate(self.players.values()):
            column = index % columns
            row = index // columns
            player.tile.left = left_offset + column * (cell_width + GRID_GAP)
            player.tile.top = top_offset + row * (cell_height + GRID_GAP)
            player.tile.width = cell_width
            player.tile.height = cell_height
            player.set_size(cell_width)
