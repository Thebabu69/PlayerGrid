import types
from unittest.mock import MagicMock
import pytest

from src.player.player_sources_mixin import PlayerSourcesMixin
from src.player.player_state_mixin import PlayerStateMixin
from src.ui.player_render_mixin import PlayerRenderMixin


class MultiAudioPlayerApp(PlayerSourcesMixin, PlayerStateMixin, PlayerRenderMixin):
    def __init__(self):
        self.entries = []
        self.sources = []
        self.status = types.SimpleNamespace(value="")
        self.page = types.SimpleNamespace(update=MagicMock(), run_task=MagicMock())
        self.app_settings = {"master_volume": 80.0}
        self.master_volume = 80.0
        self._shutdown_started = False

    def _save_app_settings(self, **kwargs):
        pass

    def _set_master_volume_effective(self, val: float):
        self.master_volume = float(val)
        for entry in self.entries:
            self._sync_player_effective_volume(entry)


def _make_dummy_slot(slot_id: int, initial_volume: float = 100.0, initial_muted: bool = True):
    mock_video = types.SimpleNamespace(muted=initial_muted, volume=initial_volume)
    mute_btn = types.SimpleNamespace(icon=None, tooltip="")
    vol_slider = types.SimpleNamespace(value=initial_volume)
    return {
        "id": slot_id,
        "src": f"https://example.com/stream_{slot_id}.m3u8",
        "video": mock_video,
        "player_state": {
            "playing": True,
            "muted": initial_muted,
            "volume": initial_volume,
        },
        "stream_status": {"state": "playing"},
        "mute_button": mute_btn,
        "volume_slider": vol_slider,
    }


def test_independent_mute_toggle_across_multiple_slots():
    """Das Umschalten der Stummschaltung auf Slot 1 verändert die anderen Slots nicht."""
    app = MultiAudioPlayerApp()
    slot1 = _make_dummy_slot(1, initial_volume=100.0, initial_muted=True)
    slot2 = _make_dummy_slot(2, initial_volume=80.0, initial_muted=False)
    slot3 = _make_dummy_slot(3, initial_volume=50.0, initial_muted=True)
    app.entries = [slot1, slot2, slot3]

    # Slot 1 unmuten
    app._toggle_player_mute(1)
    assert slot1["player_state"]["muted"] is False
    assert slot1["video"].muted is False

    # Slot 2 und Slot 3 müssen unverändert bleiben
    assert slot2["player_state"]["muted"] is False
    assert slot2["video"].muted is False
    assert slot3["player_state"]["muted"] is True
    assert slot3["video"].muted is True


def test_proportional_effective_volume_scaling():
    """Die effektive Lautstärke berechnet sich aus Kachel-Lautstärke * Master-Lautstärke / 100."""
    app = MultiAudioPlayerApp()
    app.master_volume_slider = types.SimpleNamespace(value=50.0)

    slot1 = _make_dummy_slot(1, initial_volume=100.0, initial_muted=False)
    app.entries = [slot1]

    # Lautstärke auf 100 setzen -> bei 50% Master muss video.volume = 50.0 sein
    app._on_volume_slider_change(1, 100.0)
    assert slot1["player_state"]["volume"] == 100.0
    assert pytest.approx(slot1["video"].volume, 0.1) == 50.0

    # Lautstärke auf 60 setzen -> bei 50% Master muss video.volume = 30.0 sein
    app._on_volume_slider_change(1, 60.0)
    assert slot1["player_state"]["volume"] == 60.0
    assert pytest.approx(slot1["video"].volume, 0.1) == 30.0


def test_zero_volume_sets_mute():
    """Lautstärke 0 schaltet automatisch auf stumm."""
    app = MultiAudioPlayerApp()
    app.master_volume_slider = types.SimpleNamespace(value=100.0)
    slot1 = _make_dummy_slot(1, initial_volume=50.0, initial_muted=False)
    app.entries = [slot1]

    app._on_volume_slider_change(1, 0.0)
    assert slot1["player_state"]["volume"] == 0.0
    assert slot1["player_state"]["muted"] is True
    assert slot1["video"].muted is True
    assert slot1["video"].volume == 0.0


def test_audio_solo_mutes_other_slots():
    """Audio-Solo schaltet den gewählten Slot an und alle anderen Slots stumm."""
    app = MultiAudioPlayerApp()
    app.app_settings = {"master_volume": 100.0}
    slot1 = _make_dummy_slot(1, initial_volume=80.0, initial_muted=True)
    slot2 = _make_dummy_slot(2, initial_volume=90.0, initial_muted=False)
    slot3 = _make_dummy_slot(3, initial_volume=70.0, initial_muted=False)
    app.entries = [slot1, slot2, slot3]
    app.player_entries = app.entries

    # Slot 1 auf Solo schalten
    app._audio_solo_player(1)

    # Slot 1 muss laut sein
    assert slot1["player_state"]["muted"] is False
    assert slot1["video"].muted is False
    assert slot1["video"].volume == 80.0

    # Slot 2 und Slot 3 müssen stumm sein
    assert slot2["player_state"]["muted"] is True
    assert slot2["video"].muted is True
    assert slot3["player_state"]["muted"] is True
    assert slot3["video"].muted is True
