import io
import json
import subprocess
from pathlib import Path

import pytest

from src.runtime import dl_cb


def _completed(
    returncode: int, stdout: str = "", stderr: str = ""
) -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(
        args=[], returncode=returncode, stdout=stdout, stderr=stderr
    )


@pytest.fixture
def errors_log(tmp_path, monkeypatch):
    monkeypatch.setattr(dl_cb, "app_path", lambda *parts: tmp_path.joinpath(*parts))
    return tmp_path / "data" / dl_cb.DOWNLOAD_ERRORS_LOG_NAME


def _read_entries(errors_log: Path) -> list[dict]:
    text = errors_log.read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def test_resolve_room_url_falls_back_and_logs(monkeypatch, errors_log):
    calls = []

    def fake_run(cmd, fh, cwd=None):
        calls.append(cmd)
        if len(calls) < 2:
            return _completed(1)
        return _completed(0, "https://example.com/chunklist_0_video_x.m3u8\n")

    monkeypatch.setattr(dl_cb, "run_cmd_capture_no_fail", fake_run)
    monkeypatch.setattr(dl_cb, "resolve_command", lambda name: name)

    fh = io.StringIO()
    video, audio = dl_cb.resolve_room_url("https://chaturbate.com/testroom/", fh)

    assert video == "https://example.com/chunklist_0_video_x.m3u8"
    assert audio is None
    assert len(calls) == 2

    entries = _read_entries(errors_log)
    assert len(entries) == 1
    entry = entries[0]
    assert entry["error_type"] == "format_fallback"
    assert entry["attempted_format"] == "2560x1440"
    assert entry["chosen_format"] == "1920x1080"
    assert entry["runner"] == "dl_cb"
    assert "zurueckgefallen" in fh.getvalue()


def test_resolve_room_url_no_fallback_no_log(monkeypatch, errors_log):
    monkeypatch.setattr(
        dl_cb,
        "run_cmd_capture_no_fail",
        lambda cmd, fh, cwd=None: _completed(
            0, "https://example.com/chunklist_0_video_x.m3u8\n"
        ),
    )
    monkeypatch.setattr(dl_cb, "resolve_command", lambda name: name)

    video, _ = dl_cb.resolve_room_url("https://chaturbate.com/testroom/", io.StringIO())

    assert video == "https://example.com/chunklist_0_video_x.m3u8"
    assert not errors_log.exists()


def test_resolve_room_url_all_formats_fail(monkeypatch, errors_log):
    monkeypatch.setattr(
        dl_cb, "run_cmd_capture_no_fail", lambda cmd, fh, cwd=None: _completed(1)
    )
    monkeypatch.setattr(dl_cb, "resolve_command", lambda name: name)

    with pytest.raises(RuntimeError, match="1080p und 2K"):
        dl_cb.resolve_room_url("https://chaturbate.com/testroom/", io.StringIO())
    assert not errors_log.exists()


def test_resolve_room_url_retries_transient_errors_with_exponential_backoff(monkeypatch):
    calls = []
    sleeps = []

    def fake_run(cmd, fh, cwd=None):
        calls.append(cmd)
        if len(calls) <= 3:
            return _completed(1, stderr="503 Service Unavailable")
        return _completed(0, "https://example.com/chunklist_0_video_x.m3u8\n")

    monkeypatch.setattr(dl_cb, "run_cmd_capture_no_fail", fake_run)
    monkeypatch.setattr(dl_cb, "resolve_command", lambda name: name)
    monkeypatch.setattr(dl_cb.time, "sleep", sleeps.append)

    video, audio = dl_cb.resolve_room_url(
        "https://chaturbate.com/testroom/", io.StringIO()
    )

    assert video == "https://example.com/chunklist_0_video_x.m3u8"
    assert audio is None
    assert len(calls) == 4
    assert [cmd[cmd.index("-f") + 1] for cmd in calls] == [
        "bestvideo[width=2560][height=1440]+bestaudio/best[width=2560][height=1440]"
    ] * 4
    assert sleeps == [5.0, 10.0, 20.0]


@pytest.mark.parametrize(
    "message",
    ["room is offline", "room is currently in a private show"],
)
def test_resolve_room_url_permanent_errors_stop_without_retry_or_fallback(
    monkeypatch, message
):
    calls = []
    sleeps = []

    def fake_run(cmd, fh, cwd=None):
        calls.append(cmd)
        return _completed(1, stderr=message)

    monkeypatch.setattr(dl_cb, "run_cmd_capture_no_fail", fake_run)
    monkeypatch.setattr(dl_cb, "resolve_command", lambda name: name)
    monkeypatch.setattr(dl_cb.time, "sleep", sleeps.append)

    with pytest.raises(RuntimeError, match="Stream nicht verfügbar"):
        dl_cb.resolve_room_url("https://chaturbate.com/testroom/", io.StringIO())

    assert len(calls) == 1
    assert calls[0][calls[0].index("-f") + 1] == (
        "bestvideo[width=2560][height=1440]+bestaudio/best[width=2560][height=1440]"
    )
    assert sleeps == []


def test_download_stream_retries_without_impersonation_before_format_fallback(monkeypatch, tmp_path, errors_log):
    attempts = []

    def fake_stream(cmd, fh, fail_msg, cwd=None):
        fmt = cmd[cmd.index("-f") + 1]
        attempts.append(fmt)
        if len(attempts) == 1:
            raise RuntimeError("Download fehlgeschlagen (ExitCode 1)")

    monkeypatch.setattr(dl_cb, "run_cmd_stream", fake_stream)
    monkeypatch.setattr(dl_cb, "resolve_command", lambda name: name)
    monkeypatch.setattr(dl_cb, "derive_audio_url", lambda url: None)

    out = dl_cb.download_stream(
        "https://example.com/playlist.m3u8", None, tmp_path, io.StringIO()
    )

    assert attempts == ["bv+ba/b", "bv+ba/b"]
    assert out.parent == tmp_path
    assert not errors_log.exists()


def test_download_stream_fallback_also_fails(monkeypatch, tmp_path, errors_log):
    def fake_stream(cmd, fh, fail_msg, cwd=None):
        raise RuntimeError("Download fehlgeschlagen (ExitCode 1)")

    monkeypatch.setattr(dl_cb, "run_cmd_stream", fake_stream)
    monkeypatch.setattr(dl_cb, "resolve_command", lambda name: name)
    monkeypatch.setattr(dl_cb, "derive_audio_url", lambda url: None)

    with pytest.raises(RuntimeError, match="Download fehlgeschlagen"):
        dl_cb.download_stream(
            "https://example.com/playlist.m3u8", None, tmp_path, io.StringIO()
        )


def test_download_stream_omits_referer_for_non_chaturbate(monkeypatch, tmp_path, errors_log):
    commands = []

    def fake_stream(cmd, fh, fail_msg, cwd=None):
        commands.append(cmd)

    monkeypatch.setattr(dl_cb, "run_cmd_stream", fake_stream)
    monkeypatch.setattr(dl_cb, "resolve_command", lambda name: name)
    monkeypatch.setattr(dl_cb, "derive_audio_url", lambda url: None)

    dl_cb.download_stream(
        "https://example.com/playlist.m3u8",
        None,
        tmp_path,
        io.StringIO(),
        is_chaturbate=False,
    )

    assert commands[0][commands[0].index("--referer") + 1] == "https://example.com"


def test_download_stream_keeps_referer_for_chaturbate(monkeypatch, tmp_path, errors_log):
    commands = []

    def fake_stream(cmd, fh, fail_msg, cwd=None):
        commands.append(cmd)

    monkeypatch.setattr(dl_cb, "run_cmd_stream", fake_stream)
    monkeypatch.setattr(dl_cb, "resolve_command", lambda name: name)
    monkeypatch.setattr(dl_cb, "derive_audio_url", lambda url: None)

    dl_cb.download_stream(
        "https://chaturbate.com/testroom/playlist.m3u8",
        None,
        tmp_path,
        io.StringIO(),
        is_chaturbate=True,
    )

    assert "--referer" in commands[0]
    assert commands[0][commands[0].index("--referer") + 1] == "https://chaturbate.com"
