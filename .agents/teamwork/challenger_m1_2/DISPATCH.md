# Task Assignment: Challenger M1-2 (Settings & Download History Normalization Stress Test)

**Your Working Directory**: `E:\Projekte\PlayerGrid\.agents\teamwork\challenger_m1_2`
**Your Role**: teamwork_preview_challenger
**Authoritative User Request**: `E:\Projekte\PlayerGrid\.agents\teamwork\ORIGINAL_REQUEST.md` (You MUST read this first!)
**Project Scope Document**: `E:\Projekte\PlayerGrid\.agents\teamwork\orchestrator_1\PROJECT.md`
**Worker Handoff**: `E:\Projekte\PlayerGrid\.agents\teamwork\worker_m1\handoff.md`

## Objective
Empirically verify and stress-test the correctness and robustness of GAP-DL-01 in `src/runtime/settings.py`:
1. Write a standalone test script/oracle to fuzz and stress-test `_normalize_completed_download_entry()`, `save_completed_download_history()`, and `load_completed_download_history()`.
2. Adversarial inputs:
   - Malformed `duration_seconds`: `NaN`, `+inf`, `-inf`, `-10`, `0`, `0.0`, `"123.45"`, `True`, `False`, `[123]`, `{"a": 1}`, `""`, `None`, extreme values (`1e15`).
   - Malformed `log_file`: huge strings (1MB), unicode, path with spaces/quotes/backslashes, relative vs absolute paths, `None`, empty string, non-strings.
   - Corrupted JSON on disk, missing files, concurrent writes.
   - Roundtrip persistence fidelity: saving entries and reloading them.
3. Run your stress tests using `.\.venv\Scripts\python.exe`.
4. Document findings, test scripts, and verdict (`CONFIRMED CORRECT` or `FAILED`) in `handoff.md`.


## 2026-10-08T21:36:54Z
You are Challenger M1-2.
Your working directory is: E:\Projekte\PlayerGrid\.agents\teamwork\challenger_m1_2
Your task instructions are in: E:\Projekte\PlayerGrid\.agents\teamwork\challenger_m1_2\DISPATCH.md
Authoritative User Request is in: E:\Projekte\PlayerGrid\.agents\teamwork\ORIGINAL_REQUEST.md (You MUST read this first!)
Project Scope is in: E:\Projekte\PlayerGrid\.agents\teamwork\orchestrator_1\PROJECT.md
Worker Handoff is in: E:\Projekte\PlayerGrid\.agents\teamwork\worker_m1\handoff.md

Write adversarial stress tests and fuzzers for GAP-DL-01 (Settings & history normalization: duration_seconds, log_file, boundary values, corrupted data, roundtrip fidelity).
Run stress tests using .\.venv\Scripts\python.exe.
Document results, test scripts, and verdict in handoff.md, then notify parent via send_message.
