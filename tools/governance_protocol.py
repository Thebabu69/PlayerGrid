"""Persistent coordinator-only dispatch and handoff protocol for PlayerGrid."""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parents[1]
GOVERNANCE_ROOT = PROJECT_ROOT / ".agents" / "governance"
DISPATCH_DIR = GOVERNANCE_ROOT / "dispatches"
HANDOFF_DIR = GOVERNANCE_ROOT / "handoffs"
TEST_REQUEST_DIR = GOVERNANCE_ROOT / "test_requests"

ROLE_SCOPES = {
    "planner": ("docs/active/",),
    "developer": ("src/", "tools/"),
    "tester": ("tests/",),
    "auditor": (".agents/governance/",),
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ensure_directories() -> None:
    for directory in (DISPATCH_DIR, HANDOFF_DIR, TEST_REQUEST_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def _write_json(path: Path, payload: dict) -> None:
    temporary_path = path.with_suffix(".tmp")
    temporary_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)


def _normalize_relative_path(value: str) -> str:
    normalized = value.replace("\\", "/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized


def _validate_scope(role: str, scope: list[str]) -> None:
    allowed_prefixes = ROLE_SCOPES.get(role)
    if not allowed_prefixes:
        raise ValueError(f"Unbekannte oder nicht dispatchbare Rolle: {role}")
    normalized_scope = [_normalize_relative_path(item) for item in scope]
    if not normalized_scope or any(
        not any(item.startswith(prefix) for prefix in allowed_prefixes)
        for item in normalized_scope
    ):
        allowed = ", ".join(allowed_prefixes)
        raise ValueError(f"Write-Scope für {role} verletzt; erlaubt: {allowed}")


def _validate_changed_files(dispatch: dict, changed_files: list[str]) -> None:
    scope = dispatch["write_scope"]
    for changed_file in changed_files:
        normalized_file = _normalize_relative_path(changed_file)
        if not any(
            normalized_file == allowed
            or allowed.endswith("/") and normalized_file.startswith(allowed)
            for allowed in scope
        ):
            raise ValueError(
                f"Handoff-Datei außerhalb des Dispatch-Scopes: {changed_file}"
            )


def create_dispatch(
    *,
    role: str,
    task: str,
    scope: list[str],
    forbidden: str,
    model: str,
) -> dict:
    """Create a coordinator-issued dispatch and return its persisted record."""
    if not task.strip():
        raise ValueError("Ein Dispatch benötigt eine fachliche Aufgabe.")
    _validate_scope(role, scope)
    _ensure_directories()
    dispatch_id = f"dispatch-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}-{uuid4().hex[:8]}"
    record = {
        "id": dispatch_id,
        "channel": "coordinator",
        "recipient": role,
        "task": task.strip(),
        "write_scope": [_normalize_relative_path(item) for item in scope],
        "forbidden": forbidden,
        "model": model,
        "status": "queued",
        "handoff_required": True,
        "created_at": _utc_now(),
        "handoff_id": None,
    }
    _write_json(DISPATCH_DIR / f"{dispatch_id}.json", record)
    return record


def record_handoff(
    *,
    dispatch_id: str,
    status: str,
    evidence: list[str],
    changed_files: list[str],
    notes: str = "",
) -> dict:
    """Persist a role handoff addressed to the coordinator."""
    if status not in {"done", "blocked"}:
        raise ValueError("Handoff-Status muss 'done' oder 'blocked' sein.")
    _ensure_directories()
    dispatch_path = DISPATCH_DIR / f"{dispatch_id}.json"
    if not dispatch_path.exists():
        raise FileNotFoundError(f"Dispatch nicht gefunden: {dispatch_id}")
    dispatch = json.loads(dispatch_path.read_text(encoding="utf-8"))
    if dispatch.get("status") != "running":
        raise ValueError(
            f"Dispatch muss vor dem Handoff gestartet werden: {dispatch_id}"
        )
    if not evidence:
        raise ValueError("Ein Pflicht-Handoff benötigt mindestens einen Beleg.")
    _validate_changed_files(dispatch, changed_files)
    handoff_id = f"handoff-{uuid4().hex[:12]}"
    handoff = {
        "id": handoff_id,
        "channel": "coordinator",
        "dispatch_id": dispatch_id,
        "sender": dispatch["recipient"],
        "status": status,
        "evidence": list(evidence),
        "changed_files": list(changed_files),
        "notes": notes,
        "created_at": _utc_now(),
    }
    _write_json(HANDOFF_DIR / f"{handoff_id}.json", handoff)
    dispatch["status"] = status
    dispatch["handoff_id"] = handoff_id
    dispatch["updated_at"] = _utc_now()
    _write_json(dispatch_path, dispatch)
    return handoff


def start_dispatch(dispatch_id: str) -> dict:
    """Mark one queued coordinator dispatch as running."""
    _ensure_directories()
    dispatch_path = DISPATCH_DIR / f"{dispatch_id}.json"
    if not dispatch_path.exists():
        raise FileNotFoundError(f"Dispatch nicht gefunden: {dispatch_id}")
    dispatch = json.loads(dispatch_path.read_text(encoding="utf-8"))
    if dispatch.get("status") != "queued":
        raise ValueError(f"Dispatch ist nicht wartend: {dispatch_id}")
    dispatch["status"] = "running"
    dispatch["updated_at"] = _utc_now()
    _write_json(dispatch_path, dispatch)
    return dispatch


def create_test_request(*, test_target: str) -> dict:
    """Queue a test request for coordinator execution."""
    allowed_targets = {
        "playergrid-verifier": [r".\.venv\Scripts\python.exe", r"tests\verify_player_grid.py"],
        "web-ui-verifier": [r".\.venv\Scripts\python.exe", r"tests\verify_web_ui.py"],
    }
    command = allowed_targets.get(test_target)
    if command is None:
        raise ValueError(f"Nicht erlaubter Testauftrag: {test_target}")
    _ensure_directories()
    request_id = f"test-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}-{uuid4().hex[:8]}"
    request = {
        "id": request_id,
        "channel": "coordinator",
        "requested_by": "coordinator",
        "target": test_target,
        "command": command,
        "status": "queued",
        "created_at": _utc_now(),
    }
    _write_json(TEST_REQUEST_DIR / f"{request_id}.json", request)
    return request


def execute_test_request(request_id: str, *, timeout_seconds: int = 120) -> dict:
    """Execute one queued, allowlisted test request as the coordinator."""
    _ensure_directories()
    request_path = TEST_REQUEST_DIR / f"{request_id}.json"
    if not request_path.exists():
        raise FileNotFoundError(f"Testauftrag nicht gefunden: {request_id}")
    request = json.loads(request_path.read_text(encoding="utf-8"))
    if request.get("status") != "queued":
        raise ValueError(f"Testauftrag ist nicht mehr ausführbar: {request_id}")
    request["status"] = "running"
    request["started_at"] = _utc_now()
    _write_json(request_path, request)
    try:
        result = subprocess.run(
            request["command"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except Exception as exc:
        request["status"] = "error"
        request["error"] = str(exc)
        request["finished_at"] = _utc_now()
        _write_json(request_path, request)
        raise
    request["status"] = "passed" if result.returncode == 0 else "failed"
    request["returncode"] = result.returncode
    request["stdout"] = result.stdout[-12000:]
    request["stderr"] = result.stderr[-12000:]
    request["finished_at"] = _utc_now()
    _write_json(request_path, request)
    return request
