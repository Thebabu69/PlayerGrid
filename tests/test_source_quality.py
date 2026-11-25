"""Automatisierte Strukturprüfungen für die aktive Python-Codebasis."""

from __future__ import annotations

import ast
import importlib
from pathlib import Path

from src.runtime.settings import DEFAULT_APP_SETTINGS, normalize_app_settings


ROOT = Path(__file__).resolve().parent.parent
SRC_ROOT = ROOT / "src"


def _source_functions():
    for path in SRC_ROOT.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        # Find line ranges of if TYPE_CHECKING: blocks to ignore method stubs
        type_checking_lines = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.If):
                is_tc = (isinstance(node.test, ast.Name) and node.test.id == "TYPE_CHECKING") or (
                    isinstance(node.test, ast.Attribute) and node.test.attr == "TYPE_CHECKING"
                )
                if is_tc:
                    for body_node in node.body:
                        for lineno in range(getattr(body_node, "lineno", 0), getattr(body_node, "end_lineno", 0) + 1):
                            type_checking_lines.add(lineno)

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.lineno not in type_checking_lines:
                    yield path, node


def test_all_source_functions_have_docstrings():
    missing = [
        f"{path.relative_to(ROOT)}:{node.lineno}:{node.name}"
        for path, node in _source_functions()
        if ast.get_docstring(node) is None
    ]
    assert not missing, "Fehlende Funktions-Docstrings: " + ", ".join(missing)


def test_settings_normalization_preserves_every_default_key():
    normalized = normalize_app_settings({})
    assert set(normalized) == set(DEFAULT_APP_SETTINGS)


def test_every_source_module_is_importable():
    failures = []
    for path in SRC_ROOT.rglob("*.py"):
        if path.name == "__init__.py":
            continue
        module_name = ".".join(path.relative_to(ROOT).with_suffix("").parts)
        try:
            importlib.import_module(module_name)
        except Exception as exc:
            failures.append(f"{module_name}: {type(exc).__name__}: {exc}")
    assert not failures, "Nicht importierbare src-Module: " + "; ".join(failures)


def test_every_source_file_compiles():
    failures = []
    for path in SRC_ROOT.rglob("*.py"):
        try:
            compile(path.read_text(encoding="utf-8"), str(path), "exec")
        except SyntaxError as exc:
            failures.append(f"{path.relative_to(ROOT)}:{exc.lineno}: {exc.msg}")
    assert not failures, "Syntaxfehler in src: " + "; ".join(failures)
