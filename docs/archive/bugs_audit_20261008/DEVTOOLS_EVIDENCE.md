# DevTools Evidence: window-size 400 errors

Evidence: see `docs/img/20261008_webui_window_size_400.png` (DevTools console / Network tab). The Web UI issues many `POST /api/window-size` requests, several returning HTTP 400.

Observed symptoms
- Rapid client-side resize events produce repeated POSTs.
- Some payloads report width < 800 and are rejected by the server with 400.
- Noisy errors in server logs and DevTools, possible hidden side effects.

Recommendation (additive only)
- Client: add 200–300 ms debounce to window-size POST logic and clamp/min-width before sending (e.g. if width < 800, skip or send 800).
- Server: relax strict 400 behavior for borderline sizes (return 204 or clamp) and lower log level for frequent resize events.
- Acceptance: Playwright smoke test that rapidly resizes and asserts no 400 responses appear (see docs/active/ACCEPTANCE_CRITERIA_ADDITIONS.md).

Reference image: docs/img/20261008_webui_window_size_400.png
