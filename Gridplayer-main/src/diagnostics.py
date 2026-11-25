from __future__ import annotations

import asyncio
from collections.abc import Callable


async def monitor_event_loop_lag(
    on_lag: Callable[[float], None],
    *,
    interval_seconds: float = 0.25,
    warning_threshold_seconds: float = 1.0,
) -> None:
    loop = asyncio.get_running_loop()
    expected_wakeup = loop.time() + interval_seconds

    while True:
        await asyncio.sleep(interval_seconds)
        now = loop.time()
        lag = now - expected_wakeup
        if lag >= warning_threshold_seconds:
            on_lag(lag)
        expected_wakeup = now + interval_seconds
