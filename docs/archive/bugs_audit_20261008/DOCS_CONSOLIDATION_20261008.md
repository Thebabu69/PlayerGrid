Kurzbefund zur Konsolidierung (2026-10-08)

Zusammenfassung
- "Sanftes Stoppen" (q an ffmpeg / SIGTERM) + harter Fallback (taskkill /T /F) ist als Policy spezifiziert:
  - docs/active/UMSETZUNGSPLAN.md enthält die Formulierung und ist auf "☑" gesetzt.
  - FUNKTIONALE_ANFORDERUNGEN.md referenziert FA-DL-09 (Beenden aller Worker / Prozessbäume).
- Implementierung und Test:
  - Code nutzt sowohl sanftes Stoppen als auch taskkill-Fallback (z.B. src/player/player_state_mixin.py, src/runtime/dl_cb.py, src/player/download_jobs.py, src/roomcards/web_launcher.py).
  - Es existiert ein automatischer Test: tests/test_terminate_process_tree.py prüft graceful stdin‑'q' und das harte Kill; Test ist Windows‑orientiert und nutzt Dummy‑Prozesse.

Risiko / Status
- Automatisierte Tests sind grün (Dummy/Windows). Das echte Szenario mit echtem ffmpeg/yt-dlp wurde noch nicht manuell verifiziert — echtes Risiko für "Waisen" besteht bis zu dieser manuellen Abnahme.
- Einige Archiv‑Artefakte (REUSABLE_VERIFICATION_PLAYBOOK.md, VERIFICATION_MATRIX.md, IMPROVEMENT_GUIDE.md u.a.) liegen noch unter docs/archive/pre_consolidation_20261008 und sind nicht aktiv verlinkt.
- TODO_COPILOT_RUNBOOK.md und TODO.md referenzieren `taskkill /T /F` an einigen Stellen; das ist konsistent mit der Zwei‑Stufen‑Policy, aber die explizite Akzeptanzbedingung (Manuell: keine ffmpeg.exe nach App‑Beenden) fehlt als einzelner, leicht findbarer Akzeptanzpunkt.

Empfehlungen / Nächste Schritte (nur Docs, keine Codeänderung)
1) Acceptance‑Criteria in docs/active/FUNKTIONALE_ANFORDERUNGEN.md oder UMSETZUNGSPLAN.md um einen klaren, sichtbaren Nachweis ergänzen, z.B.:
   - "Manuelle Abnahme: Nach App‑Beenden keine ffmpeg.exe oder --run-recorder Prozesse im Task‑Manager; zuletzt beendete Aufnahmen sind spielbar und enthalten korrekte size_bytes/duration/ended_at."
2) Verschiebe oder verlinke die relevanten Verifikations‑Artefakte aus docs/archive/pre_consolidation_20261008 nach docs/active/archive/ (nur Kopie/Link) — damit Runbook und Playbook leicht auffindbar sind.
3) Ergänze in der Testbeschreibung (tests/test_terminate_process_tree.py) einen klaren Kommentar: "Automatischer Dummy‑Test ≠ echte Akzeptanz. Manuelle Abnahme erforderlich: see UMSETZUNGSPLAN 'Schritt 3' checklist." 
4) Führe die manuelle Abnahme durch (siehe Checkliste unten) und dokumentiere Ergebnis in docs/active/ (bei Erfolg: markiere FA-DL-09 endgültig als verifiziert).

Manuelle Abnahme‑Checkliste (empfohlen)
- Start: mindestens 2 Recorder mit echtem ffmpeg‑Worker (nicht Dummy) starten.
- Aktion: App sauber beenden (Dateimenü → Beenden / Fenster X) während Aufnahmen laufen.
- Erwartung:
  - Keine ffmpeg.exe Prozesse im Task‑Manager nach 5 s (oder nach Timeout + taskkill).
  - Beendete Aufnahme ist abspielbar; size_bytes > 0; duration stimmt; ended_at gesetzt.
  - Keine Daten‑Korruption (vollständige Datei, ffprobe validiert).
- Ergebnis/Dokumentation: Screenshot Task‑Manager, ffprobe-Ausgabe, Vermerk in docs/active/RECENT_CHANGES.md

Fazit
- Policy und Tests sind vorhanden, aber die letzte Meile (manuelle Akzeptanz gegen echte ffmpeg‑Läufe) fehlt. Wenn du willst, füge ich diese Akzeptanzkriterien direkt in FUNKTIONALE_ANFORDERUNGEN.md und lege eine Kopie des Verification‑Playbooks in docs/active/archive/ an (nur docs, keine Codeänderungen).