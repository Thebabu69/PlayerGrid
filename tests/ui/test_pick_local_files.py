import asyncio
import types

import pytest

# Import the module under test
from src.ui import player_dialogs_mixin as pdm


class DummyFile:
    def __init__(self, path):
        self.path = path


class DummyFP:
    def __init__(self, on_result=None):
        self.on_result = on_result
        self.picked = False
        self.allowed_extensions = None

    async def pick_files(self, allowed_extensions=None, **_kwargs):
        self.picked = True
        self.allowed_extensions = allowed_extensions
        return [DummyFile("C:/videos/clip.mp4")]


class DummyPage:
    def __init__(self):
        self.services = []

    def update(self):
        pass


class DummyPlayer(pdm.PlayerDialogsMixin):
    def __init__(self):
        self.page = DummyPage()
        self.status = types.SimpleNamespace(value="")
        self._file_picker = None
        self.added = []

    def add_sources(self, sources):
        self.added.append(sources)


def test_pick_local_files_creates_and_uses_filepicker(monkeypatch):
    # Replace the FilePicker used inside the module with our DummyFP
    monkeypatch.setattr(pdm.ft, "FilePicker", DummyFP)

    p = DummyPlayer()

    # Call the method under test (async in der aktuellen Flet-API)
    asyncio.run(p.pick_local_files())

    # After calling, a FilePicker should exist and be registered als Page-Service
    assert hasattr(p, "_file_picker") and p._file_picker is not None
    assert p._file_picker in p.page.services

    # The DummyFP.pick_files should have been invoked and recorded allowed extensions
    assert getattr(p._file_picker, "picked", False) is True
    assert isinstance(p._file_picker.allowed_extensions, list)
    assert "mp4" in p._file_picker.allowed_extensions

    # Ausgewaehlte Datei wird an add_sources() weitergereicht
    assert p.added == [["C:/videos/clip.mp4"]]
