# Package marker to make the 'video_dl' package importable
# Re-export commonly used symbols for convenience so callers can do:
#   from src.runtime.video_dl import download_hls
from .hls import (
    download_hls,
    parse_hls_manifest_from_text,
    parse_hls_manifest_from_url,
)
from .extractor import (
    select_best_format_with_ytdlp,
    get_video_info_with_ytdlp,
    fetch_and_parse_sidx,
    extract_video_id,
)
from .host_adapter import HostAdapter, HostAdapterRegistry
from .sidx import parse_byte_range, parse_sidx_data
from .cli import main as cli_main

__all__ = [
    "cli",
    "extractor",
    "host_adapter",
    "sidx",
    "hls",
    "download_hls",
    "parse_hls_manifest_from_text",
    "parse_hls_manifest_from_url",
    "select_best_format_with_ytdlp",
    "get_video_info_with_ytdlp",
    "fetch_and_parse_sidx",
    "extract_video_id",
    "HostAdapter",
    "HostAdapterRegistry",
    "parse_byte_range",
    "parse_sidx_data",
    "cli_main",
]
