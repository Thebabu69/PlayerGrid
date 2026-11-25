from __future__ import annotations

from unittest.mock import patch

from src.player.room_playback import resolve_stripchat_room_source
from src.runtime.download_strategy import classify_url, get_download_strategy


ROOM_URL = "https://stripchat.com/mayabaee1"
DE_ROOM_URL = "https://de.stripchat.com/mayabaee1/"
EXPECTED_MASTER_URL = "https://edge-hls.doppiocdn.com/hls/12345678/master/12345678_auto.m3u8"


class _Response:
    headers = type("Headers", (), {"get_content_charset": lambda self: None})()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return (
            '<html><script>window.__PRELOADED_STATE__ = {'
            '"model": {"id": 12345678, "username": "mayabaee1"},'
            '"fallbackDomains": ["doppiocdn.com", "doppiocdn.media"]'
            '};</script></html>'
        ).encode()


def test_stripchat_room_is_classified_and_uses_download_worker():
    assert classify_url(ROOM_URL) == "stripchat_room"
    assert classify_url(DE_ROOM_URL) == "stripchat_room"
    strategy = get_download_strategy(ROOM_URL)
    assert strategy.runner == "dl_cb"
    assert strategy.required_tools == ("yt-dlp", "ffmpeg")


def test_stripchat_room_resolves_master_playlist():
    with patch("src.player.room_playback.urlopen", return_value=_Response()) as opener, \
         patch("src.runtime.mouflon.load_mouflon_keys", return_value={}):
        assert resolve_stripchat_room_source(ROOM_URL) == EXPECTED_MASTER_URL

    request = opener.call_args.args[0]
    assert request.get_header("Referer") == ROOM_URL
