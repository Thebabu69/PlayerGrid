"""RED regressions for non-blocking finalization of confirmed recordings on close."""

from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.player.player_recording_mixin import PlayerRecordingMixin
from src.ui.player_window_mixin import PlayerWindowMixin


class _SchedulingPage:
    """Minimal page whose dispatcher actually schedules coroutines on this loop."""

    def __init__(self) -> None:
        self.tasks: list[asyncio.Task[None]] = []
        self.update_calls = 0

    def update(self) -> None:
        self.update_calls += 1

    def run_task(self, callback, *args) -> None:
        self.tasks.append(asyncio.create_task(callback(*args)))


class _ConfirmedRecordingCloseHost(PlayerWindowMixin, PlayerRecordingMixin):
    """Small host exposing the real close_window -> recording-action call path."""

    def __init__(self, page, entry: dict, job: dict, events: list[str]) -> None:
        self.page = page
        self.entries = [entry]
        self._entry = entry
        self._job = job
        self.events = events
        self.status = SimpleNamespace(value="")
        self._active_dialog = None
        self._pending_dialogs: list[object] = []

    def _persist_runtime_settings(self) -> None:
        pass

    def _active_auto_record_entries(self):
        return [(self._entry, self._job)]

    def _stop_auto_record_for_entry(self, _entry: dict):
        return self._job

    async def _finish_recording_keep_action_async(
        self, _action: str, output_file: Path, _related_parts=None
    ) -> None:
        self.events.append("file_action_started")
        await asyncio.sleep(0)
        output_file.write_text("finalized", encoding="utf-8")
        self.events.append("file_action_finalized")

    async def _finish_closing_window(self) -> None:
        self.events.append("finish_closing_window_started")


def test_confirmed_recording_close_waits_for_scheduled_file_finalization(
    tmp_path: Path,
):
    """close_window must not start final teardown before its scheduled keep action finishes."""

    async def run() -> None:
        output_file = tmp_path / "active-recording.mkv"
        output_file.write_text("capturing", encoding="utf-8")
        events: list[str] = []
        entry = {"id": 1, "auto_keep_confirmed": True}
        job = {"id": 1, "output_file": output_file}
        page = _SchedulingPage()
        host = _ConfirmedRecordingCloseHost(page, entry, job, events)

        await host.close_window()
        await asyncio.gather(*page.tasks)

        assert output_file.read_text(encoding="utf-8") == "finalized"
        assert events == [
            "file_action_started",
            "file_action_finalized",
            "finish_closing_window_started",
        ]

    asyncio.run(run())


def test_rapid_confirmed_recording_closes_schedule_one_finalization_and_one_teardown(
    tmp_path: Path,
):
    """Two close requests share one delayed recording finalization and teardown."""

    async def run() -> None:
        output_file = tmp_path / "active-recording.mkv"
        output_file.write_text("capturing", encoding="utf-8")
        events: list[str] = []
        entry = {"id": 1, "auto_keep_confirmed": True}
        job = {"id": 1, "output_file": output_file}
        page = _SchedulingPage()
        finalization_started = asyncio.Event()
        release_finalization = asyncio.Event()

        class _DelayedFinalizationHost(_ConfirmedRecordingCloseHost):
            def __init__(self) -> None:
                super().__init__(page, entry, job, events)
                self.file_finalizations = 0
                self.active_finalizations = 0
                self.max_active_finalizations = 0
                self.finish_closing_calls = 0

            async def _finish_recording_keep_action_async(
                self, _action: str, path: Path, _related_parts=None
            ) -> None:
                self.active_finalizations += 1
                self.max_active_finalizations = max(
                    self.max_active_finalizations, self.active_finalizations
                )
                finalization_started.set()
                await release_finalization.wait()
                path.write_text("finalized", encoding="utf-8")
                self.file_finalizations += 1
                self.active_finalizations -= 1

            async def _finish_closing_window(self) -> None:
                self.finish_closing_calls += 1

        host = _DelayedFinalizationHost()

        await host.close_window()
        await host.close_window()
        await asyncio.sleep(0)
        assert finalization_started.is_set()

        release_finalization.set()
        await asyncio.gather(*page.tasks)

        assert output_file.read_text(encoding="utf-8") == "finalized"
        assert host.file_finalizations == 1
        assert host.finish_closing_calls == 1
        assert host.max_active_finalizations == 1

    asyncio.run(run())


@pytest.mark.parametrize(
    ("job", "expected_status"),
    [
        ({}, "Aufnahme konnte nicht gefunden werden."),
        (
            {"output_file": Path("does-not-exist.mkv")},
            "Aufnahme nicht gefunden: does-not-exist.mkv",
        ),
    ],
    ids=["output-file-absent", "output-file-missing"],
)
def test_confirmed_recording_close_aborts_when_output_file_is_unavailable(
    job: dict, expected_status: str
):
    """A scheduled close keeps the window open when its confirmed recording vanished."""

    async def run() -> None:
        events: list[str] = []
        entry = {"id": 1, "auto_keep_confirmed": True}
        page = _SchedulingPage()
        host = _ConfirmedRecordingCloseHost(page, entry, job, events)

        await host.close_window()
        await asyncio.gather(*page.tasks)

        assert host.status.value == expected_status
        assert page.update_calls == 1
        assert "finish_closing_window_started" not in events
        assert host._shutdown_started is False

    asyncio.run(run())


@pytest.mark.parametrize(
    "page",
    [
        SimpleNamespace(update_calls=0, run_task=None),
        SimpleNamespace(
            update_calls=0,
            run_task=lambda *_args: (_ for _ in ()).throw(
                RuntimeError("dispatcher unavailable")
            ),
        ),
    ],
    ids=["dispatcher-missing", "dispatcher-fails"],
)
def test_confirmed_recording_close_never_falls_back_to_sync_file_work_without_dispatcher(
    tmp_path: Path, page
):
    """A dispatcher error visibly reports without doing file work or closing."""

    async def run() -> None:
        output_file = tmp_path / "active-recording.mkv"
        output_file.write_text("capturing", encoding="utf-8")
        events: list[str] = []
        entry = {"id": 1, "auto_keep_confirmed": True}
        job = {"id": 1, "output_file": output_file}
        host = _ConfirmedRecordingCloseHost(page, entry, job, events)
        sync_file_actions: list[Path] = []

        def synchronous_file_action(_action, path, _related_parts=None) -> None:
            sync_file_actions.append(path)

        def record_update() -> None:
            page.update_calls += 1

        page.update = record_update
        host._finish_recording_keep_action_sync = synchronous_file_action

        await host.close_window()

        assert sync_file_actions == []
        assert host.status.value
        assert page.update_calls == 1
        assert "finish_closing_window_started" not in events
        assert host._shutdown_started is False

    asyncio.run(run())
