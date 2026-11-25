from datetime import datetime, timedelta
import json

from src.runtime.media_state import MediaStateTracker
from src.player.player_state_mixin import PlayerStateMixin


def test_image_interval_closes_when_video_returns():
    start = datetime(2026, 9, 21, 16, 0, 0)
    end = start + timedelta(seconds=45)
    tracker = MediaStateTracker()

    assert tracker.observe("image", start)["changed"] is True
    assert tracker.observe("image", start + timedelta(seconds=10))["changed"] is False
    tracker.observe("video", end)

    assert tracker.media_type == "video"
    assert tracker.gaps == [
        {
            "start": start,
            "reason": "media_type_changed",
            "media_type": "image",
            "end": end,
            "ended_by": "video",
        }
    ]


def test_image_interval_closes_as_stream_end():
    start = datetime(2026, 9, 21, 16, 0, 0)
    end = start + timedelta(seconds=12)
    tracker = MediaStateTracker()

    tracker.observe("image", start)
    tracker.observe("none", end)

    assert tracker.media_type == "none"
    assert tracker.gaps[0]["ended_by"] == "none"
    assert tracker.gaps[0]["end"] == end


def test_unknown_media_type_is_safe_offline_state():
    tracker = MediaStateTracker("invalid")
    transition = tracker.observe("not-a-player")

    assert transition == {"from": "none", "to": "none", "changed": False}
    assert tracker.gaps == []


def test_player_entry_records_explicit_image_media_transition():
    entry = {"stream_status": {"state": "playing"}}
    mixin = PlayerStateMixin()

    assert mixin._set_entry_media_type(entry, "image", "jpeg_player") is True
    status = entry["stream_status"]
    assert status["media_type"] == "image"
    assert status["media_gap_open"]["reason"] == "jpeg_player"

    mixin._set_entry_media_type(entry, "video", "hls_restored")
    status = entry["stream_status"]
    assert status["media_type"] == "video"
    assert status["media_gap_open"] is None
    assert status["media_gaps"][0]["ended_by"] == "video"


def test_player_adapter_signal_is_strictly_opt_in():
    mixin = PlayerStateMixin()

    assert mixin._detect_player_media_type(type("Video", (), {"media_type": "image"})()) == "image"
    assert mixin._detect_player_media_type(type("Video", (), {"is_jpeg": True})()) == "image"
    assert mixin._detect_player_media_type(type("Video", (), {"media_type": "audio"})()) is None


def test_entry_media_gap_closes_when_entry_is_removed():
    entry = {"stream_status": {"state": "playing"}}
    mixin = PlayerStateMixin()

    mixin._set_entry_media_type(entry, "image", "jpeg_player")
    assert mixin._close_entry_media_gap(entry, "entry_removed") is True
    status = entry["stream_status"]

    assert status["media_gap_open"] is None
    assert status["media_gaps"][0]["ended_by"] == "none"
    assert status["reason"] == "entry_removed"
    assert mixin._close_entry_media_gap(entry) is False


def test_completed_media_gap_is_logged_with_recording_and_player_times(
    tmp_path, monkeypatch
):
    log_path = tmp_path / "data" / "download_errors.log"
    monkeypatch.setattr("src.runtime.core.app_path", lambda *parts: tmp_path.joinpath(*parts))
    entry = {
        "file_path": tmp_path / "recording.mkv",
        "player_state": {"position_ms": 12_000},
        "stream_status": {"state": "playing"},
    }
    mixin = PlayerStateMixin()

    entry["player_state"]["position_ms"] = 5_000
    mixin._set_entry_media_type(entry, "image", "jpeg_player")
    entry["player_state"]["position_ms"] = 12_000
    mixin._set_entry_media_type(entry, "video", "hls_restored")

    payload = json.loads(log_path.read_text(encoding="utf-8").strip())
    assert payload["error_type"] == "media_image_detected"
    assert payload["output_file"] == str(tmp_path / "recording.mkv")
    assert payload["image_start_seconds"] == 5.0
    assert payload["image_end_seconds"] == 12.0
    assert payload["image_duration"] == 7.0
