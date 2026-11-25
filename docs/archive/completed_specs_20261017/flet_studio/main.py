import asyncio
import logging
import math
from collections.abc import Callable

import flet as ft
import flet_video as ftv
from growing_media import is_growing_mkv_source, monitor_growing_media_duration
from player_controls import PlayerControls

LOG_LEVEL = logging.INFO
logging.basicConfig(format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("app").setLevel(LOG_LEVEL)

# Replace with a direct-playback stream URL or an asset/file URI for your media.
MEDIA_SOURCE = "https://daserste-live.ard-mcdn.de/daserste/live/hls/de/master.m3u8"
FRAME_WIDTH = 1280
FRAME_HEIGHT = 768
VIDEO_ASPECT_RATIO = 16 / 9
GRID_GAP = 8
PLAYER_FOOTER_HEIGHT = 112


def format_time(seconds: float) -> str:
    total_seconds = max(0, int(seconds))
    hours, remainder = divmod(total_seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours:02}:{minutes:02}:{secs:02}"
    return f"{minutes:02}:{secs:02}"


def main(page: ft.Page):
    grid_size = 2
    next_player_id = 0
    active_player_id: int | None = None
    grid_picker_focused = False
    player_tiles: dict[int, ft.Container] = {}
    player_videos: dict[int, ftv.Video] = {}
    player_actions: dict[int, dict[str, Callable]] = {}
    player_control_widgets: dict[int, PlayerControls] = {}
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

        for index, (player_id, tile) in enumerate(player_tiles.items()):
            column = index % grid_size
            row = index // grid_size
            tile.left = left_offset + column * (cell_width + GRID_GAP)
            tile.top = top_offset + row * (cell_height + GRID_GAP)
            tile.width = cell_width
            tile.height = cell_height
            controls = player_control_widgets.get(player_id)
            if controls is not None:
                controls.set_scale(cell_width)

    def activate_player(player_id: int):
        nonlocal active_player_id
        if player_id in player_videos:
            active_player_id = player_id

    def close_player(player_id: int):
        nonlocal active_player_id
        tile = player_tiles.pop(player_id, None)
        player_videos.pop(player_id, None)
        player_actions.pop(player_id, None)
        player_control_widgets.pop(player_id, None)
        if tile is not None:
            frame.controls.remove(tile)
        if active_player_id == player_id:
            active_player_id = next(iter(player_videos), None)
        layout_players()
        page.update()

    def create_player():
        nonlocal next_player_id, active_player_id
        player_id = next_player_id
        next_player_id += 1
        playback = {
            "position": 0.0,
            "duration": 0.0,
            "playing": True,
            "muted": False,
            "volume": 100.0,
            "speed": 1.0,
            "repeat": False,
            "subtitles": False,
            "show_remaining": False,
        }
        duration_task: asyncio.Task | None = None
        controls: PlayerControls
        video: ftv.Video

        def update_time(position: float | None = None):
            duration = playback["duration"]
            current = playback["position"] if position is None else position
            if duration > 0:
                if playback["show_remaining"]:
                    remaining = max(0.0, duration - current)
                    controls.time_label.value = (
                        f"{format_time(current)} / -{format_time(remaining)}"
                    )
                else:
                    controls.time_label.value = (
                        f"{format_time(current)} / {format_time(duration)}"
                    )
                controls.progress.disabled = False
                controls.progress.value = min(
                    100.0, max(0.0, current / duration * 100.0)
                )
            else:
                controls.time_label.value = f"{format_time(current)} / LIVE"
                controls.progress.value = 0.0
                controls.progress.disabled = True

        def refresh_progress():
            update_time()
            controls.play_button.icon = (
                ft.Icons.PAUSE if playback["playing"] else ft.Icons.PLAY_ARROW
            )
            controls.mute_button.icon = (
                ft.Icons.VOLUME_OFF if playback["muted"] else ft.Icons.VOLUME_UP
            )
            controls.repeat_label.value = (
                "Wiederholen: Ein" if playback["repeat"] else "Wiederholen: Aus"
            )
            controls.subtitle_label.value = (
                "Untertitel: Ein" if playback["subtitles"] else "Untertitel: Aus"
            )
            controls.speed_label.value = f"{playback['speed']:.2g}×"
            page.update()

        async def seek_to(seconds: float):
            target = max(0.0, seconds)
            duration = playback["duration"]
            if duration > 0:
                target = min(target, duration)
            target_ms = int(target * 1000)
            try:
                await video.seek(ft.Duration(milliseconds=target_ms))
            except Exception:
                try:
                    await video.seek(target_ms)
                except Exception:
                    logging.getLogger("app.player").debug(
                        "Seek failed", exc_info=True
                    )
                    return
            playback["position"] = target
            refresh_progress()

        async def seek_by(delta_seconds: float):
            position = playback["position"]
            try:
                current = await video.get_current_position()
                position = current.in_microseconds / 1_000_000
            except Exception:
                pass
            await seek_to(position + delta_seconds)

        async def toggle_play_pause():
            playback["playing"] = not playback["playing"]
            try:
                if playback["playing"]:
                    await video.play()
                else:
                    await video.pause()
            except Exception:
                logging.getLogger("app.player").debug(
                    "Play/pause command failed", exc_info=True
                )
            refresh_progress()

        def on_seek_preview(e):
            duration = playback["duration"]
            if duration <= 0:
                return
            preview_position = duration * float(e.control.value or 0) / 100.0
            update_time(preview_position)
            page.update()

        async def on_seek(e):
            duration = playback["duration"]
            if duration > 0:
                await seek_to(duration * float(e.control.value or 0) / 100.0)

        def toggle_time_display():
            playback["show_remaining"] = not playback["show_remaining"]
            refresh_progress()

        def toggle_mute():
            playback["muted"] = not playback["muted"]
            if not playback["muted"] and playback["volume"] <= 0:
                playback["volume"] = 50.0
                controls.volume.value = 50.0
            video.muted = playback["muted"]
            video.volume = 0.0 if playback["muted"] else playback["volume"]
            refresh_progress()

        def on_volume_change(e):
            volume = min(100.0, max(0.0, float(e.control.value or 0)))
            playback["volume"] = volume
            playback["muted"] = volume <= 0
            video.volume = volume
            video.muted = playback["muted"]
            refresh_progress()

        def change_speed(delta: float):
            speed = min(3.0, max(0.25, playback["speed"] + delta))
            playback["speed"] = round(speed, 2)
            video.playback_rate = playback["speed"]
            refresh_progress()

        def toggle_repeat():
            playback["repeat"] = not playback["repeat"]
            video.playlist_mode = (
                ftv.PlaylistMode.SINGLE
                if playback["repeat"]
                else ftv.PlaylistMode.NONE
            )
            refresh_progress()

        def toggle_subtitles():
            playback["subtitles"] = not playback["subtitles"]
            video.subtitle_track = (
                ftv.VideoSubtitleTrack.auto()
                if playback["subtitles"]
                else ftv.VideoSubtitleTrack.none()
            )
            refresh_progress()

        async def jump_to_live():
            duration = playback["duration"]
            if duration <= 0:
                try:
                    current_duration = await video.get_duration()
                    duration = current_duration.in_microseconds / 1_000_000
                except Exception:
                    return
            if duration > 0:
                await seek_to(max(0.0, duration - 1.0))

        def toggle_fullscreen():
            video.fullscreen = not video.fullscreen
            controls.fullscreen_button.icon = (
                ft.Icons.FULLSCREEN_EXIT
                if video.fullscreen
                else ft.Icons.FULLSCREEN
            )
            page.update()

        actions = {
            "play_pause": toggle_play_pause,
            "seek_back": lambda: seek_by(-10),
            "seek_forward": lambda: seek_by(10),
            "seek_preview": on_seek_preview,
            "seek": on_seek,
            "toggle_time": toggle_time_display,
            "mute": toggle_mute,
            "volume": on_volume_change,
            "speed_down": lambda: change_speed(-0.25),
            "speed_up": lambda: change_speed(0.25),
            "repeat": toggle_repeat,
            "subtitles": toggle_subtitles,
            "live": jump_to_live,
            "fullscreen": toggle_fullscreen,
        }
        controls = PlayerControls(actions)
        player_actions[player_id] = actions
        player_control_widgets[player_id] = controls

        def on_position_change(e):
            data = e.data
            playback["position"] = data.in_microseconds / 1_000_000
            refresh_progress()

        def on_duration_change(e):
            data = e.data
            seconds = data.in_microseconds / 1_000_000
            if seconds > 0:
                playback["duration"] = max(playback["duration"], seconds)
                refresh_progress()

        def apply_polled_duration(seconds: float):
            if seconds > playback["duration"]:
                playback["duration"] = seconds
                refresh_progress()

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
            subtitle_track=ftv.VideoSubtitleTrack.none(),
            on_load=on_video_load,
            on_position_change=on_position_change,
            on_duration_change=on_duration_change,
        )

        def on_tile_hover(e, pid=player_id):
            if e.data:
                activate_player(pid)

        tile = ft.Container(
            key=f"player-{player_id}",
            on_hover=on_tile_hover,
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
                    controls.content,
                ],
            ),
        )
        player_tiles[player_id] = tile
        player_videos[player_id] = video
        if active_player_id is None:
            active_player_id = player_id
        frame.controls.append(tile)

    def on_keyboard_event(e: ft.KeyboardEvent):
        if (
            grid_picker_focused
            or active_player_id not in player_videos
            or e.ctrl
            or e.alt
            or e.meta
        ):
            return
        raw_key = e.key or ""
        player_id = active_player_id
        if raw_key in {" ", "Space", "Spacebar"}:
            asyncio.create_task(toggle_for_player(player_id))
            return
        key = raw_key.replace(" ", "").upper()
        if key in {"ARROWLEFT", "LEFT"}:
            asyncio.create_task(seek_for_player(player_id, -10))
        elif key in {"ARROWRIGHT", "RIGHT"}:
            asyncio.create_task(seek_for_player(player_id, 10))
        elif key == "M":
            mute_for_player(player_id)

    async def toggle_for_player(player_id: int):
        action = player_actions.get(player_id, {}).get("play_pause")
        if action is not None:
            await action()

    async def seek_for_player(player_id: int, delta: float):
        key = "seek_back" if delta < 0 else "seek_forward"
        action = player_actions.get(player_id, {}).get(key)
        if action is not None:
            await action()

    def mute_for_player(player_id: int):
        action = player_actions.get(player_id, {}).get("mute")
        if action is not None:
            action()

    def grid_picker_focus(_e):
        nonlocal grid_picker_focused
        grid_picker_focused = True

    def grid_picker_blur(_e):
        nonlocal grid_picker_focused
        grid_picker_focused = False

    page.on_keyboard_event = on_keyboard_event
    if not page.web:
        window = getattr(page, "window", None)
        if window is not None:
            window.width = FRAME_WIDTH + 40
            window.height = FRAME_HEIGHT + 140

    def change_grid(e):
        nonlocal grid_size, active_player_id
        grid_size = int(e.control.value[0])
        capacity = grid_size * grid_size

        while len(player_tiles) > capacity:
            last_player_id = next(reversed(player_tiles))
            tile = player_tiles.pop(last_player_id)
            player_videos.pop(last_player_id, None)
            player_actions.pop(last_player_id, None)
            player_control_widgets.pop(last_player_id, None)
            frame.controls.remove(tile)

        while len(player_tiles) < capacity:
            create_player()

        if active_player_id not in player_videos:
            active_player_id = next(iter(player_videos), None)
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
        on_focus=grid_picker_focus,
        on_blur=grid_picker_blur,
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
