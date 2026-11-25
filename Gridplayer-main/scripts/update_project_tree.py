from __future__ import annotations

import argparse
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
START_MARKER = "<!-- BEGIN PROJECT TREE -->"
END_MARKER = "<!-- END PROJECT TREE -->"
IGNORED_NAMES = {".git", ".venv", ".flet", "__pycache__", "build", "dist"}
IGNORED_SUFFIXES = {".egg-info", ".pyc", ".pyo"}


def _entries(directory: Path) -> list[Path]:
    return sorted(
        (
            entry
            for entry in directory.iterdir()
            if entry.name not in IGNORED_NAMES
            and entry.suffix not in IGNORED_SUFFIXES
        ),
        key=lambda entry: (not entry.is_dir(), entry.name.casefold()),
    )


def _append_tree(directory: Path, prefix: str, lines: list[str]) -> None:
    entries = _entries(directory)
    for index, entry in enumerate(entries):
        is_last = index == len(entries) - 1
        branch = "└── " if is_last else "├── "
        name = f"{entry.name}/" if entry.is_dir() else entry.name
        lines.append(f"{prefix}{branch}{name}")
        if entry.is_dir():
            continuation = "    " if is_last else "│   "
            _append_tree(entry, prefix + continuation, lines)


def _replace_tree(readme: str) -> str:
    if START_MARKER not in readme or END_MARKER not in readme:
        raise ValueError(f"README.md must contain {START_MARKER} and {END_MARKER}")
    start = readme.index(START_MARKER)
    end = readme.index(END_MARKER, start) + len(END_MARKER)
    lines = ["."]
    _append_tree(ROOT, "", lines)
    tree = "\n".join(lines)
    generated_block = (
        f"{START_MARKER}\n```text\n{tree}\n```\n{END_MARKER}"
    )
    return readme[:start] + generated_block + readme[end:]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate or verify the project tree in README.md."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail if README.md does not contain the current project tree",
    )
    args = parser.parse_args()

    readme = README.read_text(encoding="utf-8")
    updated = _replace_tree(readme)
    if args.check:
        if updated != readme:
            print(
                "README.md project tree is out of date. "
                "Run: python scripts/update_project_tree.py",
                file=sys.stderr,
            )
            return 1
        return 0

    README.write_text(updated, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
