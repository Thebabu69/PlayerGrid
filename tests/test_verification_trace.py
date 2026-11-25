from __future__ import annotations

import json

import pytest

from verification_trace import VerificationTrace


def test_trace_proves_order_and_target_values(tmp_path):
    trace = VerificationTrace("audio-volume-rebuild")
    trace.checkpoint("ui.action", control="volume-slider")
    trace.checkpoint("input.normalized", volume=75.0, muted=False)
    trace.checkpoint("target.player_created", volume=75.0, muted=False)
    trace.checkpoint("state.persisted", volume=75.0, muted=False)

    trace.assert_events(
        "ui.action",
        "input.normalized",
        "target.player_created",
        "state.persisted",
    )
    trace.assert_data(3, volume=75.0, muted=False)

    output = tmp_path / "trace.jsonl"
    trace.write_jsonl(output)
    rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert rows[2]["event"] == "target.player_created"
    assert rows[2]["data"] == {"muted": False, "volume": 75.0}


def test_trace_fails_when_a_checkpoint_or_target_value_is_wrong():
    trace = VerificationTrace("wrong-target")
    trace.checkpoint("ui.action")
    trace.checkpoint("target.player_created", volume=0.0, muted=False)

    with pytest.raises(AssertionError):
        trace.assert_events("ui.action", "input.normalized", "target.player_created")
    with pytest.raises(AssertionError):
        trace.assert_data(2, volume=75.0, muted=False)
