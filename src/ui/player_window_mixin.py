from __future__ import annotations

import asyncio
import atexit
import inspect
import json
import threading
from datetime import datetime
from typing import Any, TYPE_CHECKING

import flet as ft

from src.runtime.core import append_runtime_log


class PlayerWindowMixin:
    """Verwaltet Fenstergröße, Layout und Flet-Seitenereignisse.

    Aufgabe / Verantwortung:
        Stellt Methoden zur Fenstergrößenanpassung, Grid- und Spaltenkalkulation,
        Download-Panel-Sizing, Schließ- und Drag-and-Drop-Eventbehandlung bereit.
    """

    if TYPE_CHECKING:
        page: Any
        player_only_mode: Any
        header_host: Any
        header_bar_height: Any
        cols: Any
        grid: Any
        grid_scroll: Any
        entries: Any
        download_panel: Any
        download_panel_header_height: Any
        download_table_header_height: Any
        download_panel_body_padding: Any
        download_panel_body: Any
        download_panel_toggle_button: Any
        cols_dropdown: Any
        status: Any
        live_mode_dropdown: Any
        download_dialog: Any
        active_downloads: Any
        completed_downloads: Any
        download_footer_min_height: Any
        download_footer_max_rows: Any
        download_footer_base_height: Any
        download_row_height: Any
        def add_sources(self, *args, **kwargs) -> Any: ...
        def _save_app_settings(self, *args, **kwargs) -> Any: ...
        def _keep_or_delete_pending_recording(self, *args, **kwargs) -> Any: ...
        def _capture_player_control_states(self, *args, **kwargs) -> Any: ...
        def _terminate_process_tree(self, *args, **kwargs) -> Any: ...
        def _update_download_states(self, *args, **kwargs) -> Any: ...
        def _persist_runtime_settings(self, *args, **kwargs) -> Any: ...
        def _active_auto_record_entries(self, *args, **kwargs) -> Any: ...
        def _finalize_confirmed_and_return_undecided(self, *args, **kwargs) -> Any: ...
        async def _keep_or_delete_pending_recording_async(
            self, *args, **kwargs
        ) -> Any: ...
        def _prompt_close_with_active_recordings(self, *args, **kwargs) -> Any: ...
        def refresh_downloads(self, *args, **kwargs) -> Any: ...
        def _refresh_file_menu(self, *args, **kwargs) -> Any: ...
        def _sync_active_players_file(self, *args, **kwargs) -> Any: ...
        def _scale_player_card_controls(self, *args, **kwargs) -> Any: ...
        def _safe_video_play(self, *args, **kwargs) -> Any: ...
        def _safe_video_pause(self, *args, **kwargs) -> Any: ...
        def _cancel_player_reconnect_tasks(self, *args, **kwargs) -> Any: ...

    def on_page_resized(self, _=None):
        """Reagiert auf Größenänderungen des Fensters und passt Grid- und Panel-Höhen dynamisch an.

        Input:
            _ (Any, optional): Flet-Resize-Event (wird nicht ausgewertet).

        Was passiert:
            1. Sichert die aktuellen Steuerungszustände der aktiven Player via _capture_player_control_states().
            2. Berechnet und aktualisiert die Grid-Layout-Parameter und die Kopfzeilenhöhe.
            3. Berechnet die verfügbare Höhe für das Video-Grid unter Berücksichtigung des Download-Panels.
            4. Persistiert die Laufzeiteinstellungen und führt ein page.update() aus.

        Output:
            None: Passt das Fensterlayout direkt an.
        """
        self._capture_player_control_states()
        self._reflow_grid_layout(update_controls=True)
        self._update_header_layout()
        self._persist_runtime_settings()
        self.page.update()

    def _update_header_layout(self):
        """Aktualisiert die Höhe und Ausrichtung der Menü- und Status-Kopfzeile.

        Input:
            Keine (außer self).

        Was passiert:
            1. Prüft, ob der Player-Only-Modus aktiv ist oder header_host fehlt (bricht vorzeitig ab).
            2. Setzt die Kopfzeilenhöhe fix auf 42 Pixel.
            3. Aktualisiert das Höhenattribut des Flet-Header-Containers.

        Output:
            None: Modifiziert die Header-Höhe direkt.
        """
        if self.player_only_mode or not hasattr(self, "header_host"):
            return
        self.header_bar_height = 42
        self.header_host.height = self.header_bar_height

    def _grid_card_col_value(self) -> int:
        """Berechnet den Flet-ResponsiveRow-Spaltenfaktor (Basis 12) für die gewählte Spaltenanzahl.

        Input:
            Keine (außer self).

        Was passiert:
            1. Ermittelt die konfigurierte Spaltenanzahl (Standard: 3, Minimum: 1).
            2. Teilt die 12 Rasterspalten der ResponsiveRow durch die Spaltenanzahl.
               Für Spalten 1 bis 6:
               - cols in (1, 2, 3, 4, 6) -> 12 // cols (12, 6, 4, 3, 2)
               - cols == 5 -> 2 (ermöglicht 5 bis 6 Karten pro Zeile)
            3. Begrenzt das Ergebnis nach unten auf mindestens 1.

        Output:
            int: Berechneter Spaltenfaktor für Flet-ResponsiveRow (1 bis 12).
        """
        cols = max(1, int(self.cols or 3))
        if cols == 5:
            return 2
        return max(1, 12 // cols)

    def _grid_card_width(self) -> float | None:
        """Berechnet die Zielbreite einzelner Player-Karten basierend auf der verfügbaren Fensterbreite.

        Input:
            Keine (außer self).

        Was passiert:
            1. Gibt None zurück, falls der Player-Only-Modus aktiv ist.
            2. Liest die aktuelle Fensterbreite der Page aus (Fallback: 1400 Pixel).
            3. Zieht horizontales Padding und Zwischenabstände für die Spaltenanzahl ab.
            4. Teilt die verbleibende Breite durch die Spaltenanzahl und begrenzt sie auf mindestens 240 Pixel.

        Output:
            float | None: Zielbreite in Pixeln oder None im Player-Only-Modus.
        """
        if self.player_only_mode:
            return None
        page_width = float(
            getattr(self.page, "width", 0)
            or getattr(self.page, "window_width", 0)
            or 1400
        )
        horizontal_padding = 24
        spacing = 10
        cols = max(1, int(self.cols or 1))
        available_width = max(
            240.0, page_width - horizontal_padding - (spacing * max(0, cols - 1))
        )
        return max(240.0, available_width / cols)

    def _calculate_grid_geometry(self) -> dict[str, Any]:
        """Berechnet die zentrale Geometrie fuer das Player-Grid.

        Die Methode ist der Layout-Einstiegspunkt fuer Viewport, Spalten,
        Abstaende, Header und Download-Panel. Sie setzt keine Kartenwerte,
        sondern liefert eine reproduzierbare Geometriebeschreibung.
        """
        page_width = float(
            getattr(self.page, "width", 0)
            or getattr(self.page, "window_width", 0)
            or getattr(getattr(self.page, "window", None), "width", 0)
            or 1400
        )
        page_height = float(
            getattr(self.page, "height", 0)
            or getattr(self.page, "window_height", 0)
            or getattr(getattr(self.page, "window", None), "height", 0)
            or 900
        )
        cols = max(1, int(self.cols or 1))
        spacing = 0 if getattr(self, "player_only_mode", False) else 10
        horizontal_padding = 0 if getattr(self, "player_only_mode", False) else 24
        viewport_width = max(240.0, page_width - horizontal_padding)
        available_width = max(
            240.0,
            viewport_width - (spacing * max(0, cols - 1)),
        )
        card_width = None if getattr(self, "player_only_mode", False) else max(
            240.0,
            available_width / cols,
        )

        window = getattr(self.page, "window", None)
        is_fullscreen = (
            getattr(window, "full_screen", None) is True
            or getattr(window, "fullscreen", None) is True
        )
        is_player_only = bool(getattr(self, "player_only_mode", False))
        header_height = (
            0.0
            if is_player_only or is_fullscreen
            else float(getattr(self, "header_bar_height", 42) or 42)
        )
        panel_height = (
            0.0
            if is_player_only or is_fullscreen
            else float(getattr(self, "download_panel_total_height", 0) or 0)
        )
        content_spacing = 6.0 if panel_height > 0 else 0.0
        grid_height = max(
            120.0,
            page_height - header_height - panel_height - content_spacing - 8.0,
        ) if not is_player_only and not is_fullscreen else max(120.0, page_height)
        card_height = (
            None
            if card_width is None
            else max(135.0, card_width * 9.0 / 16.0)
        )
        return {
            "cols": cols,
            "spacing": spacing,
            "viewport_width": page_width,
            "viewport_height": page_height,
            "card_width": card_width,
            "card_height": card_height,
            "grid_height": grid_height,
            "header_height": header_height,
            "panel_height": panel_height,
        }

    def _reflow_grid_layout(self, update_controls: bool = False) -> dict[str, Any]:
        """Fuehrt Update des Panels, Grid-Geometrie und Karten synchron aus."""
        self._update_download_panel_height()
        geometry = self._calculate_grid_geometry()
        self._apply_grid_layout_settings(geometry)
        self._refresh_grid_layout(update_controls=update_controls)
        grid_target = getattr(self, "grid_scroll", self.grid)
        grid_target.height = geometry["grid_height"]
        if hasattr(self, "grid"):
            self.grid.runs_count = geometry["cols"]
            self.grid.spacing = geometry["spacing"]
            self.grid.run_spacing = geometry["spacing"]
            self.grid.child_aspect_ratio = 16 / 9
        return geometry

    def _apply_grid_layout_settings(self, geometry: dict[str, Any] | None = None):
        """Wendet Spaltenbreiten, Abstände und Spaltenwerte auf alle aktiven Player-Karten an.

        Input:
            Keine (außer self).

        Was passiert:
            1. Setzt die Zwischenabstände (spacing/run_spacing) des Grids (0 bei Player-Only, sonst 10).
            2. Berechnet Spaltenfaktor und Zielbreite über _grid_card_col_value() und _grid_card_width().
            3. Weist jedem aktiven Player-Karten-Control in self.entries die neuen Werte fehlertolerant zu.

        Output:
            None: Passt die Dimensionen aller Karten-Controls direkt an.
        """
        geometry = geometry or self._calculate_grid_geometry()
        spacing = int(geometry["spacing"])
        self.grid.spacing = spacing
        self.grid.run_spacing = spacing
        col_value = self._grid_card_col_value()
        card_width = geometry["card_width"]
        card_height = geometry["card_height"]
        for entry in self.entries:
            card = entry.get("card")
            if card is not None:
                try:
                    card.col = col_value
                except Exception:
                    pass
                try:
                    card.width = card_width
                except Exception:
                    pass
                try:
                    card.height = card_height
                except Exception:
                    pass
                if hasattr(self, "_scale_player_card_controls") and card_width:
                    try:
                        self._scale_player_card_controls(card, card_width)
                    except Exception:
                        pass

    def _refresh_grid_layout(self, update_controls: bool = False) -> None:
        """Synchronisiert die Control-Liste des Grids mit den intern verwalteten Playereinträgen.

        Input:
            update_controls (bool, optional): Gibt an, ob betroffene Grid-Controls explizit aktualisiert werden sollen. Standard ist False.

        Was passiert:
            1. Vergleicht die Anzahl der Controls im Grid mit self.entries und gleicht sie bei Abweichung ab.
            2. Weist die Karten der aktiven Einträge self.grid.controls zu.
            3. Ruft optional update() für grid, grid_scroll, grid_host und grid_area auf.

        Output:
            None: Synchronisiert die Grid-Elemente.
        """
        self._sync_grid_membership()
        if update_controls:
            for control_name in ("grid", "grid_scroll", "grid_host", "grid_area"):
                control = getattr(self, control_name, None)
                update = getattr(control, "update", None)
                if callable(update):
                    try:
                        update()
                    except Exception:
                        pass

    def _sync_grid_membership(self) -> None:
        """Synchronisiert die sichtbaren Karten strikt aus ``self.entries``.

        ``entries`` ist der PlayerGrid-Membership-Owner. Einzelne Add-/Remove-
        Pfade dürfen die Flet-Control-Liste nicht unabhängig davon pflegen;
        dadurch bleiben Reihenfolge, Left-Shift und Reflow deterministisch.
        """
        try:
            self.grid.controls = [
                entry["card"]
                for entry in self.entries
                if entry.get("card") is not None
            ]
        except Exception:
            return

    def _update_grid_height(self):
        """Berechnet die verbleibende Höhe für den Player-Bereich abzüglich Header und Download-Panel.

        Input:
            Keine (außer self).

        Was passiert:
            1. Aktualisiert die Download-Panel-Höhe via _update_download_panel_height().
            2. Prüft Vollbildmodus oder Player-Only-Modus und weist bei Bedarf die volle Höhe zu.
            3. Zieht von der Gesamtfeldhöhe Header-Höhe, Padding, Panel-Höhe und Spacing ab.
            4. Setzt die Höhe der Grid-Scroll-Komponente auf mindestens 120 Pixel.

        Output:
            None: Aktualisiert die Höhe des Grid-Containers.
        """
        self._reflow_grid_layout(update_controls=True)

    def _update_download_panel_height(self):
        """Berechnet und aktualisiert die Höhe des Download-Panels je nach Ein-/Ausklappzustand und Job-Anzahl.

        Input:
            Keine (außer self).

        Was passiert:
            1. Aktualisiert den Umschalt-Button via _refresh_download_panel_toggle_button().
            2. Blendet das Panel vollständig aus, wenn es eingeklappt ist oder Vollbild aktiv ist.
            3. Ermittelt thread-sicher die sichtbaren aktiven Downloads (ohne Live-Cache-Jobs).
            4. Berechnet die kompakte Zielhöhe basierend auf Zeilenanzahl und Panel-Kopfzeile.

        Output:
            None: Passt Sichtbarkeit und Höhe des Download-Panels an.
        """
        self._refresh_download_panel_toggle_button()
        collapsed = bool(getattr(self, "download_panel_collapsed", False))
        window = getattr(self.page, "window", None)
        is_fs = (
            getattr(window, "full_screen", None) is True
            or getattr(window, "fullscreen", None) is True
        )
        if hasattr(self, "download_panel_body") and self.download_panel_body:
            self.download_panel_body.visible = not (collapsed or is_fs)
        if collapsed or is_fs:
            if hasattr(self, "download_panel") and self.download_panel:
                self.download_panel.visible = False
            self.download_panel_total_height = 0
            return

        if hasattr(self, "download_panel") and self.download_panel:
            self.download_panel.visible = True
        with (self.__dict__.get("_download_state_lock") or self.__dict__.setdefault("_download_state_lock", threading.RLock())):
            active_snapshot = list(self.active_downloads)
        visible_active = self._visible_download_jobs(active_snapshot)
        max_rows = int(getattr(self, "download_footer_max_rows", 8) or 8)
        row_height = int(getattr(self, "download_row_height", 24) or 24)
        header_height = int(getattr(self, "download_panel_header_height", 24) or 24)
        table_header_height = int(getattr(self, "download_table_header_height", 26))
        body_padding = int(getattr(self, "download_panel_body_padding", 16))
        visible_rows = max(1, min(max_rows, len(visible_active)))
        panel_height = header_height + table_header_height + (visible_rows * row_height) + body_padding
        self.download_panel_expanded_height = panel_height
        self.download_panel_expanded_count = len(visible_active)
        self.download_panel_total_height = panel_height
        if hasattr(self, "download_panel") and self.download_panel:
            self.download_panel.height = panel_height
        if hasattr(self, "download_panel_body") and self.download_panel_body:
            self.download_panel_body.height = max(0, panel_height - header_height)

    def _refresh_download_panel_toggle_button(self):
        """Aktualisiert Text und Pfeilsymbol der Ein-/Ausklapp-Schaltfläche des Download-Bereichs.

        Input:
            Keine (außer self).

        Was passiert:
            1. Prüft die Existenz des download_panel_toggle_button Controls.
            2. Liest den Zustand von download_panel_collapsed aus.
            3. Weist passenden Text ('Ausklappen' / 'Einklappen'), Icon (Pfeil hoch / runter) und Tooltip zu.

        Output:
            None: Aktualisiert die visuelle Darstellung des Toggle-Buttons.
        """
        if not hasattr(self, "download_panel_toggle_button") or not self.download_panel_toggle_button:
            return
        collapsed = bool(getattr(self, "download_panel_collapsed", False))
        label = "Ausklappen" if collapsed else "Einklappen"
        icon = ft.Icons.KEYBOARD_ARROW_UP if collapsed else ft.Icons.KEYBOARD_ARROW_DOWN
        self.download_panel_toggle_button.content = ft.Row(
            spacing=2,
            tight=True,
            controls=[
                ft.Text(label, size=10),
                ft.Icon(icon, size=12),
            ],
        )
        self.download_panel_toggle_button.tooltip = (
            "Downloadbereich öffnen" if collapsed else "Downloadbereich einklappen"
        )

    def toggle_download_panel(self, _=None):
        """Schaltet das Download-Panel zwischen ein- und ausgeklapptem Zustand um.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Invertiert das Flag download_panel_collapsed.
            2. Persistiert den neuen Zustand in den App-Settings via _save_app_settings().
            3. Berechnet die Grid-Höhe neu über _update_grid_height().
            4. Führt ein page.update() zur Anzeige-Aktualisierung durch.

        Output:
            None: Schaltet das Panel um und stößt das Rendering an.
        """
        self.download_panel_collapsed = not self.download_panel_collapsed
        self._save_app_settings(download_panel_collapsed=self.download_panel_collapsed)
        self._update_grid_height()
        self.page.update()

    def set_cols(self, value: int):
        """Setzt die Spaltenanzahl des Grids, passt Layouts an und speichert die Einstellung.

        Input:
            value (int): Neue Spaltenanzahl für das Video-Grid.

        Was passiert:
            1. Sichert die Steuerungszustände der aktiven Player.
            2. Aktualisiert self.cols, das Spalten-Dropdown und zugehörige Text-Controls.
            3. Setzt runs_count am Grid und wendet Spalteneinstellungen auf alle Karten an.
            4. Aktualisiert Layout, Höhen, persistiert die Spaltenanzahl und setzt die Statusmeldung.

        Output:
            None: Konfiguriert das neue Spaltenraster.
        """
        self._capture_player_control_states()
        self.cols = value
        self.cols_dropdown.value = str(value)
        cols_val = getattr(self, "cols_val_text", None)
        if cols_val is not None:
            cols_val.value = f"⊞ {value} Spalten"
        self.grid.runs_count = value
        self._reflow_grid_layout(update_controls=True)
        self._save_app_settings(cols=self.cols)
        self.status.value = f"Layout: {self.cols} Spalten"
        self.page.update()

    def on_cols_dropdown_change(self, e: ft.ControlEvent):
        """Behandelt Benutzereingaben über das Spaltenauswahl-Dropdown.

        Input:
            e (ft.ControlEvent): Flet-Ereignis des Dropdown-Menüs mit den neuen Auswahldaten.

        Was passiert:
            1. Extrahiert den Rohwert aus den Eventdaten oder dem Event-Control.
            2. Validiert und konvertiert den Wert in eine Ganzzahl (bricht bei Konvertierungsfehlern ab).
            3. Ruft set_cols() mit der ausgewählten Spaltenanzahl auf.

        Output:
            None: Leitet den validierten Wert an set_cols weiter.
        """
        raw_value = (
            e.data
            if getattr(e, "data", None) is not None
            else getattr(e.control, "value", None)
        )
        if raw_value is None:
            return
        try:
            value = int(raw_value)
        except (TypeError, ValueError):
            return
        self.set_cols(value)

    def _show_dialog(self, dlg: ft.AlertDialog):
        """Öffnet einen modalen Flet-Dialog und registriert ihn als aktiven Dialog.

        Input:
            dlg (ft.AlertDialog): Der anzuzeigende modale Flet-Dialog.

        Was passiert:
            1. Speichert dlg in self._active_dialog.
            2. Versucht den Dialog über self.page.show_dialog() modern zu öffnen.
            3. Nutzt bei Bedarf Fallback über dlg.open = True und page.update().

        Output:
            None: Zeigt den Dialog auf der Page an.
        """
        pending = self.__dict__.setdefault("_pending_dialogs", [])
        current = getattr(self, "_active_dialog", None)
        if current is not None and current is not dlg:
            # K-2: Nicht über einen offenen modalen Dialog drüberlegen, sondern einreihen.
            if dlg not in pending:
                pending.append(dlg)
            return
        self._active_dialog = dlg
        opened = False
        try:
            self.page.show_dialog(dlg)
            opened = True
        except Exception:
            try:
                dlg.open = True
                self.page.update()
                opened = True
            except Exception as exc:
                append_runtime_log(
                    "system_resilience", "show_dialog_failed", error=str(exc)
                )
        if not opened:
            # Verwaisten Dialog-Zustand nicht stehen lassen (blockiert sonst den Refresh-Loop).
            self._active_dialog = None

    def _close_dialog(self, _=None):
        """Schließt den aktuell aktiven Flet-Dialog und setzt abhängige Eingabefelder zurück.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Liest und dereferenziert self._active_dialog (bricht vorzeitig ab, falls kein Dialog aktiv).
            2. Versucht self.page.pop_dialog() oder setzt dlg.open = False mit anschließendem Update.
            3. Bereinigt etwaige temporäre Attribute des Download-Dialogs (Source, Metadaten).
            4. Öffnet den nächsten eingereihten Dialog (Dialog-Queue).

        Output:
            None: Schließt den modalen Dialog und bereinigt Dialogzustände.
        """
        dlg = self._active_dialog
        self._active_dialog = None
        if not dlg:
            return
        try:
            self.page.pop_dialog()
        except Exception:
            try:
                dlg.open = False
                dlg.update()
            except Exception:
                pass
        try:
            self.page.update()
        except Exception:
            pass
        if dlg is getattr(self, "download_dialog", None):
            self.download_dialog_source = None
            self.download_dialog_room_metadata = None
            self.download_dialog_original_source = None
        pending = self.__dict__.get("_pending_dialogs") or []
        if pending:
            self._show_dialog(pending.pop(0))

    def _configure_window_close_handling(self):
        """Konfiguriert den Flet-Fenster-Event-Handler zum geordneten Schließen und Abfangen von Close-Events.

        Input:
            Keine (außer self).

        Was passiert:
            1. Prüft, ob das Fensterobjekt existiert und die App nicht im Player-Only-Modus läuft.
            2. Setzt window.prevent_close auf True, um unkontrolliertes Schließen durch das OS zu verhindern.
            3. Bindet self._on_window_event als zentralen Event-Handler an window.on_event.

        Output:
            None: Aktiviert den Fensterschließ-Schutz.
        """
        window = getattr(self.page, "window", None)
        if window is None or self.player_only_mode:
            return
        try:
            window.prevent_close = True
            window.on_event = self._on_window_event
        except Exception:
            pass

    def _is_close_event(self, event) -> bool:
        """Prüft, ob ein empfangenes Fensterereignis eine Schließanforderung des Nutzers darstellt.

        Input:
            event (Any): Flet-Fensterereignisobjekt.

        Was passiert:
            1. Liest 'type' und 'data' aus dem Event fehlertolerant als Kleinbuchstaben-Strings aus.
            2. Prüft, ob der Typ auf 'close' endet oder data 'close' bzw. 'close-requested' entspricht.

        Output:
            bool: True, wenn es sich um ein Schließereignis handelt, andernfalls False.
        """
        event_type = str(getattr(event, "type", "") or "").lower()
        event_data = str(getattr(event, "data", "") or "").lower()
        return event_type.endswith("close") or event_data in {
            "close",
            "close-requested",
        }

    def _is_drop_event(self, event) -> bool:
        """Prüft, ob es sich um ein Datei- oder URL-Drop-Ereignis handelt.

        Input:
            event (Any): Flet-Fensterereignisobjekt.

        Was passiert:
            1. Liest 'type' und 'data' des Events aus.
            2. Sucht nach 'drop' oder 'drag' in Typ oder Daten oder prüft auf das Attribut 'files'.

        Output:
            bool: True, wenn Drag-and-Drop-Daten vorliegen, andernfalls False.
        """
        event_type = str(getattr(event, "type", "") or "").lower()
        event_data = str(getattr(event, "data", "") or "").lower()
        return (
            "drop" in event_type
            or "drag" in event_type
            or "drop" in event_data
            or hasattr(event, "files")
        )

    def _is_minimize_event(self, event) -> bool:
        """Prüft, ob es sich um ein Fensterminimierungs-Ereignis handelt.

        Input:
            event (Any): Flet-Fensterereignisobjekt.

        Was passiert:
            1. Liest 'type' und 'data' aus dem Event fehlertolerant als Kleinbuchstaben-Strings aus.
            2. Prüft, ob 'minimize' in type oder data enthalten ist.

        Output:
            bool: True, wenn das Fenster minimiert wurde, andernfalls False.
        """
        event_type = str(getattr(event, "type", "") or "").lower()
        event_data = str(getattr(event, "data", "") or "").lower()
        return "minimize" in event_type or "minimize" in event_data

    def _is_restore_event(self, event) -> bool:
        """Prüft, ob es sich um ein Wiederherstellungs-/Entminimierungs-Ereignis handelt.

        Input:
            event (Any): Flet-Fensterereignisobjekt.

        Was passiert:
            1. Liest 'type' und 'data' aus dem Event fehlertolerant als Kleinbuchstaben-Strings aus.
            2. Erkennt 'restore' sowie einen Fokusgewinn nach Minimierung.

        Output:
            bool: True, wenn das Fenster wiederhergestellt wurde, andernfalls False.
        """
        event_type = str(getattr(event, "type", "") or "").lower()
        event_data = str(getattr(event, "data", "") or "").lower()
        if "restore" in event_type or "restore" in event_data:
            return True
        return bool(getattr(self, "_window_minimized", False)) and (
            event_type == "focus"
            or event_type.endswith(".focus")
            or event_data == "focus"
        )

    def _extract_dropped_sources(self, raw_data: Any) -> list[str]:
        """Extrahiert saubere Dateipfade oder URLs aus verschiedenen Drop-Datenformaten.

        Input:
            raw_data (Any): Rohdaten des Drop-Events (Liste, String, JSON-String oder Objekt mit files/data).

        Was passiert:
            1. Normalisiert die Rohdaten in eine flache Item-Liste (prüft Attribute wie files, data, path, name).
            2. Parst JSON-Arrays und trennt mehrzeilige Eingabestrings in einzelne Pfade auf.
            3. Bereinigt Leerzeichen und Anführungszeichen.
            4. Dedupliziert die extrahierten Quellen unter strikter Beibehaltung der Reihenfolge.

        Output:
            list[str]: Bereinigte und deduplizierte Liste von Dateipfaden oder URLs.
        """
        if not raw_data:
            return []
        items_to_process: list[Any] = []
        if isinstance(raw_data, list):
            items_to_process.extend(raw_data)
        elif hasattr(raw_data, "files") and getattr(raw_data, "files"):
            files_attr = getattr(raw_data, "files")
            if isinstance(files_attr, list):
                items_to_process.extend(files_attr)
            else:
                items_to_process.append(files_attr)
        elif hasattr(raw_data, "data") and getattr(raw_data, "data"):
            data_attr = getattr(raw_data, "data")
            if isinstance(data_attr, list):
                items_to_process.extend(data_attr)
            elif isinstance(data_attr, str):
                items_to_process.append(data_attr)
        elif isinstance(raw_data, str):
            items_to_process.append(raw_data)

        result: list[str] = []
        for item in items_to_process:
            if hasattr(item, "path") and getattr(item, "path"):
                val = str(getattr(item, "path")).strip()
                if val:
                    result.append(val)
                continue
            if hasattr(item, "name") and getattr(item, "name") and not isinstance(item, str):
                val = str(getattr(item, "name")).strip()
                if val:
                    result.append(val)
                continue
            item_str = str(item).strip()
            if not item_str:
                continue
            # Versuche JSON-Array-Parsing (z.B. '["C:/path/file.mp4"]')
            if item_str.startswith("[") and item_str.endswith("]"):
                try:
                    parsed_list = json.loads(item_str)
                    if isinstance(parsed_list, list):
                        for sub in parsed_list:
                            sub_clean = str(sub).strip().strip("\"'")
                            if sub_clean:
                                result.append(sub_clean)
                        continue
                except Exception:
                    pass
            # Zeilenweise Aufteilung (mehrere Dateien via Drag & Drop)
            lines = [line.strip().strip("\"'") for line in item_str.splitlines() if line.strip()]
            for line in lines:
                if line:
                    result.append(line)

        # Deduplizieren unter Beibehaltung der Reihenfolge
        seen: set[str] = set()
        deduped: list[str] = []
        for src in result:
            if src not in seen:
                seen.add(src)
                deduped.append(src)
        return deduped

    def handle_dropped_sources(self, raw_sources: Any) -> list[str]:
        """Nimmt gedroppte Dateien oder URLs entgegen und fügt sie dem Player hinzu.

        Input:
            raw_sources (Any): Rohdaten des Drag-and-Drop-Ereignisses.

        Was passiert:
            1. Extrahiert bereinigte Quellen über _extract_dropped_sources().
            2. Übergibt gefundene Quellen an self.add_sources().
            3. Aktualisiert den UI-Status mit der Anzahl hinzugefügter Quellen und stößt page.update() an.

        Output:
            list[str]: Liste der erfolgreich übergebenen Quellen-Strings.
        """
        extracted = self._extract_dropped_sources(raw_sources)
        if not extracted:
            return []
        self.add_sources(extracted)
        if hasattr(self, "status") and self.status:
            self.status.value = f"{len(extracted)} Quelle(n) via Drag & Drop hinzugefügt."
        if hasattr(self, "page") and self.page:
            try:
                self.page.update()
            except Exception:
                pass
        return extracted

    async def _on_window_event(self, event):
        """Zentraler Event-Handler für Flet-Fensterereignisse wie Schließen, Drag-and-Drop oder Minimieren.

        Input:
            event (Any): Flet-Fensterereignis.

        Was passiert:
            1. Prüft über _is_close_event(), ob das Fenster geschlossen werden soll.
            2. Löst bei Schließanforderung await self.close_window(event) aus.
            3. Prüft über _is_drop_event(), ob Dateien/Links abgelegt wurden, und übergibt sie an handle_dropped_sources().
            4. Prüft über _is_minimize_event(), ob das Fenster minimiert wurde, und pausiert die Wiedergabe zur Ressourcenschonung.
            5. Prüft über _is_restore_event(), ob das Fenster wiederhergestellt wurde, und setzt zuvor pausierte Player fort.

        Output:
            None: Delegiert das Ereignis an den entsprechenden Sub-Handler.
        """
        if self._is_close_event(event):
            await self.close_window(event)
        elif self._is_drop_event(event):
            self.handle_dropped_sources(event)
        elif self._is_minimize_event(event):
            self._handle_window_minimized()
        elif self._is_restore_event(event):
            event_type = getattr(event, "type", None)
            trigger = getattr(event_type, "value", event_type)
            self._handle_window_restored(
                str(trigger or getattr(event, "data", "") or "").lower()
            )

    def _handle_window_minimized(self) -> None:
        """Pausiert aktiv wiedergebende Player bei Fensterminimierung zur Bandbreiten- und CPU-Schonung.

        Input:
            None.

        Was passiert:
            1. Prüft, ob pause_on_minimize in den Einstellungen aktiviert ist (Standard: True).
            2. Falls nicht aktiviert, erfolgt ein vorzeitiger Abbruch ohne Pausierung.
            3. Setzt den Minimierungszustand, bricht laufende Reconnects ab und pausiert die Statusüberwachung.
            4. Markiert aktive Player als 'minimized_paused' und pausiert sie asynchron.
            5. Aktive Hintergrund-Aufnahmen/Downloads (active_downloads) laufen unbeeinflusst weiter.

        Output:
            None.
        """
        pause_enabled = True
        if hasattr(self, "app_settings") and isinstance(self.app_settings, dict):
            pause_enabled = bool(self.app_settings.get("pause_on_minimize", True))
        if not pause_enabled:
            return

        if getattr(self, "is_minimized_paused", False):
            return
        self.is_minimized_paused = True
        self._window_restore_in_progress = False
        if not getattr(self, "_exit_state_hook_registered", False):
            self._exit_state_hook_registered = True
            atexit.register(self._log_exit_state)

        self._window_minimized = True
        entries = getattr(self, "entries", None) or []
        cancel_reconnect = getattr(self, "_cancel_player_reconnect_tasks", None)
        for entry in entries:
            state = entry.get("player_state") if isinstance(entry, dict) else None
            entry_id = entry.get("id") if isinstance(entry, dict) else None
            if entry_id is not None and callable(cancel_reconnect):
                cancel_reconnect(entry_id)
            stream_status = entry.get("stream_status") if isinstance(entry, dict) else None
            if isinstance(stream_status, dict) and stream_status.get("check_running"):
                stream_status["check_running"] = False
                if stream_status.get("reconnect_attempts"):
                    stream_status["next_reconnect_at"] = datetime.now()
            is_playing = bool(state.get("playing", False)) if isinstance(state, dict) else False
            if is_playing:
                entry["minimized_paused"] = True
                if isinstance(state, dict):
                    state["playing"] = False
                video = entry.get("video")
                if video is not None:
                    try:
                        if hasattr(self, "page") and self.page and hasattr(self.page, "run_task"):
                            self.page.run_task(self._safe_video_pause, video)
                        elif hasattr(self, "_safe_video_pause"):
                            res = self._safe_video_pause(video)
                            if inspect.isawaitable(res):
                                asyncio.create_task(res)
                    except Exception:
                        pass
        append_runtime_log(
            "window_event",
            "minimized",
            action="pause_active_players",
            grid_id=id(self),
            page_id=id(self.page) if getattr(self, "page", None) is not None else None,
        )

    def _handle_window_restored(self, trigger: str = "restore") -> None:
        """Setzt zuvor durch Fensterminimierung pausierte Player wieder fort.

        Input:
            trigger (str): Auslösendes Fensterereignis.

        Was passiert:
            1. Iteriert durch alle Kacheln in self.entries.
            2. Falls 'minimized_paused' gesetzt war, wird das Flag entfernt und die Wiedergabe
               über _safe_video_play wieder aufgenommen.

        Output:
            None.
        """
        if getattr(self, "_window_restore_in_progress", False):
            return
        has_entry_pause = any(
            isinstance(entry, dict) and entry.get("minimized_paused")
            for entry in (getattr(self, "entries", None) or [])
        )
        if not getattr(self, "is_minimized_paused", False) and not has_entry_pause:
            return
        self._window_restore_in_progress = True
        self.is_minimized_paused = False
        self._window_minimized = False
        entries = getattr(self, "entries", None) or []
        for entry in entries:
            if isinstance(entry, dict) and entry.pop("minimized_paused", False):
                state = entry.get("player_state")
                if isinstance(state, dict):
                    # Do not advertise playback before the bridge confirms
                    # that play() succeeded.
                    state["playing"] = False
                video = entry.get("video")
                if video is not None:
                    try:
                        if hasattr(self, "page") and self.page and hasattr(self.page, "run_task"):
                            play_fn = getattr(self, "_safe_video_play", None)
                            if inspect.iscoroutinefunction(play_fn):
                                self.page.run_task(
                                    self._resume_minimized_player, entry
                                )
                            elif callable(play_fn):
                                result = play_fn(video)
                                if result is not False and isinstance(state, dict):
                                    state["playing"] = True
                        elif hasattr(self, "_safe_video_play"):
                            res = self._safe_video_play(video)
                            if inspect.isawaitable(res):
                                asyncio.create_task(
                                    self._resume_minimized_player(entry)
                                )
                            elif res is not False and isinstance(state, dict):
                                state["playing"] = True
                    except Exception:
                        pass
        append_runtime_log(
            "window_event",
            "restored",
            action="resume_minimized_players",
            trigger=trigger,
            grid_id=id(self),
            page_id=id(self.page) if getattr(self, "page", None) is not None else None,
        )

    def _log_exit_state(self) -> None:
        """Protokolliert den letzten Download- und Fenstermodus beim Prozessende."""
        try:
            append_runtime_log(
                "window_event",
                "process_exit_state",
                active_downloads=len(getattr(self, "active_downloads", {}) or {}),
                is_minimized=bool(getattr(self, "is_minimized_paused", False)),
                grid_id=id(self),
            )
        except Exception:
            pass

    async def _resume_minimized_player(self, entry: dict[str, Any]) -> None:
        """Setzt einen minimierten Player fort und bestätigt den Zustand erst nach play()."""
        session = self._get_player_session(entry) if hasattr(self, "_get_player_session") else None
        if session is not None:
            try:
                res = await session.set_playing(True)
            except Exception:
                res = False
            state = entry.get("player_state")
            if isinstance(state, dict):
                state["playing"] = bool(res)
            return

        video = entry.get("video")
        if video is None:
            return
        try:
            result = self._safe_video_play(video)
            if inspect.isawaitable(result):
                result = await result
            state = entry.get("player_state")
            if isinstance(state, dict):
                state["playing"] = result is not False
        except Exception:
            state = entry.get("player_state")
            if isinstance(state, dict):
                state["playing"] = False

    def _is_visible_download_job(self, job: dict[str, Any]) -> bool:
        """Prüft, ob ein Download-Job in der Benutzeroberfläche sichtbar dargestellt werden soll.

        Input:
            job (dict[str, Any]): Download-Job-Dictionary mit Status- und Metadaten.

        Was passiert:
            1. Prüft das Kennzeichen 'is_live_cache' im Job-Dictionary.
            2. Schließt interne Hintergrund-Live-Cache-Jobs von der sichtbaren UI-Liste aus.

        Output:
            bool: True für reguläre Benutzerdownloads, False für interne Live-Cache-Jobs.
        """
        return not bool(job.get("is_live_cache"))

    def _visible_download_jobs(self, jobs: list[dict]) -> list[dict]:
        """Filtert eine Liste von Download-Jobs auf diejenigen, die in der UI angezeigt werden sollen.

        Input:
            jobs (list[dict]): Liste aller vorliegenden Download-Job-Dictionaries.

        Was passiert:
            1. Iteriert über alle Jobs der übergebenen Liste.
            2. Filtert Jobs anhand von _is_visible_download_job().

        Output:
            list[dict]: Gefilterte Liste mit ausschließlich für den Benutzer sichtbaren Jobs.
        """
        return [job for job in jobs if self._is_visible_download_job(job)]

    def _stop_running_downloads(self, include_live_cache: bool = False) -> int:
        """Beendet laufende Download-Prozesse asynchron und nicht-blockierend in separaten Threads.

        Input:
            include_live_cache (bool, optional): Bestimmt, ob auch interne Live-Cache-Jobs gestoppt werden sollen. Standard ist False.

        Was passiert:
            1. Ermittelt unter Locks alle aktiven Downloads ohne Exit-Code.
            2. Markiert die Jobs mit 'stop_requested' = True.
            3. Startet für jeden Job einen Hintergrund-Daemon-Thread mit _terminate_process_tree().
            4. Aktualisiert den Download-Status über _update_download_states().

        Output:
            int: Anzahl der zum Beenden angewiesenen Download-Jobs.
        """
        with (self.__dict__.get("_download_state_lock") or self.__dict__.setdefault("_download_state_lock", threading.RLock())):
            running_jobs = [
                x
                for x in list(self.active_downloads)
                if x.get("returncode") is None
                and (include_live_cache or self._is_visible_download_job(x))
            ]
            to_stop = []
            for job in running_jobs:
                if not job.get("stop_requested"):
                    job["stop_requested"] = True
                    to_stop.append(job)

            if not hasattr(self, "_termination_threads") or self._termination_threads is None:
                self._termination_threads = []
            else:
                self._termination_threads = [t for t in self._termination_threads if t.is_alive()]

            for job in to_stop:
                proc = job.get("process")
                if proc is not None:
                    thread = threading.Thread(
                        target=self._terminate_process_tree,
                        args=(proc,),
                        daemon=True,
                    )
                    thread.start()
                    self._termination_threads.append(thread)
        self._update_download_states()
        return len(running_jobs)

    def _remove_entry_from_layout(self, entry_id: int) -> dict[str, Any] | None:
        """Entfernt einen Playereintrag aus dem Layout via sequentiellen Links-Shift.

        Input:
            entry_id (int): Eindeutige ID des zu entfernenden Player-Eintrags.

        Was passiert:
            1. Sucht den Index des Eintrags mit entry_id in self.entries (bricht ab, falls nicht gefunden).
            2. Stoppt die Videowiedergabe und leert die Playlist des betroffenen Video-Controls.
            3. Entfernt den Eintrag aus self.entries und das Control aus self.grid.controls (sequentieller Links-Shift).
            4. Aktualisiert self.sources, wendet Grid-Layout an, passt Höhen an und synchronisiert das Dateimenü.

        Output:
            dict[str, Any] | None: Gibt nach Abschluss None zurück.
        """
        removed_index = next(
            (
                index
                for index, item in enumerate(self.entries)
                if item["id"] == entry_id
            ),
            None,
        )
        if removed_index is None:
            return None
        entry = self.entries[removed_index]
        session = entry.get("session")
        if session is not None:
            dispose = getattr(session, "dispose", None)
            if callable(dispose):
                dispose()
        else:
            try:
                entry["video"].autoplay = False
                entry["video"].playlist = []
            except Exception:
                pass
        # Sequentieller Links-Shift (FA-PL-04, FA-PL-05):
        # Element an removed_index entfernen. Alle nachfolgenden Einträge rücken
        # sequentiell um eine Position nach links auf und behalten ihre Identität/Quelle.
        self.entries.pop(removed_index)
        if getattr(self, "active_player_id", None) == entry_id:
            remaining = getattr(self, "entries", []) or []
            if removed_index < len(remaining):
                self.active_player_id = remaining[removed_index].get("id")
            elif remaining:
                self.active_player_id = remaining[-1].get("id")
            else:
                self.active_player_id = None
        refresh_active = getattr(self, "_refresh_active_player_badges", None)
        if callable(refresh_active):
            refresh_active()
        self._sync_grid_membership()
        try:
            self.sources.remove(entry["src"])
        except ValueError:
            pass
        self._reflow_grid_layout(update_controls=True)
        self.status.value = f"{len(self.grid.controls)} Player geladen."
        self._refresh_file_menu()
        self._sync_active_players_file()
        return None

    async def _destroy_window(self):
        """Zerstört das Flet-Fenster und beendet die Applikation vollständig.

        Input:
            Keine (außer self).

        Was passiert:
            1. Sucht nach Methoden 'destroy' oder 'close' auf dem window-Objekt der Page.
            2. Führt die gefundene Methode aus (behandelt synchrone und awaitable Rückgaben).
            3. Fällt bei Bedarf auf page.window_destroy() zurück.

        Output:
            None: Schließt das Fenster auf Betriebssystemebene.
        """
        window = getattr(self.page, "window", None)
        if window is not None:
            destroy = getattr(window, "destroy", None)
            if callable(destroy):
                result = destroy()
                if inspect.isawaitable(result):
                    await result
                return
            close = getattr(window, "close", None)
            if callable(close):
                result = close()
                if inspect.isawaitable(result):
                    await result
                return
        page_window_destroy = getattr(self.page, "window_destroy", None)
        if callable(page_window_destroy):
            result = page_window_destroy()
            if inspect.isawaitable(result):
                await result

    async def close_window(self, _=None):
        """Führt den Schließvorgang aus, sichert Session-Quellen und fragt ungespeicherte Aufnahmen ab.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Setzt das Flag _shutdown_started auf True und speichert aktuelle Session-Quellen via save_session_sources().
            2. Persistiert die Laufzeiteinstellungen über _persist_runtime_settings().
            3. Prüft auf laufende Auto-Record-Aufnahmen: Bestätigte werden stumm behalten, unbestätigte führen zum Auswahldialog.
            4. Übergibt bei freigegebener Schließung an _finish_closing_window().

        Output:
            None: Leitet das Schließen ein oder zeigt einen Bestätigungsdialog an.
        """
        if getattr(self, "_shutdown_started", False):
            return
        self._shutdown_started = True
        append_runtime_log(
            "system_resilience",
            "close_window_started",
            active_dialog=type(getattr(self, "_active_dialog", None)).__name__
            if getattr(self, "_active_dialog", None) is not None
            else None,
        )
        # A close request takes precedence over an unrelated modal dialog.
        # Otherwise the recording decision dialog can remain queued behind a
        # dialog that is no longer reachable while the window is unresponsive.
        self.__dict__.setdefault("_pending_dialogs", []).clear()
        if getattr(self, "_active_dialog", None) is not None:
            self._close_dialog()
        srcs = [e.get("original_src") or e.get("src") for e in self.entries if e.get("original_src") or e.get("src")]
        srcs = [s for s in srcs if s]
        try:
            from src.runtime.settings import save_session_sources
            save_session_sources(srcs)
        except Exception as exc:
            append_runtime_log(
                "system_resilience",
                "close_window_save_session_sources_failed",
                error=str(exc),
            )
        self._persist_runtime_settings()

        pending = self._active_auto_record_entries()
        append_runtime_log(
            "system_resilience",
            "close_window_pending_recordings",
            count=len(pending),
        )
        confirmed = [
            (entry, job)
            for entry, job in pending
            if entry.get("auto_keep_confirmed") or entry.get("auto_record_confirmed")
        ]
        undecided = [
            (entry, job)
            for entry, job in pending
            if not (entry.get("auto_keep_confirmed") or entry.get("auto_record_confirmed"))
        ]
        if confirmed:
            run_task = getattr(self.page, "run_task", None)
            if not callable(run_task):
                self.status.value = (
                    "Bestätigte Aufnahmen konnten nicht verarbeitet werden: "
                    "kein asynchroner Dispatcher verfügbar."
                )
                self._render_close_error_status()
                self._shutdown_started = False
                return
            try:
                run_task(
                    self._finalize_confirmed_recordings_then_continue_closing,
                    confirmed,
                    undecided,
                )
            except Exception as exc:
                append_runtime_log(
                    "system_resilience",
                    "close_window_schedule_confirmed_recordings_failed",
                    error=str(exc),
                )
                self.status.value = (
                    "Bestätigte Aufnahmen konnten nicht asynchron verarbeitet werden."
                )
                self._render_close_error_status()
                self._shutdown_started = False
            return

        if undecided:
            self._prompt_close_with_active_recordings(undecided)
            return

        await self._finish_closing_window()

    async def _finalize_confirmed_recordings_then_continue_closing(
        self,
        confirmed: list[tuple[dict, dict]],
        undecided: list[tuple[dict, dict]],
    ) -> None:
        """Finalisiert bestätigte Aufnahmen asynchron, bevor das Schließen fortgesetzt wird."""
        try:
            all_succeeded = True
            for entry, job in confirmed:
                if not await self._keep_or_delete_pending_recording_async(
                    entry, job, "keep"
                ):
                    all_succeeded = False
        except Exception as exc:
            append_runtime_log(
                "system_resilience",
                "close_window_keep_pending_recording_failed",
                error=str(exc),
            )
            self.status.value = (
                "Bestätigte Aufnahmen konnten nicht asynchron verarbeitet werden."
            )
            self._render_close_error_status()
            self._shutdown_started = False
            return

        if not all_succeeded:
            self._render_close_error_status()
            self._shutdown_started = False
            return

        if undecided:
            self._prompt_close_with_active_recordings(undecided)
            return
        await self._finish_closing_window()

    def _render_close_error_status(self) -> None:
        """Aktualisiert den sichtbaren Fehlerstatus, ohne den Schließablauf fortzusetzen."""
        try:
            update = getattr(self.page, "update", None)
            if callable(update):
                update()
        except Exception:
            pass

    async def _finish_closing_window(self):
        """Beendet Hintergrundprozesse geordnet und schließt das Flet-Fenster ohne Blockieren.

        Input:
            Keine (außer self).

        Was passiert:
            1. Versteckt das Fenster sofort (window.visible = False), um visuelle Latenz zu vermeiden.
            2. Beendet etwaige Roomcards-Subprozesse und stoppt aktive Downloads via _stop_running_downloads().
            3. Beendet alle aktiven Mouflon-Proxies über stop_all_mouflon_proxies().
            4. Wartet kooperativ bis zu 3,0 Sekunden auf Terminierungs-Threads (_join_all).
            5. Ruft abschließend await self._destroy_window() auf.

        Output:
            None: Beendet alle Prozesse und schließt das Fenster endgültig.
        """
        window = getattr(self.page, "window", None)
        if window is not None:
            try:
                window.visible = False
                self.page.update()
            except Exception:
                pass

        roomcards_process = getattr(self, "_roomcards_process", None)
        if roomcards_process is not None and roomcards_process.poll() is None:
            await asyncio.to_thread(self._terminate_process_tree, roomcards_process)
        self._roomcards_process = None
        stopped_count = await asyncio.to_thread(self._stop_running_downloads)

        # Mouflon-Proxies beim Beenden geordnet schließen (AP-8.3j)
        try:
            from src.runtime.mouflon import stop_all_mouflon_proxies
            stop_all_mouflon_proxies()
        except Exception as exc:
            append_runtime_log(
                "system_resilience",
                "stop_all_mouflon_proxies_failed",
                error=str(exc),
            )

        if stopped_count:
            self.status.value = f"{stopped_count} Download(s) werden beendet."
        else:
            self.status.value = "Fenster wird geschlossen."
        try:
            self.refresh_downloads()
        except Exception as exc:
            append_runtime_log(
                "system_resilience",
                "finish_closing_refresh_downloads_failed",
                error=str(exc),
            )
        # Terminierungs-Threads kooperativ abwarten (max. 3,0 s gesamt), damit
        # FFmpeg und taskkill ausreichend Zeit zur Finalisierung (moov atom) haben.
        pending_threads = list(getattr(self, "_termination_threads", []) or [])
        if pending_threads:
            def _join_all() -> None:
                """Wartet kooperativ gebündelt auf die Beendigung aller Terminierungs-Threads.

                Input:
                    Keine.

                Was passiert:
                    1. Setzt eine Zeitgrenze von maximal 3,0 Sekunden ab dem Startzeitpunkt.
                    2. Iteriert über alle ausstehenden Terminierungs-Threads in pending_threads.
                    3. Führt thread.join() mit dem verbleibenden Rest-Timeout aus.

                Output:
                    None: Kehrt nach Ablauf der Threads oder Erreichen des Timeouts zurück.
                """
                import time as _time

                deadline = _time.monotonic() + 3.0
                for t in pending_threads:
                    t.join(timeout=max(0.0, deadline - _time.monotonic()))

            try:
                await asyncio.to_thread(_join_all)
            except Exception as exc:
                append_runtime_log(
                    "system_resilience",
                    "finish_closing_join_threads_failed",
                    error=str(exc),
                )
        await self._destroy_window()
