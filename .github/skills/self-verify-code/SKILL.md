---
name: self-verify-code
description: 'After producing or modifying code, automatically capture the users explicit requirements and restrictions, then write and run a minimal verification routine with timestamped proof logs. Use when: verifying a fix, validating a feature, confirming a refactor did not break behaviour, proving async logic, proving UI or layout changes, checking layout restrictions, or any time the user says "test it yourself", "prove it works", "run it", "log proof", or "self-test".'
argument-hint: 'What code, behaviour, UI, or layout requirement should be verified?'
---

# Self-Verify Code

After producing code, **immediately** construct and execute a targeted test routine.
The goal is machine-readable proof: timestamped log lines showing actual outcomes, not just "no error".
The verification must cover **all explicit user requirements and restrictions**, including layout or UI constraints when those were part of the request.

---

## When to Use

- After implementing a bug fix — prove the bug path now succeeds
- After adding a feature — exercise every new code path at least once
- After a refactor — assert observable behaviour is unchanged
- After changing a UI or player layout — prove the requested layout restriction still holds
- When the user says "test it yourself", "run a test", "prove it works", "log it", etc.

---

## Procedure

### 0. Capture the User's Exact Requirements

- Extract every explicit requirement the user gave, not just the functional change.
- Extract every explicit restriction the user gave, especially layout, spacing, sizing, ordering, visibility, and interaction constraints.
- Build a short checklist before testing. Example: `must keep 3-column grid`, `must not hide download panel controls`, `must log proof`, `must preserve existing file behaviour`.
- Do not treat unstated assumptions as requirements. Test only what was asked plus the minimal regression surface around it.

### 1. Identify the Testable Surface

- Determine the function(s), class method(s), or UI behaviour changed or created.
- List the **observable outcomes** (return value, side effect, state mutation, log line, file created, etc.).
- Identify the **failure path** as well — what should NOT happen.
- Map each observable outcome back to one explicit user requirement or restriction.

### 2. Choose a Test Strategy

| Code type                       | Strategy                                                                 |
| ------------------------------- | ------------------------------------------------------------------------ |
| Pure function / utility         | Focused test in `tests/` or a temporary test-only script                 |
| Class / stateful object         | Instantiate → call methods → inspect state in a test                     |
| Async coroutine                 | `asyncio.run()` wrapper with event log                                   |
| Subprocess / process management | Spawn a no-op process, verify pid, poll, terminate                       |
| File I/O                        | Write a temp file, read it back, assert content                          |
| UI / Flet / tkinter             | Use headless-compatible logic path or mock the page object               |
| Layout / sizing / placement     | Verify computed dimensions, visibility, order, and constraint invariants |
| Lifecycle / Timing / Worker     | Simulate slow calls (`sleep`/delayed future), `RuntimeError` on destroyed session, duplicate OS events (`focus` + `restore`), or non-zero `subprocess` return codes to prove clean abort/fallback within budget |

### 3. Write the Test Routine

Put reusable regression checks in the existing test suite under `tests/`.
For one-off proof, use a temporary test-only script under `tests/` or the
session workspace. Never add verification blocks or `_verify_*.py` siblings
to production modules under `src/`.

Every explicit user requirement should correspond to at least one named test case. If the user specified a layout restriction, add a layout-focused assertion rather than only testing unrelated logic.

**Template for a test-only verification script:**

Keep this code in a test file or temporary test-only script, never in a
production module. Follow the patterns in `tests/verify_player_grid.py` and
the current workflow in `docs/active/RUNBOOK_REVIEW_AND_TESTING.md`.

```python
# --- SELF-VERIFY BLOCK ---
if __name__ == "__main__":
    import sys, traceback
    from datetime import datetime

    def _log(tag: str, msg: str):
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        line = f"[{ts}] [{tag}] {msg}"
        print(line)
        return line

    _log("START", "self-verify routine initialised")
    _failures: list[str] = []

    # ---- test cases ----
    try:
        # Replace with actual call under test:
        result = <function_under_test>(<args>)
        assert <expected_condition>, f"Expected <X>, got {result!r}"
        _log("PASS", "<description of what passed>")
    except AssertionError as _e:
        _failures.append(str(_e))
        _log("FAIL", str(_e))
    except Exception as _e:
        _failures.append(traceback.format_exc())
        _log("ERROR", traceback.format_exc())

    # ---- summary ----
    if _failures:
        _log("RESULT", f"FAILED — {len(_failures)} failure(s)")
        sys.exit(1)
    else:
        _log("RESULT", "ALL PASS")
        sys.exit(0)
# --- END SELF-VERIFY BLOCK ---
```

### 4. Execute and Capture Output

Run the test file with the project virtual-environment interpreter.
Capture the full stdout. Do NOT hide errors.
If layout restrictions were requested, ensure the output contains PASS/FAIL lines that name those restrictions explicitly.

```
.\.venv\Scripts\python.exe .\tests\test_module.py
```

For pytest-based regression tests:

```
.\.venv\Scripts\python.exe -m pytest .\tests\test_module.py -q
```

Never use a bare `python` command on Windows.

### 5. Evaluate Results

Read every log line produced. Apply these rules:

| Log tag             | Meaning                                     |
| ------------------- | ------------------------------------------- |
| `[PASS]`            | The assertion succeeded — keep it           |
| `[FAIL]`            | An assertion failed — fix the code, re-run  |
| `[ERROR]`           | Unexpected exception — fix the code, re-run |
| `[RESULT] ALL PASS` | All cases verified — report to user         |
| `[RESULT] FAILED`   | Report failures to user with context        |

### 6. Report to the User

Present a concise summary:

```
Self-verify complete:
  ✔ <test case 1 description>   [HH:MM:SS.mmm]
  ✔ <test case 2 description>   [HH:MM:SS.mmm]
  ...
  RESULT: ALL PASS
```

If any failure occurred, show the FAIL/ERROR lines and the proposed fix before re-running.

Also include a brief requirement coverage note such as:

```
Requirement coverage:
    ✔ grid height recalculates when panel opens
    ✔ requested column count remains applied
    ✔ download panel visibility restriction preserved
```

---

## Layout Restrictions

When the user explicitly asks for layout restrictions, treat them as first-class acceptance criteria.

- Verify size constraints: width, height, min/max bounds, slider ranges, aspect ratios
- Verify placement constraints: order of controls, grouping, alignment, visibility when toggled
- Verify state-dependent layout: expanded vs collapsed panels, empty vs populated grids, resized window behaviour
- Verify regression boundaries: unrelated controls should not disappear, overlap, or become inaccessible

For UI-heavy code, prefer testing the pure layout calculations directly. Example targets:

- computed grid height
- number of columns applied to the grid
- download panel total height after slider changes
- visibility state of panels and controls

If a full UI render cannot be executed headlessly, test the layout decision logic and state transitions that produce the rendered layout.

---

## Quality Criteria

- [ ] Every explicit user requirement is listed before testing
- [ ] Every explicit user restriction is either verified directly or called out as not testable in the current environment
- [ ] At least one `[PASS]` line per logical path changed
- [ ] At least one negative-path check (wrong input, missing file, etc.) is included
- [ ] Layout restrictions are verified with named assertions when UI or layout was part of the ask
- [ ] No test passes trivially (e.g., `assert True`)
- [ ] Output includes timestamps from the running code, not fabricated
- [ ] Exit code 0 for all-pass, non-zero for any failure
- [ ] Keep reusable regression tests in `tests/`; remove temporary one-off scripts when finished

---

## Async Variant

When the module uses `asyncio`:

```python
if __name__ == "__main__":
    import asyncio, sys
    from datetime import datetime

    def _log(tag, msg):
        print(f"[{datetime.now().strftime('%H:%M:%S.%f')[:-3]}] [{tag}] {msg}")

    async def _run_tests():
        _log("START", "async self-verify initialised")
        # await the coroutine under test
        result = await <async_function>(<args>)
        assert <condition>, f"got {result!r}"
        _log("PASS", "<description>")
        _log("RESULT", "ALL PASS")

    asyncio.run(_run_tests())
```

---

## Notes

- **Never fabricate log output.** Only report lines actually produced by executing the code.
- **Mock sparingly.** Prefer real objects where possible; only mock I/O that would block (network, GUI event loop).
- For Flet/tkinter apps: extract and test the pure-Python logic layer (calculations, state mutations) independently of the UI framework.
- For layout work: prefer verifying invariants and computed values over brittle pixel-perfect checks unless the user explicitly asked for exact dimensions.
- If a requirement cannot be self-verified with the available runtime, state that clearly and propose the smallest viable manual check.
- Clean up any temp files or spawned processes created during the test.

