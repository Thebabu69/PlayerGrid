import subprocess

from src.player.player_state_mixin import PlayerStateMixin


class _Process:
    pid = 1234

    def __init__(self, error=None):
        self.error = error

    def wait(self, timeout):
        if self.error is not None:
            raise self.error


def test_process_wait_timeout_is_expected_and_not_logged(monkeypatch):
    events = []
    mixin = PlayerStateMixin()
    monkeypatch.setattr(
        mixin,
        "_log_player_event",
        lambda event, **fields: events.append((event, fields)),
    )

    mixin._wait_for_process_exit(_Process(subprocess.TimeoutExpired("wait", 1)))

    assert events == []


def test_process_wait_unexpected_error_is_logged_with_context(monkeypatch):
    events = []
    mixin = PlayerStateMixin()
    monkeypatch.setattr(
        mixin,
        "_log_player_event",
        lambda event, **fields: events.append((event, fields)),
    )

    mixin._wait_for_process_exit(_Process(RuntimeError("unexpected")))

    assert events == [
        (
            "process_wait_unexpected_error",
            {
                "process_id": 1234,
                "action": "wait",
                "error_type": "RuntimeError",
            },
        )
    ]
