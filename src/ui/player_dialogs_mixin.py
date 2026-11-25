from __future__ import annotations
from typing import Any, Callable, TYPE_CHECKING, cast
import flet as ft


def _format_bytes(size_bytes: int) -> str:
    """Formatiert Byte-Größen in menschenlesbaren Text (B, KB, MB, GB, TB).

    Input:
        size_bytes (int): Dateigröße in Bytes (Ganzzahl).

    Was passiert:
        1. Validiert den Eingangswert und begrenzt negative Werte auf 0.
        2. Teilt den Wert schrittweise durch 1024 und ermittelt die passende Einheit (B bis TB).
        3. Formatiert den Wert mit Nachkommastelle (außer für reine Bytes).

    Output:
        str: Formatierte Zeichenkette wie '15.4 MB' oder '512 B'.
    """
    val = float(max(0, size_bytes))
    units = ["B", "KB", "MB", "GB", "TB"]
    idx = 0
    while val >= 1024 and idx < len(units) - 1:
        val /= 1024
        idx += 1
    if idx == 0:
        return f"{int(val)} B"
    return f"{val:.1f} {units[idx]}"


def _get_file_info(raw_file: str) -> dict[str, Any]:
    """Ermittelt Datei-Metadaten für Dialoganzeigen.

    Input:
        raw_file (str): Roher Dateipfad oder file://-URI.

    Was passiert:
        1. Bereinigt file://-Präfixe oder parst den Dateipfad als pathlib.Path-Objekt.
        2. Prüft die Existenz der Datei im lokalen Dateisystem via path.exists().
        3. Liest bei vorhandenen Dateien Größe (formatiert via _format_bytes) und Änderungszeitpunkt aus.
        4. Fängt Zugriffsfehler ab und erzeugt ein strukturiertes Metadaten-Dictionary.

    Output:
        dict[str, Any]: Dictionary mit filename, parent_dir, full_path, exists, size_str und mtime_str.
    """
    from urllib.parse import unquote, urlparse
    from pathlib import Path
    from datetime import datetime

    path_obj: Path | None = None
    if raw_file.startswith("file:///"):
        path_str = unquote(urlparse(raw_file).path.lstrip("/"))
        if path_str:
            path_obj = Path(path_str)
    else:
        try:
            path_obj = Path(raw_file)
        except Exception:
            path_obj = None

    if path_obj:
        full_path = str(path_obj).replace("/", "\\")
        filename = path_obj.name or full_path
        parent_dir = str(path_obj.parent).replace("/", "\\")
        exists = path_obj.exists()
        size_str = ""
        mtime_str = ""
        if exists:
            try:
                st = path_obj.stat()
                size_str = _format_bytes(st.st_size)
                mtime_str = datetime.fromtimestamp(st.st_mtime).strftime("%d.%m.%Y %H:%M Uhr")
            except Exception:
                pass
        return {
            "filename": filename,
            "parent_dir": parent_dir,
            "full_path": full_path,
            "exists": exists,
            "size_str": size_str,
            "mtime_str": mtime_str,
        }

    return {
        "filename": raw_file,
        "parent_dir": "",
        "full_path": raw_file,
        "exists": False,
        "size_str": "",
        "mtime_str": "",
    }


class PlayerDialogsMixin:
    """Baut und steuert Dialoge für Quellen, Downloads und Einstellungen.

    Aufgabe / Verantwortung:
        Stellt modale Dialoge für URLs, Multi-Quellen, Dateiauswahl, Verläufe,
        Duplikatabfragen, Audioeinstellungen, globale Optionen und Shortcuts bereit.
    """


    if TYPE_CHECKING:
        app_settings: dict[str, Any]
        _close_dialog: Any
        _file_picker: Any
        _history_checkboxes: Any
        _file_history_checkboxes: Any
        _keep_or_delete_pending_recording: Any
        _prompt_each_pending_recording: Any
        _schedule_close_continuation: Any
        _show_dialog: Any
        add_sources: Any
        file_input: Any
        link_input: Any
        multi_input: Any
        page: Any
        record_input: Any
        source_history: Any
        url_history: Any
        file_history: Any
        start_recording: Any
        status: Any

    def open_link_dialog(self, _=None):
        """Öffnet den modalen Dialog zur Eingabe einer oder mehrerer Stream-URLs.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Setzt den Inhalt des link_input Textfelds zurück.
            2. Erstellt einen modalen AlertDialog mit Abbrechen- und Hinzufügen-Aktionen.
            3. Zeigt den Dialog über self._show_dialog() an.

        Output:
            None: Öffnet den Flet-Dialog.
        """
        self.link_input.value = ""
        self._show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Link einfügen"),
                content=ft.Column(
                    tight=True,
                    spacing=8,
                    controls=[
                        ft.Text("Bitte URL(s) eingeben (eine pro Zeile):", size=12),
                        self.link_input,
                    ],
                ),
                actions=cast(
                    list[ft.Control],
                    [
                        ft.OutlinedButton(content=ft.Text("Abbrechen"), on_click=self._close_dialog),
                        ft.Button("Hinzufügen", on_click=self.add_link_from_dialog),
                    ],
                ),
            )
        )

    def open_multi_dialog(self, _=None):
        """Öffnet den Dialog zum gleichzeitigen Hinzufügen mehrerer Videoquellen.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Leert das multi_input Textfeld.
            2. Baut einen modalen Dialog mit mehrzeiligem Eingabefeld auf.
            3. Öffnet den Dialog via self._show_dialog().

        Output:
            None: Zeigt den Dialog zur Eingabe mehrerer URLs/Pfade an.
        """
        self.multi_input.value = ""
        self._show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Mehrere Quellen einfügen"),
                content=ft.Column(
                    tight=True,
                    spacing=8,
                    controls=[
                        ft.Text("Mehrere Quellen einfügen (eine pro Zeile):", size=12),
                        self.multi_input,
                    ],
                ),
                actions=cast(
                    list[ft.Control],
                    [
                        ft.OutlinedButton(content=ft.Text("Abbrechen"), on_click=self._close_dialog),
                        ft.Button("Hinzufügen", on_click=self.add_multi_from_dialog),
                    ],
                ),
            )
        )

    def open_history_dialog(self, _=None):
        """Öffnet den Dialog zur Auswahl kürzlich abgespielter Stream-URLs.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Liest self.url_history aus; bricht mit Statusmeldung ab, falls der Verlauf leer ist.
            2. Erstellt für jeden Verlaufseintrag eine visuelle Karte mit Titel, Domain und Klick-Handler.
            3. Baut einen scrollbaren modalen Dialog auf und zeigt ihn an.

        Output:
            None: Zeigt den URL-Verlaufsdialog an.
        """
        urls = list(getattr(self, "url_history", []) or [])
        if not urls:
            self.status.value = "Kein URL-Verlauf vorhanden."
            self.page.update()
            return
        card_items = []
        from urllib.parse import urlparse

        def _make_url_click_handler(target_url: str):
            """Erstellt einen Event-Handler für Klicks auf einen URL-Verlaufseintrag.

            Input:
                target_url (str): Die mit dem Eintrag verknüpfte Ziel-URL.

            Was passiert:
                1. Kapselt die Ziel-URL in einer Closure-Funktion.
                2. Gibt die Handler-Funktion für das Flet-Control zurück.

            Output:
                Callable: Event-Handler-Funktion für das Klick-Ereignis.
            """
            def _handler(_e=None):
                """Handhabt den Klick auf einen URL-Verlaufseintrag und startet den Stream.

                Input:
                    _e (Any, optional): Flet-Klick-Event (wird nicht ausgewertet).

                Was passiert:
                    1. Übergibt die gekapselte target_url an self.add_sources().
                    2. Schließt den aktiven Verlaufsdialog via self._close_dialog().

                Output:
                    None: Startet den Stream und schließt den Dialog.
                """
                self.add_sources([target_url])
                self._close_dialog()
            return _handler

        for item in urls:
            raw_url = item.rstrip("/")
            parsed = urlparse(raw_url)
            room_name = parsed.path.strip("/") or raw_url
            domain = parsed.netloc or "stream"
            on_click_handler = _make_url_click_handler(item)

            row = ft.Row(
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=10,
                controls=[
                    ft.Icon(ft.Icons.PLAY_CIRCLE_FILL_OUTLINED, size=18, color=ft.Colors.BLUE_400),
                    ft.Column(
                        spacing=1,
                        expand=True,
                        controls=[
                            ft.Text(room_name, size=13, weight=ft.FontWeight.W_600, color=ft.Colors.BLUE_200),
                            ft.Text(f"{domain}  •  {raw_url}", size=11, color=ft.Colors.OUTLINE, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                        ],
                    ),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, size=16, color=ft.Colors.OUTLINE),
                ],
            )
            card_items.append(
                ft.Container(
                    content=row,
                    padding=ft.Padding(8, 6, 12, 6),
                    border_radius=6,
                    bgcolor=ft.Colors.with_opacity(0.04, ft.Colors.WHITE),
                    margin=ft.Margin(0, 0, 0, 4),
                    ink=True,
                    on_click=on_click_handler,
                )
            )

        history_list = ft.Column(
            scroll=ft.ScrollMode.ALWAYS,
            controls=card_items,
            expand=True,
            height=380,
        )
        self._show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("URL-Verlauf"),
                content=ft.Container(
                    width=680,
                    content=ft.Column(
                        tight=True,
                        spacing=8,
                        controls=[
                            ft.Text("Klicke auf einen Eintrag, um den Stream zu starten:", size=12, color=ft.Colors.OUTLINE),
                            history_list,
                        ],
                    ),
                ),
                actions=cast(
                    list[ft.Control],
                    [
                        ft.OutlinedButton(content=ft.Text("Schließen"), on_click=self._close_dialog),
                    ],
                ),
            )
        )

    def open_file_history_dialog(self, _=None):
        """Öffnet den Dialog zur Auswahl kürzlich geöffneter lokaler Videodateien.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Liest self.file_history aus; meldet Status und bricht ab, wenn der Verlauf leer ist.
            2. Ruft _get_file_info() für jeden Eintrag auf und prüft Existenz und Dateigröße.
            3. Baut scrollbare Karten mit Dateiname, Pfad, Größe und Datumsangabe auf.
            4. Zeigt den modalen Dateiverlaufsdialog über self._show_dialog() an.

        Output:
            None: Öffnet den Dateiverlaufsdialog.
        """
        files = list(getattr(self, "file_history", []) or [])
        if not files:
            self.status.value = "Kein Dateiverlauf vorhanden."
            self.page.update()
            return
        card_items = []

        def _make_file_click_handler(target_file: str):
            """Erstellt einen Event-Handler für Klicks auf einen Dateiverlaufseintrag.

            Input:
                target_file (str): Der mit dem Eintrag verknüpfte lokale Dateipfad.

            Was passiert:
                1. Kapselt target_file in einer Closure-Funktion.
                2. Gibt die erzeugte Handler-Funktion zurück.

            Output:
                Callable: Event-Handler für das Anklicken des Dateieintrags.
            """
            def _handler(_e=None):
                """Handhabt den Klick auf eine Verlaufsdatei und startet die Wiedergabe.

                Input:
                    _e (Any, optional): Flet-Klick-Event (wird nicht ausgewertet).

                Was passiert:
                    1. Übergibt target_file an self.add_sources().
                    2. Schließt den Dateiverlaufsdialog über self._close_dialog().

                Output:
                    None: Startet die Datei im Player und schließt den Dialog.
                """
                self.add_sources([target_file])
                self._close_dialog()
            return _handler

        for item in files:
            info = _get_file_info(item)
            on_click_handler = _make_file_click_handler(item)

            meta_parts = []
            if info["exists"]:
                if info["size_str"]:
                    meta_parts.append(info["size_str"])
                if info["mtime_str"]:
                    meta_parts.append(info["mtime_str"])
                status_color = ft.Colors.GREEN_400
                icon_color = ft.Colors.BLUE_400
                status_icon = ft.Icons.PLAY_CIRCLE_FILL_OUTLINED
            else:
                meta_parts.append("⚠️ Datei nicht gefunden")
                status_color = ft.Colors.ORANGE_300
                icon_color = ft.Colors.ORANGE_300
                status_icon = ft.Icons.ERROR_OUTLINE

            meta_str = "  •  ".join(meta_parts)

            row = ft.Row(
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=10,
                controls=[
                    ft.Icon(status_icon, size=18, color=icon_color),
                    ft.Column(
                        spacing=1,
                        expand=True,
                        controls=[
                            ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                controls=[
                                    ft.Container(
                                        expand=True,
                                        content=ft.Text(info["filename"], size=13, weight=ft.FontWeight.W_600, color=ft.Colors.BLUE_200 if info["exists"] else ft.Colors.WHITE70, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                                    ),
                                    ft.Text(meta_str, size=11, color=status_color),
                                ],
                            ),
                            ft.Text(info["parent_dir"], size=11, color=ft.Colors.OUTLINE, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                        ],
                    ),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, size=16, color=ft.Colors.OUTLINE),
                ],
            )

            card_items.append(
                ft.Container(
                    content=row,
                    padding=ft.Padding(8, 6, 12, 6),
                    border_radius=6,
                    bgcolor=ft.Colors.with_opacity(0.04, ft.Colors.WHITE),
                    margin=ft.Margin(0, 0, 0, 4),
                    ink=True,
                    on_click=on_click_handler,
                )
            )

        history_list = ft.Column(
            scroll=ft.ScrollMode.ALWAYS,
            controls=card_items,
            expand=True,
            height=380,
        )
        self._show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Dateiverlauf"),
                content=ft.Container(
                    width=680,
                    content=ft.Column(
                        tight=True,
                        spacing=8,
                        controls=[
                            ft.Text("Klicke auf eine Datei, um sie sofort abzuspielen:", size=12, color=ft.Colors.OUTLINE),
                            history_list,
                        ],
                    ),
                ),
                actions=cast(
                    list[ft.Control],
                    [
                        ft.OutlinedButton(content=ft.Text("Schließen"), on_click=self._close_dialog),
                    ],
                ),
            )
        )

    def open_file_dialog(self, _=None):
        """Öffnet den modalen Dialog zur manuellen Eingabe eines Dateipfads.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Setzt das Eingabefeld file_input zurück.
            2. Erstellt einen modalen AlertDialog mit Bestätigen- und Abbrechen-Schaltflächen.
            3. Öffnet den Dialog über self._show_dialog().

        Output:
            None: Zeigt den Eingabedialog für Dateipfade an.
        """
        self.file_input.value = ""
        self._show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Dateipfad einfügen"),
                content=ft.Column(
                    tight=True,
                    spacing=8,
                    controls=[
                        ft.Text("Bitte Dateipfad eingeben:", size=12),
                        self.file_input,
                    ],
                ),
                actions=cast(
                    list[ft.Control],
                    [
                        ft.OutlinedButton(content=ft.Text("Abbrechen"), on_click=self._close_dialog),
                        ft.Button("OK", on_click=self.add_file_from_dialog),
                    ],
                ),
            )
        )

    def open_record_dialog(self, _=None):
        """Öffnet den Dialog zum Starten einer Aufnahme über URL oder Raumnamen.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Leert das Eingabefeld record_input.
            2. Erstellt einen modalen AlertDialog für den Aufnahmestart.
            3. Öffnet den Dialog über self._show_dialog().

        Output:
            None: Zeigt den Aufnahme-Startdialog an.
        """
        self.record_input.value = ""
        self._show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Aufnahme starten"),
                content=self.record_input,
                actions=cast(
                    list[ft.Control],
                    [
                        ft.OutlinedButton(content=ft.Text("Abbrechen"), on_click=self._close_dialog),
                        ft.Button("Starten", on_click=self.start_recording_from_dialog),
                    ],
                ),
            )
        )

    def add_link_from_dialog(self, _=None):
        """Übernimmt die eingegebenen Links aus dem Dialog und schließt ihn.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Liest und trimmt den Wert aus self.link_input.
            2. Übergibt den bereinigten Link an self.add_sources(), falls nicht leer.
            3. Schließt den Dialog über self._close_dialog().

        Output:
            None: Fügt die Quelle hinzu und schließt das Popup.
        """
        if value := (self.link_input.value or "").strip():
            self.add_sources([value])
        self._close_dialog()

    def add_multi_from_dialog(self, _=None):
        """Übernimmt die zeilenweise eingegebenen Quellen aus dem Multi-Dialog.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Trennt den Wert aus self.multi_input zeilenweise und filtert leere Zeilen aus.
            2. Übergibt alle gültigen Zeilen gebündelt an self.add_sources().
            3. Schließt den Dialog über self._close_dialog().

        Output:
            None: Fügt alle Quellen hinzu und schließt den Dialog.
        """
        lines = [
            x.strip() for x in (self.multi_input.value or "").splitlines() if x.strip()
        ]
        if lines:
            self.add_sources(lines)
        self._close_dialog()

    def add_file_from_dialog(self, _=None):
        """Übernimmt den manuell eingegebenen Dateipfad aus dem Dateidialog.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Liest und trimmt den Pfad aus self.file_input.
            2. Übergibt den Pfad an self.add_sources(), falls vorhanden.
            3. Schließt den Dialog über self._close_dialog().

        Output:
            None: Fügt den Dateipfad als Quelle hinzu und schließt den Dialog.
        """
        value = (self.file_input.value or "").strip()
        if value:
            self.add_sources([value])
        self._close_dialog()

    def start_recording_from_dialog(self, _=None):
        """Startet den Aufnahmevorgang mit der im Dialog eingegebenen Kennung.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Liest und trimmt den Raumnamen bzw. die URL aus self.record_input.
            2. Schließt den Dialog über self._close_dialog().
            3. Ruft self.start_recording() mit der bereinigten Kennung auf.

        Output:
            None: Schließt den Dialog und stößt den Download an.
        """
        room = (self.record_input.value or "").strip()
        self._close_dialog()
        self.start_recording(room)

    async def pick_local_files(self, _=None):
        """Öffnet den nativen System-Dateidialog zur Mehrfachauswahl lokaler Videodateien.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Definiert eine Liste unterstützter Video-Dateierweiterungen (mkv, mp4, ts, etc.).
            2. Stellt sicher, dass ein funktionsfähiger ft.FilePicker im Page-Overlay registriert ist.
            3. Öffnet die Dateiauswahl asynchron mit Mehrfachauswahl via pick_files().
            4. Übergibt alle gewählten Dateipfade an self.add_sources().

        Output:
            None: Startet die Wiedergabe der ausgewählten Videodateien.
        """
        allowed = [
            "mkv",
            "mp4",
            "ts",
            "m3u8",
            "flv",
            "m4v",
            "wmv",
            "vob",
            "m2ts",
            "3gp",
            "avi",
            "mov",
            "webm",
        ]
        # Ensure a FilePicker is present; build_app normally registers one in page.overlay
        if not hasattr(self, "_file_picker") or not self._file_picker:
            try:
                fp = ft.FilePicker()
                self.page.services.append(fp)
                self._file_picker = fp
            except Exception:
                self.status.value = "Dateiauswahl nicht verfügbar."
                self.page.update()
                return

        try:
            files = await self._file_picker.pick_files(
                allow_multiple=True,
                allowed_extensions=allowed,
            )
            if files:
                self.add_sources([f.path for f in files])
        except Exception as e:
            self.status.value = f"Dateiauswahl fehlgeschlagen: {e}"
            self.page.update()

    async def pick_file_to_trim(self, _=None):
        """Öffnet den System-Dateidialog, um eine Videodatei direkt im manuellen Trimmer zu öffnen."""
        allowed = ["mp4", "ts", "mkv", "mov", "avi", "webm", "flv", "m4v"]
        if not hasattr(self, "_file_picker") or not self._file_picker:
            try:
                fp = ft.FilePicker()
                self.page.services.append(fp)
                self._file_picker = fp
            except Exception:
                self.status.value = "Dateiauswahl nicht verfügbar."
                self.page.update()
                return

        try:
            files = await self._file_picker.pick_files(
                allow_multiple=False,
                allowed_extensions=allowed,
            )
            if files and len(files) > 0:
                trim_fn = getattr(self, "open_manual_trim_dialog", None)
                if callable(trim_fn):
                    trim_fn(files[0].path)
        except Exception as e:
            self.status.value = f"Dateiauswahl zum Trimmen fehlgeschlagen: {e}"
            self.page.update()

    def _prompt_duplicate_download(
        self, room_name: str, on_choice
    ) -> None:
        """Zeigt einen nicht-blockierenden Dialog bei doppeltem Download.

        Input:
            room_name (str): Name des Raums oder der Stream-Quelle.
            on_choice (Callable[[bool], None]): Callback-Funktion, die mit True (fortsetzen) oder False (abbrechen) aufgerufen wird.

        Was passiert:
            1. Erstellt Handler für 'Trotzdem starten' und 'Abbrechen', die den Dialog schließen und on_choice triggern.
            2. Baut einen modalen Warn-Dialog auf.
            3. Öffnet den Dialog nicht-blockierend über self._show_dialog().

        Output:
            None: Zeigt den Bestätigungsdialog an.
        """

        def on_yes(_=None):
            """Behandelt die Bestätigung des doppelten Downloads.

            Input:
                _ (Any, optional): Flet-Event (wird nicht ausgewertet).

            Was passiert:
                1. Schließt den Dialog via self._close_dialog().
                2. Ruft on_choice(True) auf.

            Output:
                None: Triggert das Starten des Downloads.
            """
            self._close_dialog()
            try:
                on_choice(True)
            except Exception:
                pass

        def on_no(_=None):
            """Behandelt den Abbruch des doppelten Downloads.

            Input:
                _ (Any, optional): Flet-Event (wird nicht ausgewertet).

            Was passiert:
                1. Schließt den Dialog via self._close_dialog().
                2. Ruft on_choice(False) auf.

            Output:
                None: Verwirft den doppelten Download.
            """
            self._close_dialog()
            try:
                on_choice(False)
            except Exception:
                pass

        self._show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Download bereits aktiv"),
                content=ft.Text(
                    f"Bereits ein Download mit dem selben Link aktiv ({room_name}).\nDownload trotzdem starten oder abbrechen?",
                    size=12,
                ),
                actions=cast(
                    list[ft.Control],
                    [
                        ft.OutlinedButton(content=ft.Text("Abbrechen"), on_click=on_no),
                        ft.Button("Trotzdem starten", on_click=on_yes),
                    ],
                ),
            )
        )

    def _confirm_duplicate(
        self,
        room_name: str,
        on_choice: Callable[[bool], None] | None = None,
    ) -> bool | None:
        """Fragt den Nutzer bei Duplikaten über einen nicht-blockierenden Dialog ab, ob ein zusätzlicher Download gestartet werden soll.

        Input:
            room_name (str): Name oder Kennung der bereits aktiven Quelle.
            on_choice (Callable[[bool], None] | None, optional): Callback zur asynchronen Rückgabe der Entscheidung.

        Was passiert:
            1. Prüft, ob on_choice als aufrufbare Funktion übergeben wurde.
            2. Delegiert bei übergebenem Callback an _prompt_duplicate_download() und gibt None zurück.
            3. Gibt standardmäßig False zurück, falls kein Callback vorhanden ist.

        Output:
            bool | None: None bei asynchroner Dialoganzeige, andernfalls False.
        """
        if callable(on_choice):
            self._prompt_duplicate_download(room_name, on_choice)
            return None
        return False

    def _prompt_close_with_active_recordings(
        self, pending: list[tuple[dict, dict]]
    ) -> None:
        """Zeigt einen nicht-blockierenden Auswahldialog für ungesicherte Aufnahmen beim Schließen des Fensters.

        Input:
            pending (list[tuple[dict, dict]]): Liste von Tupeln aus (Player-Entry, Download-Job) für aktive Aufnahmen.

        Was passiert:
            1. Formatiert Namen und Anzahl der noch ungespeicherten aktiven Aufnahmen für den Hinweistext.
            2. Definiert Aktionen für 'Alle behalten', 'Alle löschen', 'Einzeln entscheiden' und 'Abbrechen'.
            3. Zeigt den modalen Dialog über self._show_dialog() an.

        Output:
            None: Öffnet den Entscheidungsdialog beim Beenden.
        """

        def choose(action: str):
            """Erzeugt einen Click-Handler für die gewählte Sammelaktion bei aktiven Aufnahmen.

            Input:
                action (str): Die gewählte Aktion ('cancel', 'choose', 'keep_all', 'delete_all').

            Was passiert:
                1. Erstellt eine geschlossene Handler-Funktion für das gewählte Aktions-Schlüsselwort.
                2. Gibt die Handler-Funktion zur Anbindung an Flet-Buttons zurück.

            Output:
                Callable: Event-Handler für den entsprechenden Dialog-Button.
            """
            def handler(_=None):
                """Führt die gewählte Speicher- bzw. Löschaktion aus und schließt den Dialog.

                Input:
                    _ (Any, optional): Flet-Event (wird nicht ausgewertet).

                Was passiert:
                    1. Schließt den Bestätigungsdialog über self._close_dialog().
                    2. Setzt bei 'cancel' _shutdown_started auf False zurück und bricht das Beenden ab.
                    3. Öffnet bei 'choose' den sequentiellen Einzeldialog via _prompt_each_pending_recording().
                    4. Führt bei 'keep_all' bzw. 'delete_all' _keep_or_delete_pending_recording() für alle Jobs aus und setzt das Schließen fort.

                Output:
                    None: Verarbeitet die Benutzerentscheidung.
                """
                self._close_dialog()
                if action == "cancel":
                    setattr(self, "_shutdown_started", False)
                    return
                if action == "choose":
                    self._prompt_each_pending_recording(list(pending))
                else:
                    keep = action == "keep_all"
                    run_task = getattr(self.page, "run_task", None)
                    if not callable(run_task):
                        self.status.value = (
                            "Aufnahmen konnten nicht verarbeitet werden: "
                            "kein asynchroner Dispatcher verfügbar."
                        )
                        setattr(self, "_shutdown_started", False)
                        return
                    try:
                        run_task(
                            self._process_pending_recordings_and_close,
                            list(pending),
                            "keep" if keep else "delete",
                        )
                    except Exception as exc:
                        self.status.value = f"Aufnahmen konnten nicht verarbeitet werden: {exc}"
                        setattr(self, "_shutdown_started", False)

            return handler

        count = len(pending)
        labels = ", ".join(
            str(entry.get("label") or "Stream") for entry, _job in pending[:5]
        )
        if count > 5:
            labels += ", ..."
        noun = "Download/Aufnahme läuft" if count == 1 else "Downloads/Aufnahmen laufen"
        self._show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Aktive Downloads & Aufnahmen"),
                content=ft.Text(
                    f"Noch {count} {noun}: {labels}\n"
                    "Sollen sie beim Schließen behalten oder gelöscht werden?",
                    size=12,
                ),
                actions=cast(
                    list[ft.Control],
                    [
                        ft.Button("Alle behalten", on_click=choose("keep_all")),
                        ft.OutlinedButton(
                            content=ft.Text("Alle löschen"), on_click=choose("delete_all")
                        ),
                        ft.TextButton(
                            "Einzeln entscheiden", on_click=choose("choose")
                        ),
                        ft.TextButton(
                            "Abbrechen", on_click=choose("cancel")
                        ),
                    ],
                ),
            )
        )

    def open_audio_settings_dialog(self, _=None):
        """Öffnet den Dialog für Audio-Normalisierungseinstellungen und Single-Audio-Modus.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Lädt aktuelle Einstellungen (Lautheitsmessung, Schwellenwert, Zielwert, Single-Audio-Modus).
            2. Initialisiert Steuerelemente (Checkboxen, Textfelder für dB/LUFS-Werte).
            3. Definiert die Speicherfunktion save_audio_settings mit Validierung.
            4. Zeigt den Dialog über self._show_dialog() an.

        Output:
            None: Öffnet den Einstellungsdialog für Audio.
        """
        from src.runtime.settings import load_app_settings

        settings = load_app_settings()
        enabled_val = bool(settings.get("loudness_measurement_enabled", True))
        thresh_val = float(settings.get("loudness_threshold_db", -20.0))
        target_val = float(settings.get("loudness_target_db", -16.0))
        single_audio_val = bool(settings.get("single_audio_mode", False))

        single_audio_cb = ft.Checkbox(
            label="Single-Audio: Ton folgt Mauszeiger (alle anderen stumm)",
            value=single_audio_val,
            tooltip="Aktiviert: Es wird immer nur der gehoverte Player-Slot mit Ton wiedergegeben.",
        )
        enabled_cb = ft.Checkbox(
            label="Audio-Normalisierung nach Download aktivieren",
            value=enabled_val,
        )
        thresh_field = ft.TextField(
            label="Schwellenwert (dB, z.B. -20.0)",
            value=str(thresh_val),
            width=250,
            hint_text="Normalisieren wenn leiser als dieser Wert",
        )
        target_field = ft.TextField(
            label="Ziel-Lautstärke (LUFS, z.B. -16.0)",
            value=str(target_val),
            width=250,
            hint_text="Ziel-Lautstärke nach Normalisierung",
        )
        error_text = ft.Text("", size=11, color=ft.Colors.RED_400)

        def save_audio_settings(_e=None):
            """Validiert und speichert die neuen Audio-Einstellungen persistent ab.

            Input:
                _e (Any, optional): Flet-Event (wird nicht ausgewertet).

            Was passiert:
                1. Parst und validiert die eingegebenen Schwellen- und Ziel-Lautstärkewerte als Float.
                2. Aktualisiert das app_settings-Dictionary und ruft _save_app_settings() auf.
                3. Aktualisiert den Status-Text gezielt ohne globale Re-Rendering-Freezes.
                4. Schließt den Dialog über _close_dialog().

            Output:
                None: Speichert die Einstellungen oder setzt Fehlermeldung bei ungültiger Eingabe.
            """
            try:
                t_val = float(thresh_field.value.strip())
                tgt_val = float(target_field.value.strip())
            except ValueError:
                error_text.value = "Ungültige Zahlenwerte eingegeben."
                self.page.update()
                return

            new_single_audio = bool(single_audio_cb.value)
            
            # 1. Sicheres Aktualisieren des app_settings Dictionaries
            if hasattr(self, "app_settings") and isinstance(self.app_settings, dict):
                self.app_settings["single_audio_mode"] = new_single_audio
                
            # 2. Typsicherer Aufruf der Speicherfunktion der Hauptklasse über hasattr/getattr
            if hasattr(self, "_save_app_settings"):
                getattr(self, "_save_app_settings")(
                    loudness_measurement_enabled=bool(enabled_cb.value),
                    loudness_threshold_db=t_val,
                    loudness_target_db=tgt_val,
                    single_audio_mode=new_single_audio,
                )
            
            # 3. Status-Text aktualisieren (falls vorhanden)
            if hasattr(self, "status") and getattr(self, "status") is not None:
                status_ctrl = getattr(self, "status")
                status_ctrl.value = "Audio-Einstellungen gespeichert."
                try:
                    status_ctrl.update() # NUR den Text-Control aktualisieren!
                except Exception:
                    pass

            # 4. Dialog geordnet und sicher schließen
            if hasattr(self, "_close_dialog"):
                getattr(self, "_close_dialog")()
            
            # 5. UI-SCHUTZ: Anstelle des globalen self.page.update() aktualisieren wir 
            # gezielt nur das Dialog-Element oder den betroffenen Container, 
            # um das Hauptfenster vor Re-Rendering-Freezes zu bewahren.
            if hasattr(self, "page") and self.page is not None:
                try:
                    # Falls vorhanden, nur das aktive Dialog-Widget updaten
                    if hasattr(self, "dialog") and getattr(self, "dialog") is not None:
                        getattr(self, "dialog").update()
                    else:
                        # Fallback: Nur wenn absolut notwendig, die Page updaten
                        self.page.update()
                except Exception:
                    pass


        self._show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Row(
                    spacing=8,
                    tight=True,
                    controls=[
                        ft.Icon(ft.Icons.VOLUME_UP, color=ft.Colors.PRIMARY),
                        ft.Text("Audio-Einstellungen", weight=ft.FontWeight.BOLD, size=16),
                    ],
                ),
                content=ft.Container(
                    width=420,
                    content=ft.Column(
                        tight=True,
                        spacing=12,
                        controls=[
                            single_audio_cb,
                            ft.Divider(),
                            enabled_cb,
                            thresh_field,
                            target_field,
                            error_text,
                        ],
                    ),
                ),
                actions=cast(
                    list[ft.Control],
                    [
                        ft.OutlinedButton(content=ft.Text("Abbrechen"), on_click=self._close_dialog),
                        ft.Button("Speichern", on_click=save_audio_settings),
                    ],
                ),
            )
        )

    def open_settings_dialog(self, _=None):
        """Öffnet den allgemeinen Einstellungs-Dialog für UI-Skalierung und Mindestauflösung.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Liest ui_scale und min_stream_height aus self.app_settings.
            2. Erstellt einen Slider für die UI-Skalierung (1.0× bis 2.0×) und ein Textfeld für Mindestauflösung.
            3. Bindet save_ui_settings als Speichern-Handler an.
            4. Zeigt den Einstellungsdialog über self._show_dialog() an.

        Output:
            None: Zeigt den erweiterten Einstellungsdialog an.
        """
        from src.runtime.settings import save_app_settings, normalize_app_settings

        current_scale = float(self.app_settings.get("ui_scale", 1.0) or 1.0)
        current_min_height = int(self.app_settings.get("min_stream_height", 1080) or 1080)

        scale_text = ft.Text(f"Aktuell: {current_scale:.1f}×", size=11)
        scale_slider = ft.Slider(
            min=1.0,
            max=2.0,
            divisions=10,
            value=current_scale,
            label="{value}×",
            width=300,
            on_change=lambda e: scale_text.__setattr__(
                "value", f"Aktuell: {float(e.control.value if e.control.value is not None else 1.0):.1f}×"
            )
            or scale_text.update(),
        )

        min_height_field = ft.TextField(
            label="Mindestauflösung in px",
            value=str(current_min_height),
            width=280,
            keyboard_type=ft.KeyboardType.NUMBER,
            hint_text="z. B. 1080 für Full HD",
        )
        error_text = ft.Text("", color=ft.Colors.RED_400, size=11)

        def save_ui_settings(_):
            """Validiert und speichert die UI-Skalierungs- und Auflösungseinstellungen.

            Input:
                _ (Any): Flet-Event (wird nicht ausgewertet).

            Was passiert:
                1. Liest und rundet den Skalierungswert vom Slider (Standard: 1.0).
                2. Parst die Mindestauflösung als positive Ganzzahl (meldet Fehler bei ungültiger Eingabe).
                3. Aktualisiert self.app_settings und speichert sie normalisiert über save_app_settings() ab.
                4. Schließt den Dialog über self._close_dialog().

            Output:
                None: Persistiert die Einstellungen oder zeigt eine Fehlermeldung im Dialog an.
            """
            try:
                val = scale_slider.value
                new_scale = round(float(val if val is not None else 1.0), 1)
            except (TypeError, ValueError):
                new_scale = 1.0
            try:
                new_min_height = int(min_height_field.value or "1080")
                if new_min_height < 0:
                    raise ValueError
            except ValueError:
                error_text.value = "Ungültige Mindestauflösung – bitte eine positive Ganzzahl eingeben."
                error_text.update()
                return

            updated = dict(self.app_settings)
            updated["ui_scale"] = new_scale
            updated["min_stream_height"] = new_min_height
            self.app_settings = save_app_settings(normalize_app_settings(updated))
            self._close_dialog()

        self._show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Row(
                    spacing=8,
                    tight=True,
                    controls=[
                        ft.Icon(ft.Icons.TUNE, color=ft.Colors.PRIMARY),
                        ft.Text("Erweiterte Einstellungen", weight=ft.FontWeight.BOLD, size=16),
                    ],
                ),
                content=ft.Container(
                    width=420,
                    content=ft.Column(
                        tight=True,
                        spacing=12,
                        controls=[
                            ft.Text("UI-Skalierung (Schrift- & Layoutgröße):", size=12, weight=ft.FontWeight.BOLD),
                            scale_slider,
                            scale_text,
                            ft.Divider(),
                            ft.Text("HLS Stream-Qualität (Bevorzugte Auflösung):", size=12, weight=ft.FontWeight.BOLD),
                            ft.Text(
                                "Mindesthöhe für HLS-Master-Playlists (z. B. 1080 für 1080p).\n"
                                "Falls nicht vorhanden, wird die beste verfügbare Qualität gewählt.",
                                size=11,
                                color=ft.Colors.BLUE_GREY_300,
                            ),
                            min_height_field,
                            error_text,
                        ],
                    ),
                ),
                actions=cast(
                    list[ft.Control],
                    [
                        ft.OutlinedButton(content=ft.Text("Abbrechen"), on_click=self._close_dialog),
                        ft.Button("Speichern", on_click=save_ui_settings),
                    ],
                ),
            )
        )

    def open_shortcuts_dialog(self, _=None):
        """Öffnet den Dialog mit Tastaturkürzeln und Schnellfunktionen.

        Input:
            _ (Any, optional): Flet-Event (wird nicht ausgewertet).

        Was passiert:
            1. Definiert strukturierte Tastaturkürzel-Kategorien (Raster, Wiedergabe, Aufnahme, Hilfe).
            2. Erstellt formatierte Zeilen mit farblichen Tastenkürzel-Badges und Beschreibungen.
            3. Verpackt die Kategorien in einen scrollbaren Container.
            4. Zeigt den Tastaturkürzel-Dialog über self._show_dialog() an.

        Output:
            None: Öffnet die Tastaturkürzel-Übersicht.
        """
        shortcuts_data = [
            (
                "Raster & Fenster",
                [
                    ("1 - 9", "Spaltenanzahl im Video-Grid direkt einstellen"),
                    ("F / F11", "Vollbild / Kinomodus umschalten"),
                    ("Esc", "Vollbildmodus beenden / Dialoge schließen"),
                    ("Strg + W", "Aktive Kachel schließen"),
                    ("Strg + ,", "Einstellungen öffnen"),
                ],
            ),
            (
                "Wiedergabe & Ton",
                [
                    ("Klick auf Kachel", "Wiedergabe pausieren / fortsetzen"),
                    ("Leertaste / K", "Play / Pause (gehoverter Player oder global)"),
                    ("← / →", "5 Sekunden vor-/zurückspringen (gehoverter Player)"),
                    ("J / L", "10 Sekunden vor-/zurückspringen (gehoverter Player)"),
                    ("[ / ]", "Wiedergabetempo verringern / erhöhen (±0.25x)"),
                    ("M", "Stummschalten (gehoverter Player oder global mit Shift)"),
                    ("Mausrad über Lautstärke", "Lautstärke in ±5% Schritten feinjustieren"),
                ],
            ),
            (
                "Quellen & Dateien",
                [
                    ("Strg + O", "Lokale Videodatei(en) öffnen"),
                    ("Strg + L", "Stream-URL / Wiedergabe-Link öffnen"),
                    ("Drag & Drop", "Videodateien & URLs direkt ins Fenster ziehen"),
                ],
            ),
            (
                "Aufnahme & Tools",
                [
                    ("D", "Downloadbereich ein- oder ausklappen"),
                    ("R", "Chaturbate Roomcards Browser öffnen"),
                ],
            ),
            (
                "Hilfe & Support",
                [
                    ("F1 / ?", "Diese Tastaturkürzel-Übersicht anzeigen"),
                ],
            ),
        ]

        category_controls = []
        for cat_title, items in shortcuts_data:
            rows = []
            for key_str, desc_str in items:
                rows.append(
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[
                            ft.Container(
                                content=ft.Text(key_str, size=12, weight=ft.FontWeight.W_600, color=ft.Colors.PRIMARY),
                                padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                                border_radius=4,
                                bgcolor=ft.Colors.with_opacity(0.12, ft.Colors.PRIMARY),
                            ),
                            ft.Container(
                                content=ft.Text(desc_str, size=12),
                                expand=True,
                                padding=ft.Padding.only(left=12),
                            ),
                        ],
                    )
                )
            category_controls.append(
                ft.Column(
                    spacing=6,
                    tight=True,
                    controls=[
                        ft.Text(cat_title, size=13, weight=ft.FontWeight.BOLD, color=ft.Colors.ON_SURFACE_VARIANT),
                        ft.Container(
                            content=ft.Column(spacing=6, tight=True, controls=rows),
                            padding=ft.Padding.only(left=4, top=2, bottom=8),
                        ),
                    ],
                )
            )

        content = ft.Container(
            content=ft.Column(
                spacing=8,
                tight=True,
                scroll=ft.ScrollMode.AUTO,
                controls=category_controls,
            ),
            width=520,
            height=460,
        )

        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Row(
                spacing=8,
                tight=True,
                controls=[
                    ft.Icon(ft.Icons.KEYBOARD_OUTLINED, color=ft.Colors.PRIMARY),
                    ft.Text("Tastaturkürzel & Schnellfunktionen", weight=ft.FontWeight.BOLD, size=16),
                ],
            ),
            content=content,
            actions=[
                ft.TextButton("Schließen", on_click=self._close_dialog),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        self._show_dialog(dlg)
