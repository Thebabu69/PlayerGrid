"""Small, project-independent evidence trace for black-box verification tests."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class TraceEvent:
    test_id: str
    seq: int
    event: str
    data: dict[str, Any]


class VerificationTrace:
    """Records ordered checkpoints and turns them into assertable evidence."""

    def __init__(self, test_id: str) -> None:
        self.test_id = test_id
        self._events: list[TraceEvent] = []

    @property
    def events(self) -> tuple[TraceEvent, ...]:
        return tuple(self._events)

    def checkpoint(self, event: str, **data: Any) -> TraceEvent:
        checkpoint = TraceEvent(
            test_id=self.test_id,
            seq=len(self._events) + 1,
            event=event,
            data=data,
        )
        self._events.append(checkpoint)
        return checkpoint

    def assert_events(self, *expected_events: str) -> None:
        actual = tuple(item.event for item in self._events)
        assert actual == expected_events, (
            f"{self.test_id}: expected event sequence {expected_events!r}, "
            f"got {actual!r}"
        )

    def assert_data(self, seq: int, **expected: Any) -> None:
        event = self._events[seq - 1]
        assert event.data == expected, (
            f"{self.test_id}: checkpoint {seq} data mismatch: "
            f"expected {expected!r}, got {event.data!r}"
        )

    def write_jsonl(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            "".join(
                json.dumps(
                    {
                        "test_id": item.test_id,
                        "seq": item.seq,
                        "event": item.event,
                        "data": item.data,
                    },
                    ensure_ascii=False,
                    sort_keys=True,
                )
                + "\n"
                for item in self._events
            ),
            encoding="utf-8",
        )
