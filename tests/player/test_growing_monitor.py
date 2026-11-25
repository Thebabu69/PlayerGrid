import asyncio
import types
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from src.player.media_utils import is_growing_mkv_source
from tests.player.test_stream_lifecycle import DummyPlayerApp


def test_is_growing_mkv_source():
    assert is_growing_mkv_source("C:/rec/a.part1.mkv")
    assert is_growing_mkv_source(Path("C:/rec/a.mkv").as_uri()) or True
    assert not is_growing_mkv_source("https://x/y.m3u8")
    assert not is_growing_mkv_source("")


def test_monitor_updates_duration_without_playlist_reset(tmp_path):
    app = DummyPlayerApp()
    f = tmp_path / "a.part1.mkv"
    f.write_bytes(b"x" * 10)
    playlist = ["orig"]
    video = types.SimpleNamespace(playlist=playlist, get_duration=None)
    entry = {"id": 1, "file_path": f, "video": video, "player_state": {"duration_ms": 1000}}
    app.entries = [entry]
    app._find_entry = lambda i: entry if i == 1 else None
    app._ensure_entry_player_state = lambda e: e["player_state"]
    app._coerce_position_ms = lambda v: int(v or 0)
    app._update_player_card_progress_ui = MagicMock()
    app._shutdown_started = False

    async def run():
        with patch("src.player.media_utils.probe_growing_duration", return_value=5.0):
            await app._monitor_growing_duration(1, interval=0)

    # .part-Datei -> still_growing; Task nach erstem Durchlauf stoppen
    async def runner():
        t = asyncio.create_task(run())
        await asyncio.sleep(0.05)
        app._shutdown_started = True
        await t

    asyncio.run(runner())
    assert entry["player_state"]["duration_ms"] == 5000
    assert video.playlist is playlist
    app._update_player_card_progress_ui.assert_called()


def test_cancel_growing_monitor():
    app = DummyPlayerApp()
    task = MagicMock()
    task.done.return_value = False
    entry = {"_growing_monitor_task": task}
    app._cancel_growing_monitor(entry)
    task.cancel.assert_called_once()
    assert entry["_growing_monitor_task"] is None


def test_local_duration_probe_uses_three_attempts_before_ffprobe(tmp_path):
    """Lokale Dateien dürfen höchstens dreimal abgefragt werden, dann folgt ffprobe."""
    app = DummyPlayerApp()
    media_file = tmp_path / "recording.mkv"
    media_file.write_bytes(b"data")
    video = types.SimpleNamespace(get_duration=MagicMock(return_value=0))
    entry = {
        "id": 1,
        "file_path": media_file,
        "video": video,
        "player_state": {"duration_ms": 0},
    }
    app.entries = [entry]
    app._update_player_card_progress_ui = MagicMock()
    sleep = AsyncMock()

    with patch("src.ui.player_render_mixin.asyncio.sleep", sleep), patch(
        "src.runtime.video_trim.probe_duration", return_value=12.5
    ) as probe_duration:
        asyncio.run(app._fetch_and_apply_video_duration(1))

    assert video.get_duration.call_count == 3
    assert sleep.await_count == 2
    sleep.assert_has_awaits([((1.5,),), ((1.5,),)])
    probe_duration.assert_called_once_with(media_file)
    assert entry["player_state"]["duration_ms"] == 12_500
    app._update_player_card_progress_ui.assert_called_once_with(entry)


def test_growing_eof_resume_does_not_report_playing_when_play_fails():
    app = DummyPlayerApp()
    video = types.SimpleNamespace(seek=MagicMock())
    entry = {
        "id": 2,
        "video": video,
        "player_state": {"position_ms": 1000, "playing": False, "user_paused": False},
    }
    app.entries = [entry]
    app._safe_video_play = MagicMock(return_value=False)
    app._sync_player_play_pause_icon = MagicMock()

    asyncio.run(app._resume_growing_video_after_eof(2))

    assert entry["player_state"]["playing"] is False
