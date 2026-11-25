---
name: run-headless-checks
description: Selects proportionate PlayerGrid verification; runs the canonical four-checkpoint suite when the scope calls for it.
---

# Run Headless Checks Skill

Use targeted checks for localized changes. Run the canonical suite for broad or
cross-cutting changes, release verification, or when the user explicitly asks
for it. Do not treat this skill as a reason to run the full suite for every
small change.

## Instructions

1. Select the smallest check that covers the changed behavior:
   - Documentation or skill-only changes: inspect the diff and run
     `git diff --check`; no application tests are needed.
   - Localized code changes: run the relevant focused test or verifier and a
     syntax/API check when applicable.
   - UI changes: verify the user-visible result; Roomcards Web UI changes need
     the real Playwright verifier.
   - Broad/shared behavior, release verification, or explicit user request:
     execute the canonical suite from the repository root:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\tests\run_headless_checks.ps1
   ```

2. When running the canonical suite, verify all 4 checkpoints:
   - `CHECKPOINT PASS: pytest`
   - `CHECKPOINT PASS: Flet API`
   - `CHECKPOINT PASS: PlayerGrid headless verification`
   - `CHECKPOINT PASS: Roomcards Web UI / Playwright`
3. Inspect `tests/last_headless_run.log` if any checkpoint fails. Do not
   describe collection, skipped checks, or an incomplete run as a full pass.
4. Report the exact command and result, including relevant skips and platform
   boundaries.
