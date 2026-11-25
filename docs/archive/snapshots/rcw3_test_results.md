RCW3 quick test results

Date: 2026-07-10

Actions:
- Added unit tests for preview_stream: tests/test_rcw3_preview.py, tests/test_rcw3_handoff.py
- Ran tests with PYTHONPATH set to repo root.

Results:
- pytest: 2 passed, 0 failed

Notes:
- Tests are lightweight: they verify JpegStreamer._build_command and PreviewHandoff.prepare & callbacks.
- No external dependencies (ffmpeg) invoked by tests.
