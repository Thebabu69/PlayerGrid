import importlib
import json
from pathlib import Path
from unittest.mock import patch
import pytest

import src.runtime.settings as settings


def test_save_and_load_last_session_sources(tmp_path):
    # Use a temporary app settings file to avoid touching user data
    cfg = tmp_path / ".app_settings.json"
    # Monkeypatch the module-level path
    settings.APP_SETTINGS_CONFIG = cfg

    # Ensure starting from clean state
    if cfg.exists():
        cfg.unlink()

    sources = ["http://example.com/room1", "file:///C:/Videos/clip.mp4"]
    settings.save_session_sources(sources)

    loaded = settings.load_last_session_sources()
    assert isinstance(loaded, list)
    # Expect the same trimmed values back
    assert loaded == [s.strip() for s in sources]


def test_normalize_completed_download_entry_preserves_duration_and_log_file():
    """FA-DL-18b: Prüft, dass duration_seconds und log_file normalisiert und erhalten bleiben."""
    raw_entry = {
        "id": 42,
        "room": "https://example.com/live/room1",
        "room_name": "room1",
        "source_type": "HLS-Master",
        "state": "finished",
        "returncode": 0,
        "kept": True,
        "size_bytes": 1048576,
        "output_file": r"C:\Videos\room1.mkv",
        "log_file": r"C:\Logs\room1_dl.log",
        "duration_seconds": 3600.456,
        "started_at": "2026-10-08T18:00:00",
        "ended_at": "2026-10-08T19:00:00",
    }
    normalized = settings._normalize_completed_download_entry(raw_entry)
    assert normalized is not None
    assert normalized["duration_seconds"] == 3600.46
    assert normalized["log_file"] == str(Path(r"C:\Logs\room1_dl.log"))
    assert normalized["output_file"] == str(Path(r"C:\Videos\room1.mkv"))


@pytest.mark.parametrize(
    ("raw_dur", "expected_dur"),
    [
        (120, 120),
        (120.0, 120),
        (123.456, 123.46),
        ("98.5", 98.5),
        ("300", 300),
        (None, None),
        ("", None),
        ("invalid", None),
        (-5, None),
        (-0.5, None),
        (float("nan"), None),
        (float("inf"), None),
    ],
)
def test_duration_seconds_normalization_edge_cases(raw_dur, expected_dur):
    """Prüft Kantenfälle und Validierung von duration_seconds."""
    res = settings._parse_duration_seconds(raw_dur)
    assert res == expected_dur


def test_completed_download_history_roundtrip_preserves_metadata(tmp_path):
    """FA-DL-18b / FA-DL-10: Vollständiger Roundtrip über JSON-Datei mit duration und log_file."""
    cfg = tmp_path / ".download_history.json"
    with patch.object(settings, "DOWNLOAD_HISTORY_CONFIG", cfg):
        entries = [
            {
                "id": 1,
                "room": "https://example.com/stream1",
                "room_name": "stream1",
                "source_type": "dl_cb",
                "state": "finished",
                "returncode": 0,
                "kept": True,
                "size_bytes": 500000,
                "output_file": str(tmp_path / "stream1.mkv"),
                "log_file": str(tmp_path / "dl_cb_stream1.log"),
                "duration_seconds": 150.25,
                "started_at": "2026-10-08T20:00:00",
                "ended_at": "2026-10-08T20:02:30",
            }
        ]
        saved = settings.save_completed_download_history(entries)
        assert len(saved) == 1
        assert saved[0]["duration_seconds"] == 150.25
        assert saved[0]["log_file"] == str(tmp_path / "dl_cb_stream1.log")

        # Prüfe physikalische Datei auf Datenträger
        raw_json = json.loads(cfg.read_text(encoding="utf-8"))
        assert raw_json[0]["duration_seconds"] == 150.25
        assert raw_json[0]["log_file"] == str(tmp_path / "dl_cb_stream1.log")

        # Prüfe Deserialisierung beim Laden
        loaded = settings.load_completed_download_history()
        assert loaded == saved


def test_completed_download_history_legacy_backward_compatibility(tmp_path):
    """Prüft, dass ältere .download_history.json ohne duration/log_file fehlerfrei geladen werden."""
    cfg = tmp_path / ".download_history.json"
    legacy_payload = [
        {
            "id": 5,
            "room": "https://example.com/legacy",
            "room_name": "legacy",
            "source_type": "HLS-Master",
            "state": "finished",
            "returncode": 0,
            "kept": True,
            "size_bytes": 1000,
            "output_file": str(tmp_path / "legacy.mp4"),
            "started_at": "2026-10-08T10:00:00",
            "ended_at": "2026-10-08T10:05:00",
        }
    ]
    cfg.write_text(json.dumps(legacy_payload), encoding="utf-8")

    with patch.object(settings, "DOWNLOAD_HISTORY_CONFIG", cfg):
        loaded = settings.load_completed_download_history()
        assert len(loaded) == 1
        assert loaded[0]["id"] == 5
        assert loaded[0]["duration_seconds"] is None
        assert loaded[0]["log_file"] is None
