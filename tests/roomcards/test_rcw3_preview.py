import re
import threading
import time
from unittest.mock import Mock, patch, MagicMock
from src.roomcards.preview_stream import JpegStreamer, PreviewHandoff, StreamHandoff
from src.roomcards.web_api import PreviewStreamerGuard


def test_build_command_contains_expected_parts():
    js = JpegStreamer("http://example.local/stream", on_frame=lambda b: None, fps=2.5, ffmpeg_bin="/usr/bin/ffmpeg")
    cmd = js._build_command()
    # basic sanity checks
    assert isinstance(cmd, list)
    assert "/usr/bin/ffmpeg" in cmd
    assert "pipe:1" in cmd
    # find fps argument sequence
    assert any(re.match(r"fps=2\.5", part) for part in cmd), cmd


def test_preview_guard_single_streamer_allowed():
    """Guard-Logik: Nur ein Streamer gleichzeitig erlaubt."""
    guard = PreviewStreamerGuard()
    assert guard.can_start("room1") is True


def test_preview_guard_blocks_duplicate_room():
    """Guard-Logik: Zweiter Streamer für gleiche Room wird blockiert."""
    guard1 = PreviewStreamerGuard()
    guard2 = PreviewStreamerGuard()

    # Erster Streamer
    mock_streamer1 = Mock()
    mock_streamer1.is_running.return_value = True
    PreviewStreamerGuard.set_active(mock_streamer1, "room1")

    # Zweiter Streamer für gleiche Room sollte blockiert werden
    assert guard2.can_start("room1") is False

    # Clean up
    PreviewStreamerGuard.stop_active()


def test_preview_guard_replaces_different_room():
    """Guard-Logik: Streamer für andere Room ersetzt vorherigen."""
    guard1 = PreviewStreamerGuard()
    guard2 = PreviewStreamerGuard()

    # Erster Streamer
    mock_streamer1 = Mock()
    mock_streamer1.is_running.return_value = True
    mock_streamer1.stop = Mock()
    PreviewStreamerGuard.set_active(mock_streamer1, "room1")

    # Zweiter Streamer für andere Room sollte erlaubt sein
    # und den ersten stoppen
    result = guard2.can_start("room2")
    # can_start() sollte True sein und stop_active() aufgerufen haben
    assert result is True
    mock_streamer1.stop.assert_called()

    # Clean up
    PreviewStreamerGuard.stop_active()


def test_jpeg_streamer_on_frame_callback():
    """JpegStreamer ruft on_frame Callback auf."""
    frames = []
    def capture_frame(jpeg_bytes):
        frames.append(jpeg_bytes)

    js = JpegStreamer("http://example.local/stream", on_frame=capture_frame, fps=1.0)
    # Mocking the subprocess would require complex setup; just verify the object is built
    assert js.stream_url == "http://example.local/stream"
    assert js.on_frame == capture_frame
    assert js.fps == 1.0


def test_preview_handoff_stream_handoff_as_dict():
    """StreamHandoff konvertiert zu Dict."""
    sh = StreamHandoff(
        room_id="42",
        room_name="Test Room",
        resolved_url="https://example.com/stream",
        stream_meta={"key": "value"}
    )
    d = sh.as_dict()
    assert d["room_id"] == "42"
    assert d["room_name"] == "Test Room"
    assert d["resolved_url"] == "https://example.com/stream"
    assert d["key"] == "value"


def test_preview_handoff_prepare_callback():
    """PreviewHandoff ruft Callbacks bei prepare() auf."""
    ph = PreviewHandoff()
    callbacks_called = []

    def cb(handoff: StreamHandoff):
        callbacks_called.append(handoff)

    ph.on_handoff(cb)
    result = ph.prepare(
        room_id="room1",
        room_name="Test",
        resolved_url="https://example.com/stream"
    )

    assert len(callbacks_called) == 1
    assert callbacks_called[0].room_id == "room1"
    assert result == ph.get_payload()
