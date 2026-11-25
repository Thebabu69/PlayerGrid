"""Tests für den HlsStreamResolver."""

from unittest.mock import patch, MagicMock
import pytest

from src.player.hls_stream_resolver import HlsStreamResolver


class DummyHost:
    def __init__(self, min_stream_height=1080):
        self.app_settings = {"min_stream_height": min_stream_height}


def test_resolve_playback_source_non_http():
    resolver = HlsStreamResolver(DummyHost())
    assert resolver.resolve_playback_source("file:///C:/video.mp4") == "file:///C:/video.mp4"
    assert resolver.resolve_playback_source("C:\\video.mp4") == "C:\\video.mp4"


def test_resolve_playback_source_non_m3u8():
    resolver = HlsStreamResolver(DummyHost())
    assert resolver.resolve_playback_source("https://example.com/video.mp4") == "https://example.com/video.mp4"


def test_resolve_hls_master_playlist_selects_highest_bandwidth():
    m3u8_content = (
        "#EXTM3U\n"
        "#EXT-X-STREAM-INF:BANDWIDTH=1500000,RESOLUTION=1280x720\n"
        "720p.m3u8\n"
        "#EXT-X-STREAM-INF:BANDWIDTH=4500000,RESOLUTION=1920x1080\n"
        "1080p.m3u8\n"
        "#EXT-X-STREAM-INF:BANDWIDTH=3000000,RESOLUTION=1920x1080\n"
        "1080p_low.m3u8\n"
    ).encode("utf-8")

    mock_resp = MagicMock()
    mock_resp.headers.get_content_charset.return_value = "utf-8"
    mock_resp.read.return_value = m3u8_content
    mock_resp.__enter__.return_value = mock_resp

    with patch("src.player.player_sources_mixin.urlopen", return_value=mock_resp):
        resolver = HlsStreamResolver(DummyHost(min_stream_height=1080))
        best_url = resolver.resolve_hls_master_playlist("https://example.com/live/master.m3u8")
        assert best_url == "https://example.com/live/1080p.m3u8"


def test_resolve_hls_master_playlist_rejects_sub_1080p():
    m3u8_content = (
        "#EXTM3U\n"
        "#EXT-X-STREAM-INF:BANDWIDTH=1500000,RESOLUTION=1280x720\n"
        "720p.m3u8\n"
    ).encode("utf-8")

    mock_resp = MagicMock()
    mock_resp.headers.get_content_charset.return_value = "utf-8"
    mock_resp.read.return_value = m3u8_content
    mock_resp.__enter__.return_value = mock_resp

    with patch("src.player.player_sources_mixin.urlopen", return_value=mock_resp):
        resolver = HlsStreamResolver(DummyHost(min_stream_height=1080))
        with pytest.raises(RuntimeError) as exc_info:
            resolver.resolve_hls_master_playlist("https://example.com/live/master.m3u8")
        assert "Stream nicht verfügbar" in str(exc_info.value)


def test_separate_audio_does_not_bypass_low_resolution_rejection():
    m3u8_content = (
        '#EXTM3U\n'
        '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="audio",URI="audio.m3u8"\n'
        '#EXT-X-STREAM-INF:BANDWIDTH=1500000,RESOLUTION=1280x720,AUDIO="audio"\n'
        '720p.m3u8\n'
    ).encode("utf-8")
    response = MagicMock()
    response.headers.get_content_charset.return_value = "utf-8"
    response.read.return_value = m3u8_content
    response.__enter__.return_value = response

    with patch("src.player.player_sources_mixin.urlopen", return_value=response):
        resolver = HlsStreamResolver(DummyHost())
        with pytest.raises(RuntimeError, match="1080p"):
            resolver.resolve_hls_master_playlist("https://example.com/live/master.m3u8")


def test_separate_audio_preserves_master_for_supported_resolution():
    m3u8_content = (
        '#EXTM3U\n'
        '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="audio",URI="audio.m3u8"\n'
        '#EXT-X-STREAM-INF:BANDWIDTH=4000000,RESOLUTION=1920x1080,AUDIO="audio"\n'
        '1080p.m3u8\n'
    ).encode("utf-8")
    response = MagicMock()
    response.headers.get_content_charset.return_value = "utf-8"
    response.read.return_value = m3u8_content
    response.__enter__.return_value = response
    source = "https://example.com/live/master.m3u8"

    with patch("src.player.player_sources_mixin.urlopen", return_value=response):
        assert HlsStreamResolver(DummyHost()).resolve_hls_master_playlist(source) == source

