import base64
import hashlib
import itertools
from urllib.request import urlopen

import pytest

from src.runtime.mouflon import (
    MouflonHLSProxy,
    decode_m3u8_content,
    decode_mouflon_segment,
    extract_mouflon_info,
    load_mouflon_keys,
    save_mouflon_keys,
)


def _make_test_encrypted_segment(plain_text: str, pdkey: str) -> str:
    hash_bytes = hashlib.sha256(pdkey.encode("utf-8")).digest()
    encrypted_bytes = bytes(
        a ^ b for (a, b) in zip(plain_text.encode("utf-8"), itertools.cycle(hash_bytes))
    )
    return base64.b64encode(encrypted_bytes).decode("ascii").rstrip("=")


def test_decode_mouflon_segment():
    pdkey = "test_secret_key_123"
    expected_segment = "139610882_1080p_h264_1001_real_segment"
    enc = _make_test_encrypted_segment(expected_segment, pdkey)
    dec = decode_mouflon_segment(enc, pdkey)
    assert dec == expected_segment


def test_extract_mouflon_info():
    sample_m3u8 = """#EXTM3U
#EXT-X-VERSION:6
#EXT-X-MOUFLON:PSCH:v2:NTK9aqcLmNFMWrpQ
#EXT-X-TARGETDURATION:2
"""
    psch, pkey = extract_mouflon_info(sample_m3u8)
    assert psch == "v2"
    assert pkey == "NTK9aqcLmNFMWrpQ"


def test_decode_m3u8_content_v2():
    pkey = "test_pkey_abc"
    pdkey = "test_pdkey_xyz"
    real_part = "real_segment_name"
    # in v2, encoded_part is reversed in the URI
    enc = _make_test_encrypted_segment(real_part, pdkey)[::-1]

    sample_m3u8 = f"""#EXTM3U
#EXT-X-VERSION:6
#EXT-X-MOUFLON:PSCH:v2:{pkey}
#EXTINF:2.000
#EXT-X-MOUFLON:URI:https://media-hls.example.com/stream_1001_{enc}_12345.mp4
https://media-hls.example.com/media.mp4
"""
    decoded, was_decoded = decode_m3u8_content(
        sample_m3u8, custom_keys={pkey: pdkey}
    )
    assert was_decoded is True
    assert "media.mp4" not in decoded
    assert f"https://media-hls.example.com/stream_1001_{real_part}_12345.mp4" in decoded


def test_decode_m3u8_content_missing_key():
    sample_m3u8 = """#EXTM3U
#EXT-X-MOUFLON:PSCH:v2:unknown_pkey
#EXTINF:2.000
#EXT-X-MOUFLON:URI:https://media-hls.example.com/stream_1001_enc_12345.mp4
https://media-hls.example.com/media.mp4
"""
    decoded, was_decoded = decode_m3u8_content(sample_m3u8, custom_keys={})
    assert was_decoded is False
    assert decoded == sample_m3u8


def test_mouflon_keys_save_and_load(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "src.runtime.mouflon.get_mouflon_keys_path",
        lambda: tmp_path / "test_mouflon_keys.json",
    )
    save_mouflon_keys({"key1": "val1", "key2": "val2"})
    loaded = load_mouflon_keys()
    assert loaded["key1"] == "val1"
    assert loaded["key2"] == "val2"


def test_decode_m3u8_content_ll_hls_parts():
    pkey = "NTK9aqcLmNFMWrpQ"
    pdkey = "test_pdkey_abc"
    real_token = "decrypted_token"
    enc = _make_test_encrypted_segment(real_token, pdkey)[::-1]

    sample_m3u8 = f"""#EXTM3U
#EXT-X-VERSION:6
#EXT-X-MOUFLON:PSCH:v2:{pkey}
#EXT-X-TARGETDURATION:2
#EXT-X-MAP:URI="https://media-hls.doppiocdn.media/b-hls-27/60572462/init.mp4"
#EXT-X-MOUFLON:URI:https://media-hls.doppiocdn.media/b-hls-27/60572462/60572462_720p60_h264_1922_{enc}_1791545829_part0.mp4
#EXT-X-PART:DURATION=0.500,URI="https://media-hls.doppiocdn.media/b-hls-27/media.mp4",INDEPENDENT=YES
#EXTINF:2.000
"""
    decoded, was_decoded = decode_m3u8_content(sample_m3u8, custom_keys={pkey: pdkey})
    assert was_decoded is True
    assert "media.mp4" not in decoded
    assert f"60572462_720p60_h264_1922_{real_token}_1791545829_part0.mp4" in decoded
    assert '#EXT-X-PART:DURATION=0.500,URI="https://media-hls.doppiocdn.media/b-hls-27/60572462/60572462_720p60_h264_1922_' in decoded

