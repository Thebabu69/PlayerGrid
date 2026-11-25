@echo off
REM Parallel task runner for Claude prompts
REM Usage: run_tasks_parallel.bat [group]
REM Groups: all, video_dl, ui, core, roomcards, infra, consolidate, movevideodl
REM Bereinigt 2026-07-11: erledigte Steps (E1,E2,E3,F1,F2,G3,G6,I1,I5,row2,row3)
REM entfernt. Aktuelle Prioritaet/Status: docs\TODO_COPILOT_RUNBOOK.md

setlocal enabledelayedexpansion
set MODEL=claude-sonnet-5
if "%~1"=="" (set GROUP=all) else (set GROUP=%~1)

echo Starting task group: %GROUP%  (model: %MODEL%)

def start_prompt(file,label) >nul 2>&1 (
    REM Helper not available in cmd; expand inline below
)

REM Video DL related tasks
if /I "%GROUP%"=="all" goto :start_all
if /I "%GROUP%"=="video_dl" goto :start_video_dl
if /I "%GROUP%"=="ui" goto :start_ui
if /I "%GROUP%"=="core" goto :start_core
if /I "%GROUP%"=="roomcards" goto :start_roomcards
if /I "%GROUP%"=="infra" goto :start_infra
if /I "%GROUP%"=="consolidate" goto :start_consolidate
if /I "%GROUP%"=="movevideodl" goto :start_movevideodl

echo Unknown group '%GROUP%'. Valid: all, video_dl, ui, core, roomcards, infra, consolidate, movevideodl
exit /B 2

:start_all
call :start_video_dl
call :start_ui
call :start_core
call :start_roomcards
call :start_infra
call :start_consolidate
goto :done

:start_video_dl
echo Starting Video-DL tasks...
start "claude-t16" powershell -NoProfile -ExecutionPolicy Bypass -Command ". .\\run_plan.ps1; Start-BackgroundClaudePrompt -PromptPath 'docs\\prompts\\T16-6_live_cache_handoff.txt' -Label 'T16-6_live_cache_handoff' -Model %MODEL%"
start "claude-i6" powershell -NoProfile -ExecutionPolicy Bypass -Command ". .\\run_plan.ps1; Start-BackgroundClaudePrompt -PromptPath 'docs\\prompts\\I6_dvr_clip_buffer.txt' -Label 'I6_dvr_clip_buffer' -Model %MODEL%"
goto :eof

:start_ui
echo Starting UI tasks (player dialogs, card UI)...
start "claude-f5" powershell -NoProfile -ExecutionPolicy Bypass -Command ". .\\run_plan.ps1; Start-BackgroundClaudePrompt -PromptPath 'docs\\prompts\\F5_thumbnail_preview.txt' -Label 'F5_thumbnail_preview' -Model %MODEL%"
start "claude-f6" powershell -NoProfile -ExecutionPolicy Bypass -Command ". .\\run_plan.ps1; Start-BackgroundClaudePrompt -PromptPath 'docs\\prompts\\F6_status_history_tooltip.txt' -Label 'F6_status_history_tooltip' -Model %MODEL%"
start "claude-f4" powershell -NoProfile -ExecutionPolicy Bypass -Command ". .\\run_plan.ps1; Start-BackgroundClaudePrompt -PromptPath 'docs\\prompts\\F4_video_suffixes.txt' -Label 'F4_video_suffixes' -Model %MODEL%"
goto :eof

:start_core
echo Starting core small-fix tasks...
echo Keine offenen Core-Tasks in dieser Gruppe (E1/E2/I1/I5 erledigt, siehe docs\TODO_COPILOT_RUNBOOK.md).
goto :eof

:start_roomcards
echo Starting roomcards tasks...
start "claude-g1" powershell -NoProfile -ExecutionPolicy Bypass -Command ". .\\run_plan.ps1; Start-BackgroundClaudePrompt -PromptPath 'docs\\prompts\\G1_rcw3_viewport_refresh.txt' -Label 'G1_rcw3_viewport_refresh' -Model %MODEL%"
start "claude-g5" powershell -NoProfile -ExecutionPolicy Bypass -Command ". .\\run_plan.ps1; Start-BackgroundClaudePrompt -PromptPath 'docs\\prompts\\G5_roomcards_slow_refresh.txt' -Label 'G5_roomcards_slow_refresh' -Model %MODEL%"
goto :eof

:start_infra
echo Starting infra/database/analysis tasks...
start "claude-h1" powershell -NoProfile -ExecutionPolicy Bypass -Command ". .\\run_plan.ps1; Start-BackgroundClaudePrompt -PromptPath 'docs\\prompts\\H1_sqlite_download_db.txt' -Label 'H1_sqlite_download_db' -Model %MODEL%"
start "claude-g4" powershell -NoProfile -ExecutionPolicy Bypass -Command ". .\\run_plan.ps1; Start-BackgroundClaudePrompt -PromptPath 'docs\\prompts\\G4_av_sync_analysis_fix.txt' -Label 'G4_av_sync_analysis_fix' -Model %MODEL%"
start "claude-i8" powershell -NoProfile -ExecutionPolicy Bypass -Command ". .\\run_plan.ps1; Start-BackgroundClaudePrompt -PromptPath 'docs\\prompts\\I8_silence_detection.txt' -Label 'I8_silence_detection' -Model %MODEL%"
goto :eof

:start_consolidate
echo Starting Consolidate (video_dl consolidation)...
start "claude-consolidate" powershell -NoProfile -ExecutionPolicy Bypass -Command ". .\\run_plan.ps1; Start-BackgroundClaudePrompt -PromptPath 'docs\\prompts\\consolidate_video_dl_prompt.txt' -Label 'consolidate_video_dl' -Model %MODEL%"
goto :eof

:start_movevideodl
echo Starting MoveVideoDL prompt...
start "claude-movevideo" powershell -NoProfile -ExecutionPolicy Bypass -Command ". .\\run_plan.ps1; Start-BackgroundClaudePrompt -PromptPath 'docs\\prompts\\MoveVideoDL_prompt.txt' -Label 'MoveVideoDL' -Model %MODEL%"
goto :eof

:done
echo Launched requested tasks. Each task runs in its own window.
echo Monitor the Claude CLI windows and review commits when each session completes.
pause
endlocal