"""Tests für Silence/Freeze-Detection Abort-Logik."""
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from src.runtime.settings import load_app_settings, normalize_app_settings
from src.runtime.dl_cb import (
    parse_and_log_silence_events,
    parse_and_log_freeze_events,
)


def test_settings_defaults():
    """Teste, dass die Default-Einstellungen korrekt geladen werden."""
    settings = normalize_app_settings(None)
    assert settings["silence_detection_enabled"] is False
    assert settings["silence_abort_threshold_seconds"] == 120
    assert settings["freeze_detection_enabled"] is False
    assert settings["freeze_abort_threshold_seconds"] == 120
    print("✓ Settings defaults are correct")


def test_settings_normalization():
    """Teste Normalisierung von Settings-Werten."""
    # Test silence detection enabled normalization
    settings = normalize_app_settings({"silence_detection_enabled": "true"})
    assert settings["silence_detection_enabled"] is True

    settings = normalize_app_settings({"silence_detection_enabled": "false"})
    assert settings["silence_detection_enabled"] is False

    # Test silence abort threshold normalization
    settings = normalize_app_settings({"silence_abort_threshold_seconds": "60"})
    assert settings["silence_abort_threshold_seconds"] == 60

    settings = normalize_app_settings({"silence_abort_threshold_seconds": "0"})
    assert settings["silence_abort_threshold_seconds"] == 1  # Minimum 1 second

    # Test freeze detection
    settings = normalize_app_settings({"freeze_detection_enabled": "1"})
    assert settings["freeze_detection_enabled"] is True

    settings = normalize_app_settings({"freeze_abort_threshold_seconds": 180})
    assert settings["freeze_abort_threshold_seconds"] == 180

    print("✓ Settings normalization works correctly")


def test_silence_abort_threshold_exceeded():
    """Teste, dass RuntimeError geworfen wird wenn Stille-Dauer Schwelle überschreitet."""
    # Mock log output from ffmpeg mit 3 Stille-Blöcken: 50s + 40s + 35s = 125s (> 120s Schwelle)
    ffmpeg_log = """
[silencedetect @ 0x7f1234567890] silence_start: 10.5
[silencedetect @ 0x7f1234567890] silence_end: 60.5
[silencedetect @ 0x7f1234567890] silence_duration: 50.0
[silencedetect @ 0x7f1234567890] silence_start: 100.0
[silencedetect @ 0x7f1234567890] silence_end: 140.0
[silencedetect @ 0x7f1234567890] silence_duration: 40.0
[silencedetect @ 0x7f1234567890] silence_start: 200.0
[silencedetect @ 0x7f1234567890] silence_end: 235.0
[silencedetect @ 0x7f1234567890] silence_duration: 35.0
"""

    # Mock settings: silence detection enabled with 120s threshold
    with patch("src.runtime.dl_cb.load_app_settings") as mock_settings:
        mock_settings.return_value = {
            "silence_detection_enabled": True,
            "silence_abort_threshold_seconds": 120,
        }

        # Should raise RuntimeError because 125s > 120s
        try:
            parse_and_log_silence_events(ffmpeg_log, "/tmp/test_video.mkv")
            assert False, "Expected RuntimeError to be raised"
        except RuntimeError as e:
            assert "Silence-Detection: Abbruch" in str(e)
            assert "125.0s >= 120s" in str(e)
            print(f"✓ Silence abort triggered correctly: {e}")


def test_silence_no_abort_below_threshold():
    """Teste, dass kein Abort auftritt wenn Stille-Dauer unter Schwelle liegt."""
    # Mock log output mit 2 Stille-Blöcken: 30s + 40s = 70s (< 120s Schwelle)
    ffmpeg_log = """
[silencedetect @ 0x7f1234567890] silence_start: 10.5
[silencedetect @ 0x7f1234567890] silence_end: 40.5
[silencedetect @ 0x7f1234567890] silence_duration: 30.0
[silencedetect @ 0x7f1234567890] silence_start: 100.0
[silencedetect @ 0x7f1234567890] silence_end: 140.0
[silencedetect @ 0x7f1234567890] silence_duration: 40.0
"""

    with patch("src.runtime.dl_cb.load_app_settings") as mock_settings:
        mock_settings.return_value = {
            "silence_detection_enabled": True,
            "silence_abort_threshold_seconds": 120,
        }

        # Should NOT raise RuntimeError because 70s < 120s
        try:
            count = parse_and_log_silence_events(ffmpeg_log, "/tmp/test_video.mkv")
            assert count == 2
            print("✓ No abort when silence duration < threshold")
        except RuntimeError:
            assert False, "Unexpected RuntimeError raised"


def test_silence_disabled():
    """Teste, dass kein Abort auftritt wenn Silence-Detection deaktiviert ist."""
    # Mock log output mit hoher Stille (125s > Schwelle)
    ffmpeg_log = """
[silencedetect @ 0x7f1234567890] silence_start: 10.5
[silencedetect @ 0x7f1234567890] silence_end: 135.5
[silencedetect @ 0x7f1234567890] silence_duration: 125.0
"""

    with patch("src.runtime.dl_cb.load_app_settings") as mock_settings:
        mock_settings.return_value = {
            "silence_detection_enabled": False,  # Deaktiviert!
            "silence_abort_threshold_seconds": 120,
        }

        # Should NOT raise RuntimeError, despite duration > threshold
        try:
            count = parse_and_log_silence_events(ffmpeg_log, "/tmp/test_video.mkv")
            assert count == 1
            print("✓ No abort when silence detection disabled")
        except RuntimeError:
            assert False, "Unexpected RuntimeError raised"


def test_freeze_abort_threshold_exceeded():
    """Teste, dass RuntimeError geworfen wird wenn Freeze-Dauer Schwelle überschreitet."""
    # Mock log output mit 2 Freeze-Blöcken: 70s + 60s = 130s (> 120s Schwelle)
    ffmpeg_log = """
[freezedetect @ 0x7f9876543210] freeze_start: 5.0
[freezedetect @ 0x7f9876543210] freeze_end: 75.0
[freezedetect @ 0x7f9876543210] freeze_duration: 70.0
[freezedetect @ 0x7f9876543210] freeze_start: 150.0
[freezedetect @ 0x7f9876543210] freeze_end: 210.0
[freezedetect @ 0x7f9876543210] freeze_duration: 60.0
"""

    with patch("src.runtime.dl_cb.load_app_settings") as mock_settings:
        mock_settings.return_value = {
            "freeze_detection_enabled": True,
            "freeze_abort_threshold_seconds": 120,
        }

        # Should raise RuntimeError because 130s > 120s
        try:
            parse_and_log_freeze_events(ffmpeg_log, "/tmp/test_video.mkv")
            assert False, "Expected RuntimeError to be raised"
        except RuntimeError as e:
            assert "Freeze-Detection: Abbruch" in str(e)
            assert "130.0s >= 120s" in str(e)
            print(f"✓ Freeze abort triggered correctly: {e}")


def test_custom_threshold():
    """Teste mit benutzerdefiniertem Schwellenwert."""
    ffmpeg_log = """
[silencedetect @ 0x7f1234567890] silence_start: 10.5
[silencedetect @ 0x7f1234567890] silence_end: 110.5
[silencedetect @ 0x7f1234567890] silence_duration: 100.0
"""

    with patch("src.runtime.dl_cb.load_app_settings") as mock_settings:
        mock_settings.return_value = {
            "silence_detection_enabled": True,
            "silence_abort_threshold_seconds": 50,  # Niedriger Schwellenwert
        }

        # Should raise RuntimeError because 100s > 50s
        try:
            parse_and_log_silence_events(ffmpeg_log, "/tmp/test_video.mkv")
            assert False, "Expected RuntimeError to be raised"
        except RuntimeError as e:
            assert "100.0s >= 50s" in str(e)
            print(f"✓ Custom threshold works correctly: {e}")


if __name__ == "__main__":
    test_settings_defaults()
    test_settings_normalization()
    test_silence_abort_threshold_exceeded()
    test_silence_no_abort_below_threshold()
    test_silence_disabled()
    test_freeze_abort_threshold_exceeded()
    test_custom_threshold()
    print("\n✅ All tests passed!")
