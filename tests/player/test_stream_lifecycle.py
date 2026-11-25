import types
import asyncio
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

from src.player.player_sources_mixin import PlayerSourcesMixin
from src.player.player_recording_mixin import PlayerRecordingMixin
from src.player.player_download_mixin import PlayerDownloadMixin
from src.player.player_state_mixin import PlayerStateMixin
from src.ui.player_render_mixin import PlayerRenderMixin


class DummyPlayerApp(PlayerSourcesMixin, PlayerRecordingMixin, PlayerDownloadMixin, PlayerStateMixin, PlayerRenderMixin):
    def __init__(self):
        self.entries = []
        self.active_downloads = []
        self.completed_downloads = []
        self.status = types.SimpleNamespace(value="")
        self.page = types.SimpleNamespace(update=MagicMock(), run_task=MagicMock())
        self.download_dir = Path("C:/dummy_downloads")
        self.app_settings = {}
        self._shutdown_started = False


def test_growing_recording_buffers_before_mount_and_mounts_once():
    """Wachsende lokale .mkv-Aufnahme wartet auf Mindestpuffer (8 MB) und wird dann einmalig eingebunden."""
    app = DummyPlayerApp()
    remote_url = "https://edge.example.com/live/playlist.m3u8"
    local_part = Path("C:/dummy_downloads/live.part.mkv")
    
    mock_video = types.SimpleNamespace(playlist=[types.SimpleNamespace(url=remote_url)])
    overlay_text = types.SimpleNamespace(value="")
    overlay = types.SimpleNamespace(visible=False, bgcolor=None)
    entry = {
        "id": 1,
        "src": remote_url,
        "original_src": remote_url,
        "video": mock_video,
        "auto_record": True,
        "active_download_id": 42,
        "status_overlay": overlay,
        "status_overlay_text": overlay_text,
    }
    app.entries = [entry]
    app.active_downloads = [
        {"id": 42, "output_file": local_part, "returncode": None}
    ]

    # 1. Datei hat erst 2 MB (< 8 MB): Bleibt in Pufferphase, kein VideoMedia-Aufruf
    with patch.object(Path, "exists", return_value=True), \
         patch.object(Path, "stat", return_value=types.SimpleNamespace(st_size=2 * 1024 * 1024)), \
         patch("flet_video.VideoMedia") as mock_vm:
        app._refresh_growing_file_players()
        mock_vm.assert_not_called()
        assert entry["src"] == remote_url
        assert overlay.visible is True
        assert "Puffere Aufnahme" in overlay_text.value

    # 2. Datei erreicht 8.5 MB (>= 8 MB): Mountet die Datei in den Player
    with patch.object(Path, "exists", return_value=True), \
         patch.object(Path, "stat", return_value=types.SimpleNamespace(st_size=int(8.5 * 1024 * 1024))), \
         patch("flet_video.VideoMedia") as mock_vm:
        app._refresh_growing_file_players()
        mock_vm.assert_called_once_with(local_part.as_uri())
        assert entry["src"] == local_part.as_uri()
        assert overlay.visible is False

        # 3. Datei wächst weiter auf 12 MB: Kein erneuter Playlist-Reset
        mock_vm.reset_mock()
        app._refresh_growing_file_players()
        mock_vm.assert_not_called()


def test_network_stream_without_active_job_plays_direct_url():
    """Reine Netzwerk-Streams ohne aktiven Download werden direkt abgespielt."""
    app = DummyPlayerApp()
    remote_url = "https://edge.example.com/live/playlist.m3u8"
    
    mock_video = types.SimpleNamespace(playlist=[])
    entry = {
        "id": 1,
        "src": remote_url,
        "original_src": remote_url,
        "video": mock_video,
        "auto_record": False,
        "active_download_id": None,
    }
    app.entries = [entry]
    app.active_downloads = []

    with patch("flet_video.VideoMedia") as mock_vm:
        app._refresh_growing_file_players()
        mock_vm.assert_called_once_with(remote_url)
        
    assert entry["src"] == remote_url


def test_snapshot_does_not_commit_position_when_seek_starts_during_queries():
    app = DummyPlayerApp()
    state = {
        "position_ms": 100,
        "duration_ms": 1000,
        "playing": True,
        "volume": 100,
        "muted": False,
        "is_seeking": False,
    }

    async def current_position():
        state["is_seeking"] = True
        await asyncio.sleep(0)
        return 900

    video = types.SimpleNamespace(
        volume=100,
        muted=False,
        get_current_position=current_position,
        is_playing=lambda: True,
    )
    entry = {
        "id": 9,
        "src": "https://edge.example.com/live.m3u8",
        "video": video,
        "player_state": state,
        "stream_status": {"state": "playing"},
    }
    app.entries = [entry]
    app._update_player_card_progress_ui = MagicMock()
    app._set_entry_media_type = MagicMock()

    asyncio.run(app._snapshot_single_entry_state(entry))

    assert state["position_ms"] == 100
    assert state["is_seeking"] is True


def test_phase_2_o1_lookup_and_link_management():
    """Phase 2: active_download_id Verknüpfung, O(1) Lookups und Cleanup beim Stoppen."""
    app = DummyPlayerApp()
    remote_url = "https://chaturbate.com/alice/"
    
    entry = {
        "id": 10,
        "src": remote_url,
        "original_src": remote_url,
        "auto_record": True,
        "active_download_id": 99,
    }
    job = {
        "id": 99,
        "entry_id": 10,
        "original_source": remote_url,
        "output_file": Path("C:/dummy_downloads/alice.mkv"),
        "returncode": None,
    }
    app.entries = [entry]
    app.active_downloads = [job]
    
    # 1. _find_auto_record_job nutzt O(1) active_download_id
    found_job = app._find_auto_record_job(entry)
    assert found_job is job

    # 2. _entry_download_job nutzt O(1) active_download_id
    render_job = app._entry_download_job(entry)
    assert render_job is job

    # 3. _stop_auto_record_for_entry setzt active_download_id auf None zurück
    app.stop_download = MagicMock()
    stopped = app._stop_auto_record_for_entry(entry)
    assert stopped is job
    assert entry.get("auto_record") is False
    assert entry.get("active_download_id") is None
    app.stop_download.assert_called_once_with(99)


def test_growing_handoff_resets_position_and_prevents_pause_after_10s():
    """Beim Wechsel vom HTTP-Stream (z. B. nach 13s Pufferung) auf die lokale .part1.mkv
    müssen position_ms und stalled_since zurückgesetzt werden, damit weder ein Seek ans
    Dateiende noch ein Stall-Pause-Trigger nach 10s ausgelöst wird."""
    from datetime import datetime, timedelta

    app = DummyPlayerApp()
    remote_url = "https://edge.example.com/live/playlist.m3u8"
    local_part = Path("C:/dummy_downloads/live.part1.mkv")

    mock_video = types.SimpleNamespace(
        playlist=[types.SimpleNamespace(url=remote_url)],
        seek=MagicMock(),
        play=MagicMock(),
    )
    old_started = datetime.now() - timedelta(seconds=14)
    entry = {
        "id": 7,
        "src": remote_url,
        "original_src": remote_url,
        "video": mock_video,
        "auto_record": True,
        "active_download_id": 77,
        "player_state": {
            "position_ms": 13500,
            "duration_ms": 0,
            "playing": True,
            "user_paused": False,
            "stalled_since": datetime.now() - timedelta(seconds=5),
            "started_at": old_started,
        },
    }
    app.entries = [entry]
    app.active_downloads = [
        {"id": 77, "output_file": local_part, "returncode": None}
    ]

    # Vor dem Mounten: _has_entry_near_part_eof liefert True während der 8-MB-Pufferphase
    assert app._has_entry_near_part_eof() is True

    # _ensure_entry_player_state überschreibt started_at nicht mehr
    ps_before = app._ensure_entry_player_state(entry)
    assert ps_before["started_at"] == old_started

    with patch.object(Path, "exists", return_value=True), \
         patch.object(Path, "stat", return_value=types.SimpleNamespace(st_size=9 * 1024 * 1024)), \
         patch("flet_video.VideoMedia"):
        app._refresh_growing_file_players()

    play_calls = [
    call for call in app.page.run_task.call_args_list
    if call.args
    and getattr(call.args[0], "__name__", "")
    == "_confirm_growing_playback"
    ]
    assert len(play_calls) == 1
    asyncio.run(app._growing_file_manager._confirm_growing_playback(entry, mock_video))

    ps_after = entry["player_state"]
    assert entry["src"] == local_part.as_uri()
    assert ps_after["position_ms"] == 0
    assert ps_after["duration_ms"] == 0
    assert ps_after["stalled_since"] is None
    assert ps_after["playing"] is True
    assert app._entry_needs_runtime_restore(entry) is False

    # Transientes EOF der wachsenden Datei triggert Auto-Resume via page.run_task
    app._on_player_video_complete(7)
    app.page.run_task.assert_called_with(app._resume_growing_video_after_eof, 7)


def test_stream_offline_preserves_local_playback_and_defers_dialog():
    """Wenn ein Stream offline geht, während eine lokale Aufnahme abgespielt wird:
    - Wiedergabe wird NICHT sofort gestoppt
    - Kein Keep/Delete-Dialog wird geöffnet
    - pending_recording_job wird im Entry gespeichert
    - Erst beim Schließen der Kachel (remove_source) wird der Dialog ausgelöst."""
    import asyncio
    app = DummyPlayerApp()
    remote_url = "https://chaturbate.com/alice/"
    local_file = Path("C:/dummy_downloads/alice.part1.mkv")
    
    mock_video = types.SimpleNamespace(
        playlist=[types.SimpleNamespace(url=local_file.as_uri())],
        stop=MagicMock(),
    )
    overlay = types.SimpleNamespace(visible=False, bgcolor=None)
    overlay_text = types.SimpleNamespace(value="")
    entry = {
        "id": 101,
        "label": "Alice",
        "src": local_file.as_uri(),
        "original_src": remote_url,
        "file_path": local_file,
        "video": mock_video,
        "auto_record": True,
        "active_download_id": 55,
        "player_state": {"playing": True, "user_paused": False, "position_ms": 5000},
        "stream_status": {"state": "playing", "reconnect_attempts": 0},
        "status_overlay": overlay,
        "status_overlay_text": overlay_text,
    }
    app.entries = [entry]
    job = {
        "id": 55,
        "entry_id": 101,
        "output_file": local_file,
        "returncode": None,
    }
    app.active_downloads = [job]
    app.stop_download = MagicMock()
    app._finalize_or_prompt_recording = MagicMock()
    app._safe_video_stop = MagicMock()

    # Simuliere Terminal-Probe-Failure (Stream offline)
    async def run():
        with patch.object(Path, "exists", return_value=True), \
             patch("src.player.room_playback.resolve_room_playback_source", side_effect=RuntimeError("Room offline")):
            await app._async_reconnect_stream_task(101, remote_url, 3)

    asyncio.run(run())

    # 1. Video läuft weiter, kein safe_video_stop, kein stream_ended = True
    assert entry.get("stream_offline") is True
    assert entry.get("stream_ended") is not True
    assert entry["player_state"]["playing"] is True
    assert entry["pending_recording_job"] is job
    app._safe_video_stop.assert_not_called()
    app._finalize_or_prompt_recording.assert_not_called()

    # 2. Dateiende (EOF) erreicht: Kein Dialog, saubere Pause + STREAM BEENDET
    app._on_player_video_complete(101)
    assert entry.get("stream_ended") is True
    assert entry["player_state"]["playing"] is False
    assert overlay_text.value == "STREAM BEENDET"
    assert overlay.visible is True
    app._finalize_or_prompt_recording.assert_not_called()

    # 3. Kachel schließen: Jetzt wird der Dialog ausgelöst!
    app._remove_entry_from_layout = MagicMock()
    app._refresh_file_menu = MagicMock()
    app.refresh_downloads = MagicMock()
    
    app._remove_source_after_snapshot(101)
    app._finalize_or_prompt_recording.assert_called_once_with(entry, job)


def test_offline_playback_keeps_overlay_hidden_and_sets_badge():
    """Wenn stream_offline gesetzt ist, aber Wiedergabe läuft (playing == True), bleibt Overlay unsichtbar und Badge wechselt auf LIVE ➔ OFFLINE."""
    app = DummyPlayerApp()
    overlay = types.SimpleNamespace(visible=True, bgcolor=None)
    overlay_text = types.SimpleNamespace(value="STREAM OFFLINE")
    badge_text = types.SimpleNamespace(value="LIVE", color=None)
    badge_dot = types.SimpleNamespace(bgcolor=None)
    badge_container = types.SimpleNamespace(bgcolor=None, tooltip=None)

    entry = {
        "id": 202,
        "src": "https://example.com/live.m3u8",
        "stream_offline": True,
        "player_state": {"playing": True, "muted": True, "volume": 100},
        "stream_status": {"state": "offline", "reason": "Stream offline"},
        "status_overlay": overlay,
        "status_overlay_text": overlay_text,
        "media_type_badge": badge_container,
        "media_type_text": badge_text,
        "media_type_dot": badge_dot,
    }
    app.entries = [entry]

    # Status-Display ermitteln
    disp = app._stream_status_display(entry)
    assert disp["visible"] is False
    assert "Stream offline" in disp["detail"]
    assert "Wiedergabe" in disp["detail"]

    # Entry Controls refreshen
    app._refresh_player_detail_entry(entry)
    assert overlay.visible is False
    assert badge_text.value == "LIVE ➔ OFFLINE"
    assert "Wiedergabe läuft aus dem Aufnahme-Puffer" in badge_container.tooltip



