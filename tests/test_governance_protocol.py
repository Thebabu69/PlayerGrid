from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from tools import governance_protocol


def _use_temp_governance_root(monkeypatch, tmp_path):
    dispatch_dir = tmp_path / "dispatches"
    handoff_dir = tmp_path / "handoffs"
    test_request_dir = tmp_path / "test_requests"
    monkeypatch.setattr(governance_protocol, "GOVERNANCE_ROOT", tmp_path)
    monkeypatch.setattr(governance_protocol, "DISPATCH_DIR", dispatch_dir)
    monkeypatch.setattr(governance_protocol, "HANDOFF_DIR", handoff_dir)
    monkeypatch.setattr(governance_protocol, "TEST_REQUEST_DIR", test_request_dir)
    return dispatch_dir, handoff_dir, test_request_dir


def test_dispatch_and_handoff_stay_on_coordinator_channel(monkeypatch, tmp_path):
    dispatch_dir, handoff_dir, _ = _use_temp_governance_root(monkeypatch, tmp_path)

    dispatch = governance_protocol.create_dispatch(
        role="developer",
        task="Ändere ausschließlich den freigegebenen Produktivcode.",
        scope=["src/player/"],
        forbidden="tests/ und docs/ tabu",
        model="inherit",
    )
    assert dispatch["channel"] == "coordinator"
    assert dispatch["status"] == "queued"
    assert dispatch["handoff_required"] is True
    assert (dispatch_dir / f"{dispatch['id']}.json").exists()

    governance_protocol.start_dispatch(dispatch["id"])
    handoff = governance_protocol.record_handoff(
        dispatch_id=dispatch["id"],
        status="done",
        evidence=["py_compile erfolgreich"],
        changed_files=["src/player/example.py"],
    )
    assert handoff["channel"] == "coordinator"
    assert handoff["dispatch_id"] == dispatch["id"]
    assert len(list(handoff_dir.glob("*.json"))) == 1
    persisted = json.loads((dispatch_dir / f"{dispatch['id']}.json").read_text())
    assert persisted["status"] == "done"
    assert persisted["handoff_id"] == handoff["id"]


def test_handoff_rejects_files_outside_dispatch_scope(monkeypatch, tmp_path):
    _use_temp_governance_root(monkeypatch, tmp_path)
    dispatch = governance_protocol.create_dispatch(
        role="developer",
        task="Bearbeite den Produktionscode.",
        scope=["src/player/"],
        forbidden="tests/ tabu",
        model="inherit",
    )
    governance_protocol.start_dispatch(dispatch["id"])

    with pytest.raises(ValueError, match="außerhalb des Dispatch-Scopes"):
        governance_protocol.record_handoff(
            dispatch_id=dispatch["id"],
            status="done",
            evidence=["Änderung geprüft"],
            changed_files=["tests/example.py"],
        )


def test_handoff_requires_evidence(monkeypatch, tmp_path):
    _use_temp_governance_root(monkeypatch, tmp_path)
    dispatch = governance_protocol.create_dispatch(
        role="developer",
        task="Bearbeite den Produktionscode.",
        scope=["src/player/"],
        forbidden="tests/ tabu",
        model="inherit",
    )
    governance_protocol.start_dispatch(dispatch["id"])

    with pytest.raises(ValueError, match="mindestens einen Beleg"):
        governance_protocol.record_handoff(
            dispatch_id=dispatch["id"],
            status="done",
            evidence=[],
            changed_files=[],
        )


def test_handoff_requires_running_dispatch(monkeypatch, tmp_path):
    _use_temp_governance_root(monkeypatch, tmp_path)
    dispatch = governance_protocol.create_dispatch(
        role="developer",
        task="Bearbeite den Produktionscode.",
        scope=["src/player/"],
        forbidden="tests/ tabu",
        model="inherit",
    )

    with pytest.raises(ValueError, match="gestartet"):
        governance_protocol.record_handoff(
            dispatch_id=dispatch["id"],
            status="done",
            evidence=["Änderung geprüft"],
            changed_files=[],
        )


def test_dispatch_rejects_scope_outside_role_boundary(monkeypatch, tmp_path):
    _use_temp_governance_root(monkeypatch, tmp_path)

    with pytest.raises(ValueError, match="Write-Scope"):
        governance_protocol.create_dispatch(
            role="developer",
            task="Ungültiger Mischbereich",
            scope=["src/player/", "tests/"],
            forbidden="",
            model="inherit",
        )


def test_auditor_scope_preserves_leading_dot_directory(monkeypatch, tmp_path):
    _use_temp_governance_root(monkeypatch, tmp_path)

    dispatch = governance_protocol.create_dispatch(
        role="auditor",
        task="Prüfe Governance-Diff und Belege.",
        scope=[".agents/governance/"],
        forbidden="Keine Produktivänderungen.",
        model="inherit",
    )
    assert dispatch["write_scope"] == [".agents/governance/"]
    governance_protocol.start_dispatch(dispatch["id"])

    handoff = governance_protocol.record_handoff(
        dispatch_id=dispatch["id"],
        status="done",
        evidence=["Scope-Normalisierung geprüft"],
        changed_files=[".agents/governance/handoff.json"],
    )

    assert handoff["status"] == "done"


def test_coordinator_executes_only_allowlisted_test_request(monkeypatch, tmp_path):
    _, _, test_request_dir = _use_temp_governance_root(monkeypatch, tmp_path)
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(returncode=0, stdout="[RESULT] ALL PASS", stderr="")

    monkeypatch.setattr(governance_protocol.subprocess, "run", fake_run)
    request = governance_protocol.create_test_request(test_target="playergrid-verifier")
    result = governance_protocol.execute_test_request(request["id"])

    assert result["channel"] == "coordinator"
    assert result["status"] == "passed"
    assert calls[0][0] == [
        r".\.venv\Scripts\python.exe",
        r"tests\verify_player_grid.py",
    ]
    assert json.loads(
        (test_request_dir / f"{request['id']}.json").read_text()
    )["status"] == "passed"
