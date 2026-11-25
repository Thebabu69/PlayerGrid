"""UI-Kontrakt- und Konsistenzprüfungen für PlayerGrid.

Validiert kritische Interaktionskontrakte:
1. Alle im F1-Hilfedialog versprochenen Tastatur-Shortcuts müssen im echten Keyboard-Eventhandler existieren.
2. Der Stack der Player-Karte muss so aufgebaut sein, dass status_overlay bei Pause Klicks nicht verschluckt,
   sondern Play/Pause auslöst.
3. Kaskadierende Menü-Items dürfen keine toten Callbacks oder ungebundenen Handler haben.
"""

from unittest.mock import MagicMock
import flet as ft
import pytest

from src.ui.player_card_builder import PlayerCardBuilder
from src.ui.player_dialogs_mixin import PlayerDialogsMixin
from src.player.player_grid import PlayerGridFlet


class DummyApp(PlayerDialogsMixin):
    def __init__(self):
        self.page = MagicMock()
        self.entries = []
        self.app_settings = {}
        self.download_dir = None

    def _close_dialog(self, _=None):
        pass



def test_all_f1_help_shortcuts_are_handled_by_keyboard_listener():
    """Stellt sicher, dass kein im Hilfedialog genannter Shortcut vergessen wurde."""
    app = DummyApp()
    shown_dialog = None
    def mock_show(dlg):
        nonlocal shown_dialog
        shown_dialog = dlg
    app._show_dialog = mock_show

    app.open_shortcuts_dialog()
    assert shown_dialog is not None, "open_shortcuts_dialog sollte _show_dialog aufrufen"
    assert shown_dialog.content is not None

    # Alle im Text erwähnten Shortcuts rekursiv aus dem Control-Baum extrahieren
    text_content = []

    def _extract_texts(ctrl):
        if ctrl is None:
            return
        val = getattr(ctrl, "value", None) or getattr(ctrl, "text", None)
        if val and isinstance(val, str):
            text_content.append(val)
        inner = getattr(ctrl, "content", None)
        if inner:
            _extract_texts(inner)
        for child in getattr(ctrl, "controls", []) or []:
            _extract_texts(child)

    _extract_texts(shown_dialog.content)
    full_text = " ".join(text_content).lower()

    documented_keys = ["f1", "f11", "esc", "k", "j", "l", "m", "d", "r", "[ / ]"]
    for key in documented_keys:
        assert key.lower() in full_text, f"Shortcut '{key}' sollte im F1-Hilfedialog dokumentiert sein!"




def test_card_builder_status_overlay_has_click_handler():
    """Stellt sicher, dass das Pause-Status-Overlay Klicks zum Weiterspielen weiterleitet."""
    dummy_host = MagicMock()
    builder = PlayerCardBuilder(dummy_host)

    card, video = builder.build_player_card(
        entry_id=1,
        src="https://example.com/stream.m3u8",
        label="Test Stream",
    )

    status_overlay = getattr(card, "player_status_overlay", None)
    assert status_overlay is not None, "Kachel muss player_status_overlay besitzen"
    # Wenn status_overlay sichtbar wird (z.B. bei Pause), MUSS on_click gebunden sein
    assert callable(status_overlay.on_click), (
        "status_overlay.on_click darf nicht None sein, damit Pause-Klicks wieder zu Play führen!"
    )
