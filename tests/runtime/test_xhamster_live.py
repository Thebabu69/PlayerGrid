from __future__ import annotations

from unittest.mock import patch

from src.player.room_playback import resolve_xhamster_live_source
from src.runtime.download_strategy import classify_url, get_download_strategy


ROOM_URL = "https://de.xhamsterlive.com/LillyOcean"
BASE_ROOM_URL = "https://xhamsterlive.com/LillyOcean"
MASTER_URL = (
    "https://edge-hls.doppiocdn.media/hls/224218586/master/"
    "224218586_auto.m3u8?playlistType=lowLatency"
)


class _Response:
    headers = type("Headers", (), {"get_content_charset": lambda self: None})()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return (
            '<script>var stream = "'
            + MASTER_URL.replace("&", "\\u0026")
            + '";</script>'
        ).encode()


def test_xhamster_live_room_is_classified_and_uses_download_worker():
    assert classify_url(ROOM_URL) == "xhamster_live_room"
    assert classify_url(BASE_ROOM_URL) == "xhamster_live_room"
    strategy = get_download_strategy(ROOM_URL)
    assert strategy.runner == "dl_cb"
    assert strategy.required_tools == ("yt-dlp", "ffmpeg")


def test_xhamster_live_room_resolves_embedded_master_playlist():
    with patch("src.player.room_playback.urlopen", return_value=_Response()) as opener, \
         patch("src.runtime.mouflon.load_mouflon_keys", return_value={}):
        assert resolve_xhamster_live_source(ROOM_URL) == MASTER_URL.replace(
            "\\u0026", "&"
        )

    request = opener.call_args.args[0]
    assert request.get_header("Referer") == ROOM_URL
    assert request.get_header("User-agent") == "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
