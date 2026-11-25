#!/usr/bin/env python3
"""Prueft jede im Code verwendete ft.*-API gegen das installierte Flet.

Faengt genau die Fehlerklasse ab, die sonst erst beim Klick auffaellt
(ft.CheckBox statt ft.Checkbox) - und verhindert umgekehrt Fehlalarme
ueber angeblich entfernte Widgets, die es real noch gibt.
"""
from __future__ import annotations

import ast
import sys
import inspect
from dataclasses import fields, is_dataclass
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


def collect_flet_video_aliases(root: Path) -> set[str]:
    """Find module aliases used for flet_video imports."""
    aliases: set[str] = set()
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == "flet_video":
                        aliases.add(alias.asname or "flet_video")
    return aliases


def collect_video_calls(
    root: Path,
    module_aliases: set[str],
) -> dict[str, list[tuple[str, int, list[str]]]]:
    """Sammelt flet_video.Video(...)-Aufrufe und ihre Keyword-Namen."""
    calls: dict[str, list[tuple[str, int, list[str]]]] = {}
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                continue
            if node.func.attr != "Video":
                continue
            base = node.func.value
            if not isinstance(base, ast.Name) or base.id not in module_aliases:
                continue
            rel = path.relative_to(root.parent)
            keywords = [kw.arg for kw in node.keywords if kw.arg is not None]
            calls.setdefault(base.id, []).append((str(rel), node.lineno, keywords))
    return calls


def valid_video_properties(video_class: type) -> set[str]:
    """Ermittelt erlaubte Video-Keyword-Namen aus Signatur und Control-Properties."""
    valid: set[str] = set()
    try:
        signature = inspect.signature(video_class.__init__)
        valid.update(
            name
            for name, parameter in signature.parameters.items()
            if name != "self"
            and parameter.kind in (
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                inspect.Parameter.KEYWORD_ONLY,
            )
        )
    except (TypeError, ValueError):
        pass

    if is_dataclass(video_class):
        valid.update(field.name for field in fields(video_class))

    for cls in getattr(video_class, "__mro__", ()):
        valid.update(getattr(cls, "__annotations__", {}).keys())
        valid.update(
            name
            for name, value in cls.__dict__.items()
            if isinstance(value, property)
        )
    return valid


def main() -> int:
    if not SRC.is_dir():
        print(f"src/ nicht gefunden unter {SRC}")
        return 2

    usages = collect_ft_usages(SRC)
    missing = {name: sites for name, sites in usages.items() if not hasattr(ft, name)}

    version = getattr(ft, "__version__", "unbekannt")
    print(f"Flet-Version: {version}")
    print(f"Geprueft: {len(usages)} verschiedene ft.*-Namen\n")

    ft_ok = not missing
    if ft_ok:
        print("OK - alle verwendeten ft.*-Namen existieren im installierten Flet.")
    else:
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

    video_ok = True
    try:
        import flet_video
    except ImportError:
        print("\nSKIP - flet_video ist nicht installiert; Video-Keyword-Pruefung uebersprungen.")
    else:
        aliases = collect_flet_video_aliases(SRC)
        calls = collect_video_calls(SRC, aliases)
        call_count = sum(len(sites) for sites in calls.values())
        valid = valid_video_properties(flet_video.Video)
        invalid_sites: list[tuple[str, int, str]] = []
        for sites in calls.values():
            for file, line, keywords in sites:
                for keyword in keywords:
                    if keyword not in valid:
                        invalid_sites.append((file, line, keyword))

        print(
            f"\nGeprueft: {call_count} flet_video.Video-Aufruf(e) "
            f"gegen {len(valid)} erlaubte(r) Signatur-/Control-Property(s)."
        )
        if invalid_sites:
            video_ok = False
            print("FEHLER - unbekannte flet_video.Video-Keywords:")
            for file, line, keyword in invalid_sites:
                print(f"  {file}:{line}: unknown keyword '{keyword}'")
        else:
            print("OK - alle flet_video.Video-Keywords existieren in Signatur oder Control-Properties.")

    return 0 if ft_ok and video_ok else 1


if __name__ == "__main__":
    sys.exit(main())
