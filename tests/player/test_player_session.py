import asyncio
from types import SimpleNamespace
from unittest.mock import Mock, AsyncMock
from src.player.player_session import PlayerSession


def test_player_session_lifecycle_and_tasks():
    host = SimpleNamespace(_log_player_event=Mock(), _cancel_player_reconnect_tasks=Mock())
    entry = {"id": 1, "session_id": "test-session", "player_state": {}}
    session = PlayerSession(host, entry)

    task1 = Mock()
    session.own_task(task1)
    assert task1 in session._owned_tasks

    session.dispose()
    assert session.disposed is True
    task1.cancel.assert_called_once()
    assert len(session._owned_tasks) == 0

    task2 = Mock()
    session.own_task(task2)
    task2.cancel.assert_called_once()


def test_player_session_volume_and_muted():
    host = SimpleNamespace(
        app_settings={"master_volume": 80.0},
        _normalize_player_volume=lambda v: max(0.0, min(100.0, float(v))),
        master_volume_slider=None,
        _log_player_event=Mock(),
    )
    video = SimpleNamespace(muted=False, volume=100.0)
    entry = {"id": 2, "video": video, "player_state": {}}
    session = PlayerSession(host, entry)

    session.set_volume(50.0)
    assert entry["player_state"]["volume"] == 50.0
    assert entry["player_state"]["muted"] is False
    assert video.volume == 40.0  # 50% * 80% master

    session.set_muted(True)
    assert entry["player_state"]["muted"] is True
    assert video.muted is True
    assert video.volume == 0.0

    session.set_muted(False)
    assert entry["player_state"]["muted"] is False
    assert video.muted is False
    assert video.volume == 40.0


def test_player_session_set_playing_and_stop():
    async def run():
        host = SimpleNamespace(
            _safe_video_play=AsyncMock(return_value=True),
            _safe_video_pause=AsyncMock(return_value=True),
            _safe_video_stop=AsyncMock(return_value=True),
            _log_player_event=Mock(),
        )
        video = SimpleNamespace()
        entry = {"id": 3, "video": video, "player_state": {}}
        session = PlayerSession(host, entry)

        res = await session.set_playing(True)
        assert res is True
        assert entry["player_state"]["playing"] is True
        assert entry["player_state"]["user_paused"] is False
        host._safe_video_play.assert_awaited_once_with(video)

        res = await session.set_playing(False)
        assert res is True
        assert entry["player_state"]["playing"] is False
        assert entry["player_state"]["user_paused"] is True
        host._safe_video_pause.assert_awaited_once_with(video)

        await session.stop()
        assert entry["player_state"]["playing"] is False
        assert entry["player_state"]["user_paused"] is True
        host._safe_video_stop.assert_awaited_once_with(video)

    asyncio.run(run())


def test_player_session_pause_failure_is_reported_as_failure():
    async def run():
        video = SimpleNamespace()
        host = SimpleNamespace(
            _safe_video_pause=AsyncMock(return_value=False),
            _log_player_event=Mock(),
        )
        entry = {
            "id": 4,
            "video": video,
            "player_state": {"playing": True, "user_paused": False},
        }
        session = PlayerSession(host, entry)

        result = await session.set_playing(False)

        assert result is False
        assert entry["player_state"]["playing"] is False
        assert entry["player_state"]["user_paused"] is True
        host._safe_video_pause.assert_awaited_once_with(video)

    asyncio.run(run())
