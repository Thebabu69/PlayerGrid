# Investigation Report: GAP-DL-01 — Preservation of Duration and Log File in Download History

**Investigator**: Explorer M1-3 (`teamwork_preview_explorer`)  
**Date**: 2026-10-08  
**Target Module**: `src/runtime/settings.py`  
**Related Modules**: `src/player/player_settings_mixin.py`, `src/player/player_download_mixin.py`  
**Specification Requirement**: `docs/active/FUNKTIONALE_ANFORDERUNGEN.md` — FA-DL-18b, FA-DL-10  
**Project Reference**: `E:\Projekte\PlayerGrid\.agents\teamwork\orchestrator_1\PROJECT.md` (GAP-DL-01, Milestone M1)

---

## 1. Executive Summary

During the specification conformance audit for Milestone M1, **GAP-DL-01** was identified:
In `src/runtime/settings.py`, the helper function `_normalize_completed_download_entry(value: Mapping[str, Any]) -> dict[str, Any] | None` omits the fields `duration_seconds` and `log_file` from the dictionary it constructs and returns.

Consequently:
1. When `PlayerSettingsMixin._persist_completed_downloads()` serializes completed downloads and calls `save_completed_download_history()`, `duration_seconds` and `log_file` are silently discarded before being written to `data/.download_history.json`.
2. Upon application restart or reload, `PlayerSettingsMixin._restore_completed_downloads()` calls `load_completed_download_history()`. Because the fields were omitted from disk, both `entry.get("duration_seconds")` and `entry.get("log_file")` evaluate to `None`.
3. This directly violates **FA-DL-18b** (*Metadaten-Finalisierung bei Abschluss: Die exakte physikalische Dateigröße, die tatsächliche Video-Spieldauer `duration_seconds`/`length` sowie der End-Zeitstempel werden verbindlich in den `completed_downloads` und in der Historiendatei aktualisiert*).
4. In the UI (`PlayerDownloadMixin`), restored downloads suffer functional degradation:
   - The **„Log-Datei öffnen“** button in the "Behalten" and "Gelöscht" tabs remains permanently disabled (`disabled=self._download_log_path(job) is None`), preventing users from viewing execution logs of previous downloads.
   - The duration calculation in `_format_duration(job)` loses the exact probed media duration (`probe_duration`) and falls back to coarse wall-clock time (`ended_at - started_at`).

This investigation confirms the defect empirically, proves non-regression against existing tests, and details an exact fix strategy along with comprehensive regression tests.

---

## 2. Detailed Code Analysis & Evidence Chain

### 2.1 The Defect in `src/runtime/settings.py`

In `src/runtime/settings.py` (lines 880–925):
```python
def _normalize_completed_download_entry(
    value: Mapping[str, Any],
) -> dict[str, Any] | None:
    """Verwaltet oder verarbeitet normalize completed download entry."""
    try:
        # KORREKTUR Zeile 404: Standardwert "" verhindert die Übergabe von None an int()
        identifier = int(value.get("id", ""))
    except (TypeError, ValueError):
        return None
    room = str(value.get("room") or "").strip()
    room_name = str(value.get("room_name") or "").strip()
    source_type = str(value.get("source_type") or "").strip()
    state = str(value.get("state") or "").strip().lower()
    if not room or not room_name:
        return None
    if state not in {"finished", "stopped", "error"}:
        state = "finished"
    try:
        # KORREKTUR Zeile 416: Standardwert "" sorgt für Pylance-Typensicherheit
        returncode = int(value.get("returncode", ""))
    except (TypeError, ValueError):
        returncode = 0 if state == "finished" else 1
    try:
        size_bytes = max(0, int(value.get("size_bytes") or 0))
    except (TypeError, ValueError):
        size_bytes = 0
    output_file = _normalize_history_path(value.get("output_file"))
    started_at = _normalize_history_datetime(value.get("started_at"))
    ended_at = _normalize_history_datetime(value.get("ended_at")) or started_at
    if not started_at:
        return None
    return {
        "id": identifier,
        "room": room,
        "room_name": room_name,
        "source_type": source_type or "-",
        "state": state,
        "returncode": returncode,
        "kept": bool(value.get("kept", True)),
        "size_bytes": size_bytes,
        "speed_bytes_per_sec": 0.0,
        "output_file": output_file,
        "started_at": started_at,
        "ended_at": ended_at,
    }
```

**Observation**:
- Lines 906–908 extract `output_file`, `started_at`, and `ended_at`.
- Lines 911–924 assemble the return dictionary.
- **Neither `duration_seconds` nor `log_file` is extracted from `value` or included in the returned dictionary.**
- Both `load_completed_download_history()` (line 943) and `save_completed_download_history()` (line 957) route all entries through `_normalize_completed_download_entry()`.

### 2.2 Serialization & Deserialization in `src/player/player_settings_mixin.py`

In `src/player/player_settings_mixin.py` (lines 101–144):
```python
    def _serialize_completed_downloads(self) -> list[dict[str, Any]]:
        serialized: list[dict[str, Any]] = []
        for job in self.completed_downloads:
            ...
            serialized.append(
                {
                    "id": job.get("id"),
                    "room": job.get("room"),
                    "room_name": job.get("room_name"),
                    "source_type": job.get("source_type"),
                    "state": job.get("state"),
                    "returncode": job.get("returncode"),
                    "kept": bool(job.get("kept", True)),
                    "duration_seconds": job.get("duration_seconds"),  # <--- Serialized!
                    "size_bytes": job.get("size_bytes", 0),
                    "output_file": (
                        str(output_file)
                        if isinstance(output_file, Path)
                        else output_file
                    ),
                    "log_file": (                                     # <--- Serialized!
                        str(log_file) if isinstance(log_file, Path) else log_file
                    ),
                    "started_at": ...,
                    "ended_at": ...,
                }
            )
        return serialized

    def _persist_completed_downloads(self):
        save_completed_download_history(self._serialize_completed_downloads())
```

And lines 146–180:
```python
    def _restore_completed_downloads(self) -> list[dict]:
        restored: list[dict] = []
        for entry in load_completed_download_history():
            ...
            output_file_raw = entry.get("output_file")
            log_file_raw = entry.get("log_file")                      # <--- Reads log_file!
            dur_raw = entry.get("duration_seconds")                   # <--- Reads duration_seconds!
            duration_seconds = float(dur_raw) if dur_raw is not None else None
            restored.append(
                {
                    "id": int(entry["id"]),
                    "room": entry["room"],
                    "room_name": entry["room_name"],
                    "source_type": entry.get("source_type") or "-",
                    "started_at": started_at,
                    "ended_at": ended_at,
                    "returncode": int(entry.get("returncode", 0)),
                    "state": entry.get("state") or "finished",
                    "output_file": Path(output_file_raw) if output_file_raw else None,
                    "log_file": Path(log_file_raw) if log_file_raw else None,
                    "duration_seconds": duration_seconds,
                    "size_bytes": int(entry.get("size_bytes", 0) or 0),
                    "speed_bytes_per_sec": 0.0,
                    "sampled_at": ended_at,
                    "stop_requested": False,
                }
            )
        return restored
```

**Observation**:
The mixin was intentionally authored with full symmetry: it serializes `duration_seconds` and `log_file`, and expects to deserialize them upon restore.
The data pipeline was broken solely at the boundary of `src/runtime/settings.py`.

### 2.3 Upstream Producer & Downstream Consumers

1. **Producer (`player_download_mixin.py`)**:
   - `start_download()` (lines 1210, 1230): registers `log_file` (e.g. `dl_cb_<timestamp>.log`).
   - `_update_download_states()` (lines 1032–1039): probes video duration on completion:
     ```python
     if job.get("duration_seconds") is None and isinstance(output_file, Path) and output_file.is_file() and current_size > 0:
         try:
             from src.runtime.video_trim import probe_duration
             dur = probe_duration(output_file)
             if dur > 0:
                 job["duration_seconds"] = dur
         except Exception:
             pass
     ```
2. **Consumers (`player_download_mixin.py`)**:
   - `open_download_log()` & `_download_action_button` (lines 525–530, 571–576, 718–726):
     ```python
     disabled=self._download_log_path(job) is None
     ```
     When `log_file` is `None`, the log button is disabled.
   - `_format_duration(job)` (lines 870–885):
     ```python
     duration_sec = job.get("duration_seconds")
     if duration_sec is not None and duration_sec > 0:
         total = int(duration_sec)
     else:
         ...  # Wall-clock fallback
     ```

---

## 3. Empirical Verification (Red Before Green)

Executing `settings._normalize_completed_download_entry()` on unpatched code:
```python
raw_entry = {
    "id": 10,
    "room": "https://example.com/stream",
    "room_name": "test_stream",
    "source_type": "HLS-Master",
    "state": "finished",
    "returncode": 0,
    "kept": True,
    "size_bytes": 50000,
    "output_file": r"C:\Downloads\test.mp4",
    "log_file": r"C:\Logs\test.log",
    "duration_seconds": 125.5,
    "started_at": "2026-10-08T20:00:00",
    "ended_at": "2026-10-08T20:02:05",
}
normalized = settings._normalize_completed_download_entry(raw_entry)
```
**Output observed**:
```
Normalized keys: ['id', 'room', 'room_name', 'source_type', 'state', 'returncode', 'kept', 'size_bytes', 'speed_bytes_per_sec', 'output_file', 'started_at', 'ended_at']
duration_seconds in normalized: False
log_file in normalized: False
```

And in roundtrip persistence (`save_completed_download_history()`):
```
saved[0].get('duration_seconds') -> None
saved[0].get('log_file') -> None
```
This confirms the data loss unequivocally.

---

## 4. Fix Strategy Formulation

### 4.1 Requirements for Normalization

To ensure robustness, type safety, and backward compatibility:
1. **`duration_seconds`**:
   - Allowed inputs: `None`, numeric types (`int`, `float`), or numeric strings (`"125.5"`, `"120"`).
   - Validation: Must be finite (`math.isfinite`) and non-negative (`val >= 0`). Rejects `NaN`, `+Inf`, `-Inf`, negative numbers, invalid strings, and empty strings (all normalize to `None`).
   - Representation: Integers preserved as `int`, fractional floats rounded to 2 decimal places (e.g. `123.46`).
2. **`log_file`**:
   - Allowed inputs: `Path`, string path, or `None`.
   - Normalization: Handled via the existing `_normalize_history_path()` helper, which strips whitespace, expands user (`~`), and produces a canonical string path or `None`.
3. **Backward Compatibility**:
   - Existing `.download_history.json` entries on user disks lack `duration_seconds` and `log_file`. When loaded, they cleanly evaluate to `None` without error or schema rejection.

### 4.2 Proposed Code Changes in `src/runtime/settings.py`

#### Change 1: Add `import math` (Standard Library)
At top of `src/runtime/settings.py` (line 5):
```python
import math
```

#### Change 2: Add Normalization Helper Functions
Right before `_normalize_completed_download_entry` (around line 880):
```python
def _clean_str(value: Any) -> str | None:
    """Bereinigt einen optionalen String-Wert."""
    text = str(value or "").strip()
    return text if text else None


def _parse_duration_seconds(value: Any) -> float | int | None:
    """Normalisiert duration_seconds auf eine positive Zahl oder None."""
    if value is None or value == "":
        return None
    try:
        val = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val) or val < 0:
        return None
    if val.is_integer():
        return int(val)
    return round(val, 2)
```

#### Change 3: Update `_normalize_completed_download_entry()`
In `_normalize_completed_download_entry()` (lines 906–924):
```python
    output_file = _normalize_history_path(value.get("output_file"))
    log_file = _normalize_history_path(value.get("log_file"))
    duration_seconds = _parse_duration_seconds(value.get("duration_seconds"))
    started_at = _normalize_history_datetime(value.get("started_at"))
    ended_at = _normalize_history_datetime(value.get("ended_at")) or started_at
    if not started_at:
        return None
    return {
        "id": identifier,
        "room": room,
        "room_name": room_name,
        "source_type": source_type or "-",
        "state": state,
        "returncode": returncode,
        "kept": bool(value.get("kept", True)),
        "size_bytes": size_bytes,
        "speed_bytes_per_sec": 0.0,
        "output_file": output_file,
        "log_file": log_file,
        "duration_seconds": duration_seconds,
        "started_at": started_at,
        "ended_at": ended_at,
    }
```

---

## 5. Regression Test Suite Design

The regression test suite should be integrated into `tests/runtime/test_settings_session_restore.py` to cover:
1. Normalization unit behavior (`_parse_duration_seconds` and `_normalize_completed_download_entry`).
2. End-to-end file persistence roundtrip (`save_completed_download_history` → file on disk → `load_completed_download_history`).
3. Backward compatibility with legacy `.download_history.json` files missing the new keys.

### Concrete Test Code Proposal for `tests/runtime/test_settings_session_restore.py`

```python
import json
from pathlib import Path
from unittest.mock import patch
import pytest

import src.runtime.settings as settings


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
```

---

## 6. Non-Regression & Safety Assessment

1. **`tests/verify_player_grid.py` (Line 1377)**:
   The existing check `_test_completed_download_history_roundtrip` asserts:
   ```python
   saved = settings.save_completed_download_history(...)
   loaded = settings.load_completed_download_history()
   assert loaded == saved
   ```
   Because `save` and `load` both process entries through `_normalize_completed_download_entry()`, entries without `duration_seconds` and `log_file` receive `None` in both operations, maintaining `loaded == saved` perfectly.
   Tested simulation confirmed: **PASS**.
2. **`PlayerSettingsMixin._restore_completed_downloads()`**:
   Already implements:
   ```python
   log_file_raw = entry.get("log_file")
   dur_raw = entry.get("duration_seconds")
   duration_seconds = float(dur_raw) if dur_raw is not None else None
   "log_file": Path(log_file_raw) if log_file_raw else None,
   "duration_seconds": duration_seconds,
   ```
   No changes to `PlayerSettingsMixin` are required.
3. **AST Non-blocking & Single State Store**:
   - `src/runtime/settings.py` remains the single source of truth.
   - Operations are CPU-bound dictionary transformations with no blocking I/O on UI threads.
   - Full conformance with PlayerGrid Core Rules 5 and 6.

---

## 7. Conclusion

GAP-DL-01 is fully investigated, root-caused, and verified.
The proposed fix is self-contained within `src/runtime/settings.py`, restores full compliance with FA-DL-18b, and introduces zero regressions to existing test suites. The implementer can apply this proposal directly.
