# PR: rcw1 — Claude deliverables: web API, dev server, agent specs, PR body

## Summary

This pull request collects all Claude-agent deliverables for the `rcw1/hybrid-roomcards` sprint:

1. **Flask REST API** (`refactor/roomcards/web_api.py`) — three endpoints that expose Chaturbate
   room-listing, room-open handoff, and download-directory queries to the PyWebView front-end.
2. **`ROOMCARDS_INBOX_FILE` constant + `write_inbox_request` helper**
   (`refactor/runtime/settings.py`) — atomic JSON-inbox writer used by the API for
   Roomcards→Player handoff.
3. **Hybrid architecture plan** (`docs/plan_rcw1_hybrid_architecture.md`) — design document
   describing the Flet+PyWebView hybrid model.
4. **Dev hot-reload helper** (`refactor/roomcards/dev_server.py`) — lightweight Flask dev server
   that watches `refactor/roomcards/web_ui/` for HTML/CSS/JS changes and touches a reload-flag
   file; uses `watchdog` when installed, falls back to polling otherwise.
5. **Dev hot-reload guide** (`docs/dev_hotreload.md`) — step-by-step instructions for running
   the dev server and integrating reload events with a PyWebView window.
6. **Agent YAML specs** (`docs/agent_backend.yaml`, `docs/agent_docs.yaml`,
   `docs/agent_frontend.yaml`, `docs/agent_player.yaml`, `docs/agent_qa.yaml`) — per-agent
   capability and constraint definitions used by the multi-agent orchestration plan.
7. **Sourcery dry-run docs** (`docs/SOURCERY_DRY_RUN_INSTRUCTIONS.md`,
   `docs/SOURCERY_DRY_RUN_REPORT.md`, `.sourcery.yaml`) — instructions and report template
   for the Sourcery automated refactoring dry-run.
8. **Developer reference** (`docs/DEVELOPER.md`) — condensed developer quick-reference extracted
   from `CLAUDE.md` and `refactor/docs/`.
9. **This PR body** (`docs/PR_RCW1_CLAUDE_BODY.md`) — detailed PR body and checklists.

> **Note:** `tests/test_web_api.py` (pytest coverage for the Flask endpoints) was authored on the
> sibling branch `rcw1/claude-implementations` and is tracked separately. It is referenced in the
> reviewer checklist as a follow-up merge item.

---

## Changed files

| Path | Type | Description |
|---|---|---|
| `refactor/roomcards/web_api.py` | new | Flask REST API (3 endpoints) |
| `refactor/roomcards/dev_server.py` | new | Dev hot-reload helper (watchdog / polling) |
| `refactor/runtime/settings.py` | modified | `ROOMCARDS_INBOX_FILE` + `write_inbox_request` |
| `docs/plan_rcw1_hybrid_architecture.md` | new | Hybrid Flet+PyWebView architecture plan |
| `docs/dev_hotreload.md` | new | Dev server usage guide |
| `docs/DEVELOPER.md` | new | Developer quick-reference |
| `docs/agent_backend.yaml` | new | Backend agent spec |
| `docs/agent_docs.yaml` | new | Docs agent spec |
| `docs/agent_frontend.yaml` | new | Frontend agent spec |
| `docs/agent_player.yaml` | new | Player agent spec |
| `docs/agent_qa.yaml` | new | QA agent spec |
| `docs/SOURCERY_DRY_RUN_INSTRUCTIONS.md` | new | Sourcery dry-run instructions |
| `docs/SOURCERY_DRY_RUN_REPORT.md` | new | Sourcery dry-run report template |
| `.sourcery.yaml` | new | Sourcery configuration |
| `docs/PR_RCW1_CLAUDE_BODY.md` | new/updated | This PR body and checklists |

---

## Testing instructions

### 1. Syntax-check all Claude-modified Python files

```powershell
python -m py_compile `
  refactor/roomcards/web_api.py `
  refactor/roomcards/dev_server.py `
  refactor/runtime/settings.py
```

Expected output: no errors, exit code 0.

### 2. Run the Flask endpoint unit tests (from sibling branch — follow-up)

Once `tests/test_web_api.py` is merged from `rcw1/claude-implementations`:

```powershell
py -3 -m pytest -q tests/test_web_api.py
```

Tests use mocks and a temporary directory — no network access required. Expected: all green.

### 3. Start the dev server for interactive UI development

```powershell
# from repository root
python -m refactor.roomcards.dev_server
```

Expected console output:
```
[dev_server] Flask app started at http://127.0.0.1:8765
[dev_server] Watching refactor\roomcards\web_ui with watchdog
```
(or the polling fallback message if `watchdog` is not installed)

Open `http://127.0.0.1:8765/api/download-dir` in a browser — should return JSON with a `path` key.

### 4. Run the full headless verification suite

```powershell
python .\alt\archive\_verify_player_grid.py
```

This suite mocks Flet/Flet-Video and covers player-grid logic, roomcards flows, download
strategy, and hidden worker flags. No regressions should be introduced by these Claude changes
(they are additive / documentation only).

### 5. Verify inbox handoff (manual smoke)

```powershell
# Start main player app
powershell -ExecutionPolicy Bypass -File .\start_player_app.ps1

# In a second terminal, POST to the API
Invoke-RestMethod -Method POST -Uri http://127.0.0.1:8765/api/open-room `
  -ContentType application/json `
  -Body '{"room": "https://chaturbate.com/example/", "action": "open"}'
```

Expected: response `{"status": "ok"}` and inbox file written next to the app sidecar path.

---

## Reviewer checklist

- [ ] **API contract** — Verify the three endpoints (`GET /api/rooms`, `POST /api/open-room`,
  `GET /api/download-dir`) return the JSON shapes documented in `web_api.py` docstrings.
  Confirm error responses use appropriate HTTP status codes (400 for bad input, 500 for upstream
  errors).
- [ ] **Inbox atomicity** — Review `write_inbox_request` in `web_api.py` and confirm it uses a
  `.tmp` → `replace()` pattern to avoid partial writes visible to the reader process.
- [ ] **Tests (follow-up)** — Confirm `tests/test_web_api.py` from `rcw1/claude-implementations`
  is queued for merge. Verify that tests cover all three endpoints, use `unittest.mock` / `tmp_path`
  fixtures, and require no network access.
- [ ] **Dev hot-reload helper** — Review `refactor/roomcards/dev_server.py`: confirm Flask is
  started with `use_reloader=False` (no duplicate watchers), `watchdog` import is inside a
  try/except so the polling fallback works without extra deps, and the reload flag path is
  deterministic relative to the package root.
- [ ] **Dev docs** — Confirm `docs/dev_hotreload.md` is accurate: setup steps, expected console
  output, PyWebView integration note, and flag-polling pattern all match the actual implementation.
- [ ] **Agent specs** — Verify `docs/agent_*.yaml` files list correct `inputs`, `outputs`,
  `constraints`, and `estimate` fields consistent with the `docs/TODO_COPILOT_RUNBOOK.md` roadmap.
- [ ] **No legacy-file edits** — Confirm no root-level legacy Python files (`alt/*.py`) were
  modified. All changes should be in `refactor/`, `docs/`, or repository-config files.
- [ ] **German UI copy preserved** — No changes touch user-visible German strings in
  `refactor/player/` or `refactor/roomcards/`.

---

## Merge checklist

- [ ] CI green (all workflow checks passing)
- [ ] Headless verifier passes locally (`python .\alt\archive\_verify_player_grid.py`)
- [ ] `py_compile` passes on all changed Python files (no syntax errors)
- [ ] `tests/test_web_api.py` unit tests pass (after sibling branch is merged)
- [ ] No unresolved review comments
- [ ] Branch is up to date with `main` (rebase or merge if needed)

---

## Step-by-step manual test plan for reviewers

Follow these steps in order to validate the Claude deliverables end-to-end.

### Step 1 — Checkout and environment setup

```powershell
git checkout rcw1/hybrid-roomcards
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install flask  # if not already in requirements.txt
```

### Step 2 — Syntax verification

```powershell
python -m py_compile refactor/roomcards/web_api.py
python -m py_compile refactor/roomcards/dev_server.py
python -m py_compile refactor/runtime/settings.py
Write-Host "All files compile OK"
```

Expected: no output (no errors), exit code 0.

### Step 3 — API endpoint smoke test

Start the Flask app directly:

```powershell
python -m refactor.roomcards.web_api
```

In a second terminal:

```powershell
# Should return JSON with 'path' key
Invoke-RestMethod http://127.0.0.1:8765/api/download-dir

# Should return 400 (missing 'room')
try {
  Invoke-RestMethod -Method POST -Uri http://127.0.0.1:8765/api/open-room `
    -ContentType application/json -Body '{}'
} catch { $_.Exception.Response.StatusCode }

# Should return 200 and write inbox file
Invoke-RestMethod -Method POST -Uri http://127.0.0.1:8765/api/open-room `
  -ContentType application/json `
  -Body '{"room": "https://chaturbate.com/example/", "action": "open"}'
```

### Step 4 — Dev server hot-reload verification

```powershell
# In terminal 1: start dev server
python -m refactor.roomcards.dev_server

# In terminal 2: touch a web_ui file and observe the reload message
echo "/* test */" >> refactor/roomcards/web_ui/style.css
# Expected in terminal 1:
#   [dev_server] Detected UI change, reload flag updated: ..\.reload_flag
```

Confirm `.reload_flag` timestamp changes after the file edit.

### Step 5 — Headless verifier (no regressions)

```powershell
python .\alt\archive\_verify_player_grid.py
```

All checks should pass. Report any failures as regressions (these changes are additive).

### Step 6 — Unit tests (follow-up, requires `tests/test_web_api.py`)

Once `rcw1/claude-implementations` is merged:

```powershell
py -3 -m pytest -q tests/test_web_api.py
```

Expected: all tests green, no network calls made.

---

## TL;DR copy-paste PR body

> Use the block below as the GitHub PR description when opening the pull request.

---

```
rcw1: Claude deliverables — web API, dev server, agent specs, PR body

## Summary

Collects Claude-agent deliverables for the rcw1/hybrid-roomcards sprint:

- `refactor/roomcards/web_api.py` — Flask REST API (GET /api/rooms, POST /api/open-room, GET /api/download-dir)
- `refactor/roomcards/dev_server.py` — Dev hot-reload helper (watchdog/polling, starts Flask + watches web_ui/)
- `refactor/runtime/settings.py` — Added ROOMCARDS_INBOX_FILE and write_inbox_request (atomic inbox writer)
- `docs/plan_rcw1_hybrid_architecture.md` — Hybrid Flet+PyWebView architecture design doc
- `docs/dev_hotreload.md` — Dev server usage guide
- `docs/DEVELOPER.md` — Condensed developer quick-reference
- `docs/agent_*.yaml` — Per-agent YAML specs (backend, docs, frontend, player, qa)
- `docs/SOURCERY_DRY_RUN_INSTRUCTIONS.md` + `docs/SOURCERY_DRY_RUN_REPORT.md` + `.sourcery.yaml`
- `docs/PR_RCW1_CLAUDE_BODY.md` — Detailed PR body and checklists (this file)

Note: `tests/test_web_api.py` lives on rcw1/claude-implementations and is a follow-up merge item.

## Testing

```powershell
# Syntax check
python -m py_compile refactor/roomcards/web_api.py refactor/roomcards/dev_server.py refactor/runtime/settings.py

# Headless verifier (no regressions)
python .\alt\archive\_verify_player_grid.py

# Unit tests (after sibling branch merged)
py -3 -m pytest -q tests/test_web_api.py

# Start dev server
python -m refactor.roomcards.dev_server
```

## Review checklist
- [ ] API contract correct (JSON shapes, HTTP status codes)
- [ ] Inbox atomicity (tmp→replace pattern)
- [ ] Dev server: use_reloader=False, watchdog fallback works
- [ ] Dev docs accurate
- [ ] Agent YAML specs consistent with runbook
- [ ] No legacy alt/ files edited
- [ ] German UI strings unchanged

## Merge checklist
- [ ] CI green
- [ ] Headless verifier passes
- [ ] py_compile passes on all changed Python files
- [ ] Unit tests pass (after test file merged)
- [ ] No unresolved review comments
```
