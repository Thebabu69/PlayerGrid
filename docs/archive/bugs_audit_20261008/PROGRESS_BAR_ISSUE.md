# Player Progress Bar Issue (observed)

Symptom
- Player card progress bar often shows a full bar on creation (value=100) or otherwise displays incorrect initial progress until the first UI refresh.

Evidence
- Code: `src/ui/player_render_mixin.py` creates `ft.Slider(..., value=100)` and relies on later `_update_player_card_progress_ui()` calls to set correct value.
- Behaviour: If UI update is delayed or not immediately triggered, the slider briefly shows 100%.

Impact
- Visual confusion for users; perceived incorrect playback progress.

Recommended acceptance & verification (manual + automated)
1. Manual quick-check:
   - Open app, add a player with a known duration and initial position >0.
   - Confirm the progress bar percentage corresponds to position within 1s of card creation.
2. Automated Red-test (pytest stub):
   - Create a new player card object with duration=120000 ms and position=30000 ms; assert slider.value == 25.0 after creation routines run.
3. Suggested minimal fix (implementation note only):
   - Set slider initial value to 0 and call `_update_player_card_progress_ui(entry)` immediately after card creation.
   - Add unit test to assert expected slider value after build.

Cross-reference: docs/active/ACCEPTANCE_CRITERIA_ADDITIONS.md
