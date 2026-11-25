import asyncio
import logging
import math

import flet as ft
import flet_video as ftv
from growing_media import is_growing_mkv_source
from growing_media import monitor_growing_media_duration

logging.basicConfig(format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("app").setLevel(logging.INFO)


# Replace with a direct-playback stream URL or an asset/file URI for your media.
MEDIA_SOURCE = "https://daserste-live.ard-mcdn.de/daserste/live/hls/de/master.m3u8"
FRAME_WIDTH = 800
FRAME_HEIGHT = 480
VIDEO_ASPECT_RATIO = 16 / 9
GRID_GAP = 4
PLAYER_FOOTER_HEIGHT = 28


def format_time(seconds: float) -> str:
    total_seconds = max(0, int(seconds))
    return f"{total_seconds // 60:02}:{total_seconds % 60:02}"


def main(page: ft.Page):
    grid_size = 2
    next_player_id = 0
    player_tiles: dict[int, ft.Container] = {}
    frame = ft.Stack(width=FRAME_WIDTH, height=FRAME_HEIGHT, controls=[])

    def layout_players():
        gap_total = GRID_GAP * (grid_size - 1)
        width_limited = (FRAME_WIDTH - gap_total) / grid_size
        height_per_cell = (FRAME_HEIGHT - gap_total) / grid_size
        height_limited = VIDEO_ASPECT_RATIO * (
            height_per_cell - PLAYER_FOOTER_HEIGHT
        )
        cell_width = min(width_limited, height_limited)
        video_height = cell_width / VIDEO_ASPECT_RATIO
        cell_height = video_height + PLAYER_FOOTER_HEIGHT
        columns_width = grid_size * cell_width + gap_total
        rows = math.ceil(len(player_tiles) / grid_size) if player_tiles else 0
        rows_height = rows * cell_height + max(0, rows - 1) * GRID_GAP
        left_offset = (FRAME_WIDTH - columns_width) / 2
        top_offset = (FRAME_HEIGHT - rows_height) / 2

        for index, tile in enumerate(player_tiles.values()):
            column = index % grid_size
            row = index // grid_size
            tile.left = left_offset + column * (cell_width + GRID_GAP)
            tile.top = top_offset + row * (cell_height + GRID_GAP)
            tile.width = cell_width
            tile.height = cell_height

    def close_player(player_id: int):
        tile = player_tiles.pop(player_id, None)
        if tile is not None:
            frame.controls.remove(tile)
            layout_players()
            page.update()

    def create_player():
        nonlocal next_player_id
        player_id = next_player_id
        next_player_id += 1
        playback = {"position": 0.0, "duration": 0.0}
        duration_task: asyncio.Task | None = None
        progress = ft.ProgressBar(value=0.0)
        time_label = ft.Text("00:00 / LIVE")

        def update_progress():
            duration = playback["duration"]
            position = playback["position"]
            progress.value = min(position / duration, 1.0) if duration > 0 else 0.0
            end_label = format_time(duration) if duration > 0 else "LIVE"
            time_label.value = f"{format_time(position)} / {end_label}"
            page.update()

        def on_position_change(e):
            playback["position"] = e.data.in_microseconds / 1_000_000
            update_progress()

        def on_duration_change(e):
            # Keep event-driven updates and the growing-file poll in sync.
            playback["duration"] = e.data.in_microseconds / 1_000_000
            update_progress()

        def apply_polled_duration(seconds: float):
            if seconds > playback["duration"]:
                playback["duration"] = seconds
                update_progress()

        def on_video_load(_e):
            nonlocal duration_task
            if not is_growing_mkv_source(MEDIA_SOURCE):
                return
            if duration_task is not None and not duration_task.done():
                return
            duration_task = asyncio.create_task(
                monitor_growing_media_duration(
                    video,
                    source=MEDIA_SOURCE,
                    is_active=lambda: player_id in player_tiles,
                    on_duration=apply_polled_duration,
                    enable_ffprobe=not page.web,
                )
            )

        video = ftv.Video(
            key=f"video-{player_id}",
            expand=True,
            autoplay=True,
            fit=ft.BoxFit.COVER,
            playlist=[ftv.VideoMedia(MEDIA_SOURCE)],
            on_load=on_video_load,
            on_position_change=on_position_change,
            on_duration_change=on_duration_change,
        )

        tile = ft.Container(
            key=f"player-{player_id}",
            content=ft.Column(
                expand=True,
                spacing=0,
                controls=[
                    ft.Stack(
                        expand=True,
                        controls=[
                            video,
                            ft.Container(
                                top=4,
                                right=4,
                                content=ft.IconButton(
                                    icon=ft.Icons.CLOSE,
                                    tooltip="Close player",
                                    on_click=lambda e, pid=player_id: close_player(pid),
                                ),
                            ),
                        ],
                    ),
                    progress,
                    ft.Row(
                        alignment=ft.MainAxisAlignment.END,
                        controls=[time_label],
                    ),
                ],
            ),
        )
        player_tiles[player_id] = tile
        frame.controls.append(tile)

    def change_grid(e):
        nonlocal grid_size
        grid_size = int(e.control.value[0])
        capacity = grid_size * grid_size

        while len(player_tiles) > capacity:
            last_player_id = next(reversed(player_tiles))
            tile = player_tiles.pop(last_player_id)
            frame.controls.remove(tile)

        while len(player_tiles) < capacity:
            create_player()

        layout_players()
        page.update()

    for _ in range(grid_size * grid_size):
        create_player()
    layout_players()

    grid_picker = ft.Dropdown(
        label="Grid size",
        value="2 × 2",
        options=[
            ft.DropdownOption(text=f"{size} × {size}")
            for size in range(1, 5)
        ],
        on_select=change_grid,
    )

    page.add(
        ft.SafeArea(
            content=ft.Column(
                controls=[
                    grid_picker,
                    frame,
                ]
            )
        )
    )


if __name__ == "__main__":
    ft.run(main)
