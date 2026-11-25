import unittest

from media.backend import is_hls_url


class HlsUrlTests(unittest.TestCase):
    def test_detects_playlist_suffix_case_insensitively(self):
        self.assertTrue(is_hls_url("https://example.test/stream.M3U8?token=abc"))
        self.assertTrue(is_hls_url("https://example.test/stream.m3u"))

    def test_does_not_match_suffix_in_query_string(self):
        self.assertFalse(is_hls_url("https://example.test/video.mp4?next=stream.m3u8"))
