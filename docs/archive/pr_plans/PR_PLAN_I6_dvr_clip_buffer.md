PR Plan: I6_dvr_clip_buffer — DVR clip buffer & handoff helper

Summary:
- New module refactor/runtime/dvr_handoff.py with staging/publish API using atomic os.replace and heartbeat helpers.

Subtasks:
1. I6_step1_create_module_api: add DvrBuffer class + API
2. I6_step2_atomic_publish_with_os_replace: implement publish_handoff() using os.replace
3. I6_step3_heartbeat_helpers: heartbeat write/read for recorder<>player
4. I6_step4_docs_and_pycompile: API doc + py_compile

Branch: feat/dvr-handoff
Tests: py_compile + doc examples (manual smoke recommended)
Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>
