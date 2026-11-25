# Development

Run commands from the repository root.

## Set up the environment

Use the Python version and dependencies declared in `pyproject.toml`. Install
[uv](https://docs.astral.sh/uv/) and sync the project dependencies, including
the development group:

```sh
uv sync --locked --dev
```

The minimum supported Python version is declared in `pyproject.toml`. CI tests
both that minimum and a newer supported version; update the CI matrix if the
minimum changes.

`uv.lock` pins the resolved dependency versions for local development and CI.
After changing dependencies in `pyproject.toml`, run `uv lock` and commit both
files.

## Run the application

Start the app with Flet:

```sh
uv run --locked flet run src/main.py
```

## Run tests

The project tests use Python's built-in `unittest` runner. Add `src/` to the
module search path so the application packages are importable:

```sh
PYTHONPATH=src uv run --locked python -m unittest discover -s tests -p 'test_*.py' -v
```

CI also runs the complete test discovery command on every push and pull
request. New tests matching `test_*.py` are picked up automatically.

## Keep tests and documentation current

- Start from the issue's acceptance criteria. Add or adjust tests to represent
  the required behavior, including a regression test when fixing a bug.
- Review tests touched by a changed requirement. Update or remove tests only
  when the expected behavior itself changed or was removed; document that
  reason in the pull request.
- Update this guide when setup, run, test, or developer workflows change.
  Update `CHANGELOG.md` for user-visible changes.
- The project tree in `README.md` is generated. After adding, removing, or
  moving files, run `python scripts/update_project_tree.py`. CI runs the same
  script with `--check` and fails if the tree was not refreshed.

## Diagnostics and saved state

Logs are written to the console and a rotating `gridplayer.log` file (2 MB per
file, three backups) in the platform's user state directory:

- Windows: `%LOCALAPPDATA%\Gridplayer\gridplayer.log`
- macOS: `~/Library/Logs/Gridplayer/gridplayer.log`
- Linux: `${XDG_STATE_HOME:-~/.local/state}/Gridplayer/gridplayer.log`

An event-loop delay of at least one second is logged with the currently playing
player IDs. A player with no position progress for 15 seconds while marked as
playing logs a stall and displays a retry message. These signals can identify a
Python-side or player-specific stall, but cannot prove that the native Flet
renderer itself is frozen.

The current grid and player preferences are already saved through Flet
`SharedPreferences`, with writes debounced after changes. No separate settings
file is needed. This is local app state, not a portable playback-history or
cross-device sync feature.
