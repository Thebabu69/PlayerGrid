"""Tests für die Normalisierung von ``roomcard_preview_fps`` (Settings-Regel)."""

import pytest

from src.runtime.settings import (
    DEFAULT_APP_SETTINGS,
    ROOMCARD_PREVIEW_FPS_MAX,
    ROOMCARD_PREVIEW_FPS_MIN,
    normalize_app_settings,
)


def test_preview_fps_user_value_is_preserved():
    """Ein gültiger Nutzerwert darf beim Normalisieren nicht überschrieben werden."""
    assert normalize_app_settings({"roomcard_preview_fps": 24})["roomcard_preview_fps"] == 24.0


def test_preview_fps_missing_uses_default():
    """Fehlt der Key, gilt der Default."""
    result = normalize_app_settings({})
    assert result["roomcard_preview_fps"] == DEFAULT_APP_SETTINGS["roomcard_preview_fps"]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (0, ROOMCARD_PREVIEW_FPS_MIN),
        (-5, ROOMCARD_PREVIEW_FPS_MIN),
        (999, ROOMCARD_PREVIEW_FPS_MAX),
    ],
)
def test_preview_fps_is_clamped(raw, expected):
    """Werte außerhalb 1-30 werden begrenzt."""
    assert normalize_app_settings({"roomcard_preview_fps": raw})["roomcard_preview_fps"] == expected


@pytest.mark.parametrize("raw", ["abc", None, True, float("nan"), float("inf")])
def test_preview_fps_invalid_falls_back_to_default(raw):
    """Ungültige Werte fallen auf den Default zurück."""
    result = normalize_app_settings({"roomcard_preview_fps": raw})
    assert result["roomcard_preview_fps"] == DEFAULT_APP_SETTINGS["roomcard_preview_fps"]
