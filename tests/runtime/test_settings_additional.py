"""Zusätzliche Tests für Einstellungen: ui_scale, min_stream_height und Audio/UI Defaults."""

from __future__ import annotations

import pytest

from src.runtime.settings import (
    DEFAULT_APP_SETTINGS,
    normalize_app_settings,
)


@pytest.mark.parametrize(
    ("raw_scale", "expected"),
    [
        (1.0, 1.0),
        (1.5, 1.5),
        (2.0, 2.0),
        (0.5, 1.0),   # Untere Grenze geklemmt auf 1.0
        (-1.0, 1.0),  # Negative Werte geklemmt auf 1.0
        (2.5, 2.0),   # Obere Grenze geklemmt auf 2.0
        ("1.25", 1.25),
        ("ungueltig", 1.0),
        (None, 1.0),
    ],
)
def test_ui_scale_normalization_and_clamping(raw_scale, expected):
    """Prüft korrekte Normalisierung und Clamping von ui_scale zwischen 1.0 und 2.0."""
    result = normalize_app_settings({"ui_scale": raw_scale})
    assert result["ui_scale"] == expected


@pytest.mark.parametrize(
    ("raw_height", "expected"),
    [
        (1080, 1080),
        (1440, 1440),
        (2160, 2160),
        (720, 720),
        (-100, 0),     # Negative Werte auf 0 begrenzt
        ("1440", 1440),
        ("ungueltig", 1080),  # Fallback auf Standardwert
        (None, 1080),
    ],
)
def test_min_stream_height_normalization(raw_height, expected):
    """Prüft Normalisierung der Mindestauflösung min_stream_height."""
    result = normalize_app_settings({"min_stream_height": raw_height})
    assert result["min_stream_height"] == expected


@pytest.mark.parametrize(
    ("raw_muted", "expected"),
    [
        (True, True),
        (False, False),
        ("true", True),
        (1, True),
        (0, False),
        (None, False),
    ],
)
def test_default_player_muted_normalization(raw_muted, expected):
    """Prüft boolesche Normalisierung von default_player_muted."""
    result = normalize_app_settings({"default_player_muted": raw_muted})
    assert result["default_player_muted"] is expected


@pytest.mark.parametrize(
    ("raw_pause", "expected"),
    [
        (True, True),
        (False, False),
        ("true", True),
        (1, True),
        (0, False),
        (None, True),  # Standardwert ist True
    ],
)
def test_pause_on_minimize_normalization(raw_pause, expected):
    """Prüft boolesche Normalisierung von pause_on_minimize mit Default True."""
    payload = {} if raw_pause is None else {"pause_on_minimize": raw_pause}
    result = normalize_app_settings(payload)
    assert result["pause_on_minimize"] is expected


@pytest.mark.parametrize(
    ("key", "default"),
    [
        ("download_prompt_on_complete", False),
        ("default_player_muted", True),
        ("single_audio_mode", False),
        ("pause_on_minimize", True),
    ],
)
def test_text_boolean_settings_reject_false_string_as_truthy(key, default):
    """Textuelle False-Werte dürfen nicht durch Python-Truthiness aktiviert werden."""
    result = normalize_app_settings({key: "false"})
    assert result[key] is False
    assert normalize_app_settings({})[key] is default


@pytest.mark.parametrize(
    ("raw_value", "expected"),
    [
        ("false", False),
        ("true", True),
        (False, False),
        (True, True),
    ],
)
def test_download_panel_collapsed_normalizes_text_and_boolean_values(raw_value, expected):
    """The persisted panel-collapse setting must not treat textual false as truthy."""
    result = normalize_app_settings({"download_panel_collapsed": raw_value})
    assert result["download_panel_collapsed"] is expected


def test_download_panel_collapsed_defaults_to_false_when_omitted():
    """Omitting the panel setting preserves the documented collapsed=False default."""
    assert normalize_app_settings({})["download_panel_collapsed"] is False


def test_roomcard_web_tag_mode_accepts_exclude_but_embedded_mode_does_not():
    """exclude ist ein Web-UI-Modus und darf nicht in den eingebetteten Match-Modus gelangen."""
    web_result = normalize_app_settings({"roomcard_web_tag_mode": "exclude"})
    embedded_result = normalize_app_settings({"roomcard_tag_match_mode": "exclude"})

    assert web_result["roomcard_web_tag_mode"] == "exclude"
    assert embedded_result["roomcard_tag_match_mode"] == "any"
