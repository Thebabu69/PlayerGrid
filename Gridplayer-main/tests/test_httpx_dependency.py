import importlib
import unittest


class HttpxDependencyTests(unittest.TestCase):
    def test_httpx_dependency_is_available(self):
        httpx = importlib.import_module("httpx")
        self.assertIsNotNone(httpx)

        streams = importlib.import_module("media.streams")
        downloads = importlib.import_module("media.downloads")
        self.assertIs(streams.httpx, httpx)
        self.assertIs(downloads.httpx, httpx)
