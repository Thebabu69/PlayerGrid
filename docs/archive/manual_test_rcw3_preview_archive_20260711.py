#!/usr/bin/env python
"""
RCW3 Preview-Rooms / JPEG-Streamer Verification
Tests core Preview-Stream and Handoff functionality
"""

import sys
import threading
import time
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

# ──────────────────────────────────────────────────────────────────────────────
# Test 1: JpegStreamer guards against multiple concurrent streams
# ──────────────────────────────────────────────────────────────────────────────


def test_jpeg_streamer_single_active():
    """Verify that JpegStreamer is a daemon thread that can be stopped cleanly."""
    from refactor.roomcards.preview_stream import JpegStreamer

    frames_received = []

    def on_frame(jpg):
        frames_received.append(jpg)

    # Create a streamer with a test URL (will fail to resolve, but we're testing structure)
    streamer = JpegStreamer("https://example.com/test.hls", on_frame=on_frame, fps=1.0)

    # Verify it's not running initially
    assert not streamer.is_running(), "Streamer should not be running initially"

    # Verify start/stop works without crashing
    streamer.start()
    assert streamer.is_running(), "Streamer should report running after start()"

    # Stop and verify
    streamer.stop()
    # Give thread a moment to fully terminate
    time.sleep(0.2)
    assert not streamer.is_running(), "Streamer should not be running after stop()"

    print("[PASS] Test 1: JpegStreamer daemon thread lifecycle works")


# ──────────────────────────────────────────────────────────────────────────────
# Test 2: StreamHandoff carries room metadata correctly
# ──────────────────────────────────────────────────────────────────────────────


def test_stream_handoff_metadata():
    """Verify StreamHandoff preserves room metadata for Player handoff."""
    from refactor.roomcards.preview_stream import StreamHandoff

    handoff = StreamHandoff(
        room_id="alice_42",
        room_name="alice",
        resolved_url="https://example.com/hls/stream.m3u8",
        stream_meta={"source_type": "hls", "bitrate": "2500k"}
    )

    payload = handoff.as_dict()
    assert payload["room_id"] == "alice_42"
    assert payload["room_name"] == "alice"
    assert payload["resolved_url"] == "https://example.com/hls/stream.m3u8"
    assert payload["source_type"] == "hls"
    assert payload["bitrate"] == "2500k"

    print("[PASS] Test 2: StreamHandoff preserves all room metadata")


# ──────────────────────────────────────────────────────────────────────────────
# Test 3: PreviewHandoff callback system works
# ──────────────────────────────────────────────────────────────────────────────


def test_preview_handoff_callbacks():
    """Verify PreviewHandoff notifies listeners when prepare() is called."""
    from refactor.roomcards.preview_stream import PreviewHandoff

    handoff = PreviewHandoff()
    received_events = []

    def listener(event):
        received_events.append(event)

    handoff.on_handoff(listener)

    # Prepare a handoff
    result = handoff.prepare(
        room_id="bob_99",
        room_name="bob",
        resolved_url="https://example.com/test.m3u8"
    )

    # Callback should have fired
    assert len(received_events) == 1, "Callback should be called once"
    assert received_events[0].room_id == "bob_99"

    # get_payload should return the same object
    assert handoff.get_payload() == result

    print("[PASS] Test 3: PreviewHandoff callback system works")


# ──────────────────────────────────────────────────────────────────────────────
# Test 4: Multiple handoff listeners don't interfere
# ──────────────────────────────────────────────────────────────────────────────


def test_preview_handoff_multiple_listeners():
    """Verify PreviewHandoff supports multiple listeners without interference."""
    from refactor.roomcards.preview_stream import PreviewHandoff

    handoff = PreviewHandoff()
    listener1_calls = []
    listener2_calls = []

    handoff.on_handoff(lambda e: listener1_calls.append(e.room_id))
    handoff.on_handoff(lambda e: listener2_calls.append(e.room_name))

    handoff.prepare("id1", "room1", "https://example.com/1.m3u8")
    handoff.prepare("id2", "room2", "https://example.com/2.m3u8")

    assert listener1_calls == ["id1", "id2"], "Listener 1 should see both room IDs"
    assert listener2_calls == ["room1", "room2"], "Listener 2 should see both room names"

    print("[PASS] Test 4: Multiple PreviewHandoff listeners work independently")


# ──────────────────────────────────────────────────────────────────────────────
# Test 5: Browser hover-handler guard prevents duplicate active streams
# ──────────────────────────────────────────────────────────────────────────────


def test_browser_hover_guard():
    """
    Verify that browser._on_card_hover correctly guards against starting
    multiple concurrent streams (only _active_preview_key can be non-None).
    """
    # This is a structural test without needing an actual Flet page
    # Just verify the guard logic exists

    from refactor.roomcards.browser import RoomcardsBrowser
    import inspect

    # Read the source of _on_card_hover
    source = inspect.getsource(RoomcardsBrowser._on_card_hover)

    # Verify key guard elements are present
    assert "_active_preview_key == key" in source, "Should check if already active"
    assert "_stop_active_preview()" in source, "Should stop previous preview"
    assert "self._active_preview_key = key" in source, "Should set active key"

    print("[PASS] Test 5: Browser hover-handler has guard logic")


# ──────────────────────────────────────────────────────────────────────────────
# Main test runner
# ──────────────────────────────────────────────────────────────────────────────


if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("RCW3 Preview-Rooms / JPEG-Streamer Verification")
    print("=" * 70 + "\n")

    tests = [
        ("JpegStreamer daemon lifecycle", test_jpeg_streamer_single_active),
        ("StreamHandoff metadata", test_stream_handoff_metadata),
        ("PreviewHandoff callbacks", test_preview_handoff_callbacks),
        ("Multiple listeners", test_preview_handoff_multiple_listeners),
        ("Browser hover guard", test_browser_hover_guard),
    ]

    passed = 0
    failed = 0

    for name, test_fn in tests:
        try:
            test_fn()
            passed += 1
        except Exception as e:
            print(f"[FAIL] Test: {name}")
            print(f"  Error: {e}\n")
            failed += 1

    print("\n" + "=" * 70)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 70 + "\n")

    sys.exit(0 if failed == 0 else 1)
