# run_plan.ps1
# Aktuelle Prioritaet/Status: docs/TODO_COPILOT_RUNBOOK.md (autoritativ), docs/TODO.md (Snapshot).
# Task-Prompts: docs/prompts/*.txt nach docs/prompts/_TEMPLATE.md — Ensure-PromptFile nutzt
# diese Dateien, sofern sie bereits existieren; die $prompt*-Bloecke unten sind nur Fallback
# fuer den erstmaligen Export.
# Offene Schritte im Dispatcher: F3-F6, G1, G4, G5, H1, T16-6, I6, I8, I9 — siehe Runbook.
# Aufruf einzeln: .\run_plan.ps1 -Step G4
# Alle offenen sequenziell: .\run_plan.ps1
# Abgeschlossene Schritte (Dispatcher-Cases entfernt 2026-07-11): run_plan_archive.ps1,
#   C1a, C1b, C2, C3, C4, D1, D2, D3, D4, T16-1..T16-6,
#   E1, E2, E3 Step 1 (Rest von E3 siehe Runbook "E3-Abschluss"),
#   F1, F2 (obsolet: Auto-Record PR #37), G2 (PR #38), G3, G6, I1, I5

param(
    [string]$Step = "all",
    [string]$Note = ""
)

# Recommended model for deep refactor tasks (high-quality, higher cost)
$SONNET = "claude-sonnet-5"
$EFFORT  = "high"  # use 'high' for deep reasoning and multi-step patches
# Note: Fable 5 (promotional offer) is a different model family and consumes a separate weekly quota;
# prefer claude-sonnet-5 for repository refactor/planning unless you need Fable-specific style.

function Run-Step {
    param([string]$Label, [string]$Model, [string]$Prompt)
    Write-Host "`n==============================" -ForegroundColor Cyan
    Write-Host "  $Label  (model: $Model)" -ForegroundColor Cyan
    Write-Host "==============================`n" -ForegroundColor Cyan
    & claude --model $Model $Prompt
    if ($LASTEXITCODE -ne 0) {
        Write-Host "`nFEHLER in $Label (exit $LASTEXITCODE) — abgebrochen." -ForegroundColor Red
        exit 1
    }
}

function Start-BackgroundClaudePrompt {
    param(
        [string]$PromptPath,
        [string]$Label,
        [string]$Model = $SONNET
    )
    # Ensure output dir exists
    $outDir = Join-Path -Path $PSScriptRoot -ChildPath 'docs\claude_responses'
    New-Item -ItemType Directory -Path $outDir -Force | Out-Null

    $ts = Get-Date -Format 'yyyyMMdd_HHmmss'
    $safeLabel = ($Label -replace '[^A-Za-z0-9_-]', '_')
    $outFile = Join-Path -Path $outDir -ChildPath "${safeLabel}_$ts.txt"

    Write-Host "`n==============================" -ForegroundColor Cyan
    Write-Host "  $Label  (model: $Model)" -ForegroundColor Cyan
    Write-Host "==============================`n" -ForegroundColor Cyan

    $prompt = Get-Content -Raw -Path $PromptPath
    & claude --model $Model --permission-mode acceptEdits $prompt 2>&1 | Tee-Object -FilePath $outFile

    return $outFile
}

function Ensure-PromptFile {
    param(
        [string]$VarName,
        [string]$FileName
    )
    $promptDir = Join-Path -Path $PSScriptRoot -ChildPath 'docs\prompts'
    New-Item -ItemType Directory -Path $promptDir -Force | Out-Null
    $outPath = Join-Path -Path $promptDir -ChildPath ($FileName + '.txt')
    if (-not (Test-Path $outPath)) {
        try {
            $val = Get-Variable -Name $VarName -ErrorAction Stop | Select-Object -ExpandProperty Value
            if ($val) { Set-Content -Path $outPath -Value $val -Encoding UTF8 }
        } catch {
            Write-Host "Warn: Could not write prompt file for ${VarName}: $_" -ForegroundColor Yellow
            return $null
        }
    }
    return $outPath
}

function Append-PlanNote {
    param([string]$StepName, [string]$NoteText)
    if ([string]::IsNullOrWhiteSpace($NoteText)) { return }
    $notesFile = Join-Path -Path $PSScriptRoot -ChildPath "plan_notes.md"
    $timestamp = Get-Date -Format "s"
    $entry = "$timestamp - $StepName - $NoteText"
    try {
        Add-Content -Path $notesFile -Value $entry -Encoding UTF8
        Write-Host "Anmerkung zu '$StepName' in $notesFile gespeichert." -ForegroundColor Green
    } catch {
        Write-Host "Fehler beim Schreiben der Anmerkung: $_" -ForegroundColor Yellow
    }
}

# If a note was provided for the Consolidate step, record it immediately so it appears
# when the step runs or in logs even if the step later fails to start.
if ($Note -and $Note.Trim() -ne "" -and $Step -eq "Consolidate") {
    Append-PlanNote -StepName "Consolidate" -NoteText $Note
}

# ---------------------------------------------------------------------------
# E1 — _download_refresh_loop: return entfernen
# ---------------------------------------------------------------------------
$promptE1 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Problem: src/player/player_download_mixin.py — in _download_refresh_loop() gibt es
einen except-Block der mit return endet. Dadurch bricht die Endlosschleife dauerhaft ab
wenn ein einziger transient error auftritt (z.B. Netzwerk-Timeout, Flet-Zustandsfehler).

Schritt 1 — Lies src/player/player_download_mixin.py, finde _download_refresh_loop().
Schritt 2 — Finde den except-Block mit print("[WARN] download-refresh:...") und return.
  Entferne die return-Zeile. Nur diese eine Änderung.
Schritt 3 — Verifikation:
  python -m py_compile src/player/player_download_mixin.py
Schritt 4 — Commit:
  "Fix download-refresh loop: survive transient exceptions"
'@

# ---------------------------------------------------------------------------
# E2 — Duplikates _find_entry entfernen
# ---------------------------------------------------------------------------
$promptE2 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Problem: _find_entry ist identisch in player_state_mixin.py und player_sources_mixin.py
definiert. Bei Mehrfachvererbung in PlayerGridFlet gewinnt die MRO-Reihenfolge — stille
Inkonsistenz-Gefahr.

Schritt 1 — Lies src/player/player_sources_mixin.py, finde die _find_entry-Definition.
Schritt 2 — Lies src/player/player_grid.py, prüfe die class-Zeile von PlayerGridFlet:
  Steht PlayerStateMixin vor PlayerSourcesMixin in der MRO?
  Ja → _find_entry in player_sources_mixin.py löschen.
  Nein → Reihenfolge korrigieren UND dann löschen.
  Nur das Nötigste ändern.
Schritt 3 — Verifikation:
  python -m py_compile src/player/player_sources_mixin.py src/player/player_grid.py
  python .\tests\verify_player_grid.py
Schritt 4 — Commit:
  "Remove duplicate _find_entry from PlayerSourcesMixin"
'@

# ---------------------------------------------------------------------------
# E3 — Tkinter-Dialoge → Flet AlertDialog / FilePicker
# ---------------------------------------------------------------------------
$promptE3 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Problem: src/player/player_dialogs_mixin.py verwendet tkinter-Fenster für
Eingabe-Dialoge (_prompt_single_line, _prompt_multi_line, _confirm_duplicate,
_prompt_history_selection, pick_local_files). Das verursacht Rechtsklick/Paste-Probleme,
ein zweites Taskleisten-Fenster und fehlenden Dark Mode.

Vorbild: open_record_dialog() in derselben Datei nutzt bereits ft.AlertDialog korrekt.
Lies diese Methode zuerst um das Muster zu verstehen.

Schritt 1 — Lies src/player/player_dialogs_mixin.py vollständig.
Schritt 2 — Lies src/player/__main__.py: Prüfe ob ft.FilePicker bereits in
  page.overlay registriert ist (suche nach FilePicker). Falls nicht, ergänze es in
  der Flet-App-Initialisierung.

Schritt 3 — Ersetze _prompt_single_line() durch ft.AlertDialog mit ft.TextField:
  - Modal, Titel = title-Parameter, ft.TextField mit hint_text=prompt
  - Buttons: "Abbrechen" (close dialog, return None) und "OK" (close dialog, return value)
  - Enter-Taste: Submit via on_submit am TextField
  - Da Flet-Dialoge async sind: Hilfsmuster via asyncio.Event oder Callback

Schritt 4 — Ersetze _prompt_multi_line() analog mit ft.TextField(multiline=True, min_lines=6)

Schritt 5 — Ersetze _confirm_duplicate() mit ft.AlertDialog (2 Buttons: Abbrechen / Trotzdem starten)

Schritt 6 — Ersetze pick_local_files() mit ft.FilePicker:
  file_picker.pick_files(allow_multiple=True, allowed_extensions=["mkv","mp4","ts","m3u8","flv","m4v","wmv","vob","m2ts","3gp","avi","mov","webm"])
  Ergebnis in on_result-Callback → self.add_sources(...)

Schritt 7 — _attach_text_context_menu(), _prompt_history_selection() und alle tkinter-Imports
  (import tkinter as tk, from tkinter import filedialog) entfernen soweit sie nicht mehr
  gebraucht werden. Prüfe ob tkinter noch woanders importiert wird.

Schritt 8 — Verifikation:
  python -m py_compile src/player/player_dialogs_mixin.py src/player/__main__.py
  python .\tests\verify_player_grid.py

Schritt 9 — Commit:
  "Replace tkinter input dialogs with Flet AlertDialog and FilePicker"
'@

# ---------------------------------------------------------------------------
# F1 — Download-Ziel im Dialog anzeigen
# ---------------------------------------------------------------------------
$promptF1 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Ziel: Im Download-Dialog soll sichtbar sein, wo die Datei gespeichert wird.

Schritt 1 — Lies src/player/player_download_mixin.py: Finde wo der Download-Dialog
  gebaut wird (suche nach ft.AlertDialog oder _build_download_dialog oder open_download_dialog).
Schritt 2 — Lies src/player/player_sources_mixin.py: Finde _display_download_dir().
Schritt 3 — Füge unterhalb des Dateinamen-Feldes im Download-Dialog ein:
  ft.Text(self._display_download_dir(), size=11, color=ft.Colors.OUTLINE)
  Vorangestellt durch ein kürzeres Label wie ft.Text("Zielordner:", size=11)
  Nur hinzufügen, nichts entfernen oder umstrukturieren.
Schritt 4 — Verifikation:
  python -m py_compile src/player/player_download_mixin.py
Schritt 5 — Commit:
  "Show download target directory in download dialog"
'@

# ---------------------------------------------------------------------------
# F2 — Aufnahme-Toggle-Button auf Playerkarte
# ---------------------------------------------------------------------------
$promptF2 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Ziel: Schneller Aufnahme-Start/Stop direkt auf der Playerkarte ohne Dialog.

Schritt 1 — Lies src/player/player_render_mixin.py: Finde _build_player_card() und
  die Liste der action_buttons im Overlay. Verstehe wie bestehende Buttons verdrahtet sind.
Schritt 2 — Lies src/player/player_recording_mixin.py: Finde start_recording() und stop_download().
Schritt 3 — Lies src/player/player_state_mixin.py: Finde _entry_related_download_jobs().

Schritt 4 — Füge in _build_player_card() einen Record-Button ein (vor dem CLOSE-Button):
  record_btn = self._player_action_button(
      ft.Icons.FIBER_MANUAL_RECORD,
      "Aufnahme starten/stoppen",
      lambda _, eid=entry_id: self._toggle_entry_recording(eid)
  )
  Speichere die Referenz: card.player_record_toggle_button = record_btn
  Füge zum entry-Dict hinzu: "record_toggle_button": getattr(card, "player_record_toggle_button", None)

Schritt 5 — Implementiere _toggle_entry_recording(entry_id) in player_recording_mixin.py:
  entry = self._find_entry(entry_id)
  if not entry: return
  jobs = self._entry_related_download_jobs(entry)
  active = next((j for j in jobs if j.get("returncode") is None), None)
  if active:
      self.stop_download(int(active["id"]))
  else:
      self.start_recording(str(entry.get("original_src") or entry.get("src") or ""))

Schritt 6 — Ergänze in _refresh_player_detail_entry() (oder wo Icon-Farben aktualisiert werden)
  die Aktualisierung des record_toggle_button:
  jobs = self._entry_related_download_jobs(entry)
  recording = any(j.get("returncode") is None for j in jobs)
  btn = entry.get("record_toggle_button")
  if btn: btn.icon_color = ft.Colors.RED if recording else ft.Colors.WHITE

Schritt 7 — Verifikation:
  python -m py_compile src/player/player_render_mixin.py src/player/player_recording_mixin.py
  python .\tests\verify_player_grid.py
Schritt 8 — Commit:
  "Add record toggle button to player card overlay"
'@

# ---------------------------------------------------------------------------
# F3 — Video-Trim-Export für Dateien
# ---------------------------------------------------------------------------
$promptF3 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Ziel: Aus einer heruntergeladenen Datei einen Zeitbereich (z.B. 05:00–12:30) als neue
Datei exportieren, ohne Neu-Encoding (ffmpeg -c copy).

Schritt 1 — Lies src/player/player_render_mixin.py: Finde den PopupMenuButton
  ("MORE_VERT") mit seinen bestehenden Einträgen (Neu laden, Stumm, Duplizieren, Ordner).
Schritt 2 — Füge einen neuen Eintrag "Zeitbereich exportieren..." hinzu.
  Sichtbar nur wenn entry.get("source_type") eine lokale Datei ist
  (d.h. source_type in {"file", "local"} oder src.startswith("file:///")):
  ft.PopupMenuItem(text="Zeitbereich exportieren...",
      on_click=lambda _, eid=entry_id: self._open_trim_export_dialog(eid))

Schritt 3 — Implementiere _open_trim_export_dialog(entry_id) in player_recording_mixin.py:
  Öffnet ft.AlertDialog mit zwei ft.TextField: start_field (hint "05:00"), end_field (hint "12:30")
  Button "Exportieren" ruft self._export_time_range(entry_id, start_field.value, end_field.value) auf.

Schritt 4 — Implementiere _export_time_range(entry_id, start_str, end_str):
  from src.runtime.core import resolve_command
  entry = self._find_entry(entry_id)
  if not entry: return
  from .media_utils import media_src_to_path
  file_path = media_src_to_path(str(entry.get("src") or ""))
  if not file_path or not file_path.exists():
      self.status.value = "Kein lokaler Dateipfad verfügbar."; self.page.update(); return
  out = file_path.with_stem(file_path.stem + "_trim")
  ffmpeg = resolve_command("ffmpeg")
  import subprocess
  subprocess.Popen([ffmpeg, "-ss", start_str, "-to", end_str, "-i", str(file_path),
                   "-c", "copy", str(out), "-y"])
  self.status.value = f"Export gestartet: {out.name}"
  self.page.update()

Schritt 5 — Verifikation:
  python -m py_compile src/player/player_render_mixin.py src/player/player_recording_mixin.py
Schritt 6 — Commit:
  "Add time-range trim export for local video files"
'@

# ---------------------------------------------------------------------------
# F4 — VIDEO_SUFFIXES und Dateiauswahl erweitern
# ---------------------------------------------------------------------------
$promptF4 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Ziel: Verbreitete Videoformate ergänzen die derzeit nicht erkannt werden.

Schritt 1 — Lies src/player/player_download_mixin.py:
  Finde VIDEO_SUFFIXES = {...} und ergänze: ".flv", ".m4v", ".wmv", ".vob", ".m2ts", ".3gp"

Schritt 2 — Lies src/player/download_jobs.py:
  Finde VIDEO_SUFFIXES = {...} und gleiche auf dieselben Werte an.

Schritt 3 — Lies src/player/player_dialogs_mixin.py:
  Finde den filetypes/allowed_extensions-Filter für die Dateiauswahl.
  Ergänze die neuen Formate in der Filterliste.

Schritt 4 — Verifikation:
  python -m py_compile src/player/player_download_mixin.py src/player/download_jobs.py src/player/player_dialogs_mixin.py

Schritt 5 — Commit:
  "Extend VIDEO_SUFFIXES with common formats (.flv, .m4v, .wmv, .vob, .m2ts, .3gp)"
'@

# ---------------------------------------------------------------------------
# F5 — Thumbnail-Vorschau für Playereinträge
# ---------------------------------------------------------------------------
$promptF5 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Ziel: Beim Hover über den Statusbereich einer Playerkarte erscheint ein Vorschaubild
(ffmpeg-Frame bei Sekunde 5) als Tooltip.

Schritt 1 — Lies src/player/player_render_mixin.py: Finde detail_status (ft.Text).
  Lies src/player/player_sources_mixin.py: Finde add_sources() und wo Einträge gebaut werden.
  Lies src/runtime/core.py: Finde resolve_command() für den ffmpeg-Pfad.

Schritt 2 — Implementiere in player_sources_mixin.py eine neue async Methode:
  async def _generate_entry_thumbnail(self, entry: dict) -> None:
      from .media_utils import media_src_to_path
      from src.runtime.core import resolve_command
      import asyncio, base64, subprocess, tempfile
      src = entry.get("src") or entry.get("playback_src") or ""
      file_path = media_src_to_path(str(src)) if src.startswith("file:///") else None
      if file_path is None or not file_path.exists():
          return
      with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tf:
          tmp = tf.name
      ffmpeg = resolve_command("ffmpeg")
      proc = await asyncio.create_subprocess_exec(
          ffmpeg, "-ss", "5", "-i", str(file_path),
          "-vframes", "1", "-vf", "scale=160:-1", tmp, "-y",
          stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL
      )
      await proc.wait()
      from pathlib import Path
      if Path(tmp).exists() and Path(tmp).stat().st_size > 0:
          entry["thumbnail_path"] = tmp
          detail = entry.get("detail_status")
          if detail is not None:
              detail.tooltip = ft.Tooltip(
                  content=ft.Image(src=tmp, width=160, fit=ft.ImageFit.CONTAIN),
                  wait_duration=200,
              )
              try:
                  self.page.update()
              except Exception:
                  pass

Schritt 3 — Rufe _generate_entry_thumbnail(entry) in add_sources() nach dem Anhängen
  des Eintrags per run_task auf:
  if src.startswith("file:///"):
      run_task = getattr(self.page, "run_task", None)
      if callable(run_task):
          try: run_task(self._generate_entry_thumbnail, entry)
          except Exception: pass

Schritt 4 — Verifikation:
  python -m py_compile src/player/player_sources_mixin.py
  python .\tests\verify_player_grid.py

Schritt 5 — Commit:
  "Add ffmpeg thumbnail preview for local video entries"
'@

# ---------------------------------------------------------------------------
# F6 — Status-Verlauf via Tooltip
# ---------------------------------------------------------------------------
$promptF6 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Ziel: Die einzeilige Statuszeile soll beim Hover die letzten N Meldungen zeigen.

Schritt 1 — Lies src/player/player_render_mixin.py: Finde wo self.status (ft.Text)
  initialisiert oder ins Layout eingebaut wird.
  Lies src/player/player_grid.py oder player_state_mixin.py: Finde wo self.status
  als Instanzvariable angelegt wird.

Schritt 2 — Ergänze in __init__ (oder der Methode die self.status setzt):
  self._status_history: list[str] = []

Schritt 3 — Erstelle eine Hilfsmethode set_status(text: str):
  def set_status(self, text: str) -> None:
      self.status.value = text
      if text:
          self._status_history.append(text)
          if len(self._status_history) > 20:
              self._status_history.pop(0)
          history_text = "\n".join(self._status_history[-10:][::-1])
          self.status.tooltip = history_text

  WICHTIG: Ersetze in dieser Session NICHT alle self.status.value = "..." durch set_status().
  Das wäre zu viele Änderungen. Nur die Hilfsmethode anlegen und in 2-3 häufig genutzten
  Stellen (z.B. add_sources, refresh_downloads) nutzen.

Schritt 4 — Verifikation:
  python -m py_compile src/player/player_render_mixin.py src/player/player_grid.py

Schritt 5 — Commit:
  "Add status message history via status tooltip"
'@

# ---------------------------------------------------------------------------
# G1 — rcw3 Viewport-Refresh abschließen
# ---------------------------------------------------------------------------
$promptG1 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/roomcards/.

Kontext: rcw3 (Live-JPEG-Preview) ist größtenteils implementiert (Hover-Handler, JpegStreamer,
Fallback auf statisches Bild). Noch offen laut docs/TODO.md: "Implementierung der
Preview-Refresh-Logik für sichtbare Karten."

Schritt 1 — Lies src/roomcards/browser.py: Verstehe _on_card_hover() und
  _stop_active_preview().
Schritt 2 — Lies src/roomcards/browser_render.py: Verstehe _set_roomcards() und
  wie Karten aufgebaut werden.

Schritt 3 — Entscheidung: Ist ein automatischer Preview-Start für sichtbare Karten
  (ohne Hover) sinnvoll?
  - Wenn die Hover-Interaktion als ausreichend betrachtet werden kann (ein Streamer
    gleichzeitig, niedrige CPU-Last) → füge einen Kommentar "rcw3: hover-only by design"
    in browser.py ein und markiere TODO #4 als abgeschlossen.
  - Wenn ein automatischer Viewport-Trigger sinnvoll ist → implementiere ihn als
    einfache Erweiterung: beim Tab-Öffnen (load_roomcards oder Äquivalent) die erste
    sichtbare Karte starten.

Schritt 4 — Verifikation:
  python -m py_compile src/roomcards/browser.py src/roomcards/browser_render.py

Schritt 5 — Commit:
  "Complete rcw3: finalize preview strategy"
'@

# ---------------------------------------------------------------------------
# G2 — volume-controls Restaufgaben
# ---------------------------------------------------------------------------
$promptG2 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Kontext: Per-Player-Lautstärke-Slider läuft (commit 08952bf). Offen:
on_change → on_change_end, Master-Volume, Presets.

Schritt 1 — Lies src/player/player_state_mixin.py: Finde _on_volume_slider_change().
Schritt 2 — Lies src/player/player_render_mixin.py: Finde den Volume-Slider im Card-Aufbau.

Schritt 3 — on_change → on_change_end:
  Ändere am Slider-Widget: on_change=... auf on_change_end=...
  Entferne on_change falls gesetzt.

Schritt 4 — Master-Volume:
  Füge einen Master-Volume-Slider in die Statusleiste oder Toolbar ein (suche wo self.status
  und benachbarte Controls gebaut werden, oder als separates Widget in player_grid.py).
  Handler: setzt video.volume = value für alle self.entries.
  Label: "Master:" links vom Slider.

Schritt 5 — Presets (optional wenn Zeit bleibt):
  4 ft.TextButton neben dem Master-Slider: "25%", "50%", "75%", "100%"
  Klick setzt Master-Slider + alle Player.

Schritt 6 — Verifikation:
  python -m py_compile src/player/player_state_mixin.py src/player/player_render_mixin.py

Schritt 7 — Commit:
  "Volume: on_change_end, master volume slider, quick presets"
'@

# ---------------------------------------------------------------------------
# Consolidate — video_dl Konsolidierung (archive -> src merge)
# ---------------------------------------------------------------------------
$promptConsolidate = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)".
Branch: chore/claude/consolidate-video-dl (create if missing).

Aufgabe (high effort): Konsolidiere die nützlichen Teile aus dem archivierten Ordner
`archive/video_dl` in ein sauberes Modul `src/runtime/video_dl` (oder `src/video_dl`),
so dass Funktionen NICHT mehr aus `archive` importiert werden müssen.

Ziel: Der Code soll in der aktiven Refactor-Codebasis landen; Archive bleibt unberührt.

Schritte:
1) Inventarisieren: liste alle Dateien in archive/video_dl, deren public APIs und side-effects.
2) Identifiziere nützliche Funktionen/Module (HLS-Resolver, extractor, sidx, utils) und solche,
   die nicht gebraucht werden (tests/old scripts).
3) Erstelle einen schrittweisen Patch-Plan:
   - Erzeuge Branch chore/claude/consolidate-video-dl
   - Kopiere/verschiebe relevante Dateien nach src/runtime/video_dl (nicht importieren)
   - Aktualisiere Importe in download_strategy, player_mixins, hls_download, dl_cb auf den neuen Pfad
   - Falls nötig: liefere kleine compatibility wrappers und deprecate-Notices (keine runtime-API-Breaks)
4) Verifikation:
   - python -m py_compile für geänderte Dateien
   - python .\tests\verify_player_grid.py
   - Falls Fehler: minimalinvasive Fixes & Test-Review
5) Commit & PR: Commit-Serie mit klaren Messages, PR-Text + Rollback-Anleitung.

Ausgabe: 1) Detaillierter Patch-Plan + konkretes Patch-Set (git commands), 2) Test-Output, 3) PR-Text.
'@

# --- Register Consolidate Run-Step using external prompt file (docs\prompts\consolidate_video_dl_prompt.txt)
$promptConsolidateFile = Join-Path -Path $PSScriptRoot -ChildPath 'docs\prompts\consolidate_video_dl_prompt.txt'
if (Test-Path $promptConsolidateFile) {
    $promptConsolidate = Get-Content -Raw -Path $promptConsolidateFile
}

# Register dispatcher case (idempotent)
$dispatcherCases = @{
    "Consolidate" = { $pf = $promptConsolidateFile; if (-not (Test-Path $pf)) { $tmp = Join-Path $PSScriptRoot 'docs\prompts\consolidate_video_dl_prompt.txt'; Set-Content -Path $tmp -Value $promptConsolidate -Encoding UTF8; $pf = $tmp } ; Start-BackgroundClaudePrompt -PromptPath $pf -Label 'consolidate_video_dl' -Model $SONNET }
}

# ---------------------------------------------------------------------------
# G3 — video-del: non-CB HLS-Quellen routen
# ---------------------------------------------------------------------------
$promptG3 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Kontext: video_dl ist als Runner eingebunden (commit 02ae2eb). Aktuell routet
download_strategy.py hls_master-Quellen auf video_dl. Offen: nicht-CB-HLS und file:///-Quellen
sauber handhaben.

Schritt 1 — Lies src/runtime/download_strategy.py vollständig.
Schritt 2 — Lies src/player/player_sources_mixin.py:add_sources():
  Wie werden file:///-Quellen aktuell behandelt? Gibt es einen unnötigen
  Auflösungsversuch für lokale Dateien?

Schritt 3 — Falls lokale Dateien (file:///) in add_sources() durch _resolve_playback_source()
  laufen und dabei unnötige HTTP-Requests ausgelöst werden → füge eine frühzeitige
  Rückkehr ein: if src.startswith("file:///"): return src

Schritt 4 — Prüfe in download_strategy.py: Gibt es HLS-URLs die kein Chaturbate sind
  und trotzdem auf video_dl laufen sollen? Falls der hls_master-Typ bereits alle
  m3u8-URLs abdeckt → kein Code nötig, Kommentar ergänzen.

Schritt 5 — Verifikation:
  python -m py_compile src/runtime/download_strategy.py src/player/player_sources_mixin.py
  python .\tests\verify_player_grid.py

Schritt 6 — Commit:
  "Clean up file:/// handling and confirm video_dl routing for HLS sources"
'@

# ---------------------------------------------------------------------------
# G4 — av-sync Analyse + Fix
# ---------------------------------------------------------------------------
$promptG4 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Kontext: AV-Synchronisation bei HLS-Streams kann driften. aresample wurde bereits
in hls_download.py ergänzt (commit 5dbf48c). Offen: Analyse und Absicherung.

Schritt 1 — Lies src/runtime/hls_download.py und src/runtime/dl_cb.py:
  Notiere welche ffmpeg-Flags AV-Sync betreffen: -avoid_negative_ts, aresample,
  -fflags +genpts, -af aresample=async=1.

Schritt 2 — Prüfe ob dl_cb.py (für Chaturbate-Streams) -avoid_negative_ts und
  aresample ebenfalls setzt. Falls nicht → ergänzen.

Schritt 3 — Füge in src/player/player_state_mixin.py eine Debug-Hilfsmethode ein:
  def _log_stream_av_delta(self, entry: dict) -> None:
      """Loggt position_ms und last_progress_at für AV-Debug."""
      ps = entry.get("player_state") or {}
      print(f"[AV-DEBUG] entry={entry.get('label')} pos={ps.get('position_ms')} "
            f"stalled={ps.get('stalled_since')}")
  Diese Methode muss nicht aufgerufen werden — nur als Hilfsmittel bereitstellen.

Schritt 4 — Füge in tests\verify_player_grid.py einen Regressionstest hinzu:
  _test_av_sync_flags_in_hls_command()
  Prüft dass der ffmpeg-Befehl in hls_download.py -avoid_negative_ts und aresample enthält.

Schritt 5 — Verifikation:
  python -m py_compile src/runtime/hls_download.py src/runtime/dl_cb.py
  python .\tests\verify_player_grid.py

Schritt 6 — Commit:
  "Add AV-sync flags to dl_cb and regression test for HLS command"
'@

# ---------------------------------------------------------------------------
# G5 — roomcards-slow-refresh
# ---------------------------------------------------------------------------
$promptG5 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/roomcards/.

Problem: Tag-Klicks reagieren erst nach mehreren Sekunden (Netzwerk-Reload blockiert die UI).
Reset/Aktualisieren hinterlässt kurzzeitig eine leere Ansicht.

Schritt 1 — Lies src/roomcards/browser_actions.py:
  Finde _on_tag_check_change() oder _toggle_tag() — welche Methode feuert bei Tag-Klick?
  Finde reset_filters().
Schritt 2 — Lies src/roomcards/browser_render.py:
  Finde refresh_roomcard_images() und _set_roomcards().
  Prüfe ob self._last_room_payload existiert (Caching letztes API-Ergebnis).

Schritt 3 — Fix Tag-Klick:
  In _on_tag_check_change() (oder Äquivalent): Zuerst self._apply_tag_match_mode() auf dem
  letzten gecachten Payload aufrufen und UI aktualisieren, DANN asynchron reload starten.
  Muster:
    filtered = self._apply_tag_match_mode(self._last_room_payload.get("rooms", []))
    self._set_roomcards(filtered)
    self.page.update()
    self.load_roomcards()  # holt frische Daten

Schritt 4 — Fix Reset:
  In reset_filters(): dieselbe Sofort-Reaktion mit ungefilterten _last_room_payload.rooms.

Schritt 5 — Verifikation:
  python -m py_compile src/roomcards/browser_actions.py src/roomcards/browser_render.py
  python .\tests\verify_player_grid.py

Schritt 6 — Commit:
  "Fix roomcards: instant tag-filter response and non-blank reset"
'@

# ---------------------------------------------------------------------------
# G6 — yt-dlp Stream-URL-Auflösung für Nicht-CB-Seiten
# ---------------------------------------------------------------------------
$promptG6 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Ziel: URLs von Twitch, Stripchat, BongaCams, YouTube Live, Kick etc. sollen automatisch
aufgelöst und in flet_video abgespielt werden. yt-dlp kann von 1000+ Seiten die direkte
Stream-URL (m3u8/mpd) extrahieren.

Schritt 1 — Lies src/runtime/download_strategy.py vollständig.
  Verstehe wie Quellentypen klassifiziert werden (is_cb, is_hls_master etc.).
  Lies src/runtime/core.py: Finde resolve_command() für den yt-dlp-Pfad.

Schritt 2 — Lies src/player/player_sources_mixin.py: Finde _resolve_playback_source()
  und _resolve_hls_master_playlist(). Verstehe den Auflösungsablauf.

Schritt 3 — download_strategy.py: Füge neuen Typ hinzu.
  Bedingung: http(s)-URL, nicht Chaturbate, nicht direkt .m3u8/.m3u-Endung,
  nicht file:///, required_tools=("yt-dlp",).
  Neuer DownloadStrategy-Kind: "ytdlp_stream"

Schritt 4 — player_sources_mixin.py: Ergänze in _resolve_playback_source() einen Block
  für ytdlp_stream-Quellen:
  from src.runtime.download_strategy import describe_source_type
  from src.runtime.core import resolve_command
  _, strategy = describe_source_type(src)  # oder äquivalent
  if strategy.kind == "ytdlp_stream":
      ytdlp = resolve_command("yt-dlp")
      if ytdlp:
          import subprocess
          try:
              result = subprocess.run(
                  [ytdlp, "--get-url", "--no-playlist", "--quiet", src],
                  capture_output=True, text=True, timeout=15
              )
              lines = [l.strip() for l in result.stdout.splitlines() if l.strip().startswith("http")]
              if lines:
                  return lines[0]
          except Exception as e:
              print(f"[WARN] yt-dlp resolve: {e}")
  return src  # Fallback: Original-URL

Schritt 5 — Fehlerfall absichern:
  Wenn yt-dlp nicht installiert ist oder die URL nicht unterstützt wird → return src
  (flet_video versucht es dann direkt — schadet nicht).

Schritt 6 — Verifikation:
  python -m py_compile src/runtime/download_strategy.py src/player/player_sources_mixin.py
  python .\tests\verify_player_grid.py

Schritt 7 — Commit:
  "Add yt-dlp stream URL resolution for non-Chaturbate sources"
'@

# ---------------------------------------------------------------------------
# H1 — SQLite-Datenbank für Video-Metadaten
# ---------------------------------------------------------------------------
$promptH1 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Ziel: Download-History von JSON-Liste auf SQLite umstellen. Kein neues Package nötig
(sqlite3 ist built-in). Bestehende JSON-Daten werden migriert, nichts geht verloren.

── Schritt 1: Lies src/runtime/settings.py ─────────────────────────────

Verstehe vollständig:
- DATA_DIR, DOWNLOAD_HISTORY_CONFIG, MAX_COMPLETED_DOWNLOAD_HISTORY
- _normalize_completed_download_entry() — das ist das bestehende Schema
- load_completed_download_history() und save_completed_download_history()

── Schritt 2: src/runtime/download_db.py (neue Datei) ──────────────────

Erstelle die Datei mit folgenden Funktionen:

from __future__ import annotations
import json
import sqlite3
from pathlib import Path
from typing import Any
from .core import app_path

DB_PATH = app_path("data") / "downloads.db"

def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS downloads (
                id             INTEGER PRIMARY KEY,
                room           TEXT    NOT NULL DEFAULT '',
                room_name      TEXT    NOT NULL DEFAULT '',
                source_type    TEXT    NOT NULL DEFAULT '-',
                platform       TEXT    NOT NULL DEFAULT '',
                state          TEXT    NOT NULL DEFAULT 'finished',
                returncode     INTEGER NOT NULL DEFAULT 0,
                size_bytes     INTEGER NOT NULL DEFAULT 0,
                duration_sec   REAL,
                output_file    TEXT,
                thumbnail_path TEXT,
                notes          TEXT    NOT NULL DEFAULT '',
                started_at     TEXT    NOT NULL DEFAULT '',
                ended_at       TEXT
            )
        """)

def _derive_platform(room: str) -> str:
    if "chaturbate.com" in room: return "chaturbate"
    if "stripchat.com" in room:  return "stripchat"
    if "bongacams.com" in room:  return "bongacams"
    if "twitch.tv" in room:      return "twitch"
    return "other"

def upsert_download(entry: dict[str, Any]) -> None:
    platform = entry.get("platform") or _derive_platform(str(entry.get("room") or ""))
    with _conn() as conn:
        conn.execute("""
            INSERT OR REPLACE INTO downloads
            (id, room, room_name, source_type, platform, state, returncode,
             size_bytes, duration_sec, output_file, thumbnail_path, notes,
             started_at, ended_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            entry.get("id"),
            str(entry.get("room") or ""),
            str(entry.get("room_name") or ""),
            str(entry.get("source_type") or "-"),
            platform,
            str(entry.get("state") or "finished"),
            int(entry.get("returncode") or 0),
            int(entry.get("size_bytes") or 0),
            entry.get("duration_sec"),
            entry.get("output_file"),
            entry.get("thumbnail_path"),
            str(entry.get("notes") or ""),
            str(entry.get("started_at") or ""),
            entry.get("ended_at"),
        ))

def load_downloads(limit: int = 500, search: str | None = None) -> list[dict[str, Any]]:
    with _conn() as conn:
        if search:
            pattern = f"%{search}%"
            rows = conn.execute(
                "SELECT * FROM downloads WHERE room_name LIKE ? OR output_file LIKE ? "
                "ORDER BY started_at DESC LIMIT ?",
                (pattern, pattern, limit)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM downloads ORDER BY started_at DESC LIMIT ?", (limit,)
            ).fetchall()
    return [dict(r) for r in rows]

def migrate_from_json(json_path: Path) -> int:
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
    except Exception:
        return 0
    if not isinstance(data, list):
        return 0
    count = 0
    for item in data:
        if not isinstance(item, dict):
            continue
        try:
            upsert_download(item)
            count += 1
        except Exception:
            continue
    return count

── Schritt 3: settings.py anpassen ──────────────────────────────────────────

In save_completed_download_history(): nach dem JSON-Schreiben zusätzlich:
  try:
      from .download_db import upsert_download
      for entry in normalized:
          upsert_download(entry)
  except Exception as e:
      print(f"[WARN] download_db upsert: {e}")

In load_completed_download_history(): vor dem JSON-Lesen versuchen aus DB zu laden:
  try:
      from .download_db import load_downloads
      rows = load_downloads(limit=500)
      if rows:
          return rows
  except Exception:
      pass
  # Fallback: bisheriges JSON-Lesen unverändert

── Schritt 4: Migration beim App-Start ──────────────────────────────────────

Lies src/player/__main__.py: Finde wo die App initialisiert wird (vor ft.app()).
Füge dort ein:
  from src.runtime.download_db import init_db, migrate_from_json
  from src.runtime.settings import DOWNLOAD_HISTORY_CONFIG
  init_db()
  if DOWNLOAD_HISTORY_CONFIG.exists():
      n = migrate_from_json(DOWNLOAD_HISTORY_CONFIG)
      if n > 0:
          print(f"[INFO] {n} Download-Eintraege aus JSON in SQLite migriert")

── Schritt 5: ffprobe-Dauer (optional, nur wenn Zeit) ───────────────────────

In src/player/player_download_mixin.py: Finde wo state="finished" gesetzt wird
(wenn returncode==0). Ergänze dort einen async Task der ffprobe aufruft:
  async def _update_download_duration(self, job: dict) -> None:
      from pathlib import Path
      from src.runtime.core import resolve_command
      from src.runtime.download_db import upsert_download
      import asyncio, json as _json
      output_file = job.get("output_file")
      if not output_file or not Path(str(output_file)).exists():
          return
      ffprobe = resolve_command("ffprobe")
      if not ffprobe:
          return
      try:
          proc = await asyncio.create_subprocess_exec(
              ffprobe, "-v", "quiet", "-show_entries", "format=duration",
              "-of", "json", str(output_file),
              stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL
          )
          out, _ = await proc.communicate()
          duration = float(_json.loads(out)["format"]["duration"])
          job["duration_sec"] = duration
          upsert_download(job)
      except Exception as e:
          print(f"[WARN] ffprobe duration: {e}")

── Schritt 6: Verifikation ──────────────────────────────────────────────────

python -m py_compile src/runtime/download_db.py src/runtime/settings.py src/player/__main__.py
python .\tests\verify_player_grid.py

── Schritt 7: Commit ────────────────────────────────────────────────────────

"Add SQLite download database with metadata schema and JSON migration"
'@

# ---------------------------------------------------------------------------
# I1 — Sitzungswiederherstellung
# ---------------------------------------------------------------------------
$promptI1 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Ziel: Beim Schliessen aktive Quellen speichern; beim naechsten Start anbieten sie
wiederherzustellen.

Schritt 1 — Lies src/runtime/settings.py: Finde load_app_settings() und
  save_app_settings(). Verstehe das bestehende JSON-Schema von .app_settings.json.

Schritt 2 — Ergaenze save_app_settings() um einen optionalen Parameter
  last_session_sources: list[str] | None = None. Wenn gesetzt, in den Settings-Dict
  unter Key "last_session_sources" schreiben. Lies dafuer zuerst die bestehenden
  Settings, merge, dann speichern.

Schritt 3 — Ergaenze load_app_settings() oder lege eine separate Hilfsfunktion
  load_last_session_sources() -> list[str] an die den Key "last_session_sources"
  aus der JSON-Datei liest und zurueckgibt (leere Liste wenn nicht vorhanden).

Schritt 4 — Lies src/player/player_window_mixin.py oder player_grid.py:
  Finde den close/on_window_event-Handler. Ergaenze dort vor dem Schliessen:
  srcs = [e.get("original_src") or e.get("src") for e in self.entries if e.get("original_src") or e.get("src")]
  srcs = [s for s in srcs if s]
  save_app_settings(last_session_sources=srcs)

Schritt 5 — Lies src/player/__main__.py oder player_grid.py: Finde wo die App
  nach dem Start initialisiert wird (nach page-Setup). Ergaenze:
  from src.runtime.settings import load_last_session_sources
  last_srcs = load_last_session_sources()
  if last_srcs:
      def _offer_restore():
          # ft.AlertDialog mit "Letzte Sitzung wiederherstellen? (N Quellen)"
          # Ja → self.add_sources(last_srcs)
          pass
      page.run_task(_offer_restore)  # oder equivalent
  Implementiere _offer_restore als innere Funktion mit ft.AlertDialog.

Schritt 6 — Verifikation:
  python -m py_compile src/runtime/settings.py src/player/__main__.py

Schritt 7 — Commit:
  "Add session restore: offer to reopen last sources on startup"
'@

# ---------------------------------------------------------------------------
# I5 — Download-Warteschlange
# ---------------------------------------------------------------------------
$promptI5 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Ziel: Nicht mehr als MAX_CONCURRENT_DOWNLOADS Downloads gleichzeitig; Rest wartet in Queue.

Schritt 1 — Lies src/player/player_download_mixin.py vollstaendig.
  Verstehe wie Downloads gestartet werden (start_download oder Aequivalent) und wie
  laufende Jobs gezaehlt werden.

Schritt 2 — Ergaenze am Anfang der Klasse (in __init__ oder _init_download_state):
  MAX_CONCURRENT_DOWNLOADS = 3
  self._download_queue: list[dict] = []

Schritt 3 — In der Methode die einen neuen Download startet: vor dem eigentlichen Start
  laufende Jobs zaehlen (returncode is None). Wenn Anzahl >= MAX_CONCURRENT_DOWNLOADS:
  Job-Dict in self._download_queue anhaengen und Status setzen
  (job["state"] = "waiting", self.status.value = "Warteschlange: N Jobs"). Fruehzeitig
  zurueckkehren.

Schritt 4 — Ergaenze _check_download_queue(self): prueft ob laufende Downloads < Limit
  und startet naechsten aus self._download_queue falls vorhanden. Rufe diese Methode
  auf wenn ein Download abgeschlossen wird (returncode gesetzt).

Schritt 5 — Verifikation:
  python -m py_compile src/player/player_download_mixin.py
  python .\tests\verify_player_grid.py

Schritt 6 — Commit:
  "Add download queue with configurable concurrency limit"
'@

# ---------------------------------------------------------------------------
# I6 — DVR-Clip-Buffer
# ---------------------------------------------------------------------------
$promptI6 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Ziel: Fuer Live-Player-Eintraege einen "Letzten Clip speichern (30s)"-Button/Menuepunkt
anbieten. Nutzt ffmpeg mit HLS-Rueckwaerts-Segmenten.

Schritt 1 — Lies src/player/player_render_mixin.py: Finde den PopupMenuButton
  (MORE_VERT) und seine bestehenden Eintraege.
Schritt 2 — Lies src/player/player_recording_mixin.py: Verstehe start_recording()
  und wie ffmpeg gestartet wird.
Schritt 3 — Lies src/runtime/hls_download.py oder dl_cb.py: Notiere wie der
  ffmpeg-Pfad und das Download-Verzeichnis ermittelt werden.

Schritt 4 — Neuer Menueeintrag "Clip speichern (letzte 30s)..." im MORE_VERT-Popup.
  Nur sichtbar wenn entry.get("source_type") ein Live-Typ ist
  (is_live oder source_type in {"cb_hls", "hls_master", "ytdlp_stream"} oder
  nicht "file" startend). Klick: self._save_dvr_clip(entry["id"])

Schritt 5 — Implementiere _save_dvr_clip(entry_id, duration_sec=30) in
  player_recording_mixin.py:
  entry = self._find_entry(entry_id)
  if not entry: return
  src = str(entry.get("playback_src") or entry.get("src") or "")
  if not src: return
  from src.runtime.core import resolve_command
  from src.runtime.settings import load_download_dir
  import subprocess, datetime
  ffmpeg = resolve_command("ffmpeg")
  ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
  label = str(entry.get("label") or "clip").replace("/","_")
  out = load_download_dir() / f"{label}_clip_{ts}.mkv"
  subprocess.Popen([
      ffmpeg, "-y",
      "-i", src,
      "-t", str(duration_sec),
      "-c", "copy",
      str(out)
  ])
  self.status.value = f"Clip-Export: {out.name}"
  self.page.update()

Schritt 6 — Verifikation:
  python -m py_compile src/player/player_render_mixin.py src/player/player_recording_mixin.py

Schritt 7 — Commit:
  "Add DVR clip-save menu item for live player entries"
'@

# ---------------------------------------------------------------------------
# I8 — Silence-Detection nach Export
# ---------------------------------------------------------------------------
$promptI8 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Ziel: Nach einem Trim-Export (F3) optional ffmpeg silencedetect laufen lassen und
die gefundenen Stille-Zeitstempel als Info anzeigen.

Schritt 1 — Lies src/player/player_recording_mixin.py: Finde _export_time_range()
  (implementiert durch F3) oder die Trim-Export-Logik.

Schritt 2 — Implementiere _detect_silence(file_path: Path) -> list[tuple[float,float]]:
  from src.runtime.core import resolve_command
  import asyncio, re
  async def _detect_silence_async(file_path):
      ffmpeg = resolve_command("ffmpeg")
      proc = await asyncio.create_subprocess_exec(
          ffmpeg, "-i", str(file_path),
          "-af", "silencedetect=noise=-40dB:d=2",
          "-f", "null", "-",
          stdout=asyncio.subprocess.DEVNULL,
          stderr=asyncio.subprocess.PIPE
      )
      _, err = await proc.communicate()
      output = err.decode(errors="replace")
      starts = [float(m) for m in re.findall(r"silence_start: ([\d.]+)", output)]
      ends   = [float(m) for m in re.findall(r"silence_end: ([\d.]+)", output)]
      return list(zip(starts, ends))

Schritt 3 — In _export_time_range() nach dem subprocess.Popen:
  Nicht warten (Export laeuft im Hintergrund). Stattdessen nach einer kurzen Verzoegerung
  (oder als separater optionaler Aufruf) _detect_silence_async auf die EINGANGSDATEI
  (nicht die Ausgabe) aufrufen und Ergebnis in ft.AlertDialog zeigen:
  "Gefundene Stille (Eingabedatei):
  02:15 – 02:48
  07:30 – 08:01"
  Dialog nur anzeigen wenn mindestens eine Stille-Stelle gefunden wurde.

Schritt 4 — Verifikation:
  python -m py_compile src/player/player_recording_mixin.py

Schritt 5 — Commit:
  "Add silence detection report after trim export"
'@

# ---------------------------------------------------------------------------
# I9 — Favoriten-Tab im Player
# ---------------------------------------------------------------------------
$promptI9 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Aktive Codebasis: src/.

Ziel: Gespeicherte Favoriten-Rooms direkt im Player als klickbare Kacheln anzeigen.

Schritt 1 — Lies src/runtime/settings.py: Finde wie Roomcard-Favoriten gespeichert
  und geladen werden (suche nach "favorite", "fav"). Notiere Datenstruktur eines Favoriten
  (hat er room_url, room_name, thumbnail?).

Schritt 2 — Lies src/player/player_render_mixin.py: Finde wo Tabs oder
  Haupt-Navigationselemente gebaut werden. Verstehe wie neue Abschnitte eingefuegt werden.

Schritt 3 — Lege einen neuen Bereich "Favoriten" an — als ft.ExpansionTile oder als
  zusaetzlicher Abschnitt unterhalb der Quellliste (nicht als voller Tab wenn aufwendig).
  Zeigt eine ft.GridView oder ft.Column mit je einem ft.ElevatedButton pro Favorit:
  Label = room_name, On-Click = self.add_sources([room_url]).
  Leer-Zustand: ft.Text("Keine Favoriten gespeichert") mit Hinweis auf Roomcards.

Schritt 4 — Lade Favoriten beim Start des Panels (lazy, beim ersten Aufklappen oder
  beim App-Start). Hilfsmethode _load_favorites_panel() in player_sources_mixin.py
  oder player_render_mixin.py.

Schritt 5 — Verifikation:
  python -m py_compile src/player/player_render_mixin.py src/player/player_sources_mixin.py
  python .\tests\verify_player_grid.py

Schritt 6 — Commit:
  "Add favorites panel to player for quick room access"
'@

# ---------------------------------------------------------------------------
# T16-6 — Live-Cache, Growing-File, Close-Window, Roomcards-Handoff
# ---------------------------------------------------------------------------
$promptT166 = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" (Branch claude/sleepy-bohr-ezzx75).
Testdatei: tests\verify_player_grid.py. Plan: docs\plan_next_steps.md Abschnitt T16-6.

Vier Gruppen:

A - Live-Cache Verzeichnis: Test erwartet Download-Dir, Code schreibt in Temp-Dir.
  Lies _start_live_cache_source o.ae. Kleinste Korrektur.

B - Growing-File-Refresh (5 Tests):
  Lies _refresh_growing_file o.ae. Passe Mocks und Assertions an aktuellen Ablauf an.

C - Close-Window Live-Cache-Prompts (3 Tests):
  Grep nach Prompt-Methode im close_window-Ablauf. Passe Mock-Targets und Assertions an.

D - Roomcards-Handoff (2 Tests):
  Lies Handoff-Methode. Passe Mock-Setup und Call-Assertions an aktuelle Signatur an.

Verifikation: python .\tests\verify_player_grid.py
  Ziel: 0 Fehler. Falls Fehler: ersten Traceback ausgeben, stoppen.

Commit: "T16-6: Fix live-cache, growing-file, close-window and handoff test drift"
'@

# ---------------------------------------------------------------------------
# Consolidate: src/runtime/video_dl — Claude prompt + run-step
$promptConsolidate = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)" auf einem neuen Branch `chore/claude/consolidate-video-dl`.
Aktive Codebasis: src/runtime/video_dl + src/runtime + src/player.

Aufgabe (high effort): Konsolidiere das vorhandene Paket `src/runtime/video_dl` als wiederverwendbares Modul:

1) Inventarisierung: liste alle Dateien, public API-Funktionen/klassen, Abhängigkeiten und potenzielle Seiteneffekte (module-level code, logging, global state).
2) Vorschlag für Modulstruktur: Aufteilung in `video_dl/core.py`, `video_dl/hls.py`, `video_dl/extractor.py`, `video_dl/utils.py` (audio-sync, loudness), plus Tests/fixtures. Liefere eine Import-Map (alte Pfade -> neue Pfade) und minimalen CHANGELOG-Eintrag.
3) Implementiere das Patch-Set in Git: erstelle Branch `chore/claude/consolidate-video-dl`, verschiebe/rename Dateien, aktualisiere alle Importe (download_strategy, player_mixins, hls_download, dl_cb). Führe nur die nötigen API-Adaptionen durch und liefere kleine Kompatibilitäts-Wrappers wenn nötig.
4) Tests & Verifikation:
   - Führe `python -m py_compile` für geänderte Dateien aus.
   - Führe headless verifier: `python .\tests\verify_player_grid.py` und melde Failures.
   - Falls Failures auftreten, ergänze minimal-fix commits mit erklärenden Nachrichten.
5) PR & Rollback: Erzeuge PR-Beschreibung mit Diff-Highlights, Test-Output, Risiken und Rollback-Schritten (z.B. Revert-Commit-Befehl).

Output: 1) Konsolidierungs-Plan (kurz) + 2) Konkretes Patch-Set (commit-ready) + 3) Prüfbericht (py_compile + verifier) + 4) PR-Text.
'@

# Move video_dl: add Claude prompt
$promptMoveVideoDL = @'
Du arbeitest im Repo "E:\Neuer Ordner (2)\Neuer Ordner (2)".
Branch: chore/move-video-dl (create if missing).

Aufgabe: Verschiebe das Paket `src/runtime/video_dl` nach `archive/video_dl` (Archivierung) und aktualisiere alle Importe entsprechend.

Schritte:
1) Erzeuge Branch `chore/move-video-dl`.
2) Verschiebe die Dateien (git mv) von src\runtime\video_dl -> archive\video_dl.
3) Suche und aktualisiere alle Import-Pfade, die auf `src.runtime.video_dl` verweisen.
4) Stelle sicher, dass `archive/video_dl/__init__.py` existiert und die API-Pfade kompatibel sind.
5) Verifikation:
   - python -m py_compile für geänderte Dateien
   - python .\tests\verify_player_grid.py
6) Commit-Message: "Archive video_dl: move src/runtime/video_dl -> archive/video_dl" und PR mit Risiken + Rollback.

Hinweise:
- IDE zeigt "Refactoring‑Vorschau" vor Anwendung; CLI git mv + scripted replace gibt volle Kontrolle.
- Verwende claude-sonnet-5 (high) wenn ein Patch‑Set erstellt werden soll; für reine Inventarisierung reicht ein kurzläufer (claude-opus-4-8).
'@

# Dispatcher
# ---------------------------------------------------------------------------
switch ($Step) {
    "Consolidate" { $pf = $promptConsolidateFile; if (-not (Test-Path $pf)) { $tmp = Join-Path $PSScriptRoot 'docs\prompts\consolidate_video_dl_prompt.txt'; Set-Content -Path $tmp -Value $promptConsolidate -Encoding UTF8; $pf = $tmp } ; Start-BackgroundClaudePrompt -PromptPath $pf -Label 'consolidate_video_dl' -Model $SONNET }

    # B5a — Parallel task group: start key prompts and capture outputs to docs\claude_responses
    "B5a" {
        Write-Host "Launching B5a parallel tasks (background Claude jobs)" -ForegroundColor Cyan
        $tasks = @(
            @{file='docs\prompts\MoveVideoDL_prompt.txt'; label='move_video_dl'},
            @{file='docs\prompts\consolidate_video_dl_prompt.txt'; label='consolidate_video_dl'},
            @{file='docs\prompts\T16-6_live_cache_handoff.txt'; label='t16_live_cache'}
        )
        foreach ($t in $tasks) {
            $p = Join-Path -Path $PSScriptRoot -ChildPath $t.file
            if (Test-Path $p) {
                Start-BackgroundClaudePrompt -PromptPath $p -Label $t.label -Model $SONNET | Out-Null
                Start-Sleep -Milliseconds 250
            } else {
                Write-Host "Prompt missing: $p" -ForegroundColor Yellow
            }
        }
        Write-Host "B5a tasks launched. Outputs will be in docs\\claude_responses." -ForegroundColor Green
    }

    "F3"    { $pf = Ensure-PromptFile -VarName 'promptF3' -FileName 'F3_video_trim_export'; Start-BackgroundClaudePrompt -PromptPath $pf -Label 'F3_video_trim_export' -Model $SONNET }
    "F4"    { $pf = Ensure-PromptFile -VarName 'promptF4' -FileName 'F4_video_suffixes'; Start-BackgroundClaudePrompt -PromptPath $pf -Label 'F4_video_suffixes' -Model $SONNET }
    "F5"    { $pf = Ensure-PromptFile -VarName 'promptF5' -FileName 'F5_thumbnail_preview'; Start-BackgroundClaudePrompt -PromptPath $pf -Label 'F5_thumbnail_preview' -Model $SONNET }
    "F6"    { $pf = Ensure-PromptFile -VarName 'promptF6' -FileName 'F6_status_history_tooltip'; Start-BackgroundClaudePrompt -PromptPath $pf -Label 'F6_status_history_tooltip' -Model $SONNET }
    "G1"    { $pf = Ensure-PromptFile -VarName 'promptG1' -FileName 'G1_rcw3_viewport_refresh'; Start-BackgroundClaudePrompt -PromptPath $pf -Label 'G1_rcw3_viewport_refresh' -Model $SONNET }
    "G4"    { $pf = Ensure-PromptFile -VarName 'promptG4' -FileName 'G4_av_sync_analysis_fix'; Start-BackgroundClaudePrompt -PromptPath $pf -Label 'G4_av_sync_analysis_fix' -Model $SONNET }
    "G5"    { $pf = Ensure-PromptFile -VarName 'promptG5' -FileName 'G5_roomcards_slow_refresh'; Start-BackgroundClaudePrompt -PromptPath $pf -Label 'G5_roomcards_slow_refresh' -Model $SONNET }
    "H1"    { $pf = Ensure-PromptFile -VarName 'promptH1' -FileName 'H1_sqlite_download_db'; Start-BackgroundClaudePrompt -PromptPath $pf -Label 'H1_sqlite_download_db' -Model $SONNET }
    "T16-6" { $pf = Ensure-PromptFile -VarName 'promptT166' -FileName 'T16-6_live_cache_handoff'; Start-BackgroundClaudePrompt -PromptPath $pf -Label 'T16-6_live_cache_handoff' -Model $SONNET }
    "I6"    { $pf = Ensure-PromptFile -VarName 'promptI6' -FileName 'I6_dvr_clip_buffer'; Start-BackgroundClaudePrompt -PromptPath $pf -Label 'I6_dvr_clip_buffer' -Model $SONNET }
    "I8"    { $pf = Ensure-PromptFile -VarName 'promptI8' -FileName 'I8_silence_detection'; Start-BackgroundClaudePrompt -PromptPath $pf -Label 'I8_silence_detection' -Model $SONNET }
    "I9"    { $pf = Ensure-PromptFile -VarName 'promptI9' -FileName 'I9_favorites_tab'; Start-BackgroundClaudePrompt -PromptPath $pf -Label 'I9_favorites_tab' -Model $SONNET }
    "all" {
        Write-Host "Launching all prompts as background Claude jobs..." -ForegroundColor Cyan
        $allTasks = @(
            @{var='promptF3'; file='F3_video_trim_export'},
            @{var='promptF4'; file='F4_video_suffixes'},
            @{var='promptF5'; file='F5_thumbnail_preview'},
            @{var='promptF6'; file='F6_status_history_tooltip'},
            @{var='promptG1'; file='G1_rcw3_viewport_refresh'},
            @{var='promptG4'; file='G4_av_sync_analysis_fix'},
            @{var='promptG5'; file='G5_roomcards_slow_refresh'},
            @{var='promptH1'; file='H1_sqlite_download_db'},
            @{var='promptT166'; file='T16-6_live_cache_handoff'},
            @{var='promptI6'; file='I6_dvr_clip_buffer'},
            @{var='promptI8'; file='I8_silence_detection'},
            @{var='promptI9'; file='I9_favorites_tab'}
        )
        foreach ($t in $allTasks) {
            $pf = Ensure-PromptFile -VarName $t.var -FileName $t.file
            if ($pf) { Start-BackgroundClaudePrompt -PromptPath $pf -Label $t.file -Model $SONNET | Out-Null ; Start-Sleep -Milliseconds 200 }
        }
        Write-Host "`nAlle Schritte gestartet. Outputs will be in docs\\claude_responses." -ForegroundColor Green
        git log --oneline -8
    }
    default {
        Write-Host "Unbekannter Step: $Step" -ForegroundColor Red
        Write-Host "Gueltige Werte: Consolidate, B5a, F3-F6, G1, G4, G5, H1, T16-6, I6, I8, I9, all"
        exit 1
    }
}
