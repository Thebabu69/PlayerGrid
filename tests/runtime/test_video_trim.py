import json
from pathlib import Path

from src.runtime.video_trim import (
    build_remove_intervals,
    events_to_remove_intervals,
    read_detection_events,
    trim_video,
)


def event(kind, start, end, source="recording.mkv"):
    prefix = "freeze" if kind == "freeze_detected" else "silence"
    return {
        "error_type": kind,
        "source": source,
        f"{prefix}_start": start,
        f"{prefix}_end": end,
        f"{prefix}_duration": end - start,
    }


def test_thresholds_and_overlaps_are_merged():
    intervals = build_remove_intervals(
        [
            event("silence_detected", 10, 45),
            event("freeze_detected", 40, 180),
            event("silence_detected", 200, 210),
        ]
    )
    assert intervals == [(10, 180)]


def test_short_events_can_be_selected_in_aggressive_mode():
    assert build_remove_intervals(
        [event("silence_detected", 2, 8)], aggressive=True
    ) == [(2, 8)]
    assert build_remove_intervals(
        [event("silence_detected", 2, 8)], conservative=True
    ) == []


def test_invalid_and_tiny_intervals_are_ignored():
    assert build_remove_intervals(
        [
            event("silence_detected", 2, 2.5),
            {"error_type": "silence_detected", "silence_start": "bad"},
        ]
    ) == []


def test_log_parser_filters_by_source_and_tolerates_bad_lines(tmp_path: Path):
    log = tmp_path / "errors.log"
    log.write_text(
        "\n".join(
            [
                json.dumps(event("silence_detected", 10, 50)),
                "{not-json",
                json.dumps(event("freeze_detected", 100, 250, "other.mkv")),
            ]
        ),
        encoding="utf-8",
    )
    events = read_detection_events(log, tmp_path / "recording.mkv")
    assert len(events) == 1
    assert events[0]["error_type"] == "silence_detected"


def test_missing_log_returns_empty(tmp_path: Path):
    assert read_detection_events(tmp_path / "missing.log", tmp_path / "video.mkv") == []


def test_media_image_intervals_are_always_removed():
    assert build_remove_intervals(
        [
            {
                "error_type": "media_image_detected",
                "source": "recording.mkv",
                "image_start": 10,
                "image_end": 12,
                "image_duration": 2,
            }
        ]
    ) == [(10, 12)]


def test_logged_media_image_interval_is_recovered_as_timeline_interval(tmp_path):
    log = tmp_path / "errors.log"
    video = tmp_path / "recording.mkv"
    log.write_text(
        json.dumps(
            {
                "error_type": "media_image_detected",
                "output_file": str(video),
                "source": str(video),
                "image_start": "2026-09-21T18:00:00",
                "image_end": "2026-09-21T18:00:07",
                "image_start_seconds": 5,
                "image_end_seconds": 12,
                "image_duration": 7,
            }
        ),
        encoding="utf-8",
    )
    assert events_to_remove_intervals(log, video) == [(5.0, 12.0)]


def test_trim_video_uses_copy_segments_and_protects_original(tmp_path, monkeypatch):
    input_path = tmp_path / "recording.mkv"
    output_path = tmp_path / "trimmed.mkv"
    input_path.write_bytes(b"original")
    commands = []

    class Result:
        stdout = "100\n"

    def fake_run(command, *args, **kwargs):
        commands.append(command)
        if "-show_entries" in command:
            return Result()
        if command[-1].endswith(".mkv") or "-f" in command:
            Path(command[-1]).write_bytes(b"segment")
        return Result()

    monkeypatch.setattr("src.runtime.video_trim._run", fake_run)
    trim_video(input_path, output_path, [(10, 20)])

    assert input_path.read_bytes() == b"original"
    assert output_path.exists()
    assert any("-f" in command and "concat" in command for command in commands)
    ffmpeg_commands = [command for command in commands if "-hide_banner" in command]
    assert all(str(input_path) != command[-1] for command in ffmpeg_commands)


def test_trim_rejects_existing_output_and_missing_input(tmp_path):
    input_path = tmp_path / "recording.mkv"
    output_path = tmp_path / "trimmed.mkv"
    input_path.write_bytes(b"original")
    output_path.write_bytes(b"existing")

    import pytest
    from src.runtime.video_trim import trim_video

    with pytest.raises(FileExistsError):
        trim_video(input_path, output_path, [(10, 20)])
    with pytest.raises(FileNotFoundError):
        trim_video(tmp_path / "missing.mkv", tmp_path / "new.mkv", [(10, 20)])


def test_trim_removes_partial_output_after_ffmpeg_failure(tmp_path, monkeypatch):
    input_path = tmp_path / "recording.mkv"
    output_path = tmp_path / "trimmed.mkv"
    input_path.write_bytes(b"original")
    calls = 0

    class Result:
        stdout = "100\n"

    def failing_run(command):
        nonlocal calls
        calls += 1
        if "-show_entries" in command:
            return Result()
        if calls == 3:
            raise RuntimeError("ffmpeg failed")
        return Result()

    monkeypatch.setattr("src.runtime.video_trim._run", failing_run)
    import pytest
    from src.runtime.video_trim import trim_video

    with pytest.raises(RuntimeError):
        trim_video(input_path, output_path, [(10, 20)])
    assert not output_path.exists()
    assert input_path.read_bytes() == b"original"
