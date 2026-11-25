"""Download Process Launcher für PlayerGrid.

Kapselt den fensterlosen Start von Worker-Subprozessen (dl_cb Recorder, HLS Download, Video-DL),
die Vorbereitung von Zielverzeichnissen und Ausgabepfaden sowie die Registrierung
laufender Jobs über die Host-Applikation.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
import subprocess
from typing import TYPE_CHECKING, Any, Mapping

if TYPE_CHECKING:
    from src.player.player_grid import PlayerGridFlet

logger = logging.getLogger(__name__)


class DownloadProcessLauncher:
    """Startet und überwacht Worker-Subprozesse für Downloads und Aufnahmen."""

    def __init__(self, host: PlayerGridFlet | Any) -> None:
        """Initialisiert den DownloadProcessLauncher mit einer Host-Instanz."""
        self.host = host

    def create_recorder_process(
        self,
        room: str,
        target_dir: Path | None = None,
        room_metadata: Mapping[str, Any] | None = None,
        original_source: str | None = None,
        is_live_cache: bool = False,
        auto_play_in_player: bool = False,
        start_key: str = "",
    ) -> bool:
        """Erzeugt den Subprocess für den dl_cb Recorder und registriert den Job."""
        from src.runtime.core import (
            SCRIPT_DIR,
            build_main_entry_command,
            spawn_supervised_process,
        )

        show_panel = getattr(self.host, "show_download_panel", None)
        if callable(show_panel):
            show_panel()
        base_dir = getattr(self.host, "download_dir", Path.cwd())
        effective_dir = (target_dir or base_dir).expanduser().resolve()
        effective_dir.mkdir(parents=True, exist_ok=True)
        log_file = self.host._build_download_log_path("dl_cb")
        output_file = self.host._build_download_output_path(
            room,
            ".mkv",
            target_dir=effective_dir,
        )
        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        command = build_main_entry_command(
            "--run-recorder",
            room,
            "--output-dir",
            str(effective_dir),
            "--log-file",
            str(log_file),
            "--output-file",
            str(output_file),
            "--parent-pid",
            str(os.getpid()),
        )
        proc = spawn_supervised_process(
            command,
            cwd=str(SCRIPT_DIR),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creation_flags,
        )
        self.host._append_download_job(
            room,
            proc,
            output_file=output_file,
            log_file=log_file,
            original_source=original_source,
            room_metadata=room_metadata,
            target_dir=effective_dir,
            is_live_cache=is_live_cache,
            auto_play_in_player=auto_play_in_player,
            start_key=start_key,
        )
        return True

    def start_hls_download_process(
        self,
        source: str,
        target_dir: Path | None = None,
        output_file: Path | None = None,
        room_metadata: Mapping[str, Any] | None = None,
        original_source: str | None = None,
        is_live_cache: bool = False,
        auto_play_in_player: bool = False,
    ) -> bool:
        """Startet den HLS-Download-Worker-Prozess für direkte HLS-Streams (.mp4)."""
        from src.runtime.core import (
            SCRIPT_DIR,
            build_main_entry_command,
            spawn_supervised_process,
        )

        existing_active = self.host._find_active_download(
            original_source or source,
            include_live_cache=is_live_cache,
            room_metadata=room_metadata,
        )
        if existing_active is not None:
            if hasattr(self.host, "status") and self.host.status:
                self.host.status.value = f"Download bereits aktiv: {self.host._display_label(source)}"
            return False

        if not is_live_cache:
            show_panel = getattr(self.host, "show_download_panel", None)
            if callable(show_panel):
                show_panel()
        start_key = self.host._start_guard_key(
            "download",
            source,
            room_metadata=room_metadata,
            original_source=original_source or source,
            mode="cache" if is_live_cache else "record",
        )
        if not self.host._register_start_key(start_key):
            if hasattr(self.host, "status") and self.host.status:
                self.host.status.value = f"Download bereits aktiv: {self.host._display_label(source)}"
            return False
        base_dir = getattr(self.host, "download_dir", Path.cwd())
        effective_dir = (target_dir or base_dir).expanduser().resolve()
        effective_dir.mkdir(parents=True, exist_ok=True)
        chosen_output_file = output_file or self.host._build_download_output_path(
            source, ".mp4", target_dir=effective_dir
        )
        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = spawn_supervised_process(
            build_main_entry_command(
                "--run-hls-download",
                "--master-url",
                source,
                "--output-file",
                str(chosen_output_file),
            ),
            cwd=str(SCRIPT_DIR),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creation_flags,
        )
        self.host._append_download_job(
            source,
            proc,
            output_file=chosen_output_file,
            original_source=original_source,
            room_metadata=room_metadata,
            target_dir=effective_dir,
            is_live_cache=is_live_cache,
            auto_play_in_player=auto_play_in_player,
            start_key=start_key,
        )
        return True

    def start_video_dl_process(
        self,
        source: str,
        target_dir: Path | None = None,
        output_file: Path | None = None,
        room_metadata=None,
        original_source: str | None = None,
        is_live_cache: bool = False,
        auto_play_in_player: bool = False,
    ) -> bool:
        """Startet den Video-DL-Worker-Prozess für On-Demand- und Video-Downloads (.mkv)."""
        from src.runtime.core import (
            SCRIPT_DIR,
            build_main_entry_command,
            spawn_supervised_process,
        )

        existing_active = self.host._find_active_download(
            original_source or source,
            include_live_cache=is_live_cache,
            room_metadata=room_metadata,
        )
        if existing_active is not None:
            if hasattr(self.host, "status") and self.host.status:
                self.host.status.value = f"Download bereits aktiv: {self.host._display_label(source)}"
            return False

        if not is_live_cache:
            show_panel = getattr(self.host, "show_download_panel", None)
            if callable(show_panel):
                show_panel()
        start_key = self.host._start_guard_key(
            "download",
            source,
            room_metadata=room_metadata,
            original_source=original_source or source,
            mode="cache" if is_live_cache else "record",
        )
        if not self.host._register_start_key(start_key):
            if hasattr(self.host, "status") and self.host.status:
                self.host.status.value = f"Download bereits aktiv: {self.host._display_label(source)}"
            return False
        base_dir = getattr(self.host, "download_dir", Path.cwd())
        effective_dir = (target_dir or base_dir).expanduser().resolve()
        effective_dir.mkdir(parents=True, exist_ok=True)
        chosen_output_file = output_file or self.host._build_download_output_path(
            source, ".mkv", target_dir=effective_dir
        )
        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        proc = spawn_supervised_process(
            build_main_entry_command(
                "--run-video-dl",
                "--master-url",
                source,
                "--output-file",
                str(chosen_output_file),
            ),
            cwd=str(SCRIPT_DIR),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creation_flags,
        )
        self.host._append_download_job(
            source,
            proc,
            output_file=chosen_output_file,
            original_source=original_source,
            room_metadata=room_metadata,
            target_dir=effective_dir,
            is_live_cache=is_live_cache,
            auto_play_in_player=auto_play_in_player,
            start_key=start_key,
        )
        return True
