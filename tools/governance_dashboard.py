"""
PlayerGrid — Quality Governance Leitstand
Refined using the Atlas Design System (pacifio/ui).
Features live 2-zone layout with authentic Atlas Agent Execution Stream:
- Thoughts / Agent status
- Tool Call block with latency timer (.atlas-card / code block)
- Tool Response block (stdout / return)
- Real-time token, cost & runtime metrics bar
- Operator control triggers (Pause, Step, Inspect)
Compatible with Flet 0.85/0.86.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import sys
import flet as ft

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.governance_protocol import (  # noqa: E402
    create_dispatch,
    create_test_request,
    execute_test_request,
)

# --- ATLAS DESIGN SYSTEM TOKENS ---
BG_BASE = "#000000"          # Canvas
BG_SURFACE = "#0a0a0a"       # Panels / Sections
BG_RAISED = "#0f0f0f"        # Cards / Elevated
BG_HOVER = "#171717"         # Row / Node hover

BORDER_SUBTLE = "#141414"    # Inner divider
BORDER_DEFAULT = "#1e1e1e"   # Standard separator / hair-line
BORDER_STRONG = "#3d3d3d"    # Focus / active edge
BORDER_HIGHLIGHT = "#0070f3" # Vercel / Atlas blue highlight

TEXT_PRIMARY = "#ededed"     # Main body / headings
TEXT_SECONDARY = "#a1a1a1"   # Secondary copy
TEXT_TERTIARY = "#707070"    # Captions / metadata
TEXT_MUTED = "#525252"       # De-emphasized

STATUS_SUCCESS = "#22c55e"   # Green dot
STATUS_WARNING = "#cd9731"   # Amber dot
STATUS_ERROR = "#f44747"     # Error red dot
STATUS_INFO = "#6796e6"      # Info blue dot

FONT_CODE = "Consolas"


ROLES_DATA = {
    "coordinator": {
        "title": "Koordinator",
        "tag": "ORCHESTRATOR",
        "icon": ft.Icons.MY_LOCATION,
        "dot_color": STATUS_INFO,
        "status": "Aktiv / Running",
        "scope": "docs/active/GATE_STATUS.md",
        "forbidden": "src/ (Code), tests/ (Tests)",
        "agent_model": "Claude 3.5 Sonnet / Antigravity Orchestrator",
        "thought": "Ich analysiere die Spezifikation (Gate 1 PASS) und starte den Entwickler-Agenten mit exklusivem Write-Scope auf src/player/.",
        "tool_call": 'tool_call · dispatch_to_developer',
        "tool_time": "0.4s",
        "tool_payload": '{\n  "agent": "code-developer",\n  "scope": ["src/player/player_download_mixin.py"],\n  "task": "Exponentiellen Backoff bei Retry-Kaskaden einziehen",\n  "blind_testing": true\n}',
        "tool_response": "[✓] Code-Änderungen in src/ generiert. Blind-Testing-Schranke gewahrt. Tests werden an Test-Specialist übergeben.",
        "metrics": {"tokens": "12,847 / 128k ctx", "cost": "$0.04", "runtime": "1.2s"},
        "desc": "Zentrale Drehscheibe der Stern-Architektur. Hält das Blind-Testing aufrecht, verteilt atomare Arbeitsaufträge (Dispatch), sammelt Handoff-Ergebnisse und wacht über die 3 Quality Gates.",
        "model": "inherit / flash",
    },
    "controller": {
        "title": "Controller",
        "tag": "WATCHDOG",
        "icon": ft.Icons.SHIELD,
        "dot_color": STATUS_WARNING,
        "status": "Watchdog / Active",
        "scope": "Meta-Ebene (Budgets & Regeln)",
        "forbidden": "src/, tests/ tabu",
        "agent_model": "Gemini 1.5 Flash / Controller Guard",
        "thought": "Überwache Token-Verbrauch und Fehlversuche. Aktueller Sprint liegt bei 0 Fails. Kein Loop-Break erforderlich.",
        "tool_call": 'tool_call · audit_resource_budget',
        "tool_time": "0.1s",
        "tool_payload": '{\n  "max_allowed_fails": 2,\n  "current_fails": 0,\n  "token_limit": "50,000",\n  "model_policy": "pro_for_architecture_only"\n}',
        "tool_response": "[✓] Budget-Check bestanden. Modellwahl 'inherit' für Entwickler freigegeben.",
        "metrics": {"tokens": "3,410 / 128k ctx", "cost": "$0.005", "runtime": "0.3s"},
        "desc": "Ressourcen- und Modellwächter. Weist Modelle zu (pro nur für Architektur; flash/lite für Routine). Überwacht Redo-Schleifen und bricht Endlos-Debatten nach maximal 2 Fehlversuchen ab.",
        "model": "flash / flash_lite",
    },
    "planner": {
        "title": "Planer",
        "tag": "ARCHITEKT",
        "icon": ft.Icons.EDIT_DOCUMENT,
        "dot_color": STATUS_SUCCESS,
        "status": "Gate 1: PASS",
        "scope": "docs/active/*.md",
        "forbidden": "src/, tests/ absolut tabu",
        "agent_model": "Claude 3.5 Sonnet / Architecture Specialist",
        "thought": "Spezifikation für M2 Phase 1 ausgearbeitet. MRO-Prüfung gegen player_window_mixin abgeschlossen. Write-Scope exakt eingegrenzt.",
        "tool_call": 'tool_call · generate_execution_plan',
        "tool_time": "1.8s",
        "tool_payload": '{\n  "document": "docs/active/ui_trimmer_and_grid_enhancement_plan.md",\n  "status": "Gate 1 PASS",\n  "user_approved": true\n}',
        "tool_response": "[✓] Plan in docs/active/ abgelegt. Bereit für Entwickler-Dispatch.",
        "metrics": {"tokens": "24,190 / 128k ctx", "cost": "$0.08", "runtime": "2.4s"},
        "desc": "Analysiert Anforderungen, prüft Flet-APIs & Mixin-MRO, zerlegt Features in atomare Schritte und formuliert den exklusiven Write-Scope vor der Code-Freigabe.",
        "model": "pro / inherit",
    },
    "developer": {
        "title": "Entwickler",
        "tag": "BUILDER",
        "icon": ft.Icons.CODE,
        "dot_color": STATUS_WARNING,
        "status": "Ausführung / In Progress",
        "scope": "Nur freigegebene src/-Dateien",
        "forbidden": "tests/, docs/, alt/ tabu",
        "agent_model": "Claude 3.5 Sonnet / Code Developer",
        "thought": "Empfange Scope 'src/player/player_download_mixin.py'. Testdateien sind ausgeblendet. Implementiere Backoff-Logik mit non-blocking Timer.",
        "tool_call": 'tool_call · edit_file',
        "tool_time": "0.6s",
        "tool_payload": '{\n  "path": "src/player/player_download_mixin.py",\n  "change": "introduce retry_delay = min(max_delay, base * 2**attempt)",\n  "syntax_check": "py_compile clean"\n}',
        "tool_response": "[✓] 1 Replacement vorgenommen. AST Syntax-Prüfung 0 Errors. Handoff an Koordinator.",
        "metrics": {"tokens": "18,920 / 128k ctx", "cost": "$0.06", "runtime": "1.7s"},
        "desc": "Setzt Produktivcode um. Sieht und kennt keine Tests (Blind-Testing, Tautologie-Verbot)! Darf keine Tests manipulieren, um fehlerhaften Code passend zu machen.",
        "model": "inherit / flash",
    },
    "tester": {
        "title": "Tester",
        "tag": "CHALLENGER",
        "icon": ft.Icons.SCIENCE,
        "dot_color": STATUS_INFO,
        "status": "Blind-Test / Queued",
        "scope": "Nur tests/*.py",
        "forbidden": "src/ absolut tabu",
        "agent_model": "Claude 3.5 Sonnet / Adversarial QA Specialist",
        "thought": "Schreibe unabhängigen Test gegen Flet Controls ohne Mocks. Teste 10 Rapid-Disconnect-Events in Folge.",
        "tool_call": 'tool_call · run_pytest',
        "tool_time": "0.9s",
        "tool_payload": '{\n  "test_target": "tests/test_retry_backoff.py",\n  "interpreter": ".\\\\.venv\\\\Scripts\\\\python.exe",\n  "mode": "adversarial_no_mocks"\n}',
        "tool_response": "[✓] 10 passed in 0.88s (100% PASS, 0 failures, 0 skips). Gate 2 erreicht.",
        "metrics": {"tokens": "14,210 / 128k ctx", "cost": "$0.045", "runtime": "1.1s"},
        "desc": "Schreibt unabhängige Tests auf Basis der Spezifikation. Anti-Mock-Pflicht: Nutzt echte Flet-Controls und prüft Randfälle (Disconnects, Rapid Clicks).",
        "model": "inherit",
    },
    "auditor": {
        "title": "Auditor",
        "tag": "FORENSIK",
        "icon": ft.Icons.POLICY,
        "dot_color": STATUS_INFO,
        "status": "Gate 3: PENDING",
        "scope": "Read-Only Audit-Logs",
        "forbidden": "Keine Code-Änderungen",
        "agent_model": "Gemini 1.5 Flash / Forensic Auditor",
        "thought": "Führe 8-Punkte-Forensik auf Diff durch. Prüfe AST auf synchrone Blockaden und scanne nach englischen UI-Strings.",
        "tool_call": 'tool_call · forensic_code_audit',
        "tool_time": "0.3s",
        "tool_payload": '{\n  "anti_mock_check": "CLEAN",\n  "non_blocking_ui": "CLEAN",\n  "german_copy": "CLEAN",\n  "settings_store": "CLEAN"\n}',
        "tool_response": "[✓] Urteil: CLEAN. Keine Scheinfunktionen oder Testabschwächungen gefunden. Freigabe für Merge.",
        "metrics": {"tokens": "9,850 / 128k ctx", "cost": "$0.015", "runtime": "0.5s"},
        "desc": "Unbestechliche 8-Punkte-Forensik vor dem Release (Keine gefälschten Outputs, keine leeren Fassaden, keine Testabschwächung, Non-blocking UI, deutsche Texte, Settings-Integrität).",
        "model": "flash_lite / flash",
    },
    "advisory": {
        "title": "Advisory",
        "tag": "INNOVATION",
        "icon": ft.Icons.LIGHTBULB,
        "dot_color": STATUS_WARNING,
        "status": "Inspiration / Standby",
        "scope": "Read-Only / Inspiration",
        "forbidden": "Schreibt keinen Produktivcode",
        "agent_model": "Claude 3.5 Sonnet / Lateral Thinker",
        "thought": "Analysiere bestehende Stream-Copy-Verfahren aus GridPlayer. Schlage 1-Sekunden-GOP-Verlustschnitt vor.",
        "tool_call": 'tool_call · query_knowledge_base',
        "tool_time": "0.2s",
        "tool_payload": '{\n  "query": "ffmpeg_stream_copy lossless trimming",\n  "target": "E:/Projekte/_knowledge/playbooks/ffmpeg_stream_copy.md"\n}',
        "tool_response": "[✓] Best Practice Playbook geladen. Handoff an Planer übergeben.",
        "metrics": {"tokens": "6,120 / 128k ctx", "cost": "$0.02", "runtime": "0.4s"},
        "desc": "Liefert Best Practices aus Open Source (z. B. gridplayer, FFmpeg-Snippets) und schlägt radikale Vereinfachungen vor, bevor geplant wird.",
        "model": "flash / flash_lite",
    },
}

DISPATCH_SCOPES = {
    "planner": ["docs/active/"],
    "developer": ["src/", "tools/"],
    "tester": ["tests/"],
    "auditor": [".agents/governance/"],
}


def atlas_code_chip(text: str, is_allowed: bool = True) -> ft.Container:
    border_col = "#1e3a1e" if is_allowed else "#3a1e1e"
    text_col = "#86efac" if is_allowed else "#fca5a5"
    return ft.Container(
        content=ft.Text(text, font_family=FONT_CODE, size=11, color=text_col, weight=ft.FontWeight.W_500),
        bgcolor="#050505",
        padding=ft.Padding(7, 3, 7, 3),
        border_radius=4,
        border=ft.Border.all(1, border_col),
    )


def atlas_pill(text: str, dot_color: str = STATUS_INFO) -> ft.Container:
    return ft.Container(
        bgcolor="#121212",
        padding=ft.Padding(8, 3, 8, 3),
        border_radius=999,
        border=ft.Border.all(1, BORDER_DEFAULT),
        content=ft.Row(
            spacing=6,
            controls=[
                ft.Container(width=6, height=6, border_radius=3, bgcolor=dot_color),
                ft.Text(text, size=10.5, color=TEXT_SECONDARY, weight=ft.FontWeight.W_600),
            ],
        ),
    )


def main(page: ft.Page):
    page.title = "PlayerGrid — Quality Governance Leitstand"
    page.window.width = 1240
    page.window.height = 880
    page.window.min_width = 1000
    page.window.min_height = 720
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = BG_BASE
    page.padding = 16

    selected_role_key = ["coordinator"]
    is_paused = [False]

    # --- RECHTE SEITE: ATLAS AGENT EXECUTION STREAM CONTROLS ---
    insp_title = ft.Text("Koordinator", size=17, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY)
    insp_pill = atlas_pill("ORCHESTRATOR", STATUS_INFO)
    insp_status_text = ft.Text("Aktiv / Running", size=11.5, color="#38bdf8", font_family=FONT_CODE)

    agent_model_text = ft.Text(ROLES_DATA["coordinator"]["agent_model"], size=12, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY)
    agent_thought_text = ft.Text(f'"{ROLES_DATA["coordinator"]["thought"]}"', size=12, italic=True, color=TEXT_SECONDARY)

    tool_call_title = ft.Text(ROLES_DATA["coordinator"]["tool_call"], size=11.5, weight=ft.FontWeight.BOLD, color="#38bdf8", font_family=FONT_CODE)
    tool_time_badge = ft.Text(ROLES_DATA["coordinator"]["tool_time"], size=10.5, color=TEXT_TERTIARY, font_family=FONT_CODE)
    tool_payload_text = ft.Text(ROLES_DATA["coordinator"]["tool_payload"], size=11, font_family=FONT_CODE, color="#e2e8f0")

    tool_response_text = ft.Text(ROLES_DATA["coordinator"]["tool_response"], size=11.5, font_family=FONT_CODE, color="#86efac")

    # Live-Metriken Tokens
    metric_tokens = ft.Text(f"Tokens: {ROLES_DATA['coordinator']['metrics']['tokens']}", size=11, font_family=FONT_CODE, color=TEXT_SECONDARY)
    metric_cost = ft.Text(f"Kosten: {ROLES_DATA['coordinator']['metrics']['cost']}", size=11, font_family=FONT_CODE, color=TEXT_SECONDARY)
    metric_runtime = ft.Text(f"Laufzeit: {ROLES_DATA['coordinator']['metrics']['runtime']}", size=11, font_family=FONT_CODE, color=TEXT_SECONDARY)

    pause_btn_text = ft.Text("[ ⏸ ] Agent pausieren", size=11, font_family=FONT_CODE, color=TEXT_PRIMARY)

    def toggle_pause(e):
        is_paused[0] = not is_paused[0]
        if is_paused[0]:
            pause_btn_text.value = "[ ▶ ] Agent fortsetzen"
            insp_status_text.value = "Pausiert / On Hold"
            insp_status_text.color = STATUS_WARNING
            snack = ft.SnackBar(ft.Text("⏸️ Agent-Ausführung pausiert!"), open=True)
        else:
            pause_btn_text.value = "[ ⏸ ] Agent pausieren"
            insp_status_text.value = ROLES_DATA[selected_role_key[0]]["status"]
            insp_status_text.color = "#38bdf8"
            snack = ft.SnackBar(ft.Text("▶️ Agent-Ausführung fortgesetzt!"), open=True)
        page.overlay.append(snack)
        page.update()

    def update_inspector(role_key: str):
        selected_role_key[0] = role_key
        d = ROLES_DATA[role_key]
        insp_title.value = d["title"]
        insp_pill.content.controls[0].bgcolor = d["dot_color"]
        insp_pill.content.controls[1].value = d["tag"]
        insp_status_text.value = d["status"]
        insp_status_text.color = "#38bdf8" if "PASS" not in d["status"] else "#86efac"

        agent_model_text.value = d["agent_model"]
        agent_thought_text.value = f'"{d["thought"]}"'
        tool_call_title.value = d["tool_call"]
        tool_time_badge.value = d["tool_time"]
        tool_payload_text.value = d["tool_payload"]
        tool_response_text.value = d["tool_response"]

        metric_tokens.value = f"Tokens: {d['metrics']['tokens']}"
        metric_cost.value = f"Kosten: {d['metrics']['cost']}"
        metric_runtime.value = f"Laufzeit: {d['metrics']['runtime']}"
        page.update()

    # --- LINKE SEITE: STERN-TOPOLOGIE WIDGETS ---
    def make_atlas_satellite(role_key: str, width: int = 120) -> ft.Container:
        d = ROLES_DATA[role_key]
        return ft.Container(
            width=width,
            padding=ft.Padding(10, 8, 10, 8),
            border_radius=6,
            bgcolor=BG_SURFACE,
            border=ft.Border.all(1, BORDER_DEFAULT),
            ink=True,
            on_click=lambda e: update_inspector(role_key),
            content=ft.Column(
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=3,
                controls=[
                    ft.Icon(d["icon"], size=17, color=TEXT_SECONDARY),
                    ft.Text(d["title"], size=12, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                    ft.Row(
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=4,
                        controls=[
                            ft.Container(width=5, height=5, border_radius=2.5, bgcolor=d["dot_color"]),
                            ft.Text(d["tag"], size=8.5, color=TEXT_TERTIARY, font_family=FONT_CODE),
                        ],
                    ),
                ],
            ),
        )

    # Atlas Central Hub
    hub_card = ft.Container(
        width=190,
        padding=ft.Padding(12, 10, 12, 10),
        border_radius=8,
        bgcolor=BG_SURFACE,
        border=ft.Border.all(1.2, BORDER_HIGHLIGHT),
        ink=True,
        on_click=lambda e: update_inspector("coordinator"),
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=3,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=6,
                    controls=[
                        ft.Icon(ft.Icons.MY_LOCATION, size=17, color="#38bdf8"),
                        ft.Text("KOORDINATOR", size=13, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    ],
                ),
                ft.Text("Zentraler Stern-Hub", size=10.5, color=TEXT_TERTIARY),
                atlas_pill("DISPATCHER & GATEKEEPER", STATUS_INFO),
            ],
        ),
    )

    controller_card = ft.Container(
        width=135,
        padding=ft.Padding(10, 8, 10, 8),
        border_radius=6,
        bgcolor=BG_SURFACE,
        border=ft.Border.all(1, BORDER_DEFAULT),
        ink=True,
        on_click=lambda e: update_inspector("controller"),
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=3,
            controls=[
                ft.Icon(ft.Icons.SHIELD, size=15, color="#f59e0b"),
                ft.Text("CONTROLLER", size=11, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                ft.Text("Budget & Fails", size=9, color=TEXT_TERTIARY, font_family=FONT_CODE),
            ],
        ),
    )

    advisory_card = ft.Container(
        width=135,
        padding=ft.Padding(10, 8, 10, 8),
        border_radius=6,
        bgcolor=BG_SURFACE,
        border=ft.Border.all(1, BORDER_DEFAULT),
        ink=True,
        on_click=lambda e: update_inspector("advisory"),
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=3,
            controls=[
                ft.Icon(ft.Icons.LIGHTBULB, size=15, color="#eab308"),
                ft.Text("ADVISORY", size=11, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                ft.Text("APIs & Patterns", size=9, color=TEXT_TERTIARY, font_family=FONT_CODE),
            ],
        ),
    )

    star_topology_view = ft.Container(
        padding=16,
        border_radius=8,
        border=ft.Border.all(1, BORDER_DEFAULT),
        bgcolor=BG_BASE,
        content=ft.Column(
            spacing=14,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                # Top Row: User & Gates
                ft.Container(
                    padding=ft.Padding(12, 6, 12, 6),
                    border_radius=6,
                    bgcolor=BG_SURFACE,
                    border=ft.Border.all(1, BORDER_DEFAULT),
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.CENTER,
                        spacing=8,
                        controls=[
                            ft.Icon(ft.Icons.PERSON, size=15, color=TEXT_SECONDARY),
                            ft.Text("BENUTZER / PRODUCT OWNER (Gate 1 & Gate 3 Freigaben)", size=11, weight=ft.FontWeight.W_600, color=TEXT_PRIMARY),
                        ],
                    ),
                ),
                ft.Icon(ft.Icons.ARROW_DOWNWARD, size=14, color=TEXT_MUTED),
                # Mid Row: Advisory <-> Hub <-> Controller
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=10,
                    controls=[
                        advisory_card,
                        ft.Icon(ft.Icons.COMPARE_ARROWS, size=15, color=TEXT_MUTED),
                        hub_card,
                        ft.Icon(ft.Icons.COMPARE_ARROWS, size=15, color=TEXT_MUTED),
                        controller_card,
                    ],
                ),
                # Star Dispatch Rays Down
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=28,
                    controls=[
                        ft.Column(horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2, controls=[
                            ft.Icon(ft.Icons.ARROW_DOWNWARD, size=13, color=TEXT_MUTED),
                            ft.Text("Dispatch 1", size=9, color=TEXT_TERTIARY, font_family=FONT_CODE),
                        ]),
                        ft.Column(horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2, controls=[
                            ft.Icon(ft.Icons.ARROW_DOWNWARD, size=13, color=TEXT_MUTED),
                            ft.Text("Dispatch 2", size=9, color=TEXT_TERTIARY, font_family=FONT_CODE),
                        ]),
                        ft.Column(horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2, controls=[
                            ft.Icon(ft.Icons.ARROW_DOWNWARD, size=13, color=TEXT_MUTED),
                            ft.Text("Dispatch 3", size=9, color=TEXT_TERTIARY, font_family=FONT_CODE),
                        ]),
                        ft.Column(horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=2, controls=[
                            ft.Icon(ft.Icons.ARROW_DOWNWARD, size=13, color=TEXT_MUTED),
                            ft.Text("Dispatch 4", size=9, color=TEXT_TERTIARY, font_family=FONT_CODE),
                        ]),
                    ],
                ),
                # Satellites Row
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_EVENLY,
                    controls=[
                        make_atlas_satellite("planner", 120),
                        make_atlas_satellite("developer", 120),
                        make_atlas_satellite("tester", 120),
                        make_atlas_satellite("auditor", 120),
                    ],
                ),
                # Isolationsschranke unten (perfekt zentriert)
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    controls=[
                        ft.Container(
                            padding=ft.Padding(12, 5, 12, 5),
                            border_radius=4,
                            bgcolor="#140606",
                            border=ft.Border.all(1, "#361212"),
                            content=ft.Row(
                                alignment=ft.MainAxisAlignment.CENTER,
                                spacing=8,
                                controls=[
                                    ft.Icon(ft.Icons.LOCK, size=13, color="#f87171"),
                                    ft.Text("ISOLATIONS-SCHRANKE: Keine direkte Kommunikation unter den Satelliten (Blind-Testing)", size=9.5, color="#fca5a5", font_family=FONT_CODE, weight=ft.FontWeight.W_500),
                                    ft.Icon(ft.Icons.LOCK, size=13, color="#f87171"),
                                ],
                            ),
                        ),
                    ],
                ),
            ],
        ),
    )

    # --- RECHTE SEITE: ATLAS AGENT EXECUTION STREAM PANEL ---
    agent_execution_panel = ft.Container(
        padding=16,
        border_radius=8,
        border=ft.Border.all(1, BORDER_DEFAULT),
        bgcolor=BG_SURFACE,
        content=ft.Column(
            spacing=10,
            controls=[
                # Top Header: >_ Role + Pill + Status
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Row(
                            spacing=8,
                            controls=[
                                ft.Text(">_", size=16, weight=ft.FontWeight.BOLD, color=TEXT_TERTIARY, font_family=FONT_CODE),
                                insp_title,
                                insp_pill,
                            ],
                        ),
                        insp_status_text,
                    ],
                ),
                ft.Divider(height=1, color=BORDER_DEFAULT),
                # 1. Agent & Thought Box
                ft.Container(
                    padding=ft.Padding(10, 8, 10, 8),
                    border_radius=6,
                    bgcolor=BG_RAISED,
                    border=ft.Border.all(1, BORDER_DEFAULT),
                    content=ft.Column(
                        spacing=4,
                        controls=[
                            ft.Row(spacing=6, controls=[
                                ft.Icon(ft.Icons.SMART_TOY, size=15, color="#a78bfa"),
                                ft.Text("Agent ·", size=11, color=TEXT_TERTIARY, font_family=FONT_CODE),
                                agent_model_text,
                            ]),
                            agent_thought_text,
                        ],
                    ),
                ),
                # 2. Tool Call Block (.atlas-card with timer)
                ft.Container(
                    padding=10,
                    border_radius=6,
                    bgcolor="#050505",
                    border=ft.Border.all(1, BORDER_DEFAULT),
                    content=ft.Column(
                        spacing=6,
                        controls=[
                            ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                controls=[
                                    ft.Row(spacing=6, controls=[
                                        ft.Icon(ft.Icons.SETTINGS, size=14, color="#38bdf8"),
                                        tool_call_title,
                                    ]),
                                    tool_time_badge,
                                ],
                            ),
                            ft.Container(
                                padding=ft.Padding(8, 6, 8, 6),
                                bgcolor="#020202",
                                border_radius=4,
                                border=ft.Border.all(0.8, BORDER_SUBTLE),
                                content=tool_payload_text,
                            ),
                        ],
                    ),
                ),
                # 3. Tool Response Block
                ft.Container(
                    padding=ft.Padding(10, 7, 10, 7),
                    border_radius=6,
                    bgcolor="#071207",
                    border=ft.Border.all(1, "#163316"),
                    content=ft.Row(
                        spacing=6,
                        controls=[
                            ft.Icon(ft.Icons.CHECK_CIRCLE, size=14, color="#22c55e"),
                            ft.Text("tool_response ·", size=11, color="#86efac", font_family=FONT_CODE, weight=ft.FontWeight.BOLD),
                            ft.Container(expand=True, content=tool_response_text),
                        ],
                    ),
                ),
                # 4. Live Metriken Bar
                ft.Container(
                    padding=ft.Padding(10, 6, 10, 6),
                    border_radius=4,
                    bgcolor=BG_RAISED,
                    border=ft.Border.all(1, BORDER_DEFAULT),
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            metric_tokens,
                            ft.Text("|", size=11, color=TEXT_MUTED),
                            metric_cost,
                            ft.Text("|", size=11, color=TEXT_MUTED),
                            metric_runtime,
                        ],
                    ),
                ),
                # 5. Operator Quick Actions (Cmd shortcuts style)
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Container(
                            ink=True,
                            on_click=toggle_pause,
                            padding=ft.Padding(8, 4, 8, 4),
                            border_radius=4,
                            bgcolor="#181818",
                            border=ft.Border.all(1, BORDER_DEFAULT),
                            content=pause_btn_text,
                        ),
                        ft.Container(
                            padding=ft.Padding(8, 4, 8, 4),
                            border_radius=4,
                            bgcolor="#181818",
                            border=ft.Border.all(1, BORDER_DEFAULT),
                            content=ft.Text("[ ⌘L ] Fullscreen Logs", size=11, font_family=FONT_CODE, color=TEXT_SECONDARY),
                        ),
                    ],
                ),
            ],
        ),
    )

    # --- UNTERE LEISTE MIT SCHNELLAKTIONEN ---
    def copy_current_dispatch(e):
        key = selected_role_key[0]
        data = ROLES_DATA[key]
        if key not in DISPATCH_SCOPES:
            snack = ft.SnackBar(
                ft.Text("Dispatches dürfen ausschließlich an Fachrollen gesendet werden."),
                open=True,
            )
            page.overlay.append(snack)
            page.update()
            return
        try:
            dispatch = create_dispatch(
                role=key,
                task=data["thought"],
                scope=DISPATCH_SCOPES[key],
                forbidden=data["forbidden"],
                model=data["model"],
            )
        except (OSError, ValueError) as exc:
            snack = ft.SnackBar(ft.Text(f"Dispatch konnte nicht erstellt werden: {exc}"), open=True)
            page.overlay.append(snack)
            page.update()
            return
        text = (
            "### DISPATCH-PROTOKOLL\n"
            f"- **ID:** `{dispatch['id']}`\n"
            f"- **Kanal:** `{dispatch['channel']}`\n"
            f"- **Empfänger:** `{key}` ({data['title']})\n"
            f"- **Freigegebener Write-Scope:** `{', '.join(dispatch['write_scope'])}`\n"
            f"- **Tabu-Zonen:** `{dispatch['forbidden']}`\n"
            f"- **Fachliche Aufgabe:** {dispatch['task']}\n"
            f"- **Modell-Budget:** {dispatch['model']}\n"
            f"- **Status:** `{dispatch['status']}`"
        )
        page.set_clipboard(text)
        tool_response_text.value = f"[✓] Koordinator-Dispatch {dispatch['id']} in die Governance-Warteschlange gestellt."
        tool_payload_text.value = json.dumps(dispatch, ensure_ascii=False, indent=2)
        snack = ft.SnackBar(
            ft.Text(f"📋 Dispatch '{dispatch['id']}' über den Koordinator erstellt."),
            open=True,
        )
        page.overlay.append(snack)
        page.update()

    async def run_targeted_test_async():
        try:
            request = create_test_request(test_target="playergrid-verifier")
        except (OSError, ValueError) as exc:
            snack = ft.SnackBar(ft.Text(f"Testauftrag konnte nicht erstellt werden: {exc}"), open=True)
            page.overlay.append(snack)
            page.update()
            return
        snack = ft.SnackBar(
            ft.Text(f"🧪 Koordinator-Testauftrag {request['id']} läuft..."),
            open=True,
        )
        page.overlay.append(snack)
        page.update()
        try:
            result = await asyncio.to_thread(execute_test_request, request["id"])
            msg = (
                f"✅ Koordinator-Test PASS ({result['id']})"
                if result["status"] == "passed"
                else f"❌ Koordinator-Test FAIL ({result['id']}, Code {result['returncode']})"
            )
            tool_response_text.value = (
                f"[{'✓' if result['status'] == 'passed' else '✗'}] "
                f"Testauftrag {result['id']}: {result['status']}"
            )
            tool_payload_text.value = json.dumps(result, ensure_ascii=False, indent=2)
        except (OSError, ValueError, TimeoutError) as exc:
            msg = f"Koordinator-Testauftrag fehlgeschlagen: {exc}"
        snack2 = ft.SnackBar(ft.Text(msg), open=True)
        page.overlay.append(snack2)
        page.update()

    def run_targeted_test(e):
        page.run_task(run_targeted_test_async)

    bottom_action_bar = ft.Container(
        padding=ft.Padding(12, 8, 12, 8),
        border_radius=6,
        bgcolor=BG_SURFACE,
        border=ft.Border.all(1, BORDER_DEFAULT),
        content=ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.Row(
                    spacing=8,
                    controls=[
                        ft.Button(
                            "Dispatch kopieren",
                            icon=ft.Icons.COPY,
                            on_click=copy_current_dispatch,
                            style=ft.ButtonStyle(bgcolor="#1c1c1c", color=TEXT_PRIMARY),
                        ),
                        ft.Button(
                            "Unit-Verifier ausführen",
                            icon=ft.Icons.PLAY_ARROW,
                            on_click=run_targeted_test,
                            style=ft.ButtonStyle(bgcolor="#1c1c1c", color=TEXT_PRIMARY),
                        ),
                    ],
                ),
                ft.Row(
                    spacing=12,
                    controls=[
                        ft.Text("Meilenstein: M2 (UI, Trimmer & Grid)", size=11.5, color=TEXT_SECONDARY, font_family=FONT_CODE),
                        atlas_pill("GATE 1: PASS | GATE 2: PENDING", STATUS_WARNING),
                    ],
                ),
            ],
        ),
    )

    page.add(
        ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            controls=[
                ft.Row(
                    spacing=8,
                    controls=[
                        ft.Icon(ft.Icons.SHIELD, size=20, color=TEXT_PRIMARY),
                        ft.Text("PlayerGrid — Quality Governance Leitstand", size=17, weight=ft.FontWeight.BOLD, color=TEXT_PRIMARY),
                    ],
                ),
                atlas_pill("ATLAS AGENT UI SPECIFICATION", STATUS_SUCCESS),
            ],
        ),
        ft.Divider(height=1, color=BORDER_DEFAULT),
        ft.Row(
            expand=True,
            spacing=14,
            controls=[
                ft.Container(content=star_topology_view, expand=5),
                ft.Container(content=agent_execution_panel, expand=6),
            ],
        ),
        bottom_action_bar,
    )


if __name__ == "__main__":
    ft.app(target=main)
