---
name: flet-api-check
description: Verifies Flet API compatibility against installed Flet 0.85/0.86 version before making UI changes or fixing deprecated API warnings.
---

# Flet API Check Skill

Use this skill before modifying Flet UI components or fixing Flet API warnings.

## Instructions

1. Run the Flet API validator script:

   ```powershell
   .\.venv\Scripts\python.exe .\tests\check_flet_api.py
   ```

2. Verify that all `ft.*` symbol accesses in `src/` exist in the installed Flet package.
3. Remember:
   - `Page` has no `__slots__`, so misspelled attributes like `on_resized` or `window_width` do not raise an AttributeError at construction.
   - Correct attributes in Flet 0.85/0.86: `page.on_resize`, `page.window.width`, `page.window.height`, `page.services`.
