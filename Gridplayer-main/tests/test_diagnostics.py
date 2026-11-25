import asyncio
import time
import unittest
from unittest.mock import patch

from diagnostics import monitor_event_loop_lag
from player.session import PlayerSession


class _StatusTile:
    def __init__(self):
        self.messages = []

    def set_status(self, message, *, error=False):
        self.messages.append((message, error))


class EventLoopDiagnosticsTests(unittest.IsolatedAsyncioTestCase):
    async def test_reports_a_blocked_event_loop(self):
        observed_lags = []
        task = asyncio.create_task(
            monitor_event_loop_lag(
                observed_lags.append,
                interval_seconds=0.01,
                warning_threshold_seconds=0.02,
            )
        )

        await asyncio.sleep(0.035)
        time.sleep(0.06)
        await asyncio.sleep(0.015)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task

        self.assertTrue(any(lag >= 0.02 for lag in observed_lags))

    async def test_reports_player_stall_once(self):
        session = object.__new__(PlayerSession)
        session.is_active = lambda: True
        session._video_ready = True
        session.playback = {"playing": True, "position": 12.5, "duration": 80.0}
        session._last_progress_at = time.monotonic() - 1
        session._playback_stall_reported = False
        session.player_id = 4
        session.tile_component = _StatusTile()
        session._is_at_end = lambda: False

        with (
            patch("player.session.PLAYBACK_PROGRESS_CHECK_INTERVAL_SECONDS", 0.01),
            patch("player.session.PLAYBACK_STALL_THRESHOLD_SECONDS", 0.02),
        ):
            task = asyncio.create_task(session._monitor_playback_progress())
            await asyncio.sleep(0.05)
            task.cancel()
            await task

        self.assertEqual(len(session.tile_component.messages), 1)
        self.assertTrue(session.tile_component.messages[0][1])
