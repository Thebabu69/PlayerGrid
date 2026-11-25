#!/usr/bin/env python
"""
RCW3 Handoff Tests: Verify Live-Start and Download work correctly
during and after Preview-Update activity.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

# ──────────────────────────────────────────────────────────────────────────────
# Test 1: Handoff preserves room context during concurrent preview activity
# ──────────────────────────────────────────────────────────────────────────────


def test_handoff_concurrent_with_preview():
    """
    Simulate scenario:
    - Preview stream is running on room 'alice'
    - User clicks 'Live Start' for room 'bob'
    - Handoff should correctly deliver 'bob' context
    """
    from refactor.roomcards.preview_stream import PreviewHandoff, JpegStreamer

    handoff = PreviewHandoff()
    captured_handoff = []

    def capture_handoff(event):
        captured_handoff.append({
            "room_id": event.room_id,
            "room_name": event.room_name,
            "resolved_url": event.resolved_url,
        })

    handoff.on_handoff(capture_handoff)

    # Scenario: alice preview is active
    alice_handoff = handoff.prepare(
        room_id="alice_123",
        room_name="alice",
        resolved_url="https://example.com/alice.m3u8"
    )

    # While preview runs, user clicks Live on bob
    bob_handoff = handoff.prepare(
        room_id="bob_456",
        room_name="bob",
        resolved_url="https://example.com/bob.m3u8"
    )

    # Both handoffs should be recorded
    assert len(captured_handoff) == 2, "Both handoffs should be captured"
    assert captured_handoff[0]["room_name"] == "alice"
    assert captured_handoff[1]["room_name"] == "bob"

    # get_payload should return the latest (bob)
    latest = handoff.get_payload()
    assert latest.room_name == "bob", "Latest payload should be bob"

    print("[PASS] Test 1: Handoff preserves room context during preview activity")


# ──────────────────────────────────────────────────────────────────────────────
# Test 2: Stream metadata preserved through handoff chain
# ──────────────────────────────────────────────────────────────────────────────


def test_handoff_preserves_stream_metadata():
    """
    Verify that stream metadata (source type, bitrate, etc.) is preserved
    when passed from preview through handoff to player.
    """
    from refactor.roomcards.preview_stream import PreviewHandoff

    handoff = PreviewHandoff()

    # Room with HLS-specific metadata
    handoff.prepare(
        room_id="room_hls_1",
        room_name="stream_hls",
        resolved_url="https://example.com/stream.m3u8",
        stream_meta={
            "source_type": "hls",
            "bitrate": "2500k",
            "protocol": "http",
            "provider": "example",
        }
    )

    payload = handoff.get_payload()
    data = payload.as_dict()

    # All metadata should be in the dict
    assert data["source_type"] == "hls"
    assert data["bitrate"] == "2500k"
    assert data["protocol"] == "http"
    assert data["provider"] == "example"
    assert data["room_id"] == "room_hls_1"

    print("[PASS] Test 2: Handoff preserves stream metadata through chain")


# ──────────────────────────────────────────────────────────────────────────────
# Test 3: Download callback doesn't interfere with preview stream
# ──────────────────────────────────────────────────────────────────────────────


def test_download_action_independent_of_preview():
    """
    Simulate:
    - Preview running on room 'carol'
    - User clicks 'Download' on room 'carol'
    - Download should NOT stop preview immediately (they're independent)
    - Both use separate handoff signals
    """
    from refactor.roomcards.preview_stream import PreviewHandoff, JpegStreamer

    preview_handoff = PreviewHandoff()
    download_handoff = PreviewHandoff()

    preview_events = []
    download_events = []

    preview_handoff.on_handoff(lambda e: preview_events.append(e.room_id))
    download_handoff.on_handoff(lambda e: download_events.append(e.room_id))

    # User is hovering over carol (preview active)
    preview_handoff.prepare("carol_789", "carol", "https://example.com/carol.m3u8")

    # User clicks Download on same room
    download_handoff.prepare("carol_789", "carol", "https://example.com/carol.m3u8")

    # Both should have recorded the event independently
    assert preview_events == ["carol_789"], "Preview should record hover"
    assert download_events == ["carol_789"], "Download should record click"

    # They can operate on the same room simultaneously
    print("[PASS] Test 3: Download action independent of preview stream")


# ──────────────────────────────────────────────────────────────────────────────
# Test 4: Negative case – handoff handles malformed room data gracefully
# ──────────────────────────────────────────────────────────────────────────────


def test_handoff_handles_empty_room_data():
    """
    Verify PreviewHandoff doesn't crash on edge cases:
    - Empty room_id or room_name
    - Missing resolved_url
    - None values
    """
    from refactor.roomcards.preview_stream import PreviewHandoff

    handoff = PreviewHandoff()
    events = []
    handoff.on_handoff(lambda e: events.append(e))

    # Should handle empty strings without crashing
    handoff.prepare("", "unknown", "https://example.com/unknown.m3u8")
    assert len(events) == 1

    # Should handle None-like metadata
    handoff.prepare("id2", "room2", "https://example.com/2.m3u8", stream_meta=None)
    assert len(events) == 2

    # Should handle very long URLs
    long_url = "https://example.com/" + "x" * 5000
    handoff.prepare("id3", "room3", long_url)
    assert len(events) == 3
    assert handoff.get_payload().resolved_url == long_url

    print("[PASS] Test 4: Handoff handles edge cases without crashing")


# ──────────────────────────────────────────────────────────────────────────────
# Test 5: Negative case – verify preview stream stops safely on error
# ──────────────────────────────────────────────────────────────────────────────


def test_jpeg_streamer_error_handling():
    """
    Verify JpegStreamer exits gracefully when:
    - ffmpeg is not found
    - Stream URL is malformed
    """
    from refactor.roomcards.preview_stream import JpegStreamer

    frames_received = []

    def on_frame(jpg):
        frames_received.append(jpg)

    # Test 1: Invalid ffmpeg path
    streamer = JpegStreamer(
        "https://example.com/test.m3u8",
        on_frame=on_frame,
        ffmpeg_bin="/nonexistent/ffmpeg"
    )

    # Should not crash on start, just fail gracefully
    try:
        streamer.start()
        # Give it a moment to try
        import time
        time.sleep(0.1)
        streamer.stop()
    except Exception as e:
        assert False, f"JpegStreamer should not raise on bad ffmpeg path: {e}"

    # Test 2: Callback exception should not crash the streamer
    def bad_callback(jpg):
        raise ValueError("Intentional callback error")

    streamer2 = JpegStreamer(
        "https://example.com/test.m3u8",
        on_frame=bad_callback
    )

    try:
        streamer2.start()
        import time
        time.sleep(0.1)
        streamer2.stop()
    except Exception as e:
        assert False, f"JpegStreamer should handle callback errors: {e}"

    print("[PASS] Test 5: JpegStreamer error handling is safe")


# ──────────────────────────────────────────────────────────────────────────────
# Main test runner
# ──────────────────────────────────────────────────────────────────────────────


if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("RCW3 Handoff and Download Scenario Tests")
    print("=" * 70 + "\n")

    tests = [
        ("Handoff with concurrent preview", test_handoff_concurrent_with_preview),
        ("Stream metadata preservation", test_handoff_preserves_stream_metadata),
        ("Download independent of preview", test_download_action_independent_of_preview),
        ("Edge cases handling", test_handoff_handles_empty_room_data),
        ("Error handling", test_jpeg_streamer_error_handling),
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
