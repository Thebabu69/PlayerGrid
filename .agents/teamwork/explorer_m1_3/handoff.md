# Handoff Report: GAP-DL-01 Investigation

**Agent**: Explorer M1-3 (`teamwork_preview_explorer`)  
**Folder**: `E:\Projekte\PlayerGrid\.agents\teamwork\explorer_m1_3`  
**Milestone**: M1 (Core Remediation & Gap Closure)  
**Target Issue**: GAP-DL-01 (`duration_seconds` and `log_file` omitted in `src/runtime/settings.py::_normalize_completed_download_entry`)  
**Handoff Type**: Hard (Investigation complete)

---

## 1. Observation

1. **`src/runtime/settings.py` (lines 911–924)**:
   In `_normalize_completed_download_entry(value: Mapping[str, Any]) -> dict[str, Any] | None`:
   ```python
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
   Neither `"duration_seconds"` nor `"log_file"` is extracted from `value` or included in the returned dictionary.

2. **`src/player/player_settings_mixin.py` (lines 118, 125–127, 160–162, 174–175)**:
   - Serializes `duration_seconds` (`"duration_seconds": job.get("duration_seconds")`) and `log_file` (`"log_file": str(log_file) if isinstance(log_file, Path) else log_file`) into the payload passed to `save_completed_download_history()`.
   - Deserializes them in `_restore_completed_downloads()`:
     ```python
     log_file_raw = entry.get("log_file")
     dur_raw = entry.get("duration_seconds")
     duration_seconds = float(dur_raw) if dur_raw is not None else None
     ...
     "log_file": Path(log_file_raw) if log_file_raw else None,
     "duration_seconds": duration_seconds,
     ```

3. **`src/player/player_download_mixin.py` (lines 527, 573, 718–726, 872–874, 1032–1039)**:
   - `_update_download_states()` probes and attaches `job["duration_seconds"] = dur` upon download completion.
   - `_download_log_path(job)` inspects `job.get("log_file")`; if `None`, the UI action button "Log-Datei öffnen" in the download panel is disabled (`disabled=self._download_log_path(job) is None`).
   - `_format_duration(job)` prioritizes `job.get("duration_seconds")` over wall-clock subtraction (`ended_at - started_at`).

4. **`docs/active/FUNKTIONALE_ANFORDERUNGEN.md` (lines 341–346, FA-DL-18b)**:
   > "Beim Beenden oder Stoppen einer Aufnahme (auch beim Beenden der Anwendung) wird der Job finalisiert. Die exakte physikalische Dateigröße (`size_bytes`), die tatsächliche Video-Spieldauer (`duration_seconds`/`length`) sowie der End-Zeitstempel (`ended_at`) werden verbindlich in den `completed_downloads` und in der Historiendatei aktualisiert und gerendert."

5. **Empirical Reproduction Command**:
   Executed command:
   ```powershell
   .\.venv\Scripts\python.exe -c "
   import src.runtime.settings as settings
   raw = {'id': 1, 'room': 'a', 'room_name': 'b', 'source_type': 'HLS-Master', 'started_at': '2026-10-08T10:00:00', 'log_file': 'C:/Logs/a.log', 'duration_seconds': 120.5}
   res = settings._normalize_completed_download_entry(raw)
   print('duration_seconds:', 'duration_seconds' in res)
   print('log_file:', 'log_file' in res)
   "
   ```
   Verbatim output:
   ```
   duration_seconds: False
   log_file: False
   ```

---

## 2. Logic Chain

1. **Step 1 (Observation 1 & 2)**: `PlayerSettingsMixin` saves completed downloads by passing dictionary entries with `duration_seconds` and `log_file` to `save_completed_download_history()`.
2. **Step 2 (Observation 1)**: `save_completed_download_history()` passes each entry to `_normalize_completed_download_entry()`, which drops `duration_seconds` and `log_file`.
3. **Step 3 (Observation 1 & 4)**: As a result, `.download_history.json` on disk contains neither `duration_seconds` nor `log_file`. This is an explicit breach of FA-DL-18b ("verbindlich in den completed_downloads und in der Historiendatei aktualisiert").
4. **Step 4 (Observation 2 & 3)**: When the application restarts, `PlayerSettingsMixin._restore_completed_downloads()` reads the saved history from `.download_history.json`. Because the fields were discarded, `entry.get("log_file")` and `entry.get("duration_seconds")` evaluate to `None`.
5. **Step 5 (Observation 3)**: For restored downloads from previous sessions, the "Log-Datei öffnen" button is permanently disabled, and `_format_duration(job)` degrades to coarse wall-clock time estimation.
6. **Step 6 (Synthesis)**: Adding `_parse_duration_seconds()` and normalizing `log_file` via `_normalize_history_path()` in `_normalize_completed_download_entry()` restores the data pipeline seamlessly without touching any mixin or altering any other setting.

---

## 3. Caveats

- **Scope boundary**: This investigation is strictly read-only. No source files under `src/` or `tests/` were modified.
- **Legacy Files on Disk**: Previous sessions may already have generated `.download_history.json` files lacking these keys. The proposed normalization helper gracefully returns `None` for missing keys, ensuring full backward compatibility without breaking existing user files.
- **No other caveats**: The root cause, impacts, and remedy are completely localized to `src/runtime/settings.py` and test verification.

---

## 4. Conclusion

- **Assessment**: GAP-DL-01 is a genuine regression/omission in `src/runtime/settings.py::_normalize_completed_download_entry()`.
- **Actionable Remedy**:
  1. In `src/runtime/settings.py`:
     - Add `import math` to standard library imports.
     - Introduce `_clean_str(value: Any) -> str | None` and `_parse_duration_seconds(value: Any) -> float | int | None`.
     - In `_normalize_completed_download_entry()`, extract:
       ```python
       log_file = _normalize_history_path(value.get("log_file"))
       duration_seconds = _parse_duration_seconds(value.get("duration_seconds"))
       ```
       and include `"log_file": log_file` and `"duration_seconds": duration_seconds` in the returned dictionary.
  2. In `tests/runtime/test_settings_session_restore.py`:
     - Append the 4 proposed regression unit tests (`test_normalize_completed_download_entry_preserves_duration_and_log_file`, `test_duration_seconds_normalization_edge_cases`, `test_completed_download_history_roundtrip_preserves_metadata`, and `test_completed_download_history_legacy_backward_compatibility`).

---

## 5. Verification Method

To independently verify the defect and the proposed fix:

1. **Verify Current Defect (Red)**:
   ```powershell
   .\.venv\Scripts\python.exe -c "import src.runtime.settings as s; r = s._normalize_completed_download_entry({'id': 1, 'room': 'r', 'room_name': 'rn', 'started_at': '2026-10-08T10:00:00', 'log_file': 'test.log', 'duration_seconds': 120.0}); assert 'duration_seconds' not in r and 'log_file' not in r; print('Confirmed: Keys missing')"
   ```
2. **Verify Baseline Tests Still Pass**:
   ```powershell
   .\.venv\Scripts\python.exe .\tests\verify_player_grid.py
   .\.venv\Scripts\python.exe -m pytest tests\runtime\test_settings_session_restore.py
   ```
3. **Verify Proposed Fix Strategy (Green)**:
   Apply the changes described in Section 4 of `report.md` and execute:
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests\runtime\test_settings_session_restore.py
   .\.venv\Scripts\python.exe .\tests\verify_player_grid.py
   ```
   **Invalidation condition**: If any existing check in `verify_player_grid.py` fails or if `save_completed_download_history()` drops `duration_seconds` or `log_file`.
