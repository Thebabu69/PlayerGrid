# Task Assignment: Survey Spec Miner 2 (Bereich B & E)

**Your Working Directory**: `E:\Projekte\PlayerGrid\.agents\teamwork\spec_miner_survey_2`
**Your Role**: teamwork_preview_spec_miner
**Authoritative User Request**: `E:\Projekte\PlayerGrid\.agents\teamwork\ORIGINAL_REQUEST.md` (You MUST read this first!)

## Objective
Survey and extract the exhaustive specification and feature inventory for:
- Bereich B: Download & Aufnahme (FA-DL-01 bis FA-DL-24)
- Bereich E: Querschnitt & Non-blocking (FA-QS-01 bis FA-QS-09)

## Primary Sources
1. `E:\Projekte\PlayerGrid\.agents\teamwork\ORIGINAL_REQUEST.md`
2. `E:\Projekte\PlayerGrid\docs\active\FUNKTIONALE_ANFORDERUNGEN.md`
3. `E:\Projekte\PlayerGrid\docs\active\UMSETZUNGSPLAN.md`
4. Codebase in `src/download/`, `src/runtime/`, `src/ui/player_download_mixin.py`, `src/ui/player_state_mixin.py`, etc.
5. Settings file `src/runtime/settings.py` (verify DEFAULT_APP_SETTINGS and normalize_app_settings())

## Deliverables
Write a structured report to `E:\Projekte\PlayerGrid\.agents\teamwork\spec_miner_survey_2\report.md` containing:
1. Complete list of all features FA-DL-01 .. FA-DL-24 and FA-QS-01 .. FA-QS-09.
2. For each feature: description, required behavior, inputs/outputs, edge cases (e.g. atomic writes, canonical room keys, duplicate recorder prevention, disk deletion of .mkv/.part*, batch close dialog), error handling.
3. Settings integrity checks & AST non-blocking UI rules.
4. Current implementation mapping in `src/` and any discrepancies/gaps detected.
5. Recommendations for milestone boundaries and interface contracts.
Write `handoff.md` and send a completion message to parent when done.

## 2026-10-08T20:58:37Z
SURVEY OBJECTIVE:
Map the full specification and feature inventory for:
- Bereich B: Download & Aufnahme (FA-DL-01 bis FA-DL-24)
- Bereich E: Querschnitt & Non-blocking (FA-QS-01 bis FA-QS-09)

Consult docs/active/FUNKTIONALE_ANFORDERUNGEN.md, docs/active/UMSETZUNGSPLAN.md, and source code under src/download/, src/runtime/, src/ui/. Check settings.py integrity and non-blocking rules.
Enumerate every single requirement, required behavior, inputs, outputs, edge cases (atomic writes, disk deletion, recorder singleton per canonical room key, batch close dialog), and map against current implementation in src/ to identify any gaps.
Write your full report to E:\Projekte\PlayerGrid\.agents\teamwork\spec_miner_survey_2\report.md.
Write handoff.md in your working directory and notify parent via send_message with a concise summary.

