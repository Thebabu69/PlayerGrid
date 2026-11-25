from __future__ import annotations

import json

import flet as ft


STATE_KEY = "player_grid.window_state"


class PlayerGridStorage:
    """Persist the local player list and player-grid preferences."""

    def __init__(self, preferences: ft.SharedPreferences):
        self.preferences = preferences

    async def load(self) -> dict | None:
        raw = await self.preferences.get(STATE_KEY)
        if not isinstance(raw, str):
            return None
        try:
            state = json.loads(raw)
        except (TypeError, json.JSONDecodeError):
            return None
        if not isinstance(state, dict) or not isinstance(state.get("players"), list):
            return None
        return state

    async def save(self, grid) -> None:
        players = list(grid.players.values())
        active_index = next(
            (index for index, player in enumerate(players) if player.player_id == grid.active_player_id),
            0,
        )
        state = {
            "players": [
                {
                    "source": player.source,
                    "muted": bool(player.playback["muted"]),
                    "volume": float(player.playback["volume"]),
                    "speed": float(player.playback["speed"]),
                    "repeat": bool(player.playback["repeat"]),
                    "subtitles": bool(player.playback["subtitles"]),
                    "show_remaining": bool(player.playback["show_remaining"]),
                }
                for player in players
            ],
            "active_index": active_index,
            "columns_per_row": grid.columns_per_row,
            "pause_inactive": grid.pause_inactive,
        }
        await self.preferences.set(STATE_KEY, json.dumps(state, ensure_ascii=False))
