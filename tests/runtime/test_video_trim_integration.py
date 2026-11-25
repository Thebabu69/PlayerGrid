import subprocess
from pathlib import Path
import pytest

from src.runtime.core import is_command_available, resolve_command
from src.runtime.video_trim import _trim_video_impl, probe_duration, calculate_remove_intervals


@pytest.fixture(scope="module")
def ffmpeg_bin():
    if not is_command_available("ffmpeg"):
        pytest.skip("ffmpeg ist in dieser Umgebung nicht verfügbar")
    return resolve_command("ffmpeg")


def _generate_synthetic_video(output_path: Path, duration_sec: int = 6) -> Path:
    """Erzeugt ein kurzes synthetisches MP4-Video mit Audio- und Videospur via FFmpeg."""
    ffmpeg = resolve_command("ffmpeg")
    cmd = [
        ffmpeg,
        "-y",
        "-f", "lavfi", "-i", f"testsrc=duration={duration_sec}:size=320x240:rate=25",
        "-f", "lavfi", "-i", f"sine=frequency=1000:duration={duration_sec}",
        "-g", "25",
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        str(output_path),
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=pytest.helpers.PIPE if hasattr(pytest, "helpers") else subprocess.PIPE, text=True)
    if res.returncode != 0:
        pytest.skip(f"Erzeugung des Testvideos fehlgeschlagen: {res.stderr}")
    return output_path


def test_trim_video_impl_physical_cut_and_duration(tmp_path: Path, ffmpeg_bin: str):
    """Schneidet ein echtes Video physisch mit FFmpeg und verifiziert die Enddauer."""
    source_video = tmp_path / "source.mp4"
    _generate_synthetic_video(source_video, duration_sec=6)

    orig_duration = probe_duration(source_video)
    assert 5.5 <= orig_duration <= 6.5

    # Entferne die Mitte von Sekunde 2 bis Sekunde 4
    output_video = tmp_path / "trimmed.mp4"
    remove_intervals = [(2.0, 4.0)]

    kept = _trim_video_impl(source_video, output_video, remove_intervals)
    assert len(kept) == 2  # [0.0, 2.0] und [4.0, 6.0]

    assert output_video.exists()
    assert output_video.stat().st_size > 0

    new_duration = probe_duration(output_video)
    # Ursprünglich 6s, 2s entfernt -> ca. 4s verbleibend (+/- 0.6s Keyframe-Toleranz bei -c copy)
    assert 3.4 <= new_duration <= 4.6


def test_trim_video_keep_mode_integration(tmp_path: Path, ffmpeg_bin: str):
    """Testet die Integration von calculate_remove_intervals im 'keep'-Modus mit echtem Schnitt."""
    source_video = tmp_path / "source_keep.mp4"
    _generate_synthetic_video(source_video, duration_sec=6)

    total_dur = probe_duration(source_video)
    # Behalte nur den Bereich 1.0 bis 3.0 (also 2 Sekunden)
    remove_intervals = calculate_remove_intervals(total_dur, [(1.0, 3.0)], mode="keep")

    output_video = tmp_path / "trimmed_keep.mp4"
    kept = _trim_video_impl(source_video, output_video, remove_intervals)

    assert output_video.exists()
    assert output_video.stat().st_size > 0

    new_duration = probe_duration(output_video)
    assert 1.4 <= new_duration <= 2.6
