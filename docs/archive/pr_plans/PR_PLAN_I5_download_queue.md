PR Plan: I5_download_queue — Persistent download queue

Summary:
- Add JSON-backed download queue in refactor/runtime/settings.py
- Enqueue conflicting downloads; process queue in refresh loop

Subtasks:
1. I5_step1_add_queue_persistence: implement load/save queue helpers
2. I5_step2_enqueue_on_conflict: modify download start flow to enqueue
3. I5_step3_processing_in_refresh_loop: dequeue and start when slot available
4. I5_step4_tests: unit tests + py_compile

Branch: feat/download-queue
Tests: py_compile + simulated enqueue/dequeue test
Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>
