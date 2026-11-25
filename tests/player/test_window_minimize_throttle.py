from __future__ import annotations

import asyncio
import threading
import unittest
from unittest.mock import MagicMock, patch

import flet as ft

from src.player.player_state_mixin import PlayerStateMixin
from src.player.stream_reconnect_manager import StreamReconnectManager
from src.ui.player_render_mixin import PlayerRenderMixin
from src.ui.player_window_mixin import PlayerWindowMixin


class DummyHost(PlayerWindowMixin, PlayerRenderMixin):
    def __init__(self):
        self.entries = []
        self.active_downloads = {}
        self.page = MagicMock()
        self.page.run_task.side_effect = lambda fn, *args: fn(*args)
        self.paused_calls = []
        self.played_calls = []

    def _safe_video_pause(self, video):
        self.paused_calls.append(video)

    def _safe_video_play(self, video):
        self.played_calls.append(video)

    def _find_entry(self, entry_id):
        return next(
            (entry for entry in self.entries if entry.get("id") == entry_id), None
        )


class TestWindowMinimizeThrottle(unittest.TestCase):
    def test_is_minimize_and_restore_events(self):
        host = DummyHost()
        
        event_min1 = MagicMock(type="minimize", data="")
        event_min2 = MagicMock(type="", data="minimize")
        event_res1 = MagicMock(type="restore", data="")
        event_res2 = MagicMock(type="", data="restore")
        event_other = MagicMock(type="resize", data="100x100")

        self.assertTrue(host._is_minimize_event(event_min1))
        self.assertTrue(host._is_minimize_event(event_min2))
        self.assertFalse(host._is_minimize_event(event_res1))
        self.assertFalse(host._is_minimize_event(event_other))

        self.assertTrue(host._is_restore_event(event_res1))
        self.assertTrue(host._is_restore_event(event_res2))
        self.assertFalse(host._is_restore_event(event_min1))
        self.assertFalse(host._is_restore_event(event_other))

    def test_minimize_pauses_only_active_players_and_preserves_downloads(self):
        host = DummyHost()
        
        # Player 1 is playing
        vid1 = MagicMock()
        entry1 = {"video": vid1, "player_state": {"playing": True}}
        
        # Player 2 is already paused by user
        vid2 = MagicMock()
        entry2 = {"video": vid2, "player_state": {"playing": False}}
        
        host.entries = [entry1, entry2]
        
        # Background download active
        host.active_downloads["dl_task_1"] = {"status": "recording", "proc": MagicMock()}

        # Window minimize event
        host._handle_window_minimized()

        # Check Player 1 was marked and paused
        self.assertTrue(entry1.get("minimized_paused"))
        self.assertFalse(entry1["player_state"]["playing"])
        self.assertEqual(len(host.paused_calls), 1)
        self.assertEqual(host.paused_calls[0], vid1)

        # Check Player 2 was not touched
        self.assertFalse(entry2.get("minimized_paused", False))
        self.assertFalse(entry2["player_state"]["playing"])

        # Check background downloads were untouched
        self.assertIn("dl_task_1", host.active_downloads)
        self.assertEqual(host.active_downloads["dl_task_1"]["status"], "recording")

    def test_minimize_cancels_reconnect_and_suppresses_status_refresh(self):
        async def run():
            host = DummyHost()
            video = MagicMock()
            video.playlist = []
            entry = {
                "id": 7,
                "src": "https://example.com/room",
                "original_src": "https://example.com/room",
                "video": video,
                "player_state": {"playing": True, "user_paused": False},
                "stream_status": {
                    "state": "checking",
                    "reconnect_attempts": 1,
                    "next_reconnect_at": None,
                    "check_running": True,
                },
            }
            host.entries = [entry]
            resolver_started = threading.Event()
            release_resolver = threading.Event()

            def delayed_resolver(_room_url):
                resolver_started.set()
                if not release_resolver.wait(2):
                    raise TimeoutError("test resolver release timed out")
                return "https://cdn.example/live.m3u8"

            manager = StreamReconnectManager(host)
            with patch(
                "src.player.room_playback.resolve_room_playback_source",
                side_effect=delayed_resolver,
            ):
                reconnect_task = asyncio.create_task(
                    manager.async_reconnect_stream_task(7, entry["src"], 1)
                )
                try:
                    self.assertTrue(await asyncio.to_thread(resolver_started.wait, 1))
                    host._handle_window_minimized()
                    with self.assertRaises(asyncio.CancelledError):
                        await reconnect_task
                finally:
                    release_resolver.set()

            self.assertTrue(host._window_minimized)
            self.assertFalse(entry["stream_status"]["check_running"])
            self.assertIsNotNone(entry["stream_status"]["next_reconnect_at"])
            self.assertFalse(entry["player_state"]["playing"])
            self.assertEqual(host.paused_calls, [video])
            self.assertEqual(video.playlist, [])
            self.assertFalse(host.__dict__.get("_stream_reconnect_tasks"))

            state_before_refresh = dict(entry["stream_status"])
            host._dispatch_stream_reconnect_task = MagicMock()
            await PlayerStateMixin._refresh_entry_stream_statuses(host)
            host._dispatch_stream_reconnect_task.assert_not_called()
            self.assertEqual(entry["stream_status"], state_before_refresh)

        asyncio.run(run())

    def test_restore_resumes_only_minimized_paused_players(self):
        host = DummyHost()
        
        vid1 = MagicMock()
        entry1 = {"video": vid1, "player_state": {"playing": False}, "minimized_paused": True}
        
        vid2 = MagicMock()
        entry2 = {"video": vid2, "player_state": {"playing": False}}
        
        host.entries = [entry1, entry2]

        # Window restore event
        host._handle_window_restored()

        # Player 1 restored
        self.assertNotIn("minimized_paused", entry1)
        self.assertTrue(entry1["player_state"]["playing"])
        self.assertEqual(len(host.played_calls), 1)
        self.assertEqual(host.played_calls[0], vid1)

        # Player 2 still paused
        self.assertFalse(entry2["player_state"]["playing"])

    def test_restore_does_not_report_playing_when_play_fails(self):
        host = DummyHost()
        entry = {
            "video": MagicMock(),
            "player_state": {"playing": False},
            "minimized_paused": True,
        }
        host.entries = [entry]

        async def failed_play(_video):
            return False

        host._safe_video_play = failed_play
        asyncio.run(host._resume_minimized_player(entry))

        self.assertFalse(entry["player_state"]["playing"])

    def test_focus_after_minimize_resumes_only_previously_playing_video(self):
        async def run():
            host = DummyHost()
            active_video = MagicMock()
            paused_video = MagicMock()
            active = {
                "video": active_video,
                "player_state": {"playing": True},
                "stream_status": {"state": "playing"},
            }
            paused = {
                "video": paused_video,
                "player_state": {"playing": False},
                "stream_status": {"state": "playing"},
            }
            host.entries = [active, paused]
            host._ensure_entry_player_state = lambda entry: entry["player_state"]
            host._ensure_entry_stream_status = lambda entry: entry["stream_status"]
            window = ft.Window()
            await host._on_window_event(ft.WindowEvent(
                name="event", control=window, type=ft.WindowEventType.MINIMIZE
            ))
            self.assertEqual(
                PlayerStateMixin._stream_status_display(host, active)["overlay"],
                "Pausiert",
            )

            with patch("src.ui.player_window_mixin.append_runtime_log") as window_log:
                await host._on_window_event(ft.WindowEvent(
                    name="event", control=window, type=ft.WindowEventType.FOCUS
                ))
            window_log.assert_called_once_with(
                "window_event", "restored", action="resume_minimized_players",
                trigger="focus", grid_id=id(host), page_id=id(host.page),
            )

            self.assertFalse(host._window_minimized)
            self.assertTrue(active["player_state"]["playing"])
            self.assertFalse(
                PlayerStateMixin._stream_status_display(host, active)["visible"]
            )
            self.assertFalse(paused["player_state"]["playing"])
            self.assertEqual(host.played_calls, [active_video])

            await host._on_window_event(ft.WindowEvent(
                name="event", control=window, type=ft.WindowEventType.RESTORE
            ))
            self.assertEqual(host.played_calls, [active_video])

        asyncio.run(run())

    def test_pause_bridge_error_is_recorded_for_the_player(self):
        host = DummyHost()
        video = MagicMock()
        video.pause.side_effect = RuntimeError("pause failed")
        entry = {"id": 7, "video": video}
        host.entries = [entry]
        host._log_player_event = MagicMock()

        result = asyncio.run(PlayerStateMixin._safe_video_pause(host, video))

        self.assertIs(result, False)
        host._log_player_event.assert_called_once_with(
            "video_pause_failed",
            entry=entry,
            error_type="RuntimeError",
            error="pause failed",
        )


if __name__ == "__main__":
    unittest.main()
