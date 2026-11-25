"""Unit-Tests für src/runtime/core.py: Job Object & überwachte Subprozesse (Paket 3.1)."""

from __future__ import annotations

import json
import subprocess
import sys
from unittest.mock import MagicMock, patch

import pytest

from src.runtime.core import (
    append_runtime_log,
    assign_process_to_kill_job,
    run_supervised_process,
    runtime_log_path,
    spawn_supervised_process,
)


def test_playergrid_log_environment_writes_only_under_tmp_path(tmp_path, monkeypatch):
    """PLAYERGRID_LOG_DIR directs both log-path resolution and writes into tmp_path."""
    log_dir = tmp_path / "phase-e-runtime-logs"
    monkeypatch.setenv("PLAYERGRID_LOG_DIR", str(log_dir))

    with patch("src.runtime.core.app_path", side_effect=AssertionError("fallback app_path must not run")):
        resolved = runtime_log_path("player flow")
        written = append_runtime_log("player flow", "phase_e_log_test", value=42)

    expected = log_dir / "player_flow.log"
    assert resolved == expected
    assert written == expected
    assert resolved.parent == log_dir
    assert resolved.is_file()

    payload = json.loads(resolved.read_text(encoding="utf-8"))
    assert payload["event"] == "phase_e_log_test"
    assert payload["value"] == 42


def test_spawn_supervised_process_launches_and_assigns():
    """spawn_supervised_process startet Popen und ruft assign_process_to_kill_job auf."""
    with patch("src.runtime.core.assign_process_to_kill_job") as mock_assign:
        proc = spawn_supervised_process(
            [sys.executable, "-c", "import sys; sys.exit(0)"],
            stdout=subprocess.PIPE,
        )
        try:
            assert isinstance(proc, subprocess.Popen)
            mock_assign.assert_called_once_with(proc)
        finally:
            proc.wait(timeout=5)


def test_spawn_supervised_process_handles_assign_failure(monkeypatch):
    """Fehlschlag beim Zuweisen zum Job Object darf den Prozessstart nicht verhindern."""
    with patch("src.runtime.core.assign_process_to_kill_job", side_effect=RuntimeError("Job assign error")):
        with patch("src.runtime.core.append_runtime_log") as mock_log:
            proc = spawn_supervised_process(
                [sys.executable, "-c", "import sys; sys.exit(0)"],
                stdout=subprocess.PIPE,
            )
            try:
                assert isinstance(proc, subprocess.Popen)
                assert mock_log.called
                calls = [
                    call for call in mock_log.call_args_list
                    if call[0][:2] == ("system_resilience", "spawn_supervised_process_assign_failed")
                ]
                assert len(calls) >= 1
            finally:
                proc.wait(timeout=5)


def test_run_supervised_process_success():
    """run_supervised_process führt Befehl synchron aus und liefert CompletedProcess."""
    result = run_supervised_process(
        [sys.executable, "-c", "print('hello from supervised')"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.returncode == 0
    assert "hello from supervised" in result.stdout.strip()


def test_run_supervised_process_check_raises_on_failure():
    """run_supervised_process mit check=True wirft CalledProcessError bei Fehler-Returncode."""
    with pytest.raises(subprocess.CalledProcessError) as exc_info:
        run_supervised_process(
            [sys.executable, "-c", "import sys; sys.exit(42)"],
            check=True,
        )
    assert exc_info.value.returncode == 42


def test_run_supervised_process_timeout_kills_process():
    """run_supervised_process bricht bei Timeout ab und wirft TimeoutExpired."""
    with pytest.raises(subprocess.TimeoutExpired):
        run_supervised_process(
            [sys.executable, "-c", "import time; time.sleep(10)"],
            timeout=0.2,
        )


def test_run_supervised_process_capture_output_validation():
    """capture_output darf nicht mit stdout/stderr Argumenten kombiniert werden."""
    with pytest.raises(ValueError, match="stdout and stderr arguments"):
        run_supervised_process(
            [sys.executable, "-c", "pass"],
            capture_output=True,
            stdout=subprocess.PIPE,
        )


def test_spawn_supervised_process_logs_when_assign_returns_false():
    """Wenn assign_process_to_kill_job False liefert, muss ein Fehler geloggt werden."""
    mock_proc = MagicMock(spec=subprocess.Popen)
    mock_proc.pid = 9999
    mock_proc.poll.return_value = None
    with patch("subprocess.Popen", return_value=mock_proc):
        with patch("src.runtime.core.assign_process_to_kill_job", return_value=False):
            with patch("sys.platform", "win32"):
                with patch("src.runtime.core.append_runtime_log") as mock_log:
                    proc = spawn_supervised_process(["dummy"])
                    assert proc is mock_proc
                    mock_log.assert_called_once()
                    args, kwargs = mock_log.call_args
                    assert args[0] == "system_resilience"
                    assert args[1] == "spawn_supervised_process_assign_failed"
                    assert kwargs.get("error") == "assign_process_to_kill_job returned False"


def test_run_supervised_process_with_input():
    """run_supervised_process übergibt input-Daten korrekt an stdin."""
    result = run_supervised_process(
        [sys.executable, "-c", "import sys; print(sys.stdin.read().strip())"],
        input="supervised input test",
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "supervised input test"


def test_run_supervised_process_input_and_stdin_conflict():
    """Gleichzeitige Angabe von input und stdin wirft ValueError."""
    with pytest.raises(ValueError, match="stdin and input arguments"):
        run_supervised_process(
            [sys.executable, "-c", "pass"],
            input="test",
            stdin=subprocess.PIPE,
        )


def test_append_runtime_log_rotates_old_entries(tmp_path, monkeypatch):
    log_path = tmp_path / "player_flow.log"
    previous_content = "old log entries that exceed the configured size"
    log_path.write_text(previous_content, encoding="utf-8")
    monkeypatch.setattr("src.runtime.core.runtime_log_path", lambda _name: log_path)
    monkeypatch.setattr("src.runtime.core.RUNTIME_LOG_MAX_BYTES", 16)

    assert append_runtime_log("player_flow", "new_event", value=1) == log_path

    rotated_path = log_path.with_name("player_flow.log.1")
    assert rotated_path.read_text(encoding="utf-8") == previous_content
    assert json.loads(log_path.read_text(encoding="utf-8"))["event"] == "new_event"
