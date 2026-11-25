from __future__ import annotations

import asyncio
import inspect
import json
import subprocess
import sys
import threading
import time
from collections.abc import Mapping
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qs, urlparse

import flet as ft

from src.player.room_keys import download_job_room_key, entry_room_key
from src.runtime.sources import media_src_to_path, to_media_src
from src.runtime.media_state import MediaStateTracker
from src.runtime.core import append_runtime_log

VOLUME_FADE_DURATION_SECONDS = 0.6
VOLUME_FADE_STEPS = 8


class PlayerStateMixin:
    """Mixin-Klasse zur Verwaltung und Wiederherstellung von Player-Zuständen im Grid.

    Verantwortlichkeiten:
        - Lautstärke- und Stummschaltungssteuerung (Master- und Einzellautstärke)
        - Laufzeiterfassung (Position, Gesamtdauer, Wiedergabestatus) via Snapshots
        - Zustandswiederherstellung nach UI-Layoutänderungen oder Fenster-Resizes
        - Handhabung von Offline- und Reconnect-Zyklen
    """

    def _get_player_session(self, entry: dict[str, Any]):
        """Gibt die Session-Fassade eines Entries zurueck oder erstellt sie."""
        from src.player.player_session import PlayerSession

        session = entry.get("session")
        if not isinstance(session, PlayerSession):
            session = PlayerSession(self, entry)
            entry["session"] = session
        return session

    def _derive_player_status(self, entry: dict[str, Any]) -> dict[str, Any]:
        """Leitet den kanonischen sichtbaren Status eines Players einmalig ab."""
        state = self._ensure_entry_player_state(entry)
        stream = self._ensure_entry_stream_status(entry)
        stream_state = str(stream.get("state") or "").strip().lower()
        stalled_since = state.get("stalled_since")
        stall_seconds = 0.0
        if isinstance(stalled_since, datetime):
            stall_seconds = max(0.0, (datetime.now() - stalled_since).total_seconds())
        if entry.get("stream_ended") or stream_state == "ended":
            key, detail = "ended", "Stream beendet"
        elif state.get("playing") is False or state.get("user_paused"):
            key, detail = "paused", "Pausiert"
        elif stream_state in {"offline", "private", "away", "password"}:
            key, detail = stream_state, stream_state.capitalize()
        elif stall_seconds >= 8.0:
            key, detail = "stalled", "Signal unterbrochen"
        elif stall_seconds > 1.0:
            key, detail = "buffering", "Pufferung"
        elif state.get("playing") is True:
            key, detail = "playing", "Wiedergabe"
        else:
            key, detail = "stopped", "Angehalten"
        return {"key": key, "detail": detail, "stall_seconds": stall_seconds,
                "entry_id": entry.get("id"), "source_type": entry.get("source_type"),
                "session_id": entry.get("session_id"),
                "position_ms": self._coerce_position_ms(state.get("position_ms"))}

    def _log_player_event(
        self,
        event: str,
        entry: dict[str, Any] | None = None,
        **fields: object,
    ) -> None:
        """Schreibt ein strukturiertes Player-Ereignis ohne vollständige Stream-URL."""
        page = getattr(self, "page", None)
        fields.setdefault("grid_id", id(self))
        fields.setdefault("page_id", id(page) if page is not None else None)
        if entry is not None:
            fields.setdefault("entry_id", entry.get("id"))
            fields.setdefault("label", entry.get("label") or entry.get("room_name"))
            source_type = entry.get("source_type")
            if source_type:
                fields.setdefault("source_type", source_type)
            if entry.get("session_id"):
                fields.setdefault("session_id", entry.get("session_id"))
            if entry.get("run_id"):
                fields.setdefault("run_id", entry.get("run_id"))
        try:
            append_runtime_log("player", event, **fields)
        except Exception:
            pass

    if TYPE_CHECKING:
        # PlayerGridFlet is assembled from mixins at runtime. These declarations
        # describe the shared host contract without changing the MRO.
        page: ft.Page
        entries: list[dict[str, Any]]
        active_downloads: list[dict[str, Any]]
        completed_downloads: list[dict[str, Any]]
        download_dir: Path
        app_settings: dict[str, Any]
        status: Any
        _active_start_keys: set[str]
        _entry_download_job: Any
        _finalize_or_prompt_recording: Any
        _prompt_keep_or_delete_recording_async: Any
        _reconnect_semaphore_obj: asyncio.Semaphore | None
        _refresh_player_detail_entry: Any
        _save_app_settings: Any
        _start_key_lock: Any
        _stop_auto_record_for_entry: Any
        _update_player_card_progress_ui: Any


    def _normalize_player_volume(self, value: Any) -> float:
        """Normalisiert Lautstärkewerte in den gültigen Bereich von 0.0 bis 100.0.

        Input:
            value (Any): Rohwert der Lautstärke (Zahl oder konvertierbarer Typ).

        Was passiert:
            1. Prüfung / Validierung: Versucht den Eingabewert in eine Gleitkommazahl (float) umzuwandeln.
            2. Kernverarbeitung / Logik: Begrenzt den Wert auf das Intervall [0.0, 100.0].
            3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt bei Typ- oder Wertefehlern den Standardwert 100.0 zurück.

        Output:
            float: Normalisierter Lautstärkewert zwischen 0.0 und 100.0.
        """
        try:
            volume = float(value)
        except (TypeError, ValueError):
            return 100.0
        return max(0.0, min(100.0, volume))

    def _coerce_position_ms(self, value: Any) -> int:
        """Konvertiert vielfältige Zeit- und Positionsangaben zuverlässig in Millisekunden.

        Input:
            value (Any): Zeitangabe (int, float, str, dict, Duration, timedelta, ControlEvent oder JSON-String).

        Was passiert:
            1. Prüfung / Validierung: Prüft auf None, ControlEvent-Objekte (.data) und numerische Typen.
            2. Kernverarbeitung / Logik: Wertet spezialisierte Attribute (.in_milliseconds, .milliseconds, .total_seconds), Wörterbuch-Schlüssel oder Zeit-Strings ('HH:MM:SS') aus.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt Parsing-Fehler ab und liefert mindestens 0 ms.

        Output:
            int: Zeitdauer oder Position in ganzzahligen Millisekunden (>= 0).
        """
        if value is None:
            return 0
        if hasattr(value, "data") and not isinstance(value, type):
            try:
                data_val = getattr(value, "data")
                if data_val is not None and data_val != value:
                    return self._coerce_position_ms(data_val)
            except Exception:
                pass
        if isinstance(value, (int, float)):
            return max(0, int(value))
        if hasattr(value, "in_milliseconds"):
            try:
                val = value.in_milliseconds
                raw = val() if callable(val) else val
                if isinstance(raw, (int, float, str)):
                    return max(0, int(float(raw)))
            except Exception:
                pass
        if hasattr(value, "milliseconds") and not callable(getattr(value, "milliseconds", None)):
            try:
                raw_ms = getattr(value, "milliseconds")
                if isinstance(raw_ms, (int, float, str)):
                    return max(0, int(float(raw_ms)))
            except Exception:
                pass
        if hasattr(value, "total_seconds"):
            try:
                return max(0, int(value.total_seconds() * 1000))
            except Exception:
                pass
        if isinstance(value, dict):
            for key in (
                "in_milliseconds",
                "milliseconds",
                "position_ms",
                "duration_ms",
                "position",
                "duration",
                "pos",
                "dur",
                "ms",
                "value",
            ):
                if key in value and value[key] is not None:
                    return self._coerce_position_ms(value[key])
        if isinstance(value, str):
            clean = value.strip()
            if not clean:
                return 0
            if clean.startswith("{") and clean.endswith("}"):
                try:
                    parsed = json.loads(clean)
                    if isinstance(parsed, dict):
                        return self._coerce_position_ms(parsed)
                except Exception:
                    pass
            try:
                return max(0, int(float(clean)))
            except ValueError:
                pass
            try:
                parts = [float(p) for p in clean.split(":")]
                if len(parts) == 3:
                    return max(0, int((parts[0] * 3600 + parts[1] * 60 + parts[2]) * 1000))
                if len(parts) == 2:
                    return max(0, int((parts[0] * 60 + parts[1]) * 1000))
            except Exception:
                pass
        return 0

    def _default_player_volume(self) -> float:
        """Ermittelt die voreingestellte Standard-Lautstärke aus den Benutzereinstellungen.

        Input:
            Keine direkten Parameter (nutzt self.app_settings).

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob app_settings als Mapping vorliegt.
            2. Kernverarbeitung / Logik: Liest den Schlüssel 'default_player_volume' aus und normalisiert ihn via _normalize_player_volume.
            3. Abschluss / Rückgabe: Gibt den ermittelten Wert oder den Standardwert 100.0 zurück.

        Output:
            float: Standard-Lautstärke im Bereich 0.0 bis 100.0.
        """
        app_settings = getattr(self, "app_settings", None)
        if not isinstance(app_settings, Mapping):
            return 100.0
        return self._normalize_player_volume(
            app_settings.get("default_player_volume", 100.0)
        )

    def _default_player_muted(self) -> bool:
        """Ermittelt anhand der Benutzereinstellungen, ob neue Player stummgeschaltet starten sollen.

        Input:
            Keine direkten Parameter (nutzt self.app_settings).

        Was passiert:
            1. Prüfung / Validierung: Prüft das Vorhandensein von app_settings als Mapping.
            2. Kernverarbeitung / Logik: Liest den Bool-Wert des Schlüssels 'default_player_muted' aus.
            3. Abschluss / Rückgabe: Gibt den konfigurierten Wert zurück (Standard: True).

        Output:
            bool: True, falls neue Player standardmäßig stummgeschaltet starten, sonst False.
        """
        app_settings = getattr(self, "app_settings", None)
        if not isinstance(app_settings, Mapping):
            return True
        return bool(app_settings.get("default_player_muted", True))

    def _new_player_state(self, state: dict[str, Any] | None = None) -> dict[str, Any]:
        """Erstellt oder normalisiert das Zustandswörterbuch eines Players mit konsistenten Standardwerten.

        Input:
            state (dict[str, Any] | None): Optionales bestehendes Zustandswörterbuch zur Aktualisierung.

        Was passiert:
            1. Prüfung / Validierung: Initialisiert ein Wörterbuch mit Standardeinstellungen (Position, Lautstärke, Stummschaltung, Timestamps).
            2. Kernverarbeitung / Logik: Überträgt vorhandene Werte unter Typ- und Werte-Normalisierung (Coercion von ms, Lautstärke-Clamping).
            3. Abschluss / Rückgabe: Gibt das vollständig normalisierte player_state-Dictionary zurück.

        Output:
            dict[str, Any]: Vollständig befülltes und validiertes Player-Zustandswörterbuch.
        """
        normalized: dict[str, Any] = {
            "position_ms": 0,
            "duration_ms": 0,
            "playing": True,
            "volume": self._default_player_volume(),
            "muted": self._default_player_muted(),
            "is_seeking": False,
            "last_progress_at": None,
            "stalled_since": None,
            "started_at": datetime.now(),
        }
        if not isinstance(state, dict):
            # Neue Player folgen der gespeicherten Lautstaerkeinstellung. Ein
            # erzwungenes Mute hier liess Dateien und Livestreams trotz
            # vorhandenem Audiotrack lautlos starten.
            return normalized
        normalized["position_ms"] = self._coerce_position_ms(state.get("position_ms"))
        normalized["duration_ms"] = self._coerce_position_ms(state.get("duration_ms"))
        if "is_seeking" in state:
            normalized["is_seeking"] = bool(state.get("is_seeking"))
        playing = state.get("playing")
        if isinstance(playing, bool):
            normalized["playing"] = playing
        normalized["volume"] = self._normalize_player_volume(
            state.get("volume", normalized["volume"])
        )
        normalized["muted"] = bool(state.get("muted", normalized["muted"]))
        if "playback_rate" in state:
            try:
                normalized["playback_rate"] = float(state["playback_rate"])
            except (TypeError, ValueError):
                normalized["playback_rate"] = 1.0
        for key in ("last_progress_at", "stalled_since", "started_at"):
            value = state.get(key)
            if isinstance(value, datetime):
                normalized[key] = value
        for k, v in state.items():
            if k not in normalized:
                normalized[k] = v
        return normalized

    def _ensure_entry_player_state(self, entry: dict[str, Any]) -> dict[str, Any]:
        """Stellt sicher, dass ein Grid-Eintrag ein initialisiertes player_state-Dictionary besitzt.

        Input:
            entry (dict[str, Any]): Player-Eintrags-Dictionary.

        Was passiert:
            1. Prüfung / Validierung: Liest das vorhandene 'player_state'-Feld des Eintrags aus.
            2. Kernverarbeitung / Logik: Erstellt bzw. normalisiert den Zustand mittels _new_player_state.
            3. Abschluss / Rückgabe: Speichert den Zustand im Eintrag ab und gibt ihn zurück.

        Output:
            dict[str, Any]: Das abgesicherte und initialisierte Zustandswörterbuch.
        """
        player_state = self._new_player_state(entry.get("player_state"))
        entry["player_state"] = player_state
        return player_state

    def _find_entry(self, entry_id: int) -> dict[str, Any] | None:
        """Sucht einen Player-Eintrag in der Liste aktiver Grid-Einträge anhand seiner eindeutigen ID.

        Input:
            entry_id (int): Eindeutige Kennung des gesuchten Eintrags.

        Was passiert:
            1. Prüfung / Validierung: Durchsucht die Liste self.entries.
            2. Kernverarbeitung / Logik: Gleicht das Feld 'id' jedes Eintrags mit entry_id ab.
            3. Abschluss / Rückgabe: Gibt den passenden Eintrag zurück oder None, wenn kein Eintrag gefunden wurde.

        Output:
            dict[str, Any] | None: Gefundenes Eintrags-Dictionary oder None.
        """
        return next(
            (entry for entry in self.entries if entry.get("id") == entry_id), None
        )

    def _capture_player_control_state(self, entry: dict[str, Any]) -> dict[str, Any]:
        """Synchronisiert Lautstärke und Stummschaltung des aktiven Flet-Video-Controls in das State-Dictionary.

        Input:
            entry (dict[str, Any]): Player-Eintrag mit Flet-Video-Control.

        Was passiert:
            1. Prüfung / Validierung: Stellt den Zustand via _ensure_entry_player_state sicher und prüft die Video-Instanz.
            2. Kernverarbeitung / Logik: Überträgt 'volume' und 'muted' vom Flet-Control in das player_state-Dictionary.
            3. Abschluss / Rückgabe: Gibt das aktualisierte player_state-Dictionary zurück.

        Output:
            dict[str, Any]: Aktualisiertes Player-Zustandswörterbuch.
        """
        player_state = self._ensure_entry_player_state(entry)
        video = entry.get("video")
        if video is None:
            return player_state
        player_state["volume"] = self._normalize_player_volume(
            getattr(video, "volume", player_state["volume"])
        )
        player_state["muted"] = bool(getattr(video, "muted", player_state["muted"]))
        return player_state

    def _on_volume_slider_change(self, entry_id: int, value: float) -> None:
        """Behandelt Änderungen am Lautstärkeregler einer einzelnen Player-Karte.

        Input:
            entry_id (int): Eindeutige Kennung des Player-Eintrags.
            value (float): Neuer Lautstärkewert vom Schieberegler (0 bis 100).

        Was passiert:
            1. Prüfung / Validierung: Ermittelt den Eintrag und prüft das Vorhandensein des Video-Controls.
            2. Kernverarbeitung / Logik: Berechnet unter Berücksichtigung des Master-Volumes die effektive Lautstärke und aktualisiert Video-Control und player_state.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Speichert neue Standardeinstellungen, synchronisiert Mute-Icons, aktualisiert Details und triggert page.update().

        Output:
            None: Keine Rückgabe.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        video = entry.get("video")
        if video is None:
            return
        session = self._get_player_session(entry)
        volume = self._normalize_player_volume(value)
        session.set_volume(volume)
        player_state = session.state()
        muted = bool(player_state.get("muted", volume == 0))
        self._save_app_settings(
            default_player_volume=volume,
            default_player_muted=muted,
        )
        sync_mute = getattr(self, "_sync_player_mute_icon", None)
        if callable(sync_mute):
            sync_mute(entry)
        self._refresh_player_detail_entry(entry)
        self.page.update()

    def _adjust_player_volume(self, entry_id: int, delta: float) -> None:
        """Ändert die Lautstärke eines Players um einen relativen Betrag (z.B. +5% oder -5%).

        Input:
            entry_id (int): Eindeutige Kennung des Player-Eintrags.
            delta (float): Prozentuale Änderung der Lautstärke.

        Was passiert:
            1. Prüfung / Validierung: Ermittelt den Eintrag und initialisiert ggf. den Zustand via _ensure_entry_player_state.
            2. Kernverarbeitung / Logik: Addiert delta zur aktuellen Lautstärke und begrenzt das Ergebnis auf den Bereich [0.0, 100.0].
            3. Abschluss / Rückgabe / Fehlerbehandlung: Ruft _on_volume_slider_change auf und aktualisiert den Schieberegler auf der Karte.

        Output:
            None: Keine Rückgabe.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        player_state = self._ensure_entry_player_state(entry)
        current_vol = float(player_state.get("volume", 100.0) or 0.0)
        new_vol = max(0.0, min(100.0, current_vol + delta))
        self._on_volume_slider_change(entry_id, new_vol)
        card = entry.get("card")
        if card:
            slider = getattr(card, "player_volume_slider", None)
            if slider is not None:
                slider.value = new_vol
                ctrl = getattr(slider, "content", None)
                if ctrl is not None:
                    ctrl.value = new_vol
                try:
                    slider.update()
                except Exception:
                    pass

    def _set_master_volume(self, value: float) -> None:
        """Setzt die Master-Lautstärke global und wendet sie proportional auf alle Player an.

        Input:
            value (float): Neuer Master-Lautstärkewert (0 bis 100).

        Was passiert:
            1. Prüfung / Validierung: Normalisiert die Lautstärke und aktualisiert den Master-Schieberegler und den Stummschaltungs-Button.
            2. Kernverarbeitung / Logik: Berechnet für jeden Player die effektive Lautstärke (Player-Volume * Master / 100) und passt Flet-Video-Attribute an.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Persistiert die Einstellung in app_settings und triggert page.update().

        Output:
            None: Keine Rückgabe.
        """
        master_volume = self._normalize_player_volume(value)
        slider = getattr(self, "master_volume_slider", None)
        if slider is not None:
            slider.value = master_volume
        master_muted = master_volume == 0
        btn = getattr(self, "master_volume_button", None)
        if btn is not None:
            btn.icon = ft.Icons.VOLUME_OFF if master_muted else ft.Icons.VOLUME_UP
            btn.icon_color = "#EF4444" if master_muted else "#94A3B8"
        for entry in self.entries:
            video = entry.get("video")
            if video is None:
                continue
            player_state = self._ensure_entry_player_state(entry)
            player_volume = float(player_state.get("volume", 100.0) or 0.0)
            effective_vol = self._normalize_player_volume((player_volume * master_volume) / 100.0)
            video.volume = effective_vol
            video.muted = master_muted or bool(player_state.get("muted", False))
            sync_mute = getattr(self, "_sync_player_mute_icon", None)
            if callable(sync_mute):
                sync_mute(entry)
            self._refresh_player_detail_entry(entry)
        if hasattr(self, "app_settings") and isinstance(self.app_settings, dict):
            self.app_settings["master_volume"] = master_volume
        self._save_app_settings(master_volume=master_volume)
        self.page.update()

    def _capture_player_control_states(self):
        """Aktualisiert die Zustandsdaten (Lautstärke, Stummschaltung) für alle aktiven Player-Einträge.

        Input:
            Keine direkten Parameter (nutzt self.entries).

        Was passiert:
            1. Prüfung / Validierung: Durchläuft alle Einträge in self.entries.
            2. Kernverarbeitung / Logik: Synchronisiert für jeden Eintrag via _capture_player_control_state die Control-Zustände.
            3. Abschluss / Rückgabe: Keine Rückgabe.

        Output:
            None: Keine Rückgabe.
        """
        for entry in self.entries:
            self._capture_player_control_state(entry)

    async def _snapshot_single_entry_state(self, entry: dict[str, Any]):
        """Erfasst den Laufzeitzustand eines einzelnen Players asynchron und parallel.

        Input:
            entry (dict[str, Any]): Zu analysierender Player-Eintrag.

        Was passiert:
            1. Prüfung / Validierung: Prüft Video-Existenz und filtert beendete/offline Streams heraus.
            2. Kernverarbeitung / Logik: Fragt parallel Position, Gesamtdauer und Wiedergabestatus über innere Hilfsfunktionen ab.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Aktualisiert Fortschrittsanzeige, Live-Playback-Grace-Status und Stalling-Erkennung.

        Output:
            None: Keine Rückgabe.
        """
        player_state = self._capture_player_control_state(entry)
        video = entry.get("video")
        if video is None:
            return
        snapshot_blocked_until = float(entry.get("_snapshot_blocked_until", 0.0) or 0.0)
        if time.monotonic() < snapshot_blocked_until:
            return
        stream_status = self._ensure_entry_stream_status(entry)
        current_state = str(stream_status.get("state") or "").strip().lower()
        if entry.get("stream_ended") or current_state in {"ended", "offline", "private", "password"}:
            player_state["playing"] = False
            return
        detected_media_type = self._detect_player_media_type(video)
        if detected_media_type is not None:
            self._set_entry_media_type(
                entry,
                detected_media_type,
                "player_media_type_changed",
            )
        uses_live_playback_grace = self._entry_uses_live_playback_grace(entry)
        snapshot_started_at = datetime.now()
        previous_position = self._coerce_position_ms(
            player_state.get("position_ms")
        )
        was_playing = player_state.get("playing") is True
        was_stalled = isinstance(player_state.get("stalled_since"), datetime)
        position_advanced = False

        if player_state.get("is_seeking"):
            self._log_player_event(
                "snapshot_skipped_during_seek",
                entry,
                position_ms=previous_position,
                measured_position_ms=previous_position,
            )
            return

        async def _query_pos():
            """Fragt die aktuelle Wiedergabeposition des Videos mit Timeout ab.

            Input:
                Keine (nutzt umschließende Variable video).

            Was passiert:
                1. Prüfung / Validierung: Prüft die Methoden get_current_position bzw. get_position am Video-Control.
                2. Kernverarbeitung / Logik: Führt den Aufruf ggf. asynchron mit einem Timeout von 0.2 s aus.
                3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert eine gemessene Position oder None, wenn keine valide Messung vorliegt.

            Output:
                Any | None: Gemessene Wiedergabeposition oder None bei nicht verfügbarer Messung.
            """
            try:
                get_pos = getattr(video, "get_current_position", None) or getattr(video, "get_position", None)
                if callable(get_pos):
                    if inspect.iscoroutinefunction(get_pos):
                        res = await asyncio.wait_for(get_pos(), timeout=0.18)
                    else:
                        res = await asyncio.wait_for(asyncio.to_thread(get_pos), timeout=0.18)
                        if inspect.isawaitable(res):
                            res = await asyncio.wait_for(res, timeout=0.18)
                    return res
            except (asyncio.TimeoutError, TimeoutError):
                entry["_snapshot_blocked_until"] = time.monotonic() + 5.0
                self._log_player_event(
                    "snapshot_position_timeout",
                    entry,
                    timeout_seconds=0.18,
                )
                return None
            except Exception as exc:
                entry["_snapshot_blocked_until"] = time.monotonic() + 5.0
                self._log_player_event(
                    "snapshot_position_query_failed",
                    entry,
                    error_type=type(exc).__name__,
                    error=str(exc),
                )
                return None
            return None

        async def _query_dur():
            """Fragt die Gesamtlaufzeit des Mediums mit Timeout und Dateisystem-Fallback ab.

            Input:
                Keine (nutzt umschließende Variablen video und entry).

            Was passiert:
                1. Prüfung / Validierung: Prüft, ob es sich um eine wachsende Aufnahme handelt und ob bereits eine Dauer vorliegt.
                2. Kernverarbeitung / Logik: Fragt video.get_duration ab, nutzt bei Mediendateien probe_duration im Worker-Thread oder liest video.duration.
                3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert die gefundene Dauer in ms oder None bei Fehlern.

            Output:
                int | None: Dauer in Millisekunden oder None.
            """
            file_path = entry.get("file_path")
            if not file_path:
                src_val = entry.get("src") or entry.get("original_src") or ""
                if str(src_val).startswith("file://"):
                    file_path = media_src_to_path(str(src_val))

            is_growing = self._entry_is_growing_playback(entry)

            existing_dur = player_state.get("duration_ms") or 0

            # Wenn keine wachsende Aufnahme und bereits eine gültige Dauer bekannt ist, beibehalten
            if not is_growing and existing_dur > 0:
                return existing_dur

            probed_dur = 0
            try:
                get_dur = getattr(video, "get_duration", None)
                if callable(get_dur):
                    if inspect.iscoroutinefunction(get_dur):
                        res = await asyncio.wait_for(get_dur(), timeout=0.18)
                    else:
                        res = await asyncio.wait_for(asyncio.to_thread(get_dur), timeout=0.18)
                        if inspect.isawaitable(res):
                            res = await asyncio.wait_for(res, timeout=0.18)
                    if res:
                        dur_ms = self._coerce_position_ms(res)
                        if dur_ms > 0:
                            probed_dur = dur_ms
            except (asyncio.TimeoutError, TimeoutError):
                entry["_snapshot_blocked_until"] = time.monotonic() + 5.0
            except Exception:
                pass

            if not is_growing and probed_dur <= 0 and isinstance(file_path, Path) and file_path.is_file():
                try:
                    from src.runtime.video_trim import probe_duration
                    sec = await asyncio.wait_for(
                        asyncio.to_thread(probe_duration, file_path),
                        timeout=0.5,
                    )
                    if sec > 0:
                        probed_dur = int(sec * 1000)
                except Exception:
                    pass

            if probed_dur <= 0:
                dur_attr = getattr(video, "duration", None)
                if dur_attr:
                    dur_ms = self._coerce_position_ms(dur_attr)
                    if dur_ms > 0:
                        probed_dur = dur_ms

            if probed_dur > 0:
                return max(existing_dur, probed_dur)
            return existing_dur if existing_dur > 0 else None

        async def _query_is_playing():
            """Prüft den aktiven Wiedergabestatus des Videos mit kurzem Timeout.

            Input:
                Keine (nutzt umschließende Variablen video und player_state).

            Was passiert:
                1. Prüfung / Validierung: Prüft das Attribut bzw. die Methode is_playing am Video-Control.
                2. Kernverarbeitung / Logik: Ruft is_playing mit 0.15 s Timeout ab.
                3. Abschluss / Rückgabe / Fehlerbehandlung: Prüft bei Nichtverfügbarkeit alternativ das Fortschrittsintervall (< 2.0 s) oder gibt None zurück.

            Output:
                bool | None: True wenn Wiedergabe aktiv ist, False wenn pausiert, None bei unklarem Status.
            """
            try:
                is_playing_attr = getattr(video, "is_playing", None)
                if callable(is_playing_attr):
                    if inspect.iscoroutinefunction(is_playing_attr):
                        res = await asyncio.wait_for(is_playing_attr(), timeout=0.18)
                    else:
                        res = await asyncio.wait_for(
                            asyncio.to_thread(is_playing_attr), timeout=0.18
                        )
                        if inspect.isawaitable(res):
                            res = await asyncio.wait_for(res, timeout=0.15)
                    return bool(res)
            except (asyncio.TimeoutError, TimeoutError):
                entry["_snapshot_blocked_until"] = time.monotonic() + 5.0
            except Exception:
                pass
            last_progress = player_state.get("last_progress_at")
            if last_progress and (datetime.now() - last_progress).total_seconds() < 2.0:
                return True
            return None

        try:
            pos_res, dur_val, is_playing_res = await asyncio.wait_for(
                asyncio.gather(
                    _query_pos(), _query_dur(), _query_is_playing()
                ),
                timeout=0.2,
            )
        except (asyncio.TimeoutError, TimeoutError):
            entry["_snapshot_blocked_until"] = time.monotonic() + 5.0
            self._log_player_event(
                "snapshot_player_timeout",
                entry,
                position_ms=previous_position,
                timeout_seconds=0.2,
            )
            return

        current_position_ms = previous_position
        # The queries above are awaited concurrently.  A seek can therefore
        # have started while they were in flight; re-read the flag before
        # committing any value from that stale snapshot.
        is_seeking = bool(player_state.get("is_seeking", False))
        if is_seeking:
            self._log_player_event(
                "snapshot_skipped_during_seek",
                entry,
                position_ms=previous_position,
                measured_position_ms=self._coerce_position_ms(pos_res),
            )
            return

        if pos_res is not None:
            current_position_ms = self._coerce_position_ms(pos_res)
            if current_position_ms > previous_position:
                position_advanced = True
                player_state["last_progress_at"] = snapshot_started_at
                player_state["stalled_since"] = None
                if was_stalled:
                    self._log_player_event(
                        "stall_recovered",
                        entry,
                        position_ms=current_position_ms,
                        previous_position_ms=previous_position,
                    )
            if current_position_ms > 0 or previous_position == 0:
                player_state["position_ms"] = current_position_ms

        if dur_val is not None:
            coerced_dur = self._coerce_position_ms(dur_val)
            if coerced_dur > 0:
                player_state["duration_ms"] = coerced_dur

        if hasattr(self, "_update_player_card_progress_ui"):
            try:
                self._update_player_card_progress_ui(entry)
            except (asyncio.TimeoutError, TimeoutError):
                entry["_snapshot_blocked_until"] = time.monotonic() + 5.0
            except Exception:
                pass

        if player_state.get("user_paused") is True:
            player_state["playing"] = False
            return

        if pos_res is None:
            if is_playing_res is not None:
                player_state["playing"] = bool(is_playing_res)
            return

        is_playing = bool(is_playing_res) if is_playing_res is not None else False
        started_at = player_state.get("started_at")
        if (
            (is_playing and not uses_live_playback_grace)
            or (uses_live_playback_grace and position_advanced)
            # A missing adapter status is common during startup, but an
            # adapter explicitly reporting "playing" must not mask a frozen
            # live/growing source whose position never advances.
            or (
                is_playing_res is None
                and previous_position == 0
                and current_position_ms == 0
                and isinstance(started_at, datetime)
                and (snapshot_started_at - started_at) < timedelta(seconds=2)
            )
        ):
            player_state["playing"] = True
            player_state["last_progress_at"] = snapshot_started_at
            player_state["stalled_since"] = None
            return

        if uses_live_playback_grace and player_state.get("playing") is True:
            delta_ms = current_position_ms - previous_position
            if delta_ms > 0 or (
                current_position_ms == 0
                and is_playing
                and not bool(player_state.get("buffer_underflow"))
            ):
                player_state["last_progress_at"] = snapshot_started_at
                player_state["stalled_since"] = None
                player_state["playing"] = True
                return
            stalled_since = player_state.get("stalled_since")
            if not isinstance(stalled_since, datetime):
                stalled_since = snapshot_started_at
                player_state["stalled_since"] = stalled_since
                self._log_player_event(
                    "stall_started",
                    entry,
                    entry_id=entry.get("id"),
                    source_type=entry.get("source_type"),
                    session_id=entry.get("session_id"),
                    prev_pos_ms=previous_position,
                    curr_pos_ms=current_position_ms,
                    delta_ms=delta_ms,
                    position_ms=current_position_ms,
                    video_reports_playing=is_playing,
                    was_playing=was_playing,
                )
            from src.player.player_grid import (
                PLAYER_LIVE_STALL_GRACE_SECONDS,
            )

            if (snapshot_started_at - stalled_since) < timedelta(
                seconds=PLAYER_LIVE_STALL_GRACE_SECONDS
            ):
                return

        if is_playing_res is None and not uses_live_playback_grace:
            return

        player_state["playing"] = False
        if was_playing:
            stall_seconds = None
            stalled_since = player_state.get("stalled_since")
            if isinstance(stalled_since, datetime):
                stall_seconds = round(
                    (snapshot_started_at - stalled_since).total_seconds(), 2
                )
            self._log_player_event(
                "stall_detected",
                entry,
                position_ms=current_position_ms,
                measured_position_ms=self._coerce_position_ms(pos_res),
                video_reports_playing=is_playing,
                stall_seconds=stall_seconds,
            )

    async def _snapshot_player_runtime_states(self):
        """Erfasst asynchron den aktuellen Laufzeitzustand aller Player-Einträge parallel.

        Input:
            Keine direkten Parameter (nutzt self.entries).

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob geladene Einträge in self.entries vorliegen.
            2. Kernverarbeitung / Logik: Führt _snapshot_single_entry_state für alle Einträge parallel via asyncio.gather aus.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt Einzelfehler durch return_exceptions=True ab.

        Output:
            None: Keine Rückgabe.
        """
        entries = list(self.entries)
        if not entries:
            return
        await asyncio.gather(
            *(self._snapshot_single_entry_state(entry) for entry in entries),
            return_exceptions=True,
        )

    def _detect_player_media_type(self, video: Any) -> str | None:
        """Ermittelt den Medientyp (video, image, none) anhand expliziter Signale des Playback-Adapters.

        Input:
            video (Any): Flet-Video- oder Medienadapter-Instanz.

        Was passiert:
            1. Prüfung / Validierung: Liest media_type aus und validiert auf 'video', 'image' oder 'none'.
            2. Kernverarbeitung / Logik: Prüft Adapter-Flags wie is_jpeg (liefert 'image') oder is_offline (liefert 'none').
            3. Abschluss / Rückgabe: Gibt den erkannten Typ-String oder None zurück.

        Output:
            str | None: Normalisierter Medientyp ('video', 'image', 'none') oder None.
        """
        raw_media_type = getattr(video, "media_type", None)
        if raw_media_type is not None:
            normalized = str(raw_media_type).strip().lower()
            if normalized in {"video", "image", "none"}:
                return normalized
        if bool(getattr(video, "is_jpeg", False)):
            return "image"
        if bool(getattr(video, "is_offline", False)):
            return "none"
        return None

    def _entry_needs_runtime_restore(self, entry: dict[str, Any]) -> bool:
        """Prüft, ob für einen Eintrag nach dem Neuaufbau ein Wiederherstellen von Position oder Pausierung nötig ist.

        Input:
            entry (dict[str, Any]): Zu prüfender Player-Eintrag.

        Was passiert:
            1. Prüfung / Validierung: Stellt den Zustand via _ensure_entry_player_state sicher.
            2. Kernverarbeitung / Logik: Prüft, ob position_ms > 0 ist oder playing explizit False ist.
            3. Abschluss / Rückgabe: Gibt True zurück, falls ein Restore erforderlich ist, sonst False.

        Output:
            bool: True bei Wiederherstellungsbedarf, sonst False.
        """
        player_state = self._ensure_entry_player_state(entry)
        return player_state["position_ms"] > 0 or player_state["playing"] is False

    async def _restore_player_runtime_state(self, entry_id: int):
        """Stellt Lautstärke, Stummschaltung, Abspielposition und Pausestatus eines Players asynchron wieder her.

        Input:
            entry_id (int): Eindeutige Kennung des wiederherzustellenden Eintrags.

        Was passiert:
            1. Prüfung / Validierung: Sucht den Eintrag und prüft das Vorhandensein des Video-Controls.
            2. Kernverarbeitung / Logik: Setzt Lautstärke und Stummschaltung, springt via video.seek zur gesicherten Position und steuert Play/Pause.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt Seek- und Steuerungsfehler sowie Timeouts ab.

        Output:
            None: Keine Rückgabe.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        player_state = self._ensure_entry_player_state(entry)
        video = entry.get("video")
        if video is None:
            return
        video.volume = self._normalize_player_volume(player_state.get("volume"))
        video.muted = bool(player_state.get("muted"))
        try:
            self.page.update()
        except Exception:
            pass
        position_ms = self._coerce_position_ms(player_state.get("position_ms"))
        if position_ms > 0:
            try:
                res = video.seek(position_ms)
                if inspect.isawaitable(res):
                    await asyncio.wait_for(res, timeout=2.0)
            except (AttributeError, RuntimeError, TypeError, ValueError, asyncio.TimeoutError):
                pass
        if player_state.get("playing") is False:
            await self._safe_video_pause(video)
        elif player_state.get("playing") is True and position_ms > 0:
            await self._safe_video_play(video)

    async def _safe_video_play(self, video: Any) -> bool:
        """Führt video.play() sicher aus und fängt Timeouts sowie Bridge-Fehler ab.

        Input:
            video (Any): Video-Control-Instanz.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob video definiert ist und eine 'play'-Methode besitzt.
            2. Kernverarbeitung / Logik: Ruft play() auf und wartet bei Coroutinen mit einem Timeout von 3.0 s.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt Timeouts und Bridge-Exceptions geräuschlos ab.

        Output:
            None: Keine Rückgabe.
        """
        if video is None or not hasattr(video, "play"):
            return False
        try:
            res = video.play()
            if asyncio.iscoroutine(res):
                await asyncio.wait_for(res, timeout=3.0)
            return True
        except Exception as exc:
            entry = next(
                (
                    candidate
                    for candidate in (getattr(self, "entries", None) or [])
                    if isinstance(candidate, dict)
                    and candidate.get("video") is video
                ),
                None,
            )
            self._log_player_event(
                "video_play_failed",
                entry=entry,
                error_type=type(exc).__name__,
                error=str(exc),
            )
            return False

    async def _safe_video_pause(self, video: Any, timeout: float = 3.0) -> bool:
        """Führt video.pause() sicher aus und fängt Timeouts sowie Bridge-Fehler ab.

        Input:
            video (Any): Video-Control-Instanz.
            timeout (float): Maximales Zeitfenster in Sekunden (Standard: 3.0).

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob video definiert ist und eine 'pause'-Methode besitzt.
            2. Kernverarbeitung / Logik: Ruft pause() auf und wartet bei Coroutinen mit dem definierten Timeout.
            3. Abschluss / Fehlerbehandlung: Protokolliert Timeouts und Bridge-Fehler mit Player-Zuordnung und meldet den Erfolg.

        Output:
            bool: True bei erfolgreichem Pause-Aufruf, sonst False.
        """
        if video is None or not hasattr(video, "pause"):
            return False
        try:
            res = video.pause()
            if asyncio.iscoroutine(res) or inspect.isawaitable(res):
                res = await asyncio.wait_for(res, timeout=timeout)
            return res is not False
        except Exception as exc:
            entry = next(
                (
                    candidate
                    for candidate in (getattr(self, "entries", None) or [])
                    if isinstance(candidate, dict)
                    and candidate.get("video") is video
                ),
                None,
            )
            self._log_player_event(
                "video_pause_failed",
                entry=entry,
                error_type=type(exc).__name__,
                error=str(exc),
            )
            return False

    async def _safe_video_stop(self, video: Any) -> None:
        """Stoppt ein Video sicher ohne Null-Check-Absturz in der Flutter-Bridge und gibt Dateihandles frei.

        Input:
            video (Any): Flet-Video-Control-Instanz.

        Was passiert:
            1. Prüfung / Validierung: Prüft das Video-Objekt und setzt autoplay auf False.
            2. Kernverarbeitung / Logik: Leert die Playlist sofort (gibt Dateisperren unter Windows frei) und ruft _safe_video_pause auf.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt Ausnahmen bei der Playlist-Bereinigung ab.

        Output:
            None: Keine Rückgabe.
        """
        if video is None:
            return
        try:
            video.autoplay = False
        except Exception:
            pass
        # Playlist zuerst leeren: gibt den Dateihandle der (wachsenden) Aufnahme
        # unter Windows sofort frei, auch wenn pause() anschliessend haengt.
        try:
            video.playlist = []
        except Exception as exc:
            append_runtime_log(
                "system_resilience", "safe_video_stop_playlist_clear_failed", error=str(exc)
            )
        # K-1: Property-Änderung explizit an den Flutter-Client senden,
        # sonst bleibt der mpv-Dateihandle offen.
        try:
            video.update()
        except Exception:
            pass
        await self._safe_video_pause(video, timeout=1.5)
        stop_fn = getattr(video, "stop", None)
        if callable(stop_fn):
            try:
                res = stop_fn()
                if inspect.isawaitable(res):
                    await asyncio.wait_for(res, timeout=1.5)
            except Exception:
                pass
        # Dem Client einen kurzen Tick geben, den Handle freizugeben.
        await asyncio.sleep(0.05)

    def _entry_matches_file(self, entry: dict[str, Any], file_path: Path) -> bool:
        """Prüft, ob ein Player-Eintrag eine bestimmte Mediendatei oder Datei-URI abspielt.

        Input:
            entry (dict[str, Any]): Zu vergleichender Player-Eintrag.
            file_path (Path): Zieldateipfad für den Abgleich.

        Was passiert:
            1. Prüfung / Validierung: Löst den Zieldateipfad auf und definiert den inneren Pfadnormalisierer _to_path.
            2. Kernverarbeitung / Logik: Vergleicht file_path, Quellfelder (src, playback_src, original_src) und Playlist-Ressourcen des Video-Controls mit dem Pfad.
            3. Abschluss / Rückgabe: Gibt True bei Übereinstimmung zurück, sonst False.

        Output:
            bool: True, falls der Player die Datei abspielt, sonst False.
        """
        if not file_path:
            return False
        try:
            target_resolved = Path(file_path).resolve()
        except Exception:
            target_resolved = Path(file_path)

        def _to_path(val: Any) -> Path | None:
            """Konvertiert Pfade, URIs oder Datei-Strings in ein normalisiertes Path-Objekt.

            Input:
                val (Any): Pfad-Objekt, Datei-URI (file://) oder Pfadstring.

            Was passiert:
                1. Prüfung / Validierung: Prüft auf leere Eingaben und schließt Web-Stream-Protokolle (http, rtmp, etc.) aus.
                2. Kernverarbeitung / Logik: Parst 'file:'-URIs unter Windows-Netzwerk- und Laufwerksregeln und löst absolute Pfade auf.
                3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das aufgelöste Path-Objekt oder None bei Parsingfehlern zurück.

            Output:
                Path | None: Normalisiertes Path-Objekt oder None.
            """
            if not val:
                return None
            if isinstance(val, Path):
                try:
                    return val.resolve()
                except Exception:
                    return val
            s = str(val).strip()
            if not s:
                return None
            s_lower = s.lower()
            if s_lower.startswith(("http://", "https://", "rtmp://", "rtmps://", "mms://")):
                return None
            from urllib.parse import urlparse
            from urllib.request import url2pathname
            if s_lower.startswith("file:"):
                try:
                    parsed = urlparse(s)
                    path_part = parsed.path
                    if parsed.netloc and (len(parsed.netloc) == 2 and parsed.netloc[1] == ":"):
                        path_part = f"{parsed.netloc}{path_part}"
                    elif parsed.netloc:
                        path_part = f"//{parsed.netloc}{path_part}"
                    clean = url2pathname(path_part)
                    return Path(clean).resolve()
                except Exception:
                    pass
            try:
                return Path(s).resolve()
            except Exception:
                return None

        # 1. file_path direkt prüfen
        entry_fp = entry.get("file_path")
        if entry_fp and _to_path(entry_fp) == target_resolved:
            return True

        # 2. Quell-Felder (src, playback_src, original_src) prüfen
        for field in ("src", "playback_src", "original_src"):
            val = entry.get(field)
            if val and _to_path(val) == target_resolved:
                return True

        # 3. flet_video Playlist-Ressourcen prüfen
        video = entry.get("video")
        if video is not None:
            playlist = getattr(video, "playlist", None)
            if isinstance(playlist, (list, tuple)):
                for item in playlist:
                    res = getattr(item, "resource", item)
                    if res and _to_path(res) == target_resolved:
                        return True

        return False

    def _cancel_growing_monitor(self, entry: dict[str, Any]) -> None:
        """Bricht einen laufenden Duration-Monitor-Task einer Kachel zur Vermeidung von Zombie-Tasks ab.

        Input:
            entry (dict[str, Any]): Player-Eintrag mit möglichem Hintergrund-Monitor-Task.

        Was passiert:
            1. Prüfung / Validierung: Liest _growing_monitor_task aus dem Eintrag aus und setzt den Eintrag auf None zurück.
            2. Kernverarbeitung / Logik: Prüft, ob der Task noch aktiv (not done) ist, und ruft task.cancel() auf.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt Ausnahmen bei der Task-Stornierung ab.

        Output:
            None: Keine Rückgabe.
        """
        task = entry.get("_growing_monitor_task")
        entry["_growing_monitor_task"] = None
        if task is None:
            return
        try:
            if not task.done():
                task.cancel()
        except Exception:
            pass

    async def _stop_players_for_file_async(self, file_path: Path) -> list[dict[str, Any]]:
        """Stoppt asynchron alle Player-Kacheln, die eine bestimmte Datei nutzen, um OS-Dateisperren freizugeben.

        Input:
            file_path (Path): Pfad der Datei, deren Player angehalten werden sollen.

        Was passiert:
            1. Prüfung / Validierung: Sucht in self.entries nach Übereinstimmungen via _entry_matches_file.
            2. Kernverarbeitung / Logik: Bricht Duration-Monitore ab, leert die Playlist, setzt autoplay=False und stoppt die Wiedergabe sicher via _safe_video_stop.
            3. Abschluss / Rückgabe: Markiert player_state als pausiert und gibt die Liste aller gestoppten Einträge zurück.

        Output:
            list[dict[str, Any]]: Liste der betroffenen und gestoppten Player-Einträge.
        """
        stopped_entries: list[dict[str, Any]] = []
        for entry in list(getattr(self, "entries", [])):
            if self._entry_matches_file(entry, file_path):
                cancel_mon = getattr(self, "_cancel_growing_monitor", None)
                if callable(cancel_mon):
                    try:
                        cancel_mon(entry)
                    except Exception:
                        pass
                video = entry.get("video")
                if video is not None:
                    try:
                        video.playlist = []
                    except Exception:
                        pass
                    try:
                        video.autoplay = False
                    except Exception:
                        pass
                    await self._safe_video_stop(video)
                player_state = self._ensure_entry_player_state(entry)
                player_state["playing"] = False
                player_state["user_paused"] = True
                stopped_entries.append(entry)
        return stopped_entries

    def _stop_players_for_file_sync(self, file_path: Path) -> list[dict[str, Any]]:
        """Gibt Dateihandles synchron für alle Player frei, die die angegebene Datei nutzen.

        Input:
            file_path (Path): Pfad der Datei, deren Player gestoppt werden sollen.

        Was passiert:
            1. Prüfung / Validierung: Ermittelt betroffene Einträge mittels _entry_matches_file.
            2. Kernverarbeitung / Logik: Bricht Duration-Monitore ab, leert Playlists und ruft die synchrone Pause-Methode auf.
            3. Abschluss / Rückgabe: Setzt den Wiedergabestatus auf pausiert und gibt die gestoppten Einträge zurück.

        Output:
            list[dict[str, Any]]: Liste der synchron gestoppten Player-Einträge.
        """
        stopped_entries: list[dict[str, Any]] = []
        for entry in list(getattr(self, "entries", [])):
            if self._entry_matches_file(entry, file_path):
                cancel_mon = getattr(self, "_cancel_growing_monitor", None)
                if callable(cancel_mon):
                    try:
                        cancel_mon(entry)
                    except Exception:
                        pass
                video = entry.get("video")
                if video is not None:
                    try:
                        video.playlist = []
                    except Exception:
                        pass
                    try:
                        video.autoplay = False
                    except Exception:
                        pass
                    try:
                        video.update()
                    except Exception:
                        pass
                    pause_method = getattr(video, "pause", None)
                    if callable(pause_method) and not inspect.iscoroutinefunction(pause_method):
                        try:
                            pause_method()
                        except Exception:
                            pass
                player_state = self._ensure_entry_player_state(entry)
                player_state["playing"] = False
                player_state["user_paused"] = True
                stopped_entries.append(entry)
        return stopped_entries

    async def _stop_players_for_files_async(self, file_paths: list[Path]) -> list[dict[str, Any]]:
        """Stoppt asynchron alle Player-Kacheln, die eine der angegebenen Dateien abspielen.

        Input:
            file_paths (list[Path]): Liste von Dateipfaden zur Freigabe.

        Was passiert:
            1. Prüfung / Validierung: Durchläuft alle übergebenen Dateipfade.
            2. Kernverarbeitung / Logik: Ruft für jeden Pfad _stop_players_for_file_async auf und sammelt gestoppte Einträge.
            3. Abschluss / Rückgabe: Gibt die Gesamtliste aller gestoppten Player-Einträge zurück.

        Output:
            list[dict[str, Any]]: Liste aller gestoppten Einträge über alle Pfade hinweg.
        """
        stopped: list[dict[str, Any]] = []
        for fp in file_paths:
            res = await self._stop_players_for_file_async(fp)
            stopped.extend(res)
        return stopped

    def _stop_players_for_files_sync(self, file_paths: list[Path]) -> list[dict[str, Any]]:
        """Gibt Dateihandles synchron für alle Player frei, die eine der angegebenen Dateien nutzen.

        Input:
            file_paths (list[Path]): Liste von Dateipfaden.

        Was passiert:
            1. Prüfung / Validierung: Durchläuft die Pfadliste file_paths.
            2. Kernverarbeitung / Logik: Ruft für jeden Pfad _stop_players_for_file_sync auf.
            3. Abschluss / Rückgabe: Sammelt und liefert alle gestoppten Player-Einträge zurück.

        Output:
            list[dict[str, Any]]: Liste aller synchron gestoppten Einträge.
        """
        stopped: list[dict[str, Any]] = []
        for fp in file_paths:
            res = self._stop_players_for_file_sync(fp)
            stopped.extend(res)
        return stopped

    def _seek_player_relative(self, entry_id: int, offset_ms: int) -> None:
        """Springt im angegebenen Player relativ um ein Zeitoffset vor oder zurück.

        Input:
            entry_id (int): Eindeutige Kennung des Player-Eintrags.
            offset_ms (int): Vorwärts- (positiv) oder Rückwärtssprung (negativ) in Millisekunden.

        Was passiert:
            1. Prüfung / Validierung: Prüft Eintrag und Video-Control, liest bisherige Position und Gesamtlaufzeit aus.
            2. Kernverarbeitung / Logik: Berechnet die neue Zielposition [0, duration_ms] und führt den Seek via _do_seek bzw. page.run_task aus.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Aktualisiert den UI-Status mit der neuen Position und dem Sprungintervall.

        Output:
            None: Keine Rückgabe.
        """
        entry = self._find_entry(entry_id)
        if not entry:
            return
        video = entry.get("video")
        if video is None:
            return
        player_state = self._ensure_entry_player_state(entry)
        current_pos = self._coerce_position_ms(player_state.get("position_ms", 0))
        duration_ms = self._coerce_position_ms(player_state.get("duration_ms", 0))
        target_pos = max(0, current_pos + offset_ms)
        if duration_ms > 0:
            target_pos = min(target_pos, duration_ms)
        player_state["position_ms"] = target_pos

        async def _do_seek():
            """Führt den asynchronen Seek des Videoplayers im UI-Eventloop aus.

            Input:
                Keine (nutzt umschließende Variablen video und target_pos).

            Was passiert:
                1. Prüfung / Validierung: Prüft, ob video.seek verfügbar ist.
                2. Kernverarbeitung / Logik: Ruft video.seek(target_pos) auf und wartet bei Coroutinen auf das Ergebnis.
                3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt Ausnahmen während des Seeks geräuschlos ab.

            Output:
                None: Keine Rückgabe.
            """
            try:
                seek_fn = getattr(video, "seek", None)
                if callable(seek_fn):
                    res = seek_fn(target_pos)
                    if inspect.isawaitable(res) or asyncio.iscoroutine(res):
                        await res
            except Exception:
                pass

        run_task = getattr(self.page, "run_task", None)
        if callable(run_task):
            run_task(_do_seek)
        else:
            try:
                seek_fn = getattr(video, "seek", None)
                if callable(seek_fn):
                    seek_fn(target_pos)
            except Exception:
                pass

        direction_sign = "+" if offset_ms > 0 else ""
        secs = offset_ms // 1000
        cur_sec = target_pos // 1000
        pos_str = f"{cur_sec // 60:02d}:{cur_sec % 60:02d}"
        if hasattr(self, "status") and self.status:
            self.status.value = f"Position: {pos_str} ({direction_sign}{secs}s)"
            if hasattr(self, "page") and self.page:
                try:
                    self.page.update()
                except Exception:
                    pass

    def _on_player_video_load(self, entry_id: int):
        """Behandelt das Video-Lade-Ereignis und stellt gespeicherte Laufzeitzustände asynchron wieder her.

        Input:
            entry_id (int): Eindeutige Kennung des geladenen Player-Eintrags.

        Was passiert:
            1. Prüfung / Validierung: Prüft die Existenz des Eintrags und via _entry_needs_runtime_restore, ob ein Restore nötig ist.
            2. Kernverarbeitung / Logik: Startet _restore_player_runtime_state als Hintergrundaufgabe über page.run_task.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt Laufzeitfehler beim Task-Dispatch ab.

        Output:
            None: Keine Rückgabe.
        """
        entry = self._find_entry(entry_id)
        if not entry or not self._entry_needs_runtime_restore(entry):
            entry = self._find_entry(entry_id)
            if entry:
                playback_source = str(
                    entry.get("playback_src") or entry.get("src") or ""
                )
                source_kind = (
                    "local_file"
                    if playback_source.startswith("file:")
                    else "hls"
                    if ".m3u8" in playback_source.lower()
                    else "remote"
                    if playback_source.startswith(("http://", "https://"))
                    else "unknown"
                )
                self._log_player_event(
                    "video_control_loaded",
                    entry=entry,
                    source_kind=source_kind,
                    runtime_restore=False,
                )
            return
        try:
            task = self.page.run_task(self._restore_player_runtime_state, entry_id)
            session = self._get_player_session(entry)
            own_task = getattr(session, "own_task", None)
            if callable(own_task):
                own_task(task)
        except (AttributeError, RuntimeError, TypeError, ValueError):
            return

    def _new_stream_status(self, state: dict[str, Any] | None = None) -> dict[str, Any]:
        """Erstellt oder normalisiert das Wörterbuch des Stream- und Verfügbarkeitsstatus.

        Input:
            state (dict[str, Any] | None): Optionales vorhandenes Statuswörterbuch.

        Was passiert:
            1. Prüfung / Validierung: Erstellt die Standardstruktur mit Standardwerten (state='playing', reconnect_attempts=0, etc.).
            2. Kernverarbeitung / Logik: Übernimmt und normalisiert übergebene Felder wie media_type, reconnect_attempts und Zeitstempel.
            3. Abschluss / Rückgabe: Gibt das validierte stream_status-Dictionary zurück.

        Output:
            dict[str, Any]: Vollständig initialisiertes Stream-Status-Dictionary.
        """
        normalized = {
            "state": "playing",
            "reason": "",
            "checked_at": None,
            "check_running": False,
            "reconnect_attempts": 0,
            "next_reconnect_at": None,
            "media_type": "video",
            "media_gaps": [],
            "media_gap_open": None,
        }
        if not isinstance(state, dict):
            return normalized
        stream_state = str(state.get("state") or "").strip().lower()
        if stream_state:
            normalized["state"] = stream_state
        normalized["reason"] = str(state.get("reason") or "").strip()
        checked_at = state.get("checked_at")
        if isinstance(checked_at, datetime):
            normalized["checked_at"] = checked_at
        normalized["check_running"] = bool(state.get("check_running"))
        if "reconnect_attempts" in state:
            try:
                normalized["reconnect_attempts"] = int(state["reconnect_attempts"] or 0)
            except (ValueError, TypeError):
                normalized["reconnect_attempts"] = 0
        if "next_reconnect_at" in state:
            normalized["next_reconnect_at"] = state["next_reconnect_at"]
        media_type = str(state.get("media_type") or "video").strip().lower()
        normalized["media_type"] = (
            media_type if media_type in {"video", "image", "none"} else "none"
        )
        raw_gaps = state.get("media_gaps")
        if isinstance(raw_gaps, list):
            normalized["media_gaps"] = [
                dict(gap) for gap in raw_gaps if isinstance(gap, dict)
            ]
        raw_open_gap = state.get("media_gap_open")
        if isinstance(raw_open_gap, dict):
            normalized["media_gap_open"] = dict(raw_open_gap)
        return normalized

    def _ensure_entry_stream_status(self, entry: dict[str, Any]) -> dict[str, Any]:
        """Stellt sicher, dass ein Grid-Eintrag ein initialisiertes stream_status-Dictionary besitzt.

        Input:
            entry (dict[str, Any]): Player-Eintrag.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob entry bereits ein gültiges stream_status-Dictionary besitzt.
            2. Kernverarbeitung / Logik: Erstellt andernfalls via _new_stream_status ein neues Status-Dictionary.
            3. Abschluss / Rückgabe: Speichert den Status im Eintrag und gibt ihn zurück.

        Output:
            dict[str, Any]: Abgesichertes stream_status-Dictionary.
        """
        raw = entry.get("stream_status")
        if isinstance(raw, dict) and "state" in raw and "reconnect_attempts" in raw:
            return raw
        stream_status = self._new_stream_status(raw if isinstance(raw, dict) else None)
        entry["stream_status"] = stream_status
        return stream_status

    def _set_entry_stream_status(
        self, entry: dict[str, Any], state: str, reason: str = ""
    ) -> bool:
        """Aktualisiert den Stream-Zustand eines Eintrags und passt den zugehörigen Medientyp an.

        Input:
            entry (dict[str, Any]): Zu aktualisierender Player-Eintrag.
            state (str): Neuer Status-String (z.B. 'playing', 'interrupted', 'ended').
            reason (str): Optionaler Begründungstext für Statusänderungen.

        Was passiert:
            1. Prüfung / Validierung: Stellt stream_status sicher und normalisiert Zustand und Begründung.
            2. Kernverarbeitung / Logik: Passt den Medientyp an (video bei playing, image bei interrupted, none bei ended) und aktualisiert Statusfelder.
            3. Abschluss / Rückgabe: Gibt True zurück, falls sich Zustand oder Grund geändert haben, sonst False.

        Output:
            bool: True bei erfolgter Statusänderung, sonst False.
        """
        stream_status = self._ensure_entry_stream_status(entry)
        changed = False
        normalized_state = str(state or "unknown").strip().lower() or "unknown"
        normalized_reason = str(reason or "").strip()
        if normalized_state == "playing":
            self._set_entry_media_type(entry, "video")
        elif normalized_state == "interrupted":
            self._set_entry_media_type(entry, "image", normalized_reason)
        elif normalized_state == "ended":
            self._set_entry_media_type(entry, "none", normalized_reason)
        stream_status = entry.get("stream_status") or stream_status
        if stream_status.get("state") != normalized_state:
            stream_status["state"] = normalized_state
            changed = True
        if stream_status.get("reason") != normalized_reason:
            stream_status["reason"] = normalized_reason
            changed = True
        return changed

    def _set_entry_media_type(
        self,
        entry: dict[str, Any],
        media_type: str,
        reason: str = "media_type_changed",
    ) -> bool:
        """Aktualisiert den Medientyp (video, image, none) und protokolliert Bildintervalle für spätere Schnitte.

        Input:
            entry (dict[str, Any]): Betroffener Player-Eintrag.
            media_type (str): Neuer Medientyp.
            reason (str): Auslöser bzw. Begründung für den Medientypwechsel.

        Was passiert:
            1. Prüfung / Validierung: Initialisiert einen MediaStateTracker mit aktuellen Gaps und Medientyp.
            2. Kernverarbeitung / Logik: Beobachtet den Übergang (observe), erfasst Zeitstempel/Positionen und protokolliert geschlossene Bildpausen.
            3. Abschluss / Rückgabe: Überträgt die Tracker-Ergebnisse in stream_status und gibt True zurück, wenn sich der Medientyp geändert hat.

        Output:
            bool: True, falls ein Medientypwechsel stattgefunden hat, sonst False.
        """
        stream_status = self._ensure_entry_stream_status(entry)
        tracker = MediaStateTracker(
            str(stream_status.get("media_type") or "video"),
            stream_status.get("media_gaps"),
            stream_status.get("media_gap_open"),
        )
        previous_gap_count = len(tracker.gaps)
        transition = tracker.observe(media_type, reason=reason)
        position = self._entry_position_seconds(entry)
        if tracker.open_gap is not None and "start_seconds" not in tracker.open_gap:
            if tracker._open_gap is not None:
                tracker._open_gap["start_seconds"] = position
        if len(tracker.gaps) > previous_gap_count:
            tracker.gaps[-1]["end_seconds"] = position
        stream_status["media_type"] = tracker.media_type
        stream_status["media_gaps"] = tracker.gaps
        stream_status["media_gap_open"] = tracker.open_gap
        if len(tracker.gaps) > previous_gap_count:
            self._log_completed_media_gap(entry, tracker.gaps[-1])
        return bool(transition["changed"])

    @staticmethod
    def _entry_position_seconds(entry: dict[str, Any]) -> float | None:
        """Liest die aktuelle Playerposition eines Eintrags in Sekunden aus.

        Input:
            entry (dict[str, Any]): Player-Eintrag.

        Was passiert:
            1. Prüfung / Validierung: Prüft das Vorhandensein von player_state und dem Feld 'position_ms'.
            2. Kernverarbeitung / Logik: Konvertiert den Millisekundenwert in Sekunden (Wert / 1000.0).
            3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert Sekundenwert (>= 0) oder None bei ungültigen Werten.

        Output:
            float | None: Position in Sekunden oder None.
        """
        state = entry.get("player_state")
        if not isinstance(state, dict):
            return None
        raw_value = state.get("position_ms")
        if raw_value is None:
            return None
        try:
            value = float(raw_value) / 1000.0
        except (TypeError, ValueError):
            return None
        return value if value >= 0 else None

    def _log_completed_media_gap(
        self, entry: dict[str, Any], gap: dict[str, Any]
    ) -> None:
        """Persistiert ein abgeschlossenes Bildintervall in 'download_errors.log' für spätere Trim-Operationen.

        Input:
            entry (dict[str, Any]): Player-Eintrag der Aufnahme.
            gap (dict[str, Any]): Wörterbuch mit Intervall-Metadaten (Start, Ende, Dauer, Sekunden).

        Was passiert:
            1. Prüfung / Validierung: Validiert Start- und End-Datumsangaben sowie den zugehörigen Ausgabepfad der Datei.
            2. Kernverarbeitung / Logik: Berechnet die Intervallsdauer und formatiert den JSON-Log-Eintrag.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Schreibt den Eintrag atomar in die Logdatei und fängt Datei-I/O-Fehler ab.

        Output:
            None: Keine Rückgabe.
        """
        start = gap.get("start")
        end = gap.get("end")
        if not isinstance(start, datetime) or not isinstance(end, datetime):
            return
        output_file = entry.get("file_path")
        if output_file is None:
            finder = getattr(self, "_find_auto_record_job", None)
            job = finder(entry) if callable(finder) else None
            output_file = job.get("output_file") if isinstance(job, dict) else None
        if not output_file:
            return
        try:
            from src.runtime.core import app_path

            path = app_path("data", "download_errors.log")
            path.parent.mkdir(parents=True, exist_ok=True)
            start_seconds = gap.get("start_seconds")
            end_seconds = gap.get("end_seconds")
            if start_seconds is not None and end_seconds is not None:
                duration = float(end_seconds) - float(start_seconds)
            else:
                duration = (end - start).total_seconds()
            payload = {
                "ts": datetime.now().isoformat(timespec="seconds"),
                "error_type": "media_image_detected",
                "source": str(output_file),
                "output_file": str(output_file),
                "image_start": start.isoformat(),
                "image_end": end.isoformat(),
                "image_duration": duration,
                "image_start_seconds": start_seconds,
                "image_end_seconds": end_seconds,
                "ended_by": gap.get("ended_by"),
                "reason": gap.get("reason"),
            }
            with path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(payload, ensure_ascii=True) + "\n")
        except (OSError, TypeError, ValueError):
            return

    def _close_entry_media_gap(
        self,
        entry: dict[str, Any],
        reason: str = "entry_removed",
    ) -> bool:
        """Schließt ein aktuell offenes Bildintervall und sichert es im Stream-Status des Eintrags.

        Input:
            entry (dict[str, Any]): Betroffener Player-Eintrag.
            reason (str): Grund der Schließung (z.B. 'entry_removed').

        Was passiert:
            1. Prüfung / Validierung: Prüft mittels MediaStateTracker auf ein aktuell offenes Gap (open_gap).
            2. Kernverarbeitung / Logik: Schließt das Intervall mit Endposition und protokolliert das Intervall via _log_completed_media_gap.
            3. Abschluss / Rückgabe: Aktualisiert stream_status und gibt True zurück, wenn ein Intervall geschlossen wurde.

        Output:
            bool: True, falls ein offenes Intervall erfolgreich geschlossen wurde, sonst False.
        """
        stream_status = self._ensure_entry_stream_status(entry)
        tracker = MediaStateTracker(
            str(stream_status.get("media_type") or "video"),
            stream_status.get("media_gaps"),
            stream_status.get("media_gap_open"),
        )
        if tracker.open_gap is None:
            return False
        tracker.close(ended_by="none")
        tracker.gaps[-1]["end_seconds"] = self._entry_position_seconds(entry)
        stream_status["media_type"] = tracker.media_type
        stream_status["media_gaps"] = tracker.gaps
        stream_status["media_gap_open"] = None
        stream_status["reason"] = reason
        self._log_completed_media_gap(entry, tracker.gaps[-1])
        return True

    def _entry_room_url(self, entry: dict[str, Any]) -> str | None:
        """Ermittelt die Chaturbate-Raum-URL aus der ursprünglichen oder aktuellen Quelle eines Eintrags.

        Input:
            entry (dict[str, Any]): Zu prüfender Player-Eintrag.

        Was passiert:
            1. Prüfung / Validierung: Prüft Quellkandidaten (original_src, src) gegen ROOM_URL_RE.
            2. Kernverarbeitung / Logik: Gleicht gefundene URLs mit dem Regex-Muster ab.
            3. Abschluss / Rückgabe: Gibt die erste passende Raum-URL oder None zurück.

        Output:
            str | None: Chaturbate-Raum-URL oder None.
        """
        from src.runtime.core import ROOM_URL_RE

        for candidate in (entry.get("original_src"), entry.get("src")):
            if isinstance(candidate, str) and ROOM_URL_RE.match(candidate):
                return candidate
        return None

    def _entry_room_key(self, entry: Mapping[str, Any] | None) -> str | None:
        """Extrahiert den normalisierten Raumschlüssel (Modellname) eines Grid-Eintrags.

        Input:
            entry (Mapping[str, Any] | None): Player-Eintrag oder Raumkarten-Datenstruktur.

        Was passiert:
            1. Prüfung / Validierung: Übergibt den Eintrag an die Hilfsfunktion entry_room_key.
            2. Kernverarbeitung / Logik: Verwendet self._room_name_from_url als Callback zur URL-Normalisierung.
            3. Abschluss / Rückgabe: Gibt den normalisierten Raumschlüssel als String oder None zurück.

        Output:
            str | None: Eindeutiger Raumschlüssel (z.B. Benutzername) oder None.
        """
        return entry_room_key(entry, self._room_name_from_url)

    def _roomcards_player_room_keys(self) -> set[str]:
        """Gibt eine Menge aller Raumschlüssel zurück, die aktuell in Player-Karten geöffnet sind.

        Input:
            Keine direkten Parameter (nutzt self.entries).

        Was passiert:
            1. Prüfung / Validierung: Iteriert über alle aktiven Player in self.entries.
            2. Kernverarbeitung / Logik: Extrahiert für jeden Eintrag via _entry_room_key den Raumschlüssel.
            3. Abschluss / Rückgabe: Sammelt alle nicht-leeren Raumschlüssel in einem set.

        Output:
            set[str]: Menge aller aktiven Player-Raumschlüssel.
        """
        return {
            room_key
            for entry in self.entries
            if (room_key := self._entry_room_key(entry))
        }

    def _roomcards_download_room_keys(self) -> set[str]:
        """Ermittelt alle Raumschlüssel von aktuell laufenden Downloads.

        Input:
            Keine direkten Parameter (nutzt self.active_downloads unter Thread-Sperre).

        Was passiert:
            1. Prüfung / Validierung: Liest aktive Downloads threadsicher unter _download_state_lock aus.
            2. Kernverarbeitung / Logik: Filtert Live-Cache-Jobs heraus und extrahiert Raumschlüssel via _download_job_room_key.
            3. Abschluss / Rückgabe: Sammelt und gibt alle gültigen Schlüssel als set zurück.

        Output:
            set[str]: Menge aller Raumschlüssel aktiver Downloads.
        """
        room_keys: set[str] = set()
        with (self.__dict__.get("_download_state_lock") or self.__dict__.setdefault("_download_state_lock", threading.RLock())):
            active_snapshot = list(self.active_downloads)
        for job in active_snapshot:
            if job.get("is_live_cache"):
                continue
            room_key = self._download_job_room_key(job)
            if room_key:
                room_keys.add(room_key)
        return room_keys

    def _download_job_room_key(self, job: Mapping[str, Any] | None) -> str | None:
        """Ermittelt den normalisierten Raumschlüssel für einen Download-Job.

        Input:
            job (Mapping[str, Any] | None): Download-Job-Dictionary.

        Was passiert:
            1. Prüfung / Validierung: Delegiert die Auswertung an download_job_room_key.
            2. Kernverarbeitung / Logik: Nutzt self._room_name_from_url zur URL-Extraktion.
            3. Abschluss / Rückgabe: Gibt den Schlüssel-String oder None zurück.

        Output:
            str | None: Normalisierter Raumschlüssel oder None.
        """
        return download_job_room_key(job, self._room_name_from_url)

    def _entry_uses_live_playback_grace(self, entry: dict[str, Any]) -> bool:
        """Prüft, ob für den Medieneintrag eine Kulanzzeit bei Stillständen gilt.

        Input:
            entry (dict[str, Any]): Zu prüfender Player-Eintrag.

        Was passiert:
            1. Prüfung / Validierung: Prüft wachsende Aufnahmen und Chaturbate-Raum-URLs.
            2. Kernverarbeitung / Logik: Prüft HTTP(S)-Stream-Quellen und Stream-Quellentypen.
            3. Abschluss / Rückgabe: Gibt True zurück, wenn eine Stillstands-Kulanzzeit gilt.

        Output:
            bool: True bei Livestreams oder wachsenden Aufnahmen.
        """
        if self._entry_is_growing_playback(entry):
            return True
        if self._entry_room_url(entry):
            return True
        source_type = str(entry.get("source_type") or "").strip()
        if source_type == "Datei":
            return False
        src = str(entry.get("src") or "").strip()
        return src.startswith(("http://", "https://")) or source_type in {
            "HLS-Master",
            "HLS-Media",
            "HLS-Playlist",
            "Stream",
            "HTTP-Stream",
        }

    def _entry_is_growing_playback(self, entry: dict[str, Any]) -> bool:
        """Prüft, ob ein Player eine Datei wiedergibt, die gerade geschrieben wird."""
        file_path = entry.get("file_path")
        if not file_path:
            src_val = entry.get("src") or entry.get("original_src") or ""
            if str(src_val).startswith("file://"):
                file_path = media_src_to_path(str(src_val))

        if not isinstance(file_path, Path):
            return False
        if ".part" in file_path.name:
            return True

        find_job = getattr(self, "_find_download_job_for_path", None)
        if callable(find_job) and find_job(file_path) is not None:
            return True

        find_download = getattr(self, "_find_active_download", None)
        if callable(find_download):
            for candidate in (entry.get("original_src"), entry.get("src")):
                if (
                    isinstance(candidate, str)
                    and candidate
                    and find_download(candidate, include_live_cache=False) is not None
                ):
                    return True
        return False

    # Live-Cache-Methoden entfernt (2026-10-01).
    # Archiv: alt/unused_src_20261001/player/live_cache_methods.py

    def _wait_for_process_exit(self, proc: Any, timeout_seconds: float = 5.0) -> None:
        """Wartet blockierungsfrei bis zum angegebenen Timeout auf das Beenden eines Subprozesses.

        Input:
            proc (Any): Subprozess-Instanz (z. B. subprocess.Popen).
            timeout_seconds (float): Maximales Zeitfenster in Sekunden (Standard: 5.0).

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob proc eine aufrufbare wait-Methode besitzt.
            2. Kernverarbeitung / Logik: Ruft proc.wait(timeout=timeout_seconds) auf.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt TimeoutExpired und sonstige Ausnahmen ab.

        Output:
            None: Keine Rückgabe.
        """
        wait = getattr(proc, "wait", None)
        if not callable(wait):
            return
        try:
            wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            return
        except Exception as exc:
            self._log_player_event(
                "process_wait_unexpected_error",
                process_id=getattr(proc, "pid", None),
                action="wait",
                error_type=type(exc).__name__,
            )
            return

    def _unlink_path_with_retries(
        self, path: Path, timeout_seconds: float = 1.5
    ) -> None:
        """Löscht eine Datei synchron mit mehreren Wiederholungsversuchen bei vorübergehenden Sperren.

        Input:
            path (Path): Zu löschender Dateipfad.
            timeout_seconds (float): Maximale Gesamtdauer für Löschversuche in Sekunden (Standard: 1.5).

        Was passiert:
            1. Prüfung / Validierung: Berechnet die Deadline basierend auf der aktuellen Zeit und timeout_seconds.
            2. Kernverarbeitung / Logik: Versucht path.unlink(missing_ok=True) in einer Schleife mit 100 ms Pause auszuführen.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Wirft RuntimeError, falls die Datei nach Ablauf der Deadline weiterhin gesperrt ist.

        Output:
            None: Keine Rückgabe.
        """
        # Wenn auf dem Main-Thread mit laufendem Asyncio-Loop aufgerufen, asynchron einreihen
        if threading.current_thread() is threading.main_thread():
            try:
                loop = asyncio.get_running_loop()
                if loop.is_running():
                    loop.create_task(self._unlink_path_with_retries_async(path, timeout_seconds=timeout_seconds))
                    return
            except RuntimeError:
                pass

        deadline = time.time() + max(0.1, timeout_seconds)
        last_error: OSError | None = None
        while True:
            try:
                path.unlink(missing_ok=True)
                if not path.exists():
                    return
            except FileNotFoundError:
                return
            except OSError as exc:
                last_error = exc
            if time.time() >= deadline:
                break
            time.sleep(0.05)
        detail = (
            str(last_error) if last_error is not None else "Datei wird noch verwendet."
        )
        raise RuntimeError(f"{path.name} konnte nicht entfernt werden: {detail}")

    async def _unlink_path_with_retries_async(
        self, path: Path, timeout_seconds: float = 1.5
    ) -> None:
        """Löscht eine Datei asynchron ohne Blockierung der Hauptschleife bei vorübergehenden Dateisperren.

        Input:
            path (Path): Zu löschender Dateipfad.
            timeout_seconds (float): Maximale Gesamtdauer für Löschversuche in Sekunden (Standard: 1.5).

        Was passiert:
            1. Prüfung / Validierung: Berechnet die Deadline für die Löschversuche.
            2. Kernverarbeitung / Logik: Führt das Löschen off-thread via asyncio.to_thread(_do_unlink) mit asynchronem Sleep (0.1 s) aus.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Wirft RuntimeError, falls die Datei nach Ablauf der Deadline existiert.

        Output:
            None: Keine Rückgabe.
        """
        deadline = time.time() + max(0.1, timeout_seconds)
        last_error: OSError | None = None
        while True:
            try:
                def _do_unlink() -> bool:
                    """Entfernt die Datei im Hintergrund-Thread und prüft deren Existenz.

                    Input:
                        Keine (nutzt umschließende Variable path).

                    Was passiert:
                        1. Prüfung / Validierung: Ruft path.unlink(missing_ok=True) auf.
                        2. Kernverarbeitung / Logik: Prüft, ob die Datei noch existiert.
                        3. Abschluss / Rückgabe: Liefert True, wenn die Datei erfolgreich entfernt wurde, sonst False.

                    Output:
                        bool: True wenn die Datei nicht mehr existiert, sonst False.
                    """
                    path.unlink(missing_ok=True)
                    return not path.exists()

                if await asyncio.to_thread(_do_unlink):
                    return
            except FileNotFoundError:
                return
            except OSError as exc:
                last_error = exc
            if time.time() >= deadline:
                break
            await asyncio.sleep(0.1)
        detail = (
            str(last_error) if last_error is not None else "Datei wird noch verwendet."
        )
        raise RuntimeError(f"{path.name} konnte nicht entfernt werden: {detail}")

    def _rename_path_with_retries(
        self, source: Path, target: Path, timeout_seconds: float = 1.5
    ) -> None:
        """Benennt eine Datei mit mehreren Wiederholungsversuchen bei vorübergehenden Sperren um.

        Input:
            source (Path): Ursprünglicher Dateipfad.
            target (Path): Neuer Zieldateipfad.
            timeout_seconds (float): Maximales Zeitfenster in Sekunden (Standard: 1.5).

        Was passiert:
            1. Prüfung / Validierung: Berechnet die Deadline für Umbenennungsversuche.
            2. Kernverarbeitung / Logik: Führt source.rename(target) in Intervallen von 100 ms aus.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Wirft FileNotFoundError direkt weiter oder RuntimeError nach Timeout.

        Output:
            None: Keine Rückgabe.
        """
        # Wenn auf dem Main-Thread mit laufendem Asyncio-Loop aufgerufen, asynchron einreihen
        if threading.current_thread() is threading.main_thread():
            try:
                loop = asyncio.get_running_loop()
                if loop.is_running():
                    loop.create_task(self._rename_path_with_retries_async(source, target, timeout_seconds=timeout_seconds))
                    return
            except RuntimeError:
                pass

        deadline = time.time() + max(0.1, timeout_seconds)
        last_error: OSError | None = None
        while True:
            try:
                source.rename(target)
                return
            except FileNotFoundError:
                raise
            except OSError as exc:
                last_error = exc
            if time.time() >= deadline:
                break
            time.sleep(0.05)
        detail = (
            str(last_error) if last_error is not None else "Datei wird noch verwendet."
        )
        raise RuntimeError(f"{source.name} konnte nicht umbenannt werden: {detail}")

    async def _rename_path_with_retries_async(
        self, source: Path, target: Path, timeout_seconds: float = 1.5
    ) -> None:
        """Benennt eine Datei asynchron mit Wiederholungsversuchen bei Dateisperren um (non-blocking).

        Input:
            source (Path): Ausgangspfad der Datei.
            target (Path): Zielpfad der Datei.
            timeout_seconds (float): Zeitfenster in Sekunden (Standard: 1.5).

        Was passiert:
            1. Prüfung / Validierung: Berechnet die Deadline für Umbenennungsversuche.
            2. Kernverarbeitung / Logik: Ruft source.rename(target) in einem Hintergrund-Thread via asyncio.to_thread(_do_rename) auf.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Wirft RuntimeError, falls der Vorgang bis zur Deadline fehlschlägt.

        Output:
            None: Keine Rückgabe.
        """
        deadline = time.time() + max(0.1, timeout_seconds)
        last_error: OSError | None = None
        while True:
            try:
                def _do_rename() -> None:
                    """Führt das Umbenennen im Hintergrund-Thread aus.

                    Input:
                        Keine (nutzt umschließende Variablen source und target).

                    Was passiert:
                        1. Prüfung / Validierung: Ruft source.rename(target) auf.
                        2. Kernverarbeitung / Logik: Benennt die Datei auf Dateisystemebene um.
                        3. Abschluss / Rückgabe: Keine Rückgabe.

                    Output:
                        None: Keine Rückgabe.
                    """
                    source.rename(target)

                await asyncio.to_thread(_do_rename)
                return
            except FileNotFoundError:
                raise
            except OSError as exc:
                last_error = exc
            if time.time() >= deadline:
                break
            await asyncio.sleep(0.1)
        detail = (
            str(last_error) if last_error is not None else "Datei wird noch verwendet."
        )
        raise RuntimeError(f"{source.name} konnte nicht umbenannt werden: {detail}")

    def _classify_room_probe_failure(self, message: str) -> tuple[str, str]:
        """Klassifiziert Fehlermeldungen einer Raumprüfung in standardisierte Statuskategorien und Hinweistexte.

        Input:
            message (str): Rohfehlermeldung der Verbindungs- oder yt-dlp-Prüfung.

        Was passiert:
            1. Prüfung / Validierung: Normalisiert die Nachricht und durchsucht sie nach Signalwörtern.
            2. Kernverarbeitung / Logik: Erkennt Kategorien wie 'private', 'password', 'away', 'ended', 'offline' oder 'interrupted'.
            3. Abschluss / Rückgabe: Liefert das Tupel (Statuskategorie, Benutzerhinweis).

        Output:
            tuple[str, str]: Paar aus internem Statuskürzel und lesbarem deutschen Statustext.
        """
        text = str(message or "").strip()
        lower = text.lower()
        if "private" in lower or "cpa advert trap" in lower or "p2p" in lower:
            return "private", "Private Show aktiv."
        if "password" in lower or "passwort" in lower or "ticket" in lower:
            return "password", "Stream ist passwortgeschützt."
        if "away" in lower or "abwesend" in lower:
            return "away", "Streamer ist abwesend."
        if any(
            token in lower
            for token in (
                "account suspended",
                "account is banned",
                "banned",
                "gesperrt",
                "does not exist",
                "404",
                "room not found",
            )
        ):
            return "ended", "Kanal gesperrt oder gelöscht."
        if any(
            token in lower
            for token in (
                "offline",
                "not online",
                "room is offline",
                "stream offline",
                "is not live",
                "is offline",
            )
        ):
            return "offline", "Stream ist offline."
        if any(
            token in lower
            for token in (
                "not available",
                "video unavailable",
                "no video",
            )
        ):
            return "ended", "Stream ist nicht mehr verfügbar."
        if "geoblock" in lower or "not available in your country" in lower:
            return "interrupted", "Stream in dieser Region blockiert."
        if not text:
            return "interrupted", "Streamstatus konnte nicht geprüft werden."
        return "interrupted", text

    def _entry_related_download_jobs(self, entry: dict) -> list[dict]:
        """Findet alle aktiven Download-Jobs, die zu einem bestimmten Player-Eintrag gehören.

        Input:
            entry (dict): Player-Eintrags-Dictionary.

        Was passiert:
            1. Prüfung / Validierung: Liest Dateipfad und Quell-URLs des Eintrags aus.
            2. Kernverarbeitung / Logik: Gleicht aktive Downloads unter _download_state_lock nach output_file oder Raum-URL ab.
            3. Abschluss / Rückgabe: Liefert die Liste aller zugeordneten Download-Jobs.

        Output:
            list[dict]: Liste zugehöriger aktiver Download-Job-Dictionaries.
        """
        from pathlib import Path

        file_path = entry.get("file_path")
        entry_src = entry.get("original_src") or entry.get("src")
        result = []
        with (self.__dict__.get("_download_state_lock") or self.__dict__.setdefault("_download_state_lock", threading.RLock())):
            active_snapshot = list(self.active_downloads)
        for job in active_snapshot:
            if isinstance(file_path, Path) and job.get("output_file") == file_path:
                result.append(job)
            elif entry_src and job.get("room") == entry_src:
                result.append(job)
        return result

    def _entry_live_stream_terminal_state(
        self, entry: dict[str, Any]
    ) -> tuple[str, str] | None:
        """Ermittelt, ob ein zugehöriger Live-Cache-Download in einen Endzustand übergegangen ist.

        Input:
            entry (dict[str, Any]): Player-Eintrag.

        Was passiert:
            1. Prüfung / Validierung: Durchsucht zugehörige Downloads nach Live-Cache-Jobs.
            2. Kernverarbeitung / Logik: Prüft auf Endzustände wie 'error' ('interrupted') oder 'finished'/'stopped' ('ended').
            3. Abschluss / Rückgabe: Gibt das Zustandstupel zurück oder None, wenn kein Endzustand vorliegt.

        Output:
            tuple[str, str] | None: Statuspaar oder None.
        """
        for job in self._entry_related_download_jobs(entry):
            if not job.get("is_live_cache"):
                continue
            state = str(job.get("state") or "").strip().lower()
            if state == "error":
                return "interrupted", "Live-Stream wurde unterbrochen."
            if state in {"finished", "stopped"}:
                return "ended", "Live-Stream ist beendet."
        return None

    def _stream_status_display(self, entry: dict[str, Any]) -> dict[str, Any]:
        """Berechnet Anzeigetexte und Farben für Streamstatus-Overlays über der Videokarte.

        Input:
            entry (dict[str, Any]): Player-Eintrag.

        Was passiert:
            1. Prüfung / Validierung: Stellt player_state und stream_status sicher.
            2. Kernverarbeitung / Logik: Ermittelt je nach Status ('offline', 'away', 'private', 'password', 'ended', 'interrupted', 'checking', 'paused') Overlay-Text, Detailtext und Hintergrundfarbe.
            3. Abschluss / Rückgabe: Liefert die UI-Anzeigekonfiguration als Wörterbuch zurück.

        Output:
            dict[str, Any]: Dictionary mit 'detail', 'overlay', 'overlay_bgcolor' und 'visible'.
        """
        get_session = getattr(self, "_get_player_session", None)
        session = get_session(entry) if callable(get_session) else None
        status_summary = getattr(session, "status_summary", None)
        player_status = status_summary() if callable(status_summary) else (
            self._derive_player_status(entry) if hasattr(self, "_derive_player_status") else None
        )
        player_state = self._ensure_entry_player_state(entry)
        stream_status = self._ensure_entry_stream_status(entry)
        state = str(stream_status.get("state") or "").strip().lower()
        reason = str(stream_status.get("reason") or "").strip()
        # Eine offline gegangene Live-Quelle kann aus dem lokalen Puffer weiter
        # laufen. In diesem Zustand bleibt das blockierende Offline-Overlay aus;
        # der Streamstatus bleibt trotzdem für Badge und Diagnose erhalten.
        is_playing = (
            player_state.get("playing") is True
            and not entry.get("stream_ended")
            and not player_state.get("user_paused")
        )

        if is_playing:
            # Wenn noch abgespielt wird, kein blockierendes Vollbild-Overlay zeigen!
            detail = "Wiedergabe"
            if state in ("offline", "ended") or entry.get("stream_offline"):
                detail = "Stream offline • Wiedergabe aus Puffer"
            elif state == "private":
                detail = "Private Show • Wiedergabe aus Puffer"
            elif state == "away":
                detail = "Streamer abwesend • Wiedergabe aus Puffer"
            return {
                "detail": detail,
                "overlay": "",
                "overlay_bgcolor": ft.Colors.with_opacity(0.0, ft.Colors.BLACK),
                "visible": False,
            }
        if state == "offline":
            return {
                "detail": "Stream offline",
                "overlay": "STREAM OFFLINE",
                "overlay_bgcolor": ft.Colors.with_opacity(0.82, ft.Colors.RED_900),
                "visible": True,
            }
        if state == "away":
            return {
                "detail": "Streamer abwesend",
                "overlay": "STREAMER ABWESEND",
                "overlay_bgcolor": ft.Colors.with_opacity(0.75, ft.Colors.AMBER_900),
                "visible": True,
            }
        if state == "private":
            return {
                "detail": "Private Show",
                "overlay": "Private Show",
                "overlay_bgcolor": ft.Colors.with_opacity(0.68, ft.Colors.BLACK),
                "visible": True,
            }
        if state == "password":
            return {
                "detail": "Passwortgeschützt",
                "overlay": "Passwortgeschützt",
                "overlay_bgcolor": ft.Colors.with_opacity(
                    0.68, ft.Colors.BLUE_GREY_900
                ),
                "visible": True,
            }
        if state == "ended":
            return {
                "detail": "Beendet • Stream nicht mehr verfügbar",
                "overlay": "STREAM BEENDET",
                "overlay_bgcolor": ft.Colors.with_opacity(0.82, ft.Colors.RED_900),
                "visible": True,
            }
        if state == "interrupted":
            return {
                "detail": "Stream unterbrochen",
                "overlay": "Stream unterbrochen",
                "overlay_bgcolor": ft.Colors.with_opacity(0.72, ft.Colors.BLACK),
                "visible": True,
            }
        if state == "checking":
            overlay_msg = (
                str(reason)
                if ("Reconnect" in str(reason) or "wiederhergestellt" in str(reason).lower())
                else "Streamstatus wird geprüft"
            )
            bgcolor = ft.Colors.with_opacity(
                0.78,
                ft.Colors.ORANGE_900
                if ("Reconnect" in str(reason) or "wiederhergestellt" in str(reason).lower())
                else ft.Colors.BLUE_GREY_900,
            )
            return {
                "detail": str(reason or "Status wird geprüft"),
                "overlay": overlay_msg,
                "overlay_bgcolor": bgcolor,
                "visible": True,
            }
        paused_detail = "Pausiert"
        if reason:
            paused_detail = f"{paused_detail} • Stream erreichbar"
        return {
            "detail": paused_detail,
            "overlay": "Pausiert",
            "overlay_bgcolor": ft.Colors.with_opacity(0.62, ft.Colors.BLUE_GREY_900),
            "visible": True,
        }

    @property
    def _stream_reconnect_manager(self):
        """Lazy-instanziierter StreamReconnectManager für diese Instanz."""
        mgr = self.__dict__.get("_stream_reconnect_mgr_inst")
        if mgr is None:
            from src.player.stream_reconnect_manager import StreamReconnectManager
            mgr = StreamReconnectManager(self)
            self._stream_reconnect_mgr_inst = mgr
        return mgr

    def _get_reconnect_semaphore(self) -> asyncio.Semaphore:
        """Liefert das Semaphor zur Begrenzung gleichzeitiger Reconnect-Auflösungen."""
        return self._stream_reconnect_manager.get_reconnect_semaphore()

    def _dispatch_stream_reconnect_task(
        self, entry: dict[str, Any], room_url: str, reconnect_count: int
    ) -> None:
        """Startet den Reconnect-Task asynchron im Hintergrund ohne Blockierung der Hauptschleife."""
        return self._stream_reconnect_manager.dispatch_stream_reconnect_task(
            entry, room_url, reconnect_count
        )

    async def _async_reconnect_stream_task(
        self, entry_id: int, room_url: str, reconnect_count: int
    ) -> None:
        """Führt die Netzwerk-Auflösung und Wiederverbindung off-thread im Hintergrund durch."""
        await self._stream_reconnect_manager.async_reconnect_stream_task(
            entry_id, room_url, reconnect_count
        )

    async def _refresh_entry_stream_statuses(self):
        """Aktualisiert periodisch den Verfügbarkeits- und Wiedergabestatus aller aktiven Player-Streams.

        Input:
            Keine direkten Parameter (nutzt self.entries).

        Was passiert:
            1. Prüfung / Validierung: Filtert beendete, pausierte oder durch Downloads verwaltete Streams heraus.
            2. Kernverarbeitung / Logik: Überwacht Bildmodi, erkennt Streamunterbrechungen/Stalls und steuert gestaffelte Reconnect-Countdowns.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Stößt bei fälligen Countdowns Hintergrund-Reconnects an und aktualisiert die UI-Karten.

        Output:
            None: Keine Rückgabe.
        """
        if getattr(self, "_window_minimized", False):
            return

        for entry in list(getattr(self, "entries", []) or []):
            try:
                self._refresh_single_entry_stream_status(entry)
            except Exception as exc:
                append_runtime_log(
                    "system_resilience",
                    "stream_status_entry_refresh_failed",
                    entry_id=entry.get("id") if isinstance(entry, dict) else None,
                    error_type=type(exc).__name__,
                    error=str(exc),
                )

    def _refresh_single_entry_stream_status(self, entry: dict[str, Any]) -> None:
        """Aktualisiert den Reconnect-Status einer einzelnen Player-Kachel."""
        from src.player.player_grid import (
            PLAYER_RECONNECT_INTERVALS_SECONDS,
        )

        player_state = self._ensure_entry_player_state(entry)
        stream_status = self._ensure_entry_stream_status(entry)
        if stream_status.get("media_type") == "image":
            if self._set_entry_stream_status(
                entry,
                "interrupted",
                str(stream_status.get("reason") or "Bildmodus aktiv."),
            ):
                self._refresh_player_detail_entry(entry)
            return
        if stream_status.get("media_type") == "none":
            if self._set_entry_stream_status(
                entry,
                "ended",
                str(stream_status.get("reason") or "Kein Medienpfad aktiv."),
            ):
                self._refresh_player_detail_entry(entry)
            return
        # Wenn der Stream bereits offline/beendet ist oder als unterbrochen markiert wurde,
        # darf die lokale Puffer-Wiedergabe diesen Status nicht wieder auf 'playing' überschreiben!
        current_state = str(stream_status.get("state") or "").strip().lower()
        if entry.get("stream_offline") or current_state in {"ended", "offline", "private", "password", "interrupted"}:
            stream_status["reconnect_attempts"] = 0
            stream_status["next_reconnect_at"] = None
            return

        if player_state.get("playing") is True:
            stream_status["reconnect_attempts"] = 0
            stream_status["next_reconnect_at"] = None
            if self._set_entry_stream_status(entry, "playing", ""):
                self._refresh_player_detail_entry(entry)
            return

        # Wenn der Nutzer den Player bewusst pausiert hat, kein Reconnect ausführen
        if player_state.get("user_paused") is True:
            stream_status["reconnect_attempts"] = 0
            stream_status["next_reconnect_at"] = None
            if self._set_entry_stream_status(entry, "paused", ""):
                self._refresh_player_detail_entry(entry)
            return

        # Wenn für diesen Eintrag ein Download aktiv ist, steuert der Download-Prozess (dl_cb)
        # den Reconnect eigenständig im Hintergrund. Der Player wartet auf die lokale Growing File
        # und darf keinen parallelen Netzwerk-Reconnect starten (verhindert Playlist-Ping-Pong).
        if self._entry_download_job(entry) is not None:
            return

        terminal_state = self._entry_live_stream_terminal_state(entry)
        if terminal_state is not None:
            if self._set_entry_stream_status(entry, terminal_state[0], terminal_state[1]):
                self._refresh_player_detail_entry(entry)
            return

        room_url = self._entry_room_url(entry)
        if not room_url:
            if self._set_entry_stream_status(entry, "paused", ""):
                self._refresh_player_detail_entry(entry)
            return

        # Wenn bereits ein asynchroner Reconnect-Task für diese Karte läuft, nicht stören
        if stream_status.get("check_running"):
            return

        now = datetime.now()
        next_reconnect_at = stream_status.get("next_reconnect_at")
        reconnect_count = int(stream_status.get("reconnect_attempts") or 0)

        # 1. Befindet sich der Stream in einem aktiven Reconnect-Countdown?
        if reconnect_count > 0 and next_reconnect_at is not None:
            if now < next_reconnect_at:
                secs = max(1, int((next_reconnect_at - now).total_seconds()))
                reason = f"Verbindung verloren. Reconnect {reconnect_count}/3 in {secs}s..."
                self._set_entry_stream_status(entry, "checking", reason)
                self._refresh_player_detail_entry(entry)
                return

            # Countdown abgelaufen -> Reconnect jetzt asynchron im Hintergrund starten (nicht-blockierend)
            stream_status["next_reconnect_at"] = None
            stream_status["check_running"] = True
            self._set_entry_stream_status(
                entry,
                "checking",
                f"Verbindung wird wiederhergestellt ({reconnect_count}/3)...",
            )
            self._refresh_player_detail_entry(entry)
            self._dispatch_stream_reconnect_task(entry, room_url, reconnect_count)
            return

        # 2. Verbindungsverlust / Stall neu erkannt (reconnect_count == 0)
        # Sofort Reconnect 1/3 (5s Countdown) anstoßen ohne synchrone Loop-Blockade
        delay = PLAYER_RECONNECT_INTERVALS_SECONDS[0]
        stream_status["reconnect_attempts"] = 1
        stream_status["next_reconnect_at"] = now + timedelta(seconds=delay)
        stream_status["checked_at"] = now
        self._set_entry_stream_status(
            entry, "checking", f"Verbindung verloren. Reconnect 1/3 in {delay}s..."
        )
        self._refresh_player_detail_entry(entry)

    def _terminate_process_tree(
        self, proc: subprocess.Popen, graceful_timeout: float = 1.0
    ):
        """Beendet einen Prozess samt Kindprozessen geordnet mit sanftem Stopp und hartem Fallback.

        Input:
            proc (subprocess.Popen): Zu beendender Prozess.
            graceful_timeout (float): Wartezeit für den sanften Stopp in Sekunden (Standard: 1.0).

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob der Prozess existiert und noch aktiv läuft.
            2. Kernverarbeitung / Logik: Sendet 'q' an stdin (z.B. für ffmpeg), wartet kurz und nutzt unter Windows taskkill /T /F für den gesamten Prozessbaum.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Ruft proc.kill() auf und wartet auf die finale Beendigung.

        Output:
            None: Keine Rückgabe.
        """
        if proc is None:
            return
        if getattr(proc, "poll", None) and proc.poll() is not None:
            return

        pid = getattr(proc, "pid", None)

        # 1. Sanfter Stopp-Versuch: 'q' an stdin senden (ffmpeg / Recorder)
        has_stdin = False
        try:
            stdin = getattr(proc, "stdin", None)
            if stdin is not None and not bool(getattr(stdin, "closed", True)):
                has_stdin = True
                try:
                    buf = getattr(stdin, "buffer", None)
                    if buf is not None and hasattr(buf, "write"):
                        buf.write(b"q\n")
                        if hasattr(buf, "flush"):
                            buf.flush()
                    elif hasattr(stdin, "write"):
                        stdin.write("q\n")
                        if hasattr(stdin, "flush"):
                            stdin.flush()
                except Exception:
                    pass
        except Exception:
            pass

        # 2. Kurze Grace-Periode abwarten wenn stdin 'q' gesendet wurde
        if has_stdin and graceful_timeout > 0:
            deadline = time.time() + graceful_timeout
            while time.time() < deadline:
                if proc.poll() is not None:
                    return
                time.sleep(0.05)

        # 3. Harter Fallback: Vollständigen Prozessbaum mit taskkill /T /F (Windows) beenden
        if sys.platform == "win32" and pid:
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(pid), "/T", "/F"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    check=False,
                )
            except OSError:
                pass
        try:
            proc.kill()
        except Exception:
            pass
        self._wait_for_process_exit(proc, timeout_seconds=1.0)



    def _room_name_from_url(self, room: str) -> str:
        """Extrahiert den Raumnamen aus dem URL-Pfad oder den Abfrageparametern einer Raum-URL.

        Input:
            room (str): Raum-URL oder Quellenstring.

        Was passiert:
            1. Prüfung / Validierung: Parst die URL mittels urlparse.
            2. Kernverarbeitung / Logik: Extrahiert das letzte Pfadsegment oder liest den Query-Parameter 'room' aus.
            3. Abschluss / Rückgabe: Gibt den Raumnamen als String zurück.

        Output:
            str: Extrahierter Raumname.
        """
        parsed = urlparse(room)
        base = Path(parsed.path.rstrip("/")).name
        if base:
            return base
        query = parse_qs(parsed.query)
        return (query.get("room") or [""])[0]

    def _normalize_start_identity(self, value: str | None) -> str:
        """Normalisiert Quellen- oder URL-Strings für den eindeutigen Startschlüssel-Vergleich.

        Input:
            value (str | None): Zu normalisierende Quelle oder URL.

        Was passiert:
            1. Prüfung / Validierung: Wandelt den Wert via to_media_src um und trimmt Whitespace.
            2. Kernverarbeitung / Logik: Behandelt lokale Dateipfade, entfernt abschließende Slashes bei URLs und konvertiert zu Kleinbuchstaben.
            3. Abschluss / Rückgabe: Gibt den normalisierten Identitäts-String zurück.

        Output:
            str: Normalisierter Identitäts-String.
        """
        text = to_media_src(str(value or "")).strip()
        if not text:
            return ""
        if text.startswith("file:///"):
            return text
        if text.startswith(("http://", "https://")):
            return text.rstrip("/")
        return text.lower()

    def _source_start_identity(
        self,
        source: str,
        room_metadata: Mapping[str, Any] | None = None,
        original_source: str | None = None,
    ) -> str:
        """Erzeugt eine normalisierte Quell-Identität (z. B. 'room:<name>' oder normalisierte Datei-URL).

        Input:
            source (str): Quell-URL oder Pfad.
            room_metadata (Mapping[str, Any] | None): Optionale Raum-Metadaten.
            original_source (str | None): Optionale ursprüngliche Quelle.

        Was passiert:
            1. Prüfung / Validierung: Prüft room_metadata auf Benutzernamen oder gleicht Quellen gegen ROOM_URL_RE ab.
            2. Kernverarbeitung / Logik: Formatiert Raumquellen als 'room:<name>' oder normalisiert URLs via _normalize_start_identity.
            3. Abschluss / Rückgabe: Gibt den eindeutigen Quellschlüssel zurück.

        Output:
            str: Eindeutige normalisierte Quell-Identität.
        """
        from src.runtime.core import ROOM_URL_RE

        room_key = ""
        if isinstance(room_metadata, Mapping):
            room_key = str(room_metadata.get("username") or "").strip().lower()
        if not room_key:
            for candidate in (original_source, source):
                candidate_text = str(candidate or "").strip()
                if not candidate_text:
                    continue
                if ROOM_URL_RE.match(candidate_text):
                    room_key = self._room_name_from_url(candidate_text).strip().lower()
                    if room_key:
                        break
        if room_key:
            return f"room:{room_key}"
        for candidate in (original_source, source):
            normalized = self._normalize_start_identity(candidate)
            if normalized:
                return normalized
        return ""

    def _start_guard_key(
        self,
        kind: str,
        source: str,
        room_metadata: Mapping[str, Any] | None = None,
        original_source: str | None = None,
        mode: str = "",
    ) -> str:
        """Erzeugt einen eindeutigen Wächter-Schlüssel zur Verhinderung von Doppelstarts.

        Input:
            kind (str): Art des Vorgangs (z.B. 'player', 'download').
            source (str): Quell-URL oder Pfad.
            room_metadata (Mapping[str, Any] | None): Optionale Raum-Metadaten.
            original_source (str | None): Optionale ursprüngliche Quelle.
            mode (str): Optionaler Modus-Zusatz.

        Was passiert:
            1. Prüfung / Validierung: Ermittelt die Quell-Identität via _source_start_identity.
            2. Kernverarbeitung / Logik: Kombiniert Vorgangstyp, Modus und Quellidentität mit Doppelpunkten getrennt.
            3. Abschluss / Rückgabe: Gibt den zusammengesetzten Guard-Key zurück.

        Output:
            str: Eindeutiger Start-Guard-Key (z.B. 'player:room:username').
        """
        identity = self._source_start_identity(
            source, room_metadata=room_metadata, original_source=original_source
        )
        parts = [kind.strip().lower()]
        if mode:
            parts.append(mode.strip().lower())
        if identity:
            parts.append(identity)
        return ":".join(part for part in parts if part)

    def _start_key_in_use(self, start_key: str) -> bool:
        """Prüft, ob ein Start-Guard-Key aktuell bereits von einem Player oder Download genutzt wird.

        Input:
            start_key (str): Zu prüfender Start-Schlüssel.

        Was passiert:
            1. Prüfung / Validierung: Prüft auf leeren Schlüssel und gleicht mit self._active_start_keys ab.
            2. Kernverarbeitung / Logik: Durchsucht alle Player-Einträge in self.entries sowie aktive Downloads unter Thread-Sperre.
            3. Abschluss / Rückgabe: Gibt True zurück, falls der Schlüssel bereits in Verwendung ist, sonst False.

        Output:
            bool: True wenn der Startschlüssel bereits aktiv ist, sonst False.
        """
        if not start_key:
            return False
        if start_key in self._active_start_keys:
            return True
        for entry in self.entries:
            if str(entry.get("start_key") or "").strip() == start_key:
                return True
        with (self.__dict__.get("_download_state_lock") or self.__dict__.setdefault("_download_state_lock", threading.RLock())):
            active_snapshot = list(self.active_downloads)
        for job in active_snapshot:
            if (
                job.get("returncode") is None
                and str(job.get("start_key") or "").strip() == start_key
            ):
                return True
        return False

    def _register_start_key(self, start_key: str) -> bool:
        """Registriert einen Start-Guard-Key threadsicher zur Vermeidung von Doppelstarts.

        Input:
            start_key (str): Zu reservierender Start-Schlüssel.

        Was passiert:
            1. Prüfung / Validierung: Prüft auf leeren Schlüssel (liefert True).
            2. Kernverarbeitung / Logik: Prüft unter _start_key_lock via _start_key_in_use und fügt den Schlüssel zu _active_start_keys hinzu.
            3. Abschluss / Rückgabe: Gibt True bei erfolgreicher Reservierung zurück, False bei Kollision.

        Output:
            bool: True wenn der Schlüssel erfolgreich reserviert wurde, sonst False.
        """
        if not start_key:
            return True
        if not hasattr(self, "_start_key_lock"):
            self._start_key_lock = threading.Lock()
        with self._start_key_lock:
            if self._start_key_in_use(start_key):
                return False
            self._active_start_keys.add(start_key)
            return True

    def _release_start_key(self, start_key: str) -> None:
        """Gibt einen registrierten Startschlüssel nach Beendigung oder Fehlschlag wieder frei.

        Input:
            start_key (str): Freizugebender Start-Schlüssel.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob start_key definiert ist.
            2. Kernverarbeitung / Logik: Entfernt den Schlüssel aus self._active_start_keys (discard).
            3. Abschluss / Rückgabe: Keine Rückgabe.

        Output:
            None: Keine Rückgabe.
        """
        if start_key:
            self._active_start_keys.discard(start_key)

    def _find_active_download(
        self,
        room: str | None,
        include_live_cache: bool = True,
        room_metadata: Mapping[str, Any] | None = None,
    ) -> dict | None:
        """Sucht einen aktiven Download-Job über Raum-URL, Raum-Name oder Metadaten.

        Input:
            room (str | None): Raum-URL oder Modellname.
            include_live_cache (bool): Ob Live-Cache-Aufnahmen einbezogen werden sollen (Standard: True).
            room_metadata (Mapping[str, Any] | None): Optionale Raum-Metadaten.

        Was passiert:
            1. Prüfung / Validierung: Normalisiert Suchbegriffe (Raum-URL, Raumnamen, Benutzername).
            2. Kernverarbeitung / Logik: Durchsucht aktive Downloads unter _download_state_lock nach exakten oder mengentheoretischen Übereinstimmungen.
            3. Abschluss / Rückgabe: Gibt den ersten passenden aktiven Download-Job zurück oder None.

        Output:
            dict | None: Gefundenes Download-Job-Dictionary oder None.
        """
        clean_room = str(room or "").strip().rstrip("/").lower()
        room_name = self._room_name_from_url(room) if room else ""
        clean_name = room_name.strip().lower() if room_name else ""
        meta_username = ""
        if isinstance(room_metadata, Mapping):
            meta_username = str(room_metadata.get("username") or room_metadata.get("room_key") or "").strip().lower()

        search_keys = set()
        if clean_room:
            search_keys.add(clean_room)
        if clean_name:
            search_keys.add(clean_name)
        if meta_username:
            search_keys.add(meta_username)

        with (self.__dict__.get("_download_state_lock") or self.__dict__.setdefault("_download_state_lock", threading.RLock())):
            active_snapshot = list(self.active_downloads)

        for job in active_snapshot:
            if not include_live_cache and job.get("is_live_cache"):
                continue
            if job.get("returncode") is not None:
                continue

            # Direct equality check
            if room and (job.get("room") == room or (room_name and job.get("room_name") == room_name)):
                return job

            job_room = str(job.get("room") or "").strip().rstrip("/").lower()
            job_orig = str(job.get("original_source") or "").strip().rstrip("/").lower()
            job_name = str(job.get("room_name") or "").strip().lower()
            job_key = self._download_job_room_key(job)
            if job_key:
                job_key = job_key.strip().lower()

            job_meta_user = ""
            job_meta = job.get("room_metadata")
            if isinstance(job_meta, Mapping):
                job_meta_user = str(job_meta.get("username") or job_meta.get("room_key") or "").strip().lower()

            job_keys = {k for k in (job_room, job_orig, job_name, job_key, job_meta_user) if k}
            if search_keys & job_keys:
                return job
        return None

    def _find_download_job_for_path(self, path: Path | None) -> dict | None:
        """Findet einen Download-Job anhand seines Ausgabedateipfads in aktiven oder abgeschlossenen Jobs.

        Input:
            path (Path | None): Ausgabedateipfad des gesuchten Downloads.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob path angegeben ist.
            2. Kernverarbeitung / Logik: Durchsucht aktive und abgeschlossene Downloads unter _download_state_lock nach übereinstimmendem 'output_file'.
            3. Abschluss / Rückgabe: Gibt den gefundenen Job oder None zurück.

        Output:
            dict | None: Passendes Download-Job-Dictionary oder None.
        """
        if path is None:
            return None
        with (self.__dict__.get("_download_state_lock") or self.__dict__.setdefault("_download_state_lock", threading.RLock())):
            all_jobs = list(self.active_downloads) + list(self.completed_downloads)
        return next(
            (
                job
                for job in all_jobs
                if isinstance(job.get("output_file"), Path)
                and job["output_file"] == path
            ),
            None,
        )
