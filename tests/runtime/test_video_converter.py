# tests/test_video_converter.py
from __future__ import annotations

import tempfile
from pathlib import Path
from src.runtime.video_converter import is_nvenc_available, probe_video_metadata, convert_4k_to_2k


def test_is_nvenc_available():
    # Sollte ohne Exception ein bool zurückgeben
    res = is_nvenc_available()
    assert isinstance(res, bool)


def test_probe_nonexistent_file():
    meta = probe_video_metadata(Path("nonexistent_file.mp4"))
    assert meta["width"] == 0
    assert meta["height"] == 0


def test_convert_4k_to_2k_skips_non_4k():
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tf:
        tmp_path = Path(tf.name)
    try:
        tmp_path.write_bytes(b"dummy non-video content")
        res_path = convert_4k_to_2k(tmp_path)
        assert res_path == tmp_path
    finally:
        tmp_path.unlink(missing_ok=True)
