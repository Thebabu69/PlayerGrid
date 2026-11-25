"""Adversarial stress tests and fuzzers for GAP-DL-01 in src/runtime/settings.py.

Evaluates robustness of:
- _parse_duration_seconds()
- _normalize_history_path()
- _normalize_completed_download_entry()
- save_completed_download_history()
- load_completed_download_history()

Covers malformed inputs, boundary values, extreme numbers, path sanitization,
corrupted on-disk files, concurrency locking, and roundtrip persistence fidelity.
"""

import concurrent.futures
import json
import math
import os
from pathlib import Path
import random
import string
import tempfile
from unittest.mock import patch
import pytest

import src.runtime.settings as settings


# ==============================================================================
# DIMENSION 1: duration_seconds Normalization & Fuzzing
# ==============================================================================

@pytest.mark.parametrize(
    "malformed_val",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        "nan",
        "NaN",
        "NAN",
        "inf",
        "-inf",
        "+inf",
        "Infinity",
        "-Infinity",
        -1,
        -10,
        -0.0001,
        -1e-9,
        -1e15,
        "-1",
        "-10.5",
        "",
        "   ",
        "\t\n",
        "abc",
        "duration",
        "12.34.56",
        "1e",
        "--5",
        "None",
        "null",
        [123],
        {"a": 1},
        (1, 2),
        {123},
        None,
        object(),
        lambda: 10,
        b"123",
    ],
)
def test_duration_seconds_adversarial_malformed_inputs(malformed_val):
    """Adversarial malformed inputs must safely normalize to None."""
    res = settings._parse_duration_seconds(malformed_val)
    assert res is None, f"Expected None for malformed input {malformed_val!r}, got {res!r}"


def test_duration_seconds_boolean_leakage():
    """Documents Python bool-as-int type leakage in _parse_duration_seconds.
    
    Because bool is a subclass of int in Python, float(True) == 1.0 and float(False) == 0.0.
    Empirically documents whether booleans are coerced to numbers or rejected.
    """
    res_true = settings._parse_duration_seconds(True)
    res_false = settings._parse_duration_seconds(False)
    # Finding: True parses to 1 and False parses to 0 because bool inherits from int
    assert res_true in (1, None), f"Unexpected result for True: {res_true}"
    assert res_false in (0, None), f"Unexpected result for False: {res_false}"


def test_duration_seconds_overflow_huge_int():
    """EMPIRICAL STRESS: Tests behavior when an extremely large integer is supplied.
    
    Python handles arbitrary-precision ints, but float(2**10000) raises OverflowError.
    If unhandled, this crashes the normalization pipeline.
    """
    huge_int = 2**10000  # More than 3000 decimal digits
    try:
        res = settings._parse_duration_seconds(huge_int)
        # If handled, it should be None
        assert res is None
    except OverflowError:
        # Documented failure mode: OverflowError is not caught by except (TypeError, ValueError)
        pytest.fail(
            "VULNERABILITY CONFIRMED: _parse_duration_seconds raises unhandled OverflowError "
            "on large integer inputs (float(huge_int) raises OverflowError)!"
        )


@pytest.mark.parametrize(
    ("valid_val", "expected"),
    [
        (0, 0),
        (0.0, 0),
        ("0", 0),
        ("0.0", 0),
        (1, 1),
        ("1", 1),
        (1.0, 1),
        (42, 42),
        (60.0, 60),
        (3600, 3600),
        (86400, 86400),
        ("3600", 3600),
        (123.456, 123.46),
        ("123.456", 123.46),
        (123.454, 123.45),
        (" 42.5 ", 42.5),
        (0.01, 0.01),
        (0.006, 0.01),
        (1e15, 1000000000000000),
    ],
)
def test_duration_seconds_valid_boundary_values(valid_val, expected):
    """Valid positive durations, zeros, and strings must parse correctly."""
    res = settings._parse_duration_seconds(valid_val)
    assert res == expected
    assert type(res) is type(expected)


def test_duration_seconds_idempotency():
    """Normalizing an already-normalized duration must produce the exact same value."""
    test_values = [0, 1, 100, 123.45, 3600.99, None]
    for val in test_values:
        first = settings._parse_duration_seconds(val)
        second = settings._parse_duration_seconds(first)
        assert first == second, f"Idempotency violation for {val}: {first} != {second}"


def test_duration_seconds_fuzzer_1000_random_inputs():
    """Fuzz _parse_duration_seconds with 1000 pseudorandom inputs."""
    random.seed(42)
    for _ in range(1000):
        choice = random.randint(0, 7)
        if choice == 0:
            val = random.uniform(-10000.0, -0.0001)
            expected_none = True
        elif choice == 1:
            val = random.uniform(0.0, 100000.0)
            expected_none = False
        elif choice == 2:
            val = "".join(random.choices(string.ascii_letters + string.punctuation, k=15))
            expected_none = True
        elif choice == 3:
            val = f"{random.uniform(0.0, 5000.0):.4f}"
            expected_none = False
        elif choice == 4:
            val = random.choice([None, "", "   ", [], {}, object()])
            expected_none = True
        elif choice == 5:
            val = random.choice([float("nan"), float("inf"), float("-inf")])
            expected_none = True
        elif choice == 6:
            val = random.randint(0, 10_000_000)
            expected_none = False
        else:
            val = f"-{random.randint(1, 1000)}"
            expected_none = True

        try:
            res = settings._parse_duration_seconds(val)
        except Exception as e:
            pytest.fail(f"Unhandled exception {type(e).__name__} for fuzzer input {val!r}")

        if expected_none:
            assert res is None, f"Expected None for {val!r}, got {res!r}"
        else:
            assert isinstance(res, (int, float)), f"Expected number for {val!r}, got {res!r}"
            assert res >= 0, f"Duration must not be negative: {res}"
            assert math.isfinite(res), f"Duration must be finite: {res}"


# ==============================================================================
# DIMENSION 2: log_file Normalization & Path Edge Cases
# ==============================================================================

def test_log_file_empty_and_none():
    """Empty, whitespace, and None log_file values must normalize to None."""
    for empty_val in [None, "", "   ", "\t\r\n"]:
        res = settings._normalize_history_path(empty_val)
        assert res is None, f"Expected None for {empty_val!r}, got {res!r}"


def test_log_file_unicode_and_special_paths():
    """Log file paths with Unicode characters, spaces, and Windows drives."""
    unicode_path = r"C:\Aufnahmen\Streamer_録画_2026\öäü_log.txt"
    res = settings._normalize_history_path(unicode_path)
    assert res == str(Path(unicode_path))

    spaced_path = r"C:\Program Files\Player Grid\logs\stream session.log"
    res_spaced = settings._normalize_history_path(spaced_path)
    assert res_spaced == str(Path(spaced_path))

    unc_path = r"\\nas_server\downloads\logs\stream.log"
    res_unc = settings._normalize_history_path(unc_path)
    assert res_unc == str(Path(unc_path))


def test_log_file_tilde_expansion():
    """Tilde paths must expand to the user's home directory."""
    tilde_path = "~/playergrid/logs/test.log"
    res = settings._normalize_history_path(tilde_path)
    expected = str(Path(tilde_path).expanduser())
    assert res == expected
    assert not res.startswith("~")


def test_log_file_huge_string_handling():
    """Extremely long path strings (1MB) must be handled without memory crashes."""
    huge_path = "A" * 1_000_000
    res = settings._normalize_history_path(huge_path)
    assert res is not None
    assert len(res) == 1_000_000


# ==============================================================================
# DIMENSION 3: _normalize_completed_download_entry Integrity & Boundary Values
# ==============================================================================

def test_normalize_entry_missing_mandatory_fields():
    """Entries missing id, room, room_name, or started_at must be rejected (return None)."""
    base_valid = {
        "id": 1,
        "room": "https://example.com/room1",
        "room_name": "room1",
        "started_at": "2026-10-08T20:00:00",
    }
    assert settings._normalize_completed_download_entry(base_valid) is not None

    # Missing / invalid id
    for bad_id in [None, "", "abc", [], {}]:
        bad = dict(base_valid, id=bad_id)
        assert settings._normalize_completed_download_entry(bad) is None

    # Missing / empty room
    for bad_room in [None, "", "   "]:
        bad = dict(base_valid, room=bad_room)
        assert settings._normalize_completed_download_entry(bad) is None

    # Missing / empty room_name
    for bad_room_name in [None, "", "   "]:
        bad = dict(base_valid, room_name=bad_room_name)
        assert settings._normalize_completed_download_entry(bad) is None

    # Missing / empty started_at
    for bad_started in [None, "", "   "]:
        bad = dict(base_valid, started_at=bad_started)
        assert settings._normalize_completed_download_entry(bad) is None


def test_normalize_entry_non_mapping_input():
    """EMPIRICAL STRESS: Tests behavior when value is not a Mapping.
    
    If _normalize_completed_download_entry does not guard against non-Mapping types,
    value.get('id', '') raises AttributeError.
    """
    for non_map in [None, "string_entry", 12345, [1, 2, 3]]:
        try:
            res = settings._normalize_completed_download_entry(non_map)
            assert res is None
        except AttributeError:
            pytest.fail(
                f"VULNERABILITY CONFIRMED: _normalize_completed_download_entry({non_map!r}) "
                f"crashes with unhandled AttributeError because isinstance(value, Mapping) is not checked!"
            )


def test_normalize_entry_extra_fields_sanitization():
    """Extra malicious or unneeded fields must be stripped from the normalized dictionary."""
    malicious_payload = {
        "id": 100,
        "room": "https://example.com/live",
        "room_name": "live_stream",
        "started_at": "2026-10-08T21:00:00",
        "duration_seconds": 120,
        "log_file": "C:/logs/stream.log",
        "__proto__": "polluted",
        "injection": "DROP TABLE downloads;",
        "nested_garbage": {"a": [1, 2, 3]},
    }
    normalized = settings._normalize_completed_download_entry(malicious_payload)
    assert normalized is not None
    assert "__proto__" not in normalized
    assert "injection" not in normalized
    assert "nested_garbage" not in normalized
    expected_keys = {
        "id", "room", "room_name", "source_type", "state", "returncode",
        "kept", "size_bytes", "speed_bytes_per_sec", "output_file",
        "log_file", "duration_seconds", "started_at", "ended_at",
    }
    assert set(normalized.keys()) == expected_keys


def test_normalize_entry_state_and_returncode_fallbacks():
    """State and returncode must have robust fallbacks for invalid or mixed values."""
    base = {
        "id": 1,
        "room": "room",
        "room_name": "room",
        "started_at": "2026-10-08T20:00:00",
    }

    # Case folding on valid states
    res_finished = settings._normalize_completed_download_entry(dict(base, state="FINISHED"))
    assert res_finished["state"] == "finished"
    assert res_finished["returncode"] == 0

    res_stopped = settings._normalize_completed_download_entry(dict(base, state="Stopped"))
    assert res_stopped["state"] == "stopped"

    res_error = settings._normalize_completed_download_entry(dict(base, state="ERROR"))
    assert res_error["state"] == "error"
    assert res_error["returncode"] == 1

    # Invalid state defaults to finished
    res_unknown = settings._normalize_completed_download_entry(dict(base, state="running_in_progress"))
    assert res_unknown["state"] == "finished"


def test_normalize_entry_negative_size_bytes_clamped():
    """Negative size_bytes must be clamped to 0."""
    entry = {
        "id": 1,
        "room": "room",
        "room_name": "room",
        "started_at": "2026-10-08T20:00:00",
        "size_bytes": -99999,
    }
    res = settings._normalize_completed_download_entry(entry)
    assert res is not None
    assert res["size_bytes"] == 0


# ==============================================================================
# DIMENSION 4: Disk Persistence & Corrupted File Resilience
# ==============================================================================

def test_load_history_missing_file_returns_empty_list(tmp_path):
    """Missing .download_history.json must return [] without raising."""
    non_existent = tmp_path / "does_not_exist.json"
    with patch.object(settings, "DOWNLOAD_HISTORY_CONFIG", non_existent):
        assert settings.load_completed_download_history() == []


def test_load_history_empty_file_returns_empty_list(tmp_path):
    """Empty (0-byte) file must return [] without raising."""
    empty_file = tmp_path / "empty.json"
    empty_file.write_text("", encoding="utf-8")
    with patch.object(settings, "DOWNLOAD_HISTORY_CONFIG", empty_file):
        assert settings.load_completed_download_history() == []


@pytest.mark.parametrize(
    "corrupt_content",
    [
        "{ incomplete json",
        "not json at all",
        "<html><body>404 Not Found</body></html>",
        "NaN",
        "undefined",
        "null",
        "true",
        "12345",
        '"just a string"',
        '{"id": 1, "room": "single_dict_instead_of_list"}',
    ],
)
def test_load_history_corrupt_json_payloads(tmp_path, corrupt_content):
    """Corrupted JSON syntax or non-list root structure must return []."""
    cfg = tmp_path / "corrupt.json"
    cfg.write_text(corrupt_content, encoding="utf-8")
    with patch.object(settings, "DOWNLOAD_HISTORY_CONFIG", cfg):
        assert settings.load_completed_download_history() == []


def test_load_history_non_utf8_binary_corruption(tmp_path):
    """EMPIRICAL STRESS: Tests behavior when history file contains invalid non-UTF-8 bytes.
    
    If read_text(encoding='utf-8') only catches FileNotFoundError, invalid binary data raises UnicodeDecodeError.
    """
    cfg = tmp_path / "binary_junk.json"
    cfg.write_bytes(b"\xff\xfe\x00\x00\xde\xad\xbe\xef")
    with patch.object(settings, "DOWNLOAD_HISTORY_CONFIG", cfg):
        try:
            res = settings.load_completed_download_history()
            assert res == []
        except UnicodeDecodeError:
            pytest.fail(
                "VULNERABILITY CONFIRMED: load_completed_download_history raises unhandled UnicodeDecodeError "
                "when .download_history.json contains non-UTF-8 corrupted bytes!"
            )


def test_load_history_mixed_corrupt_and_valid_array_items(tmp_path):
    """A list containing a mix of corrupted items, None, non-dicts, and valid entries must extract valid items."""
    cfg = tmp_path / "mixed.json"
    payload = [
        None,
        "string_junk",
        1234,
        {},
        {"corrupted": "missing mandatory fields"},
        {
            "id": 99,
            "room": "https://example.com/valid",
            "room_name": "valid_stream",
            "started_at": "2026-10-08T22:00:00",
            "duration_seconds": 180.5,
            "log_file": str(tmp_path / "stream.log"),
        },
        [],
        [1, 2, 3],
    ]
    cfg.write_text(json.dumps(payload), encoding="utf-8")
    with patch.object(settings, "DOWNLOAD_HISTORY_CONFIG", cfg):
        loaded = settings.load_completed_download_history()
        assert len(loaded) == 1
        assert loaded[0]["id"] == 99
        assert loaded[0]["duration_seconds"] == 180.5
        assert loaded[0]["log_file"] == str(tmp_path / "stream.log")


def test_save_history_with_corrupt_items_in_sequence():
    """EMPIRICAL STRESS: Tests save_completed_download_history with None or non-dict items.
    
    Checks if save_completed_download_history crashes when values contains non-Mapping items.
    """
    values = [
        {"id": 1, "room": "r1", "room_name": "rn1", "started_at": "2026-10-08T20:00:00"},
        None,
        "invalid_item",
        {"id": 2, "room": "r2", "room_name": "rn2", "started_at": "2026-10-08T20:00:00"},
    ]
    with tempfile.TemporaryDirectory() as td:
        cfg = Path(td) / "save_test.json"
        with patch.object(settings, "DOWNLOAD_HISTORY_CONFIG", cfg):
            try:
                saved = settings.save_completed_download_history(values)
                assert len(saved) == 2
            except AttributeError:
                pytest.fail(
                    "VULNERABILITY CONFIRMED: save_completed_download_history crashes with AttributeError "
                    "when values sequence contains None or non-Mapping items!"
                )


# ==============================================================================
# DIMENSION 5: Roundtrip Persistence Fidelity & Truncation
# ==============================================================================

def test_roundtrip_persistence_multi_entry_fidelity(tmp_path):
    """Stress tests full JSON serialization and deserialization across diverse entries."""
    cfg = tmp_path / ".download_history.json"
    with patch.object(settings, "DOWNLOAD_HISTORY_CONFIG", cfg):
        entries = [
            {
                "id": 1,
                "room": "https://chaturbate.com/streamer1",
                "room_name": "streamer1",
                "source_type": "HLS-Master",
                "state": "finished",
                "returncode": 0,
                "kept": True,
                "size_bytes": 104857600,
                "output_file": str(tmp_path / "streamer1.mkv"),
                "log_file": str(tmp_path / "streamer1.log"),
                "duration_seconds": 3600.5,
                "started_at": "2026-10-08T18:00:00",
                "ended_at": "2026-10-08T19:00:00",
            },
            {
                "id": 2,
                "room": "https://xhamsterlive.com/streamer2",
                "room_name": "streamer2",
                "source_type": "dl_cb",
                "state": "stopped",
                "returncode": 1,
                "kept": False,
                "size_bytes": 0,
                "output_file": None,
                "log_file": None,
                "duration_seconds": None,
                "started_at": "2026-10-08T19:00:00",
                "ended_at": "2026-10-08T19:01:00",
            },
            {
                "id": 3,
                "room": "https://chaturbate.com/zero_dur",
                "room_name": "zero_dur",
                "source_type": "HLS-Master",
                "state": "error",
                "returncode": 2,
                "kept": False,
                "size_bytes": 500,
                "output_file": str(tmp_path / "zero.mkv"),
                "log_file": str(tmp_path / "zero.log"),
                "duration_seconds": 0,
                "started_at": "2026-10-08T20:00:00",
                "ended_at": "2026-10-08T20:00:01",
            },
        ]

        saved = settings.save_completed_download_history(entries)
        assert len(saved) == 3

        loaded = settings.load_completed_download_history()
        assert loaded == saved

        # Multi-cycle stability test (save(load()) produces identical output)
        saved_again = settings.save_completed_download_history(loaded)
        assert saved_again == loaded

        loaded_again = settings.load_completed_download_history()
        assert loaded_again == loaded


def test_history_max_capacity_truncation(tmp_path):
    """Enforces MAX_COMPLETED_DOWNLOAD_HISTORY limit (200 entries)."""
    cfg = tmp_path / "capacity.json"
    with patch.object(settings, "DOWNLOAD_HISTORY_CONFIG", cfg):
        excessive_entries = [
            {
                "id": i,
                "room": f"https://example.com/room_{i}",
                "room_name": f"room_{i}",
                "started_at": f"2026-10-08T{i % 24:02d}:00:00",
                "duration_seconds": float(i),
                "log_file": str(tmp_path / f"log_{i}.log"),
            }
            for i in range(350)
        ]
        saved = settings.save_completed_download_history(excessive_entries)
        assert len(saved) == settings.MAX_COMPLETED_DOWNLOAD_HISTORY
        assert len(saved) == 200

        loaded = settings.load_completed_download_history()
        assert len(loaded) == settings.MAX_COMPLETED_DOWNLOAD_HISTORY


# ==============================================================================
# DIMENSION 6: Concurrency & Windows File Locking
# ==============================================================================

def test_concurrent_writes_windows_file_locking(tmp_path):
    """EMPIRICAL STRESS: Tests concurrent writes to download history on Windows.
    
    Because save_completed_download_history writes to a static tmp file (.json.tmp)
    and replaces it without locking or per-thread unique filenames, concurrent writes
    trigger Windows PermissionError (WinError 32).
    """
    cfg = tmp_path / "concurrent_history.json"
    with patch.object(settings, "DOWNLOAD_HISTORY_CONFIG", cfg):
        # Baseline initial save
        settings.save_completed_download_history([
            {"id": 0, "room": "r0", "room_name": "rn0", "started_at": "2026-10-08T00:00:00"}
        ])

        exceptions = []

        def worker(thread_id):
            entry = {
                "id": thread_id,
                "room": f"https://example.com/{thread_id}",
                "room_name": f"r{thread_id}",
                "started_at": "2026-10-08T20:00:00",
                "duration_seconds": thread_id * 5.0,
                "log_file": str(tmp_path / f"log_{thread_id}.log"),
            }
            try:
                settings.save_completed_download_history([entry])
            except Exception as e:
                exceptions.append(e)

        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
            futures = [executor.submit(worker, i) for i in range(12)]
            concurrent.futures.wait(futures)

        # After the race, verify the destination file on disk remains valid JSON
        assert cfg.exists()
        loaded = settings.load_completed_download_history()
        assert isinstance(loaded, list)
        assert len(loaded) >= 1

        # Check if Windows file locking triggered PermissionErrors
        perm_errors = [e for e in exceptions if isinstance(e, PermissionError)]
        if perm_errors:
            # Documented empirical behavior on Windows:
            # Concurrent writers clash on the static .json.tmp file path
            print(f"\n[NOTE] Detected {len(perm_errors)} PermissionError instances during concurrent writes on Windows.")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
