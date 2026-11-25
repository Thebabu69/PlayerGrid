from __future__ import annotations

from unittest.mock import MagicMock, patch

import requests

from src.runtime.video_dl import extractor


def _chunk():
    return [{"absolute_start": 0, "absolute_end": 2}]


def test_fetch_and_parse_sidx_uses_bounded_timeout():
    response = MagicMock(status_code=206, content=b"", headers={})
    with patch.object(extractor, "parse_sidx_data", return_value=[{
        "start_byte": 0,
        "end_byte": 2,
    }]), patch("requests.get", return_value=response) as get:
        result = extractor.fetch_and_parse_sidx(
            "https://example.test/video.mp4", 0, 10
        )

    assert result[0]["absolute_end"] == 13
    assert get.call_args.kwargs["timeout"] == extractor.SIDX_REQUEST_TIMEOUT


def test_fetch_and_parse_sidx_returns_none_after_request_timeout():
    with patch("requests.get", side_effect=requests.Timeout("too slow")):
        result = extractor.fetch_and_parse_sidx(
            "https://example.test/video.mp4", 0, 10
        )

    assert result is None


def test_download_chunks_parallel_returns_false_on_worker_failure(tmp_path):
    response = MagicMock(status_code=500, content=b"", headers={})
    with patch("requests.get", return_value=response) as get:
        result = extractor.download_chunks_parallel(
            "https://example.test/video.mp4",
            _chunk(),
            str(tmp_path / "out.bin"),
            retries=0,
        )

    assert result is False
    assert get.call_args.kwargs["timeout"] == extractor.SIDX_REQUEST_TIMEOUT
