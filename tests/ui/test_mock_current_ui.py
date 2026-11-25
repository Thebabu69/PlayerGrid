from tests.ui.mock_current_ui import MockPage, MockPlayerGrid, build_mock_ui


def test_mock_page_tracks_controls_and_dialogs() -> None:
    page = MockPage(width=1200, height=800)
    button = page.add(type("Button", (), {"text": "Open", "update": lambda self: self})())
    assert page.width == 1200
    assert page.height == 800
    assert button in page.controls


def test_mock_grid_add_and_remove_entry() -> None:
    page, grid = build_mock_ui()
    entry = grid.add_entry("https://example.com/live/alpha", title="Alpha")

    assert len(grid.entries) == 1
    assert entry in grid.entries
    assert len(grid.grid.controls) == 1

    grid.remove_entry(entry)
    assert len(grid.entries) == 0
    assert len(grid.grid.controls) == 0


def test_mock_page_run_task_executes_callable() -> None:
    page = MockPage()
    calls: list[str] = []

    def task() -> str:
        calls.append("done")
        return "ok"

    result = page.run_task(task)
    assert result == "ok"
    assert calls == ["done"]
    assert len(page._tasks) == 1
