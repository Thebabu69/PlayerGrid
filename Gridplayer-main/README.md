# Gridplayer

Gridplayer is a Flet application for playing and managing multiple video
streams.

## Project layout

This tree is generated from the repository. After adding or moving files, run
`python scripts/update_project_tree.py`; CI checks that it is current.

<!-- BEGIN PROJECT TREE -->
```text
.
├── .github/
│   ├── workflows/
│   │   └── tests.yml
│   ├── copilot-instructions.md
│   └── PULL_REQUEST_TEMPLATE.md
├── docs/
│   ├── architecture.md
│   └── development.md
├── scripts/
│   └── update_project_tree.py
├── src/
│   ├── media/
│   │   ├── __init__.py
│   │   ├── backend.py
│   │   ├── downloads.py
│   │   ├── recording.py
│   │   └── streams.py
│   ├── player/
│   │   ├── __init__.py
│   │   ├── controls.py
│   │   └── session.py
│   ├── ui/
│   │   ├── __init__.py
│   │   ├── downloads.py
│   │   ├── grid.py
│   │   ├── layout_options.py
│   │   ├── recording.py
│   │   ├── storage.py
│   │   ├── tile.py
│   │   └── window.py
│   ├── diagnostics.py
│   └── main.py
├── tests/
│   ├── test_architecture_ownership.py
│   ├── test_diagnostics.py
│   ├── test_httpx_dependency.py
│   └── test_media_backend.py
├── .gitignore
├── CHANGELOG.md
├── pyproject.toml
├── README.md
└── uv.lock
```
<!-- END PROJECT TREE -->

See the [development guide](docs/development.md) for environment setup and
commands to run the application and tests. See
[architecture and ownership](docs/architecture.md) before adding or moving
runtime modules.