"""Growing File Manager für wachsende Mediendateien und Live-Aufnahmen.

Kapselt die Dateiauflösung (.partN, Hauptdatei), Prefetching über Festplatten-I/O,
Prüfung auf Part-EOF-Nähe und Aktualisierung der Player-Kacheln für wachsende Aufnahmen.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
import inspect
import logging
from pathlib import Path
import threading
import time
from typing import TYPE_CHECKING, Any

import flet as ft

if TYPE_CHECKING:
    from src.player.player_grid import PlayerGridFlet

logger = logging.getLogger(__name__)


class GrowingFileManager:
    """Verwaltet das Auffinden, Prefetchen und Einbinden wachsender Aufnahmedateien."""

    GROWING_REFRESH_INTERVAL_SECONDS = 30.0
    GROWING_EOF_TOLERANCE_MS = 1500

    def __init__(self, host: PlayerGridFlet | Any) -> None:
        """Initialisiert den GrowingFileManager mit einer Host-Instanz."""
        self.host = host

    def on_segment_appended(self, entry: dict[str, Any], file_path: Path, size_bytes: int) -> bool:
        """Verarbeitet ein neu angehaengtes Segment direkt fuer die betroffene Kachel."""
        if not isinstance(entry, dict) or entry.get("stream_ended"):
            return False
        entry["file_path"] = file_path
        page = getattr(self.host, "page", None)
        run_task = getattr(page, "run_task", None)
        if callable(run_task):
            try:
                run_task(
                    self.refresh_growing_file_players_async,
                    int(entry.get("id") or 0),
                    int(size_bytes),
                )
                return True
            except Exception as exc:
                logger.warning(
                    "Could not dispatch growing segment refresh: %s",
                    exc,
                )
        return False

    @staticmethod
    def part_number(path: Path) -> int | None:
        """Ermittelt die Part-Nummer einer Dateiendung im Format '.partN'."""
        from src.player.media_utils import parse_part_number
        return parse_part_number(path)

    @staticmethod
    def next_part_file(path: Path) -> Path | None:
        """Sucht die darauffolgende Part-Datei einer Aufnahme."""
        from src.player.media_utils import find_next_part_file
        return find_next_part_file(path)

    def resolve_growing_file_for_output(
        self, out_p: Path, current: Path | None = None
    ) -> Path | None:
        """Ermittelt die aktuell abzuspielende Datei einer Aufnahme über blockierende Platten-I/O.

        Input:
            out_p (Path): Ziel- oder Basis-Ausgabepfad der Aufnahme.
            current (Path | None): Optional die aktuell bereits im Player geladene Part-Datei.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob eine bereits aktive Part-Datei weiterhin existiert und Daten enthält.
            2. Kernverarbeitung / Logik: Prüft auf Hauptausgabedatei, part1- und part-Dateien oder sucht über _find_recording_files die neueste Aufnahme-Datei.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt den gefundenen Dateipfad zurück oder None bei Fehlern/Nichtexistenz.

        Output:
            Path | None: Pfad der abzuspielenden Datei oder None.
        """
        try:
            if (
                current is not None
                and self.part_number(current) is not None
                and current.stem.startswith(out_p.stem)
                and current.exists()
                and current.stat().st_size > 0
            ):
                return current
            if out_p.exists() and out_p.stat().st_size > 0:
                return out_p
            fast_part1 = out_p.with_name(f"{out_p.stem}.part1{out_p.suffix}")
            fast_part = out_p.with_suffix(out_p.suffix + ".part")
            if fast_part1.exists() and fast_part1.stat().st_size > 0:
                return fast_part1
            if fast_part.exists() and fast_part.stat().st_size > 0:
                return fast_part
            find_recs = getattr(self.host, "_find_recording_files", None)
            rec_files_raw = find_recs(out_p) if callable(find_recs) else []
            rec_files: list[Path] = (
                [p for p in rec_files_raw if isinstance(p, Path)]
                if isinstance(rec_files_raw, (list, tuple, set))
                else []
            )
            if rec_files:
                newest_file: Path = max(
                    rec_files, key=lambda f: f.stat().st_size if f.exists() else 0
                )
                if newest_file.exists() and newest_file.stat().st_size > 0:
                    return newest_file
        except OSError:
            pass
        return None

    def take_prefetched_growing_file(self, out_p: Path) -> Path | None:
        """Entnimmt einmalig ein im Hintergrundthread ermitteltes Ergebnis aus dem Prefetch-Cache."""
        cache = self.host.__dict__.get("_growing_prefetch_cache")
        if not cache:
            return None
        return cache.pop(str(out_p), None)

    def prefetch_growing_files(self) -> dict[str, Path | None]:
        """Führt vorbereitende Platten-I/O für alle aktiven Aufnahmen im Hintergrundthread aus."""
        results: dict[str, Path | None] = {}
        sizes: dict[str, int] = {}
        entries = list(getattr(self.host, "entries", []) or [])
        lock = self.host.__dict__.get("_download_state_lock")
        if lock is None:
            lock = self.host.__dict__.setdefault("_download_state_lock", threading.RLock())
        with lock:
            jobs = list(getattr(self.host, "active_downloads", []) or [])
        for entry in entries:
            active_id = entry.get("active_download_id")
            job = next((j for j in jobs if j.get("id") == active_id), None) if active_id else None
            if job is None or not job.get("output_file"):
                continue
            out_p = Path(job["output_file"])
            current = entry.get("file_path")
            picked = self.resolve_growing_file_for_output(
                out_p, current if isinstance(current, Path) else None
            )
            if picked is not None:
                results[str(out_p)] = picked
                try:
                    sizes[str(picked)] = picked.stat().st_size
                except OSError:
                    pass
        self.host._growing_prefetch_sizes = sizes
        return results

    def has_entry_near_part_eof(self) -> bool:
        """Prüft ohne Platten-I/O, ob eine Kachel kurz vor dem Ende eines .partN-Segments oder in der initialen 8-MB-Pufferphase steht (G-1)."""
        tol = getattr(self.host, "GROWING_EOF_TOLERANCE_MS", self.GROWING_EOF_TOLERANCE_MS) * 2
        for entry in getattr(self.host, "entries", []) or []:
            if entry.get("active_download_id") and not entry.get("stream_ended"):
                src_str = str(entry.get("src") or "")
                if not src_str.startswith("file://"):
                    return True
            fp = entry.get("file_path")
            if not isinstance(fp, Path) or self.part_number(fp) is None:
                continue
            ps = entry.get("player_state") or {}
            try:
                pos_ms = int(ps.get("position_ms") or 0)
                dur_ms = int(ps.get("duration_ms") or 0)
            except (TypeError, ValueError):
                continue
            if dur_ms > 0 and pos_ms >= dur_ms - tol:
                return True
        return False

    async def refresh_growing_file_players_async(
        self, entry_id: int | None = None, size_bytes: int | None = None
    ) -> None:
        """Lagert die Festplatten-I/O für wachsende Aufnahmedateien in einen Thread aus und aktualisiert die Player."""
        now = time.monotonic()
        if entry_id is None:
            last = self.host.__dict__.get("_growing_last_refresh_at", 0.0)
            interval = (
                1.0
                if self.has_entry_near_part_eof()
                else getattr(
                    self.host,
                    "GROWING_REFRESH_INTERVAL_SECONDS",
                    self.GROWING_REFRESH_INTERVAL_SECONDS,
                )
            )
            if now - last < interval:
                return
            self.host._growing_last_refresh_at = now
        try:
            self.host._growing_prefetch_cache = await asyncio.to_thread(
                self.prefetch_growing_files
            ) if entry_id is None else {}
            self.host._growing_prefetch_sizes = {}
            if entry_id is not None and size_bytes is not None:
                entry_path = self._find_entry_path(entry_id)
                if entry_path is not None:
                    self.host._growing_prefetch_sizes[str(entry_path)] = max(
                        0, int(size_bytes)
                    )
        except Exception:
            self.host._growing_prefetch_cache = {}
            self.host._growing_prefetch_sizes = {}
        try:
            self.refresh_growing_file_players(entry_id=entry_id)
        finally:
            self.host._growing_prefetch_cache = {}
            self.host._growing_prefetch_sizes = {}

    def _find_entry_path(self, entry_id: int) -> Path | None:
        """Returns the current local path for one entry without scanning files."""
        for entry in getattr(self.host, "entries", []) or []:
            if isinstance(entry, dict) and int(entry.get("id") or 0) == int(entry_id):
                path = entry.get("file_path")
                return path if isinstance(path, Path) else None
        return None

    async def _confirm_growing_playback(
        self, entry: dict[str, Any], video: Any
    ) -> None:
        """Bestätigt den Play-Erfolg nach einem Growing-Playlist-/Part-Wechsel."""
        player_state = entry.setdefault("player_state", {})
        try:
            play_fn = getattr(self.host, "_safe_video_play", None)
            if callable(play_fn):
                result = play_fn(video)
            else:
                result = video.play()
            if inspect.isawaitable(result):
                result = await result
            if result is False:
                raise RuntimeError("video.play() returned failure")
            player_state["playing"] = True
        except Exception as exc:
            player_state["playing"] = False
            log_event = getattr(self.host, "_log_player_event", None)
            if callable(log_event):
                file_path = entry.get("file_path")
                stream_status = entry.get("stream_status")
                log_event(
                    "growing_playback_start_failed",
                    entry=entry,
                    error_type=type(exc).__name__,
                    error=str(exc),
                    is_live_cache=bool(entry.get("is_live_cache")),
                    file_name=getattr(file_path, "name", None),
                    file_size_bytes=entry.get("last_playlist_refresh_size"),
                    active_download_id=entry.get("active_download_id"),
                    stream_state=(
                        stream_status.get("state")
                        if isinstance(stream_status, dict)
                        else None
                    ),
                    user_paused=bool(player_state.get("user_paused", False)),
                )
            logger.warning(
                "Growing playback could not be started after playlist switch "
                "for entry %s: %s",
                entry.get("id"),
                exc,
            )

    async def _pause_frozen_frame_once(
        self,
        entry: dict[str, Any],
        video: Any,
        reconnecting: bool,
    ) -> None:
        """Paust eine stehende Growing-Datei einmalig am echten Dateiende."""
        player_state = entry.setdefault("player_state", {})
        if player_state.get("_frozen_frame_paused"):
            return
        player_state["_frozen_frame_paused"] = True

        pause_fn = getattr(self.host, "_safe_video_pause", None)
        paused = False
        try:
            if callable(pause_fn):
                result = pause_fn(video)
                if inspect.isawaitable(result):
                    result = await result
                paused = result is not False
            else:
                result = video.pause()
                if inspect.isawaitable(result):
                    await result
                paused = True
        except (asyncio.TimeoutError, TimeoutError, RuntimeError, AttributeError):
            paused = False

        if not paused:
            player_state["_frozen_frame_paused"] = False
            return

        player_state["playing"] = False

        status_overlay = entry.get("status_overlay")
        status_overlay_text = entry.get("status_overlay_text")
        overlay_text = (
            "Verbindung unterbrochen - verbinde neu..."
            if reconnecting
            else "Stream beendet"
        )
        if status_overlay is not None:
            status_overlay.visible = True
            status_overlay.bgcolor = ft.Colors.with_opacity(0.72, ft.Colors.BLUE_GREY_900)
        if status_overlay_text is not None:
            status_overlay_text.value = overlay_text

        log_event = getattr(self.host, "_log_player_event", None)
        if callable(log_event):
            log_event(
                "frozen_frame_paused",
                entry,
                prev_pos_ms=player_state.get("previous_position_ms"),
                curr_pos_ms=player_state.get("position_ms"),
                delta_ms=player_state.get("frozen_delta_ms"),
                video_reports_playing=False,
                reconnecting=reconnecting,
                source_type=entry.get("source_type"),
                run_id=entry.get("run_id"),
            )

        page = getattr(self.host, "page", None)
        if page is not None:
            try:
                page.update()
            except Exception:
                pass

    def refresh_growing_file_players(self, entry_id: int | None = None) -> None:
        """Aktualisiert Growing-File-Player und verbindet aktive Aufnahmen mit dem Video-Player."""
        entries = getattr(self.host, "entries", []) or []
        for entry in entries:
            if entry_id is not None and int(entry.get("id") or 0) != int(entry_id):
                continue
            file_path = entry.get("file_path")
            current_src = entry.get("src")
            is_live_cache = bool(entry.get("is_live_cache"))
            stream_status = entry.get("stream_status", {})
            current_state = str(stream_status.get("state") or "").strip().lower()

            # Wenn der Stream bereits beendet ist, aber noch ein lokaler Puffer / Teildateien abgespielt werden,
            # nicht vorzeitig abbrechen, damit Part-Handoff und Pufferung bis zum EOF funktionieren.
            has_pending_local = bool(entry.get("pending_recording_job")) or (
                isinstance(file_path, Path) and file_path.exists() and not entry.get("stream_ended")
            )
            if (entry.get("stream_ended") or current_state in {"ended", "offline", "private", "password"}) and not has_pending_local:
                continue

            # Falls noch kein aktiver Job zugeordnet ist, O(1) oder URL-Match ermitteln
            active_job = None
            if active_id := entry.get("active_download_id"):
                lock = self.host.__dict__.get("_download_state_lock")
                if lock is None:
                    lock = self.host.__dict__.setdefault("_download_state_lock", threading.RLock())
                with lock:
                    active_job = next(
                        (j for j in list(getattr(self.host, "active_downloads", [])) if j.get("id") == active_id),
                        None
                    )

            if isinstance(active_job, dict) and active_job.get("run_id"):
                entry["run_id"] = active_job.get("run_id")

            if active_job is None and file_path and isinstance(file_path, Path):
                find_job_path = getattr(self.host, "_find_download_job_for_path", None)
                if callable(find_job_path):
                    active_job = find_job_path(file_path)

            if active_job is None:
                find_dl = getattr(self.host, "_find_active_download", None)
                if callable(find_dl):
                    for candidate in (entry.get("original_src"), entry.get("src")):
                        if isinstance(candidate, str) and candidate:
                            active_job = find_dl(candidate, include_live_cache=False)
                            if active_job is not None:
                                entry["active_download_id"] = active_job.get("id")
                                active_job["entry_id"] = entry.get("id")
                                break

            if active_job is not None and active_job.get("output_file"):
                out_p = Path(active_job["output_file"])
                picked = self.take_prefetched_growing_file(out_p)
                if picked is None:
                    picked = self.resolve_growing_file_for_output(
                        out_p, file_path if isinstance(file_path, Path) else None
                    )
                if picked is not None:
                    file_path = picked

            if active_job is None and not has_pending_local:
                # Direkte Netzwerk-Streams ohne aktiven Download sofort ohne Wartezeit abspielen (AP-8.3i)
                if not isinstance(file_path, Path) or not file_path.exists() or (file_path.exists() and file_path.stat().st_size <= 0):
                    current_src = entry.get("src")
                    video = entry.get("video")
                    if video is not None and current_src and current_src.startswith(("http://", "https://")):
                        if getattr(video, "playlist", None) == []:
                            try:
                                import flet_video as fv
                                video.autoplay = True
                                video.playlist = [fv.VideoMedia(current_src)]
                            except Exception:
                                pass
                continue

            if not isinstance(file_path, Path):
                continue

            prefetched_sizes = self.host.__dict__.get("_growing_prefetch_sizes") or {}
            if str(file_path) in prefetched_sizes:
                current_size = prefetched_sizes[str(file_path)]
            else:
                if not file_path.exists():
                    continue
                try:
                    current_size = file_path.stat().st_size
                except OSError:
                    continue

            # Wenn die Datei existiert, aber leer ist und noch kein aktiver Job da ist, überspringen
            if current_size <= 0 and active_job is None:
                continue

            last_size = entry.get("last_playlist_refresh_size")
            current_src = entry.get("src")
            file_uri = file_path.as_uri()

            video = entry.get("video")
            if video is None:
                continue

            if hasattr(self.host, "_ensure_entry_player_state"):
                player_state: dict[str, Any] = self.host._ensure_entry_player_state(entry)
            else:
                player_state = entry.setdefault("player_state", {})
            is_seeking = bool(player_state.get("is_seeking", False))

            bytes_grew = (
                isinstance(last_size, int)
                and current_size > last_size
            )
            if bytes_grew and player_state.get("_frozen_frame_paused"):
                player_state["_frozen_frame_paused"] = False
                status_overlay = entry.get("status_overlay")
                if status_overlay is not None:
                    status_overlay.visible = False
            try:
                position_ms = int(player_state.get("position_ms") or 0)
                duration_ms = int(player_state.get("duration_ms") or 0)
            except (TypeError, ValueError):
                position_ms = 0
                duration_ms = 0

            proc_finished = False
            proc = active_job.get("proc") if isinstance(active_job, dict) else None
            if proc is not None:
                try:
                    proc_finished = proc.poll() is not None
                except Exception:
                    proc_finished = bool(
                        isinstance(active_job, dict)
                        and active_job.get("state") in {"finished", "error", "stopped"}
                    )
            job_finished = bool(
                isinstance(active_job, dict)
                and active_job.get("state") in {"finished", "error", "stopped"}
            )
            reached_media_end = (
                duration_ms > 0
                and position_ms >= duration_ms - 500
            )
            if (
                not bool(player_state.get("_frozen_frame_paused"))
                and reached_media_end
                and (
                    proc_finished
                    or job_finished
                    or (not bytes_grew and last_size is not None)
                )
            ):
                previous_position = int(
                    player_state.get("previous_position_ms")
                    or position_ms
                )
                player_state["previous_position_ms"] = position_ms
                player_state["frozen_delta_ms"] = position_ms - previous_position
                stream_status = entry.setdefault("stream_status", {})
                stream_state = str(stream_status.get("state") or "").lower()
                reconnecting = bool(
                    stream_status.get("check_running")
                    or stream_status.get("next_reconnect_at") is not None
                    or stream_state in {"checking", "reconnecting"}
                )
                run_task = getattr(getattr(self.host, "page", None), "run_task", None)
                if callable(run_task):
                    try:
                        run_task(
                            self._pause_frozen_frame_once,
                            entry,
                            video,
                            reconnecting,
                        )
                    except (RuntimeError, AttributeError, TypeError):
                        pass

            # Part-Handoff: Hat die Wiedergabe das Ende von '.partN' erreicht und
            # existiert '.part(N+1)', nahtlos auf das naechste Segment umschalten.
            can_handoff = (active_job is not None or entry.get("pending_recording_job") is not None)
            if (
                can_handoff
                and current_src == file_uri
                and not is_seeking
                and self.part_number(file_path) is not None
            ):
                try:
                    pos_ms = int(player_state.get("position_ms") or 0)
                    dur_ms = int(player_state.get("duration_ms") or 0)
                except (TypeError, ValueError):
                    pos_ms = dur_ms = 0
                eof_tol = getattr(self.host, "GROWING_EOF_TOLERANCE_MS", self.GROWING_EOF_TOLERANCE_MS)
                if dur_ms > 0 and pos_ms >= dur_ms - eof_tol:
                    next_part = self.next_part_file(file_path)
                    if next_part is not None:
                        try:
                            next_size = next_part.stat().st_size
                        except OSError:
                            next_size = 0
                        if next_size > 0:
                            file_path = next_part
                            current_size = next_size
                            file_uri = next_part.as_uri()
                            player_state["position_ms"] = 0
                            player_state["duration_ms"] = 0

            # Wenn es sich um eine wachsende Aufnahme handelt (aktiver Job schreibt Datei),
            # warten wir auf einen Mindestpuffer (8 MB ~8-10 s Video), damit libmpv
            # beim Starten der Datei nicht sofort ins Dateiende (EOF) läuft.
            if active_job is not None and not is_live_cache:
                from src.player.player_grid import GROWING_RECORDING_READY_BYTES
                is_file_mode = current_src == file_uri
                if not is_file_mode and current_size < GROWING_RECORDING_READY_BYTES:
                    # Noch in der Pufferphase: Statusanzeige aktualisieren
                    mb_current = current_size / (1024 * 1024)
                    mb_target = GROWING_RECORDING_READY_BYTES / (1024 * 1024)
                    status_overlay = entry.get("status_overlay")
                    status_overlay_text = entry.get("status_overlay_text")
                    if status_overlay is not None and status_overlay_text is not None:
                        status_overlay_text.value = f"Puffere Aufnahme ({mb_current:.1f} / {mb_target:.0f} MB)..."
                        status_overlay.visible = True
                        status_overlay.bgcolor = ft.Colors.with_opacity(0.72, ft.Colors.BLUE_GREY_900)
                        if hasattr(self.host, "page") and self.host.page:
                            try:
                                self.host.page.update()
                            except Exception:
                                pass
                    continue

            old_file_path = entry.get("file_path")
            source_switched = current_src != file_uri or old_file_path != file_path
            needs_source_update = (
                source_switched
                or (entry.get("is_live_cache") and last_size is None)
                or (
                    entry.get("is_live_cache")
                    and last_size is not None
                    and current_size > last_size
                    and (current_size - last_size) >= 2048
                    and not is_seeking
                )
            )

            entry["file_path"] = file_path
            entry["last_playlist_refresh_size"] = current_size

            if needs_source_update:
                entry["src"] = file_uri
                entry["playback_src"] = file_uri
                if source_switched:
                    now_dt = datetime.now()
                    player_state["position_ms"] = 0
                    player_state["duration_ms"] = 0
                    player_state["_duration_probe_dispatched"] = False
                    player_state["stalled_since"] = None
                    player_state["last_progress_at"] = now_dt
                    player_state["started_at"] = now_dt
                    if not bool(player_state.get("user_paused", False)):
                        player_state["playing"] = False
                # Puffer-Overlay wieder ausblenden, sobald die Datei abgespielt wird
                status_overlay = entry.get("status_overlay")
                if status_overlay is not None and not bool(player_state.get("user_paused")):
                    status_overlay.visible = False
                try:
                    import flet_video as fv

                    video.autoplay = True
                    video.playlist = [fv.VideoMedia(file_uri)]
                    # A playlist replacement must be flushed to the native
                    # Flet video control before play is dispatched.  Without
                    # this, a terminated live source can keep rendering its
                    # final frame while the local recording clock advances.
                    update_video = getattr(video, "update", None)
                    if callable(update_video):
                        update_video()
                    if not bool(player_state.get("user_paused", False)):
                        run_task = getattr(getattr(self.host, "page", None), "run_task", None)
                        if not callable(run_task):
                            logger.warning(
                                "Growing playback switch has no async dispatcher"
                            )
                        else:
                            try:
                                run_task(self._confirm_growing_playback, entry, video)
                            except Exception as exc:
                                logger.warning(
                                    "Could not dispatch growing playback confirmation: %s",
                                    exc,
                                )
                except Exception as e:
                    logger.warning("Playlist update to local segment failed: %s", e)

            # Phase 3: Dauer nur ueber UI-Metadaten nachfuehren, nie playlist neu setzen.
            if active_job is not None:
                refresh_dur = getattr(self.host, "_refresh_growing_entry_duration", None)
                if callable(refresh_dur):
                    try:
                        refresh_dur(entry, file_path)
                    except Exception:
                        pass
