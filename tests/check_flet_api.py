#!/usr/bin/env python3
"""Prueft jede im Code verwendete ft.*-API gegen das installierte Flet.

Faengt genau die Fehlerklasse ab, die sonst erst beim Klick auffaellt
(ft.CheckBox statt ft.Checkbox) - und verhindert umgekehrt Fehlalarme
ueber angeblich entfernte Widgets, die es real noch gibt.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

import flet as ft

SRC = Path(__file__).resolve().parents[1] / "src"


def collect_ft_usages(root: Path) -> dict[str, list[tuple[str, int]]]:
    """Sammelt alle `ft.<Name>`-Zugriffe -> [(datei, zeile), ...]."""
    usages: dict[str, list[tuple[str, int]]] = {}
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError as exc:
            print(f"SYNTAXFEHLER {path}:{exc.lineno}: {exc.msg}")
            continue
        for node in ast.walk(tree):
            # ft.Foo  und  ft.foo.Bar -> nur die erste Ebene pruefen
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id == "ft"
            ):
                rel = path.relative_to(root.parent)
                usages.setdefault(node.attr, []).append((str(rel), node.lineno))
    return usages


def main() -> int:
    if not SRC.is_dir():
        print(f"src/ nicht gefunden unter {SRC}")
        return 2

    usages = collect_ft_usages(SRC)
    missing = {name: sites for name, sites in usages.items() if not hasattr(ft, name)}

    version = getattr(ft, "__version__", "unbekannt")
    print(f"Flet-Version: {version}")
    print(f"Geprueft: {len(usages)} verschiedene ft.*-Namen\n")

    if not missing:
        print("OK - alle verwendeten ft.*-Namen existieren im installierten Flet.")
        return 0

    print(f"FEHLER - {len(missing)} unbekannte(r) ft.*-Name(n):\n")
    for name in sorted(missing):
        suggestion = ""
        lowered = name.lower()
        for candidate in dir(ft):
            if candidate.lower() == lowered and candidate != name:
                suggestion = f"  -> meintest du ft.{candidate}?"
                break
        print(f"  ft.{name}{suggestion}")
        for file, line in missing[name]:
            print(f"      {file}:{line}")
        print()
    return 1


if __name__ == "__main__":
    sys.exit(main())
