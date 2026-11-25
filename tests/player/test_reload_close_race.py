import asyncio
import sys
import threading
import types
from unittest.mock import MagicMock, patch

from src.player import room_playback
from src.player.player_sources_mixin import PlayerSourcesMixin
from src.player.stream_reconnect_manager import StreamReconnectManager
from src.ui.player_render_mixin import PlayerRenderMixin


class ReloadCloseHost(PlayerSourcesMixin, PlayerRenderMixin):
    def __init__(self):
        self.video = types.SimpleNamespace(autoplay=True, playlist=["old-media"])
        self.entry = {
            "id": 5,
            "label": "race-test",
            "original_src": "https://example.com/room",
            "src": "https://example.com/room",
            "video": self.video,
            "stream_status": {},
            "player_state": {
                "position_ms": 1_234_567,
                "duration_ms": 7_200_000,
                "playing": False,
            },
        }
        self.entries = [self.entry]
        self.sources = [self.entry["src"]]
        self.active_downloads = []
        self.grid = types.SimpleNamespace(controls=[object()])
        self.status = types.SimpleNamespace(value="")
        self.page = types.SimpleNamespace(update=lambda: None)
        self._reconnect_semaphore = asyncio.Semaphore(2)

    def _find_entry(self, entry_id):
        return next(
            (entry for entry in self.entries if entry["id"] == entry_id), None
        )

    def _ensure_entry_player_state(self, entry):
        return entry["player_state"]

    def _ensure_entry_stream_status(self, entry):
        return entry["stream_status"]

    def _set_entry_stream_status(self, entry, state, reason):
        entry["stream_status"]["state"] = state
        entry["stream_status"]["reason"] = reason

    def _get_reconnect_semaphore(self):
        return self._reconnect_semaphore

    def _capture_player_control_states(self):
        pass

    def _refresh_player_detail_entry(self, _entry):
        pass

    async def _safe_video_play(self, _video):
        return True

    def _classify_room_probe_failure(self, _error):
        return "offline", "Stream offline"

    def _stop_auto_record_for_entry(self, _entry):
        return None

    def _close_entry_media_gap(self, *_args):
        pass

    def _cancel_growing_monitor(self, _entry):
        pass

    def _find_active_download(self, *_args, **_kwargs):
        return None

    def _remove_entry_from_layout(self, entry_id):
        entry = self._find_entry(entry_id)
        entry["video"].autoplay = False
        entry["video"].playlist = []
        self.entries.remove(entry)

    def _refresh_file_menu(self):
        pass

    def refresh_downloads(self, **_kwargs):
        pass

    def _sync_active_players_file(self):
        pass

    def _queue_runtime_restore(self, _entry_id):
        pass

    def _finalize_or_prompt_recording(self, *_args):
        pass


def test_closing_player_cancels_pending_reload_without_restarting_video():
    async def run():
        resolver_started = threading.Event()
        release_resolver = threading.Event()
        resolver_finished = threading.Event()
        resolver_calls = []

        def delayed_resolver(_source):
            resolver_calls.append(_source)
            resolver_started.set()
            try:
                if not release_resolver.wait(2):
                    raise TimeoutError("test resolver release timed out")
                return "https://example.com/fresh.m3u8"
            finally:
                resolver_finished.set()

        host = ReloadCloseHost()
        with (
            patch.object(
                room_playback, "resolve_room_playback_source", delayed_resolver
            ),
            patch(
                "src.ui.player_render_mixin.fv.VideoMedia",
                side_effect=lambda src: src,
            ),
        ):
            reload_task = asyncio.create_task(
                host._async_reconnect_source_task(5, is_reload=True)
            )
            assert await asyncio.to_thread(resolver_started.wait, 1)

            duplicate_task = asyncio.create_task(
                host._async_reconnect_source_task(5, is_reload=True)
            )
            await duplicate_task
            assert resolver_calls == ["https://example.com/room"]

            PlayerSourcesMixin._remove_source_after_snapshot(host, 5)
            try:
                await reload_task
            except asyncio.CancelledError:
                pass

            release_resolver.set()
            assert await asyncio.to_thread(resolver_finished.wait, 1)
            await asyncio.sleep(0)

        assert host.entries == []
        assert host.video.autoplay is False
        assert host.video.playlist == []
        assert not host.__dict__.get("_player_source_reload_tasks")
        assert not host.__dict__.get("_player_reconnect_tasks")

    asyncio.run(run())


def test_manual_reload_blocks_automatic_reconnect_for_same_player():
    async def run():
        resolver_started = threading.Event()
        release_resolver = threading.Event()
        resolver_calls = []

        def delayed_resolver(source):
            resolver_calls.append(source)
            resolver_started.set()
            if not release_resolver.wait(2):
                raise TimeoutError("test resolver release timed out")
            return "https://example.com/manual.m3u8"

        host = ReloadCloseHost()
        with (
            patch.object(
                room_playback, "resolve_room_playback_source", delayed_resolver
            ),
            patch(
                "src.ui.player_render_mixin.fv.VideoMedia",
                side_effect=lambda src: src,
            ),
        ):
            manual_task = asyncio.create_task(
                host._async_reconnect_source_task(5, is_reload=True)
            )
            assert await asyncio.to_thread(resolver_started.wait, 1)

            await StreamReconnectManager(host).async_reconnect_stream_task(
                5, "https://example.com/room", 1
            )
            assert resolver_calls == ["https://example.com/room"]

            release_resolver.set()
            await manual_task

        assert host.entry["src"] == "https://example.com/manual.m3u8"
        assert host.entry["stream_status"]["check_running"] is False
        assert not host.__dict__.get("_player_reconnect_tasks")
        assert not host.__dict__.get("_player_source_reload_tasks")

    asyncio.run(run())


def test_automatic_reconnect_blocks_manual_reload_for_same_player():
    async def run():
        resolver_started = threading.Event()
        release_resolver = threading.Event()
        resolver_calls = []

        def delayed_resolver(source):
            resolver_calls.append(source)
            resolver_started.set()
            if not release_resolver.wait(2):
                raise TimeoutError("test resolver release timed out")
            return "https://example.com/automatic.m3u8"

        host = ReloadCloseHost()
        host.entry["stream_status"]["check_running"] = True
        fake_flet_video = types.SimpleNamespace(VideoMedia=lambda src: src)
        with (
            patch.object(
                room_playback, "resolve_room_playback_source", delayed_resolver
            ),
            patch.dict(sys.modules, {"flet_video": fake_flet_video}),
        ):
            automatic_task = asyncio.create_task(
                StreamReconnectManager(host).async_reconnect_stream_task(
                    5, "https://example.com/room", 1
                )
            )
            assert await asyncio.to_thread(resolver_started.wait, 1)

            await host._async_reconnect_source_task(5, is_reload=True)
            assert resolver_calls == ["https://example.com/room"]

            release_resolver.set()
            await automatic_task

        assert host.entry["src"] == "https://example.com/automatic.m3u8"
        assert host.entry["stream_status"]["check_running"] is False
        assert not host.__dict__.get("_player_reconnect_tasks")
        assert not host.__dict__.get("_stream_reconnect_tasks")

    asyncio.run(run())


def test_reload_button_does_not_bypass_active_reconnect():
    host = ReloadCloseHost()
    session = MagicMock()
    host._get_player_session = lambda _entry: session
    host.entry["stream_status"]["check_running"] = True

    host._reload_player_source(5)

    session.request_reload.assert_not_called()


def test_async_source_add_does_not_update_page_after_shutdown():
    async def run():
        resolver_started = threading.Event()
        release_resolver = threading.Event()
        page_destroyed = threading.Event()

        def delayed_resolver(_values):
            resolver_started.set()
            if not release_resolver.wait(2):
                raise TimeoutError("test resolver release timed out")
            return [{"source": "https://example.com/live.m3u8"}]

        def page_update():
            if page_destroyed.is_set():
                raise RuntimeError("An attempt to fetch destroyed session.")

        page = types.SimpleNamespace(update=MagicMock(side_effect=page_update))
        host = types.SimpleNamespace(
            page=page,
            status=types.SimpleNamespace(value=""),
            _shutdown_started=False,
            _pre_resolve_sources=delayed_resolver,
            _add_sources_sync=MagicMock(side_effect=lambda _values: page.update()),
        )
        task = asyncio.create_task(
            PlayerSourcesMixin._async_add_sources_task(
                host, ["https://chaturbate.com/alice/"]
            )
        )
        assert await asyncio.to_thread(resolver_started.wait, 1)
        host._shutdown_started = True
        page_destroyed.set()
        release_resolver.set()

        await task

        assert page.update.call_count == 1
        host._add_sources_sync.assert_not_called()

    asyncio.run(run())


def test_async_reload_resets_timeline_and_updates_playlist_before_play():
    async def run():
        host = ReloadCloseHost()
        events = []
        fresh_source = "https://example.com/fresh.m3u8"
        host.video.update = lambda: events.append(
            ("update", tuple(host.video.playlist))
        )

        async def safe_video_play(video):
            events.append(("play", tuple(video.playlist)))
            return True

        host._safe_video_play = safe_video_play
        with (
            patch.object(
                room_playback,
                "resolve_room_playback_source",
                return_value=fresh_source,
            ),
            patch(
                "src.ui.player_render_mixin.fv.VideoMedia",
                side_effect=lambda src: src,
            ),
        ):
            await host._async_reconnect_source_task(5, is_reload=True)

        assert host.entry["src"] == fresh_source
        assert host.entry["playback_src"] == fresh_source
        assert host.entry["player_state"]["position_ms"] == 0
        assert host.entry["player_state"]["duration_ms"] == 0
        assert host.video.playlist == [fresh_source]
        assert events == [
            ("update", (fresh_source,)),
            ("play", (fresh_source,)),
        ]

    asyncio.run(run())


def test_sync_reload_resets_timeline_and_updates_playlist_before_play():
    host = ReloadCloseHost()
    events = []
    fresh_source = "https://example.com/fresh.m3u8"
    host.video.update = lambda: events.append(
        ("update", tuple(host.video.playlist))
    )
    host.video.play = MagicMock(
        side_effect=lambda: events.append(("play", tuple(host.video.playlist)))
    )
    with patch.object(
        room_playback,
        "resolve_room_playback_source",
        return_value=fresh_source,
    ), patch(
        "src.ui.player_render_mixin.fv.VideoMedia",
        side_effect=lambda src: src,
    ):
        host._sync_reconnect_player_source(5, is_reload=True)

    host.video.play.assert_called_once_with()
    assert host.entry["src"] == fresh_source
    assert host.entry["playback_src"] == fresh_source
    assert host.entry["player_state"]["position_ms"] == 0
    assert host.entry["player_state"]["duration_ms"] == 0
    assert host.video.playlist == [fresh_source]
    assert events == [
        ("update", (fresh_source,)),
        ("play", (fresh_source,)),
    ]
    assert host.entry["player_state"]["playing"] is True


def test_remote_add_without_dispatcher_does_not_run_resolution_on_ui_thread():
    host = ReloadCloseHost()
    host.page.run_task = None
    host._add_sources_sync = MagicMock()

    PlayerSourcesMixin.add_sources(host, ["https://chaturbate.com/alice/"])

    host._add_sources_sync.assert_not_called()
    assert "asynchron" in host.status.value.lower()


def test_remote_add_after_dispatcher_failure_reports_without_sync_resolution():
    host = ReloadCloseHost()
    host.page.run_task = MagicMock(side_effect=RuntimeError("dispatcher unavailable"))
    host._add_sources_sync = MagicMock()

    PlayerSourcesMixin.add_sources(host, ["https://chaturbate.com/alice/"])

    host._add_sources_sync.assert_not_called()
    assert "asynchron" in host.status.value.lower()


def test_preresolution_error_prevents_grid_card_creation():
    host = ReloadCloseHost()
    host.entries.clear()
    host.sources.clear()
    host.grid.controls.clear()
    host.next_entry_id = 1
    host._display_label = lambda source: source
    host._new_player_state = lambda: {}
    host._build_player_card = MagicMock(
        side_effect=AssertionError("rejected source must not create a card")
    )
    host._update_grid_height = MagicMock()

    response = MagicMock()
    response.headers.get_content_charset.return_value = "utf-8"
    response.read.return_value = (
        b"#EXTM3U\n"
        b"#EXT-X-STREAM-INF:BANDWIDTH=1500000,RESOLUTION=1280x720\n"
        b"720p.m3u8\n"
    )
    response.__enter__.return_value = response
    with patch("src.player.player_sources_mixin.urlopen", return_value=response):
        resolved = host._pre_resolve_sources(["https://example.com/master.m3u8"])
        host._add_sources_sync(resolved)

    host._build_player_card.assert_not_called()
    assert host.entries == []
    assert "1080p" in host.status.value
