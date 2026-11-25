import subprocess
from pathlib import Path
from unittest.mock import MagicMock
import pytest

from src.runtime.core import is_command_available, resolve_command
from src.runtime.video_trim import concat_video_parts, probe_duration


@pytest.fixture(scope="module")
def ffmpeg_bin():
    if not is_command_available("ffmpeg"):
        pytest.skip("ffmpeg ist in dieser Umgebung nicht verfügbar")
    return resolve_command("ffmpeg")


def _generate_synthetic_part(output_path: Path, duration_sec: int = 2) -> Path:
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
    subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
    return output_path


def test_concat_video_parts_physical_merge(tmp_path: Path, ffmpeg_bin: str):
    """Fügt 3 synthetische Video-Parts verlustfrei zusammen und verifiziert die Gesamtdauer."""
    p1 = tmp_path / "stream.part1.mp4"
    p2 = tmp_path / "stream.part2.mp4"
    p3 = tmp_path / "stream.part3.mp4"
    _generate_synthetic_part(p1, duration_sec=2)
    _generate_synthetic_part(p2, duration_sec=3)
    _generate_synthetic_part(p3, duration_sec=2)

    output_file = tmp_path / "stream_merged.mp4"
    res = concat_video_parts([p1, p2, p3], output_file)

    assert res == output_file
    assert output_file.exists()
    assert output_file.stat().st_size > 0

    total_dur = probe_duration(output_file)
    # 2s + 3s + 2s = 7s (+/- 0.6s Toleranz)
    assert 6.4 <= total_dur <= 7.6


def test_build_keep_or_delete_dialog_shows_concat_button_when_multiple_parts(tmp_path: Path):
    """Wenn mehrere Parts vorliegen, bietet der Dialog einen 'Teile zusammenfügen'-Button an."""
    from src.player.player_recording_mixin import PlayerRecordingMixin

    class DummyApp(PlayerRecordingMixin):
        def __init__(self):
            self.page = MagicMock()
            self._close_dialog = MagicMock()

    app = DummyApp()
    p1 = tmp_path / "p1.mp4"
    p2 = tmp_path / "p2.mp4"
    p1.write_bytes(b"dummy1")
    p2.write_bytes(b"dummy2")

    out_file = tmp_path / "out.mp4"
    dialog = app._build_keep_or_delete_dialog(
        "Test Stream", out_file, "2 MB", lambda a: None, related_parts=[p1, p2]
    )

    action_buttons = dialog.actions
    assert len(action_buttons) == 3
    # Der erste Button ist der Concat-Button
    concat_btn = action_buttons[0]
    row_ctrl = concat_btn.content
    assert any("zusammen" in str(getattr(c, "value", "")).lower() for c in row_ctrl.controls)
