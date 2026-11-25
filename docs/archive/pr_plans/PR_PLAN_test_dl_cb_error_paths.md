PR Plan: test/dl-cb-error-paths

Sicherheitsheader: Nur Tests, Mocks und descriptions. Keine echten ffmpeg/yt-dlp runs in CI/tests.

Ziel
- Add tests that cover dl_cb error paths: missing format, ffmpeg missing, IO/write errors

Branch
- test/dl-cb-error-paths

Betroffene Dateien
- tests\test_dl_cb_errors.py
- refactor\runtime\dl_cb.py (for exposing smaller units to mock)
- docs\prompts\test_dl_cb_error_paths.txt

Detaillierte Schritte (für Claude)
1) Branch
   - git checkout -b test/dl-cb-error-paths
2) Tests to add
   - Parametrized pytest cases for these scenarios:
     a) missing format: mock yt-dlp invocation to raise Exception('Requested format is not available') then assert dl_cb handles fallback or returns structured error
     b) ffmpeg missing: mock subprocess.run or ffmpeg wrapper to raise FileNotFoundError -> assert worker marks as failed with returncode and structured log
     c) IO/write error: mock file open/write to raise OSError (errno=28 or permission) -> assert worker catches and sets failed state
   - Use monkeypatch to replace real subprocess/file operations. Assert expected structured logs or return dicts.
3) Verification
   - python -m py_compile tests\test_dl_cb_errors.py refactor\runtime\dl_cb.py
   - PYTHONPATH='.' pytest -q tests\test_dl_cb_errors.py
4) Commit & PR
   - Commit message: "Add dl_cb error-path tests"
   - Co-authored-by trailer
   - PR body: include mapping from real-world log lines (logs/dl_cb_*.log) to simulated exceptions in tests

Akzeptanzkriterien
- All new tests pass locally with mocks
- No network or subprocess calls are performed by tests

Notes
- If dl_cb currently bundles subprocess calls inline, consider small refactor to extract runner function that is easier to mock (add as part of this PR if trivial).
