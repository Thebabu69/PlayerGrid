# tests/runtime/test_bundled_tools.py
"""Tests für Bündelung und Tool-Binary-Auflösung (FA-QS-06).

Prüft find_bundled_tool, resolve_command, is_command_available, app_path,
resource_path und build_main_entry_command.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from src.runtime import core


def test_find_bundled_tool_in_app_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Prüft, dass Tools direkt im APP_DIR gefunden werden."""
    dummy_exe = tmp_path / ("ffmpeg.exe" if sys.platform.startswith("win") else "ffmpeg")
    dummy_exe.write_text("binary-stub", encoding="utf-8")

    monkeypatch.setattr(core, "APP_DIR", tmp_path)
    monkeypatch.setattr(core, "RESOURCE_DIR", tmp_path / "resources")

    found = core.find_bundled_tool("ffmpeg")
    assert found is not None
    assert found == dummy_exe.resolve()


def test_find_bundled_tool_in_resource_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Prüft, dass Tools im RESOURCE_DIR (_MEIPASS) gefunden werden."""
    res_dir = tmp_path / "bundle_resources"
    res_dir.mkdir()
    dummy_exe = res_dir / ("yt-dlp.exe" if sys.platform.startswith("win") else "yt-dlp")
    dummy_exe.write_text("binary-stub", encoding="utf-8")

    monkeypatch.setattr(core, "APP_DIR", tmp_path / "app")
    monkeypatch.setattr(core, "RESOURCE_DIR", res_dir)

    found = core.find_bundled_tool("yt-dlp")
    assert found is not None
    assert found == dummy_exe.resolve()


def test_resolve_command_falls_back_to_shutil_which(monkeypatch: pytest.MonkeyPatch):
    """Prüft, dass resolve_command auf shutil.which zurückfällt wenn nicht gebündelt."""
    monkeypatch.setattr(core, "find_bundled_tool", lambda name: None)

    with patch("shutil.which", return_value="C:\\system\\ffmpeg.exe"):
        resolved = core.resolve_command("ffmpeg")
        assert resolved == "C:\\system\\ffmpeg.exe"


def test_is_command_available(monkeypatch: pytest.MonkeyPatch):
    """Prüft is_command_available bei gebündeltem vs fehlendem Tool."""
    monkeypatch.setattr(core, "find_bundled_tool", lambda name: Path("C:/dummy/ffmpeg.exe") if name == "ffmpeg" else None)
    with patch("shutil.which", return_value=None):
        assert core.is_command_available("ffmpeg") is True
        assert core.is_command_available("nonexistent_tool") is False


def test_app_path_and_resource_path():
    """Prüft, dass app_path und resource_path valide Path-Instanzen liefern."""
    p1 = core.app_path("data", ".settings.json")
    assert isinstance(p1, Path)
    assert p1.name == ".settings.json"

    p2 = core.resource_path("src", "roomcards", "web")
    assert isinstance(p2, Path)
    assert p2.name == "web"


def test_build_main_entry_command(monkeypatch: pytest.MonkeyPatch):
    """Prüft build_main_entry_command im unfrozen vs frozen Modus."""
    # Unfrozen: Ruft Python mit -m src.player auf
    monkeypatch.setattr(core, "IS_FROZEN", False)
    cmd = core.build_main_entry_command("--roomcards-only")
    assert cmd[0] == sys.executable
    assert cmd[1:3] == ["-m", "src.player"]
    assert cmd[3] == "--roomcards-only"

    # Frozen: Ruft sys.executable direkt auf
    monkeypatch.setattr(core, "IS_FROZEN", True)
    cmd_frozen = core.build_main_entry_command("--run-recorder")
    assert cmd_frozen[0] == str(Path(sys.executable).resolve())
    assert cmd_frozen[1] == "--run-recorder"
