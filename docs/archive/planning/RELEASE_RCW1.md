RELEASE RCW1 — Merge & Release Instructions

Status: DRAFT

Overview
This document captures the merge checklist, rollback instructions, and how to run packaged smoke tests for the RCW1 milestone. Use this during the final release window.

Merge checklist
1. Ensure E2E CI and unit test jobs are green for the rcw1 milestone branch (all checks passing).
2. Confirm CHANGELOG.md and docs/RELEASE_RCW1.md are present and reviewed.
3. Verify package/build artifacts can be produced locally: run `powershell -ExecutionPolicy Bypass -File .\build_player_exe.ps1` and confirm `dist\PlayerGrid.exe` is created.
4. Run the headless verification suite: `python .\alt\_verify_player_grid.py` and inspect results.
5. Run packaged self-test (see below) and attach the evidence JSON to the release.
6. Tag the release: `git tag -a vRCW1 -m "RCW1 release"` and push tags: `git push origin vRCW1`.
7. Create GitHub Release from tag and attach `dist\PlayerGrid.exe` and test evidence.

Rollback instructions
- If an issue is discovered post-release:
  1. Immediately create a hotfix branch from the current main: `git checkout -b hotfix/rcw1-rollback`.
  2. If the fix is urgent and cannot be hotfixed quickly, revert the rcw1 merge: `git revert <merge-commit-hash>` and push the revert to main, open a revert PR titled "Revert: RCW1".
  3. If the release was tagged, delete the tag remotely after revert: `git push origin :refs/tags/vRCW1` and locally: `git tag -d vRCW1`.
  4. Notify stake-holders and QA; attach failing evidence and next steps in the revert PR.

Packaged smoke tests (DIST selftest)
- The packaged self-test runs a small smoke test embedded in the packaged exe. It checks roomlist fetch, roomcards-to-player handoff, and the download-dialog start flow.
- Usage (from the repo root or the host where the exe is placed):
  dist\PlayerGrid.exe --run-dist2-selftest --roomlist-url "<roomlist-url>" --master-url "<master-url>" --evidence-file "<path-to-evidence-json>"

Example:
  dist\PlayerGrid.exe --run-dist2-selftest --roomlist-url "https://example.com/roomlist.json" --master-url "https://example.com/master.m3u8" --evidence-file "evidence_rcw1.json"

- After running, open `evidence_rcw1.json` and verify the selftest phases passed. Attach this file to the GitHub release.

Notes & Contact
- If you need assistance, contact the release owner and the QA lead.
- This file is intentionally prescriptive; follow the steps and record evidence at each step.
