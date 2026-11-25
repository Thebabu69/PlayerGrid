"""Lightweight mock objects for the current PlayerGrid UI layer.

These stubs intentionally model the small subset the app and its tests need:
Page, Window, control containers, simple buttons and labels, and a minimal
"player grid" state container. They are meant for fast tests and local demos,
not for full Flet emulation.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any


class MockControl:
    """Minimal control stub with a page, visible state and update() hook."""

    def __init__(self, *, text: str | None = None, value: Any = None, **kwargs: Any) -> None:
        self.text = text
        self.value = value
        self.visible = kwargs.pop("visible", True)
        self.disabled = kwargs.pop("disabled", False)
        self.width = kwargs.pop("width", None)
        self.height = kwargs.pop("height", None)
        self.tooltip = kwargs.pop("tooltip", None)
        self.bgcolor = kwargs.pop("bgcolor", None)
        self.controls: list[MockControl] = []
        self.page = None
        self._extra: dict[str, Any] = dict(kwargs)

    def append(self, child: "MockControl") -> "MockControl":
        child.page = self.page
        self.controls.append(child)
        return child

    def add(self, *children: "MockControl") -> None:
        for child in children:
            self.append(child)

    def update(self) -> "MockControl":
        return self


class MockPage:
    """Simple page-level mock with window and service bookkeeping."""

    def __init__(self, *, width: int = 1400, height: int = 900) -> None:
        self.width = width
        self.height = height
        self.window = type("Window", (), {"width": width, "height": height})()
        self.services: list[Any] = []
        self.controls: list[MockControl] = []
        self.dialogs: list[MockControl] = []
        self._tasks: list[Any] = []

    def add(self, control: MockControl) -> MockControl:
        control.page = self
        self.controls.append(control)
        return control

    def remove(self, control: MockControl) -> None:
        if control in self.controls:
            self.controls.remove(control)

    def open(self, dialog: MockControl) -> MockControl:
        dialog.page = self
        self.dialogs.append(dialog)
        return dialog

    def close(self, dialog: MockControl) -> None:
        if dialog in self.dialogs:
            self.dialogs.remove(dialog)

    def run_task(self, func, *args: Any, **kwargs: Any) -> Any:
        self._tasks.append((func, args, kwargs))
        if callable(func):
            return func(*args, **kwargs)
        return func


@dataclass
class MockEntry:
    source: str
    title: str
    controls: list[MockControl] = field(default_factory=list)
    is_live: bool = False
    recording: bool = False

    def add_control(self, control: MockControl) -> MockControl:
        self.controls.append(control)
        return control


class MockPlayerGrid:
    """A minimal grid model matching the app layout used in tests."""

    def __init__(self, page: MockPage | None = None) -> None:
        self.page = page or MockPage()
        self.entries: list[MockEntry] = []
        self.grid = MockControl(text="grid")
        self.status = MockControl(text="ready")
        self.download_panel = MockControl(text="downloads")
        self.header = MockControl(text="header")
        self.grid.page = self.page
        self.status.page = self.page
        self.download_panel.page = self.page
        self.header.page = self.page
        self.page.add(self.grid)
        self.page.add(self.status)
        self.page.add(self.download_panel)
        self.page.add(self.header)

    def add_entry(self, source: str, title: str | None = None, *, is_live: bool = False) -> MockEntry:
        entry = MockEntry(source=source, title=title or source, is_live=is_live)
        self.entries.append(entry)
        card = MockControl(text=entry.title)
        self.grid.append(card)
        entry.add_control(card)
        return entry

    def remove_entry(self, entry: MockEntry) -> None:
        self.entries = [item for item in self.entries if item is not entry]
        for control in list(entry.controls):
            if control in self.grid.controls:
                self.grid.controls.remove(control)

    def set_status(self, text: str) -> None:
        self.status.text = text
        self.status.update()


def build_mock_ui(*, page: MockPage | None = None) -> tuple[MockPage, MockPlayerGrid]:
    """Convenience factory for tests and demos."""
    mock_page = page or MockPage()
    grid = MockPlayerGrid(mock_page)
    return mock_page, grid
