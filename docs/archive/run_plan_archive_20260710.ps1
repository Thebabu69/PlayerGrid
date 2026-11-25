# run_plan_archive.ps1
# Abgeschlossene Schritte — archiviert aus run_plan.ps1
# Alle Commits sind im Branch claude/sleepy-bohr-ezzx75 vorhanden.
#
# A1  cab8963  Add A1 regression: progress-bar detail_status updated after snapshot
# A2  cab8963  Add A2 regression: menu structure tests for compact-menu-reorg
# B2  63fa6e1  Extend heartbeat with active_player_keys for roomcards IPC
# B3  08952bf  Add per-player volume slider with mute integration
# B4  5dbf48c  Add aresample AV-sync to HLS ffmpeg command
# B5a d96503c  Add video_del inventory for B5 integration planning
# C1  43a0cfb  Fix test-suite: ScrollMode mock and UTF-8 label encoding
# C2  19831e2  Show active-player/download badge on roomcards
# C3  02ae2eb  Add video_dl as HLS runner, replace hls_download for hls_master sources
# C4  (TODO)   Add live JPEG preview on roomcard hover via JpegStreamer
# D1  2f2bb99  Fix undefined _entry_related_download_jobs in state_mixin
# D2  43a0cfb  Log swallowed exceptions in download-refresh and playlist-reload
# D3  d79717a  Add debounce to download dialog and stale-heartbeat status feedback
# D4  43a0cfb  Optimize roomcard grid diff and cache visible_download_jobs
# T16-1  40423d9  Fix tag_checks->tag_chips drift in browser_fetch and tests
# T16-2  a930f49  Fix roomcards mock targets after module split
# T16-3  b4d70f1  Fix UTF-8 BOM handling and dl_cb HD-fallback
# T16-4  (inline) Update tests for renamed/removed player methods
# T16-5  5d84e7f  Align test expectations: settings, status text, os-patch, recorder

param(
    [string]$Step = "list"
)

# Recommended model for consolidation/analysis
$SONNET = "claude-sonnet-5"
$OPUS   = "claude-opus-4-8"  # keep for short tasks
# Note: Fable 5 promotional access exists but is a separate quota. Use only if you prefer that model.
$OPUS   = "claude-opus-4-8"

function Run-Step {
    param([string]$Label, [string]$Model, [string]$Prompt)
    Write-Host "`n==============================" -ForegroundColor Cyan
    Write-Host "  $Label  (model: $Model)" -ForegroundColor Cyan
    Write-Host "==============================`n" -ForegroundColor Cyan
    claude --model $Model $Prompt
    if ($LASTEXITCODE -ne 0) {
        Write-Host "`nFEHLER in $Label (exit $LASTEXITCODE) — abgebrochen." -ForegroundColor Red
        exit 1
    }
}

# ---------------------------------------------------------------------------
# A1 — progress-bar-update: Integration-Test
# ---------------------------------------------------------------------------
$promptA1 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: refactor/. Testdatei: alt\archive\_verify_player_grid.py.

Aufgabe: Füge einen Integrationstest hinzu, der prüft, dass _refresh_player_detail_entry()
nach _snapshot_player_runtime_states() die UI-Felder detail_status und detail_meta korrekt setzt.

Schritte:
1. Lies refactor/player/player_state_mixin.py – finde _snapshot_player_runtime_states().
2. Lies refactor/player/player_render_mixin.py – finde _refresh_player_detail_entry() und
   was genau in detail_status.value und detail_meta.value geschrieben wird.
3. Lies alt\archive\_verify_player_grid.py ab Zeile 1440 – verstehe bestehende Snapshot-Tests
   und _make_instance(), damit der neue Test denselben Stil verwendet.
4. Füge den Test _test_progress_bar_detail_status_updated_after_snapshot() in die Testdatei
   ein (nach dem letzten bestehenden Snapshot-Test). Der Test:
   - baut ein minimales Entry mit gemocktem video-Objekt (get_current_position gibt 5000 ms,
     is_playing gibt True zurück)
   - ruft asyncio.run(inst._snapshot_player_runtime_states()) auf
   - ruft inst._refresh_player_detail_entry(entry) auf
   - prüft entry["player_state"]["position_ms"] == 5000
   - prüft entry["player_state"]["playing"] is True
   - prüft dass detail_status.value einen nicht-leeren String enthält
   (passe die Asserts an das an, was _refresh_player_detail_entry tatsächlich schreibt)
5. Registriere den Test mit _case("progress-bar A1: ...", ...).
6. Führe aus: python .\alt\archive\_verify_player_grid.py
   Erwartung: neuer Test PASS, FAIL/ERROR-Zahl bleibt bei 70.
7. Committe nur alt\archive\_verify_player_grid.py mit Nachricht:
   "Add A1 regression: progress-bar detail_status updated after snapshot"
'@

# ---------------------------------------------------------------------------
# A2 — compact-menu-reorg: Menü-Struktur-Tests
# ---------------------------------------------------------------------------
$promptA2 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: refactor/. Testdatei: alt\archive\_verify_player_grid.py.

Aufgabe: Füge drei Struktur-Tests für die Menü-Reorganisation hinzu.

Schritte:
1. Lies refactor/player/player_render_mixin.py – finde _build_player_action_menu_items()
   und notiere die exakten deutschen Labels der Menüpunkte.
2. Lies refactor/player/player_render_mixin.py oder player_dialogs_mixin.py –
   finde _refresh_file_menu() und _refresh_downloads_menu(), notiere Labels.
3. Lies alt\archive\_verify_player_grid.py – verstehe _make_instance() und den Stil
   bestehender Menü-Tests (Grep nach "menu").
4. Füge drei Tests hinzu:

   Test 1: _test_build_player_action_menu_items_returns_expected_labels()
   Test 2: _test_refresh_file_menu_includes_running_entries()
   Test 3: _test_refresh_downloads_menu_structure()

5. Registriere alle drei mit _case("compact-menu A2: ...", ...).
6. Führe aus: python .\alt\archive\_verify_player_grid.py
7. Committe nur alt\archive\_verify_player_grid.py:
   "Add A2 regression: menu structure tests for compact-menu-reorg"
'@

# ---------------------------------------------------------------------------
# B2 — roomcards-ipc-active-entries
# ---------------------------------------------------------------------------
$promptB2 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: refactor/.

Aufgabe: Heartbeat-Datei um active_player_keys erweitern.

Schritte:
1. Lies refactor/runtime/settings.py – finde touch_main_app_heartbeat().
2. Ändere Signatur: def touch_main_app_heartbeat(active_player_keys: list[str] | None = None)
3. Schreibt JSON: {"timestamp": <ISO-UTC>, "active_player_keys": [...]}
4. Ergänze read_main_app_heartbeat() – liest JSON, gibt dict oder None zurück.
5. Erweitere Heartbeat-Timer-Aufruf in PlayerGridFlet mit aktiven room_keys.
6. Ändere _active_player_room_keys() in browser_actions.py – Stale-Guard 30s.
7. Zwei Regressionstests hinzufügen.
8. Syntaxcheck + Testlauf + Commit:
   "Extend heartbeat with active_player_keys for roomcards IPC"
'@

# ---------------------------------------------------------------------------
# B3 — volume-controls-verbessern
# ---------------------------------------------------------------------------
$promptB3 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: refactor/.

Aufgabe: Volume-Slider pro Player-Karte hinzufügen.

Schritte:
1. Lies refactor/player/player_render_mixin.py – finde _build_player_card().
2. Lies refactor/player/player_state_mixin.py – bestehende Volume/Mute-Logik.
3. Füge Volume-Row in _build_player_card() ein: ft.Row mit IconButton + ft.Slider.
4. Füge _on_volume_slider_change() in player_state_mixin.py hinzu.
5. Regressionstest hinzufügen.
6. Syntaxcheck + Testlauf + Commit:
   "Add per-player volume slider with mute integration"
'@

# ---------------------------------------------------------------------------
# B4 — av-sync-implementieren
# ---------------------------------------------------------------------------
$promptB4 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: refactor/.

Aufgabe: AV-Sync-Verbesserung via ffmpeg aresample in hls_download.py.

Schritte:
1. Lies refactor/runtime/hls_download.py – finde ffmpeg-Kommando-Builder.
2. Falls separater Audio-Input: füge "-af", "aresample=async=1:min_hard_comp=0.1" ein.
3. Regressionstest + Syntaxcheck + Commit:
   "Add aresample AV-sync to HLS ffmpeg command"
'@

# ---------------------------------------------------------------------------
# B5a — video-del Inventar
# ---------------------------------------------------------------------------
$promptB5a = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).

Aufgabe: Inventarisiere C:\Users\Babu\Downloads\video_del und erstelle einen kurzen Bericht.

Schritte:
1. Get-ChildItem "C:\Users\Babu\Downloads\video_del" -Recurse
2. Klassifiziere Dateitypen.
3. Schreibe docs/video_del_inventory.md
4. Commit: "Add video_del inventory for B5 integration planning"
'@

# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------
switch ($Step) {
    "list" {
        Write-Host "`nArchivierte Schritte (bereits committed):" -ForegroundColor Yellow
        Write-Host "  A1  cab8963  progress-bar Integration-Test"
        Write-Host "  A2  cab8963  compact-menu Menü-Tests"
        Write-Host "  B2  63fa6e1  roomcards-ipc active_player_keys"
        Write-Host "  B3  08952bf  volume-controls Slider"
        Write-Host "  B4  5dbf48c  av-sync aresample"
        Write-Host "  B5a d96503c  video-del Inventar"
        Write-Host "`nZum erneuten Ausführen: .\run_plan_archive.ps1 -Step A1" -ForegroundColor Gray
    }
    "A1"  { Run-Step "A1: progress-bar Integration-Test"    $SONNET $promptA1 }
    "A2"  { Run-Step "A2: compact-menu Menü-Tests"          $SONNET $promptA2 }
    "B2"  { Run-Step "B2: roomcards-ipc active_player_keys" $OPUS   $promptB2 }
    "B3"  { Run-Step "B3: volume-controls Slider"           $OPUS   $promptB3 }
    "B4"  { Run-Step "B4: av-sync aresample"                $SONNET $promptB4 }
    "B5a" { Run-Step "B5a: video-del Inventar"              $SONNET $promptB5a }
    default {
        Write-Host "Unbekannter Step: $Step" -ForegroundColor Red
        Write-Host "Gueltige Werte: list, A1, A2, B2, B3, B4, B5a"
        exit 1
    }
}
