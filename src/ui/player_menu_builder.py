"""PlayerGrid Menu Builder.

Kapselt die Erstellung, Formatierung und Aktualisierung der Flet-Menüleisten
(Datei, Verlauf, Downloads, Roomcards, Quellen).
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import urlparse
from pathlib import Path
import flet as ft

if TYPE_CHECKING:
    from src.player.player_grid import PlayerGridFlet


class PlayerMenuBuilder:
    """Baut und verwaltet die Menüeinträge der PlayerGrid-Hauptoberfläche.

    Aufgabe / Verantwortung:
        Erstellt, aktualisiert und bindet Menüpunkte für Datei-, Verlauf-,
        Download-, Quellen- und Roomcards-Aktionen an die Flet-Host-Instanz.
    """

    def __init__(self, host: PlayerGridFlet) -> None:
        """Initialisiert den Menü-Builder mit der Host-Instanz.

        Input:
            host (PlayerGridFlet): Referenz auf die übergeordnete PlayerGrid-Anwendung.

        Was passiert:
            1. Speichert die übergebene Host-Instanz als Instanzattribut ab.
            2. Ermöglicht nachfolgenden Menüaktionen den Zugriff auf Host-Methoden und -Attribute.

        Output:
            None: Initialisiert die Instanz ohne Rückgabewert.
        """
        self.host = host

    # ---------------------------------------------------------
    # Datei-Menü
    # ---------------------------------------------------------

    def refresh_file_menu(self) -> None:
        """Aktualisiert das Datei-Menü mit dateibezogenen Aktionen und Player-Steuerung.

        Input:
            Keine (außer self).

        Was passiert:
            1. Ermittelt die Basis-Menüeinträge für Datei-Aktionen über build_file_action_items().
            2. Erstellt dynamische Menüeinträge für aktuell aktive Player (Schließen-Aktionen).
            3. Fügt globale Steuerungsoptionen (Alle stoppen, Alle stumm, Beenden) hinzu.
            4. Weist die Liste der Items der Flet-Menüschaltfläche der Host-Instanz zu.

        Output:
            None: Aktualisiert das Menü direkt an der Host-Komponente.
        """
        items = list(self.build_file_action_items())
        items.append(ft.PopupMenuItem())  # divider

        if self.host.entries:
            items.append(
                ft.PopupMenuItem(content=f"Aktive Player ({len(self.host.entries)})", icon=ft.Icons.PLAY_ARROW, disabled=True)
            )
            for entry in self.host.entries:
                label = entry.get("label", "Player")
                items.append(
                    ft.PopupMenuItem(
                        content=ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            controls=[
                                ft.Text(label, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                                ft.Text("×", size=14, weight=ft.FontWeight.BOLD, color=ft.Colors.RED_400),
                            ],
                        ),
                        tooltip=f"Schließen: {label}",
                        on_click=lambda _e, eid=entry["id"]: self.host.remove_source(eid),
                    )
                )
            items.append(ft.PopupMenuItem())  # divider

        items.append(
            ft.PopupMenuItem(
                content="Alle Player stoppen",
                icon=ft.Icons.STOP,
                on_click=self.host.stop_all,
            )
        )
        items.append(
            ft.PopupMenuItem(
                content="Alle stumm",
                icon=ft.Icons.VOLUME_OFF,
                on_click=self.host.mute_all,
            )
        )
        items.append(ft.PopupMenuItem())  # divider
        items.append(
            ft.PopupMenuItem(
                content="Beenden",
                icon=ft.Icons.EXIT_TO_APP,
                on_click=self.host.close_window,
            )
        )

        if hasattr(self.host, "file_menu_button") and self.host.file_menu_button:
            self.host.file_menu_button.items = items

    def clear_file_history(self) -> None:
        """Leert den gespeicherten Dateiverlauf und aktualisiert die Benutzeroberfläche.

        Input:
            Keine (außer self).

        Was passiert:
            1. Ruft save_file_history mit einer leeren Liste auf und aktualisiert self.host.file_history.
            2. Aktualisiert das Datei-Menü und den Quellen-Hinzufügen-Button.
            3. Setzt die Statuszeile und löst ein UI-Update der Flet-Page aus.

        Output:
            None: Setzt den Verlauf zurück und aktualisiert die UI-Elemente.
        """
        from src.runtime.settings import save_file_history

        self.host.file_history = save_file_history([])
        self.refresh_file_menu()
        self.refresh_source_button()
        if hasattr(self.host, "status") and self.host.status:
            self.host.status.value = "Dateiverlauf geleert."
        if hasattr(self.host, "page") and self.host.page:
            self.host.page.update()

    def clear_url_history(self) -> None:
        """Leert den gespeicherten URL-Verlauf und aktualisiert die Benutzeroberfläche.

        Input:
            Keine (außer self).

        Was passiert:
            1. Ruft save_url_history mit einer leeren Liste auf und aktualisiert self.host.url_history.
            2. Aktualisiert das Aufnahme-/Stream-Menü und den Quellen-Button.
            3. Setzt die Statusmeldung auf 'URL-Verlauf geleert.' und stößt page.update() an.

        Output:
            None: Setzt den URL-Verlauf zurück.
        """
        from src.runtime.settings import save_url_history

        self.host.url_history = save_url_history([])
        self.refresh_recordings_menu()
        self.refresh_source_button()
        if hasattr(self.host, "status") and self.host.status:
            self.host.status.value = "URL-Verlauf geleert."
        if hasattr(self.host, "page") and self.host.page:
            self.host.page.update()

    def build_file_action_items(self) -> list[ft.PopupMenuItem]:
        """Erstellt dateibezogene Menüeinträge für lokale Dateien, Pfade und Verlauf.

        Input:
            Keine (außer self).

        Was passiert:
            1. Erstellt Standard-Aktionen zum Öffnen lokaler Dateien oder Eingeben von Dateipfaden.
            2. Liest bis zu 8 Einträge aus dem Dateiverlauf aus und generiert dafür Menüpunkte samt Leeren-Option.
            3. Ergänzt Menüeinträge für Audio-Einstellungen und Tastaturkürzel.

        Output:
            list[ft.PopupMenuItem]: Liste von Flet-Popup-Menüeinträgen für Dateiaktionen.
        """
        items: list[ft.PopupMenuItem] = [
            ft.PopupMenuItem(
                content="Datei öffnen",
                icon=ft.Icons.FOLDER_OPEN,
                on_click=self.host.pick_local_files,
            ),
            ft.PopupMenuItem(
                content="Dateipfad eingeben",
                icon=ft.Icons.KEYBOARD_ALT,
                on_click=self.host.open_file_dialog,
            ),
        ]
        file_hist = list(getattr(self.host, "file_history", []) or [])
        if file_hist:
            items.append(ft.PopupMenuItem())
            items.append(
                ft.PopupMenuItem(
                    content=ft.Text("Zuletzt geöffnet (Dateien)", size=11, color=ft.Colors.OUTLINE),
                    disabled=True,
                )
            )
            for file_url in file_hist[:8]:
                from src.player.media_utils import media_src_to_path
                p = media_src_to_path(file_url)
                name = p.name if p else file_url
                display_name = (name[:30] + "...") if len(name) > 33 else name
                items.append(
                    ft.PopupMenuItem(
                        content=ft.Text(display_name, size=12),
                        icon=ft.Icons.MOVIE_OUTLINED,
                        tooltip=str(p or file_url),
                        on_click=lambda _e, src=file_url: self.host.add_sources([src]),
                    )
                )
            items.append(
                ft.PopupMenuItem(
                    content=ft.Text("Dateiverlauf leeren", size=11, color=ft.Colors.RED_300),
                    icon=ft.Icons.DELETE_OUTLINE,
                    on_click=lambda _e: self.clear_file_history(),
                )
            )
            items.append(ft.PopupMenuItem())
        else:
            items.append(
                ft.PopupMenuItem(
                    content="Dateiverlauf",
                    icon=ft.Icons.HISTORY,
                    on_click=self.host.open_file_history_dialog,
                    disabled=True,
                )
            )

        items.extend([
            ft.PopupMenuItem(
                content="Video trimmen / schneiden...",
                icon=ft.Icons.CONTENT_CUT,
                on_click=getattr(self.host, "pick_file_to_trim", None),
            ),
            ft.PopupMenuItem(
                content="Audio-Einstellungen...",
                icon=ft.Icons.VOLUME_UP,
                on_click=getattr(self.host, "open_audio_settings_dialog", None),
            ),
            ft.PopupMenuItem(
                content="Tastaturkürzel...",
                icon=ft.Icons.KEYBOARD,
                on_click=getattr(self.host, "open_shortcuts_dialog", None),
            ),
        ])
        return items

    # ---------------------------------------------------------
    # Stream / URL / Verlauf-Menü
    # ---------------------------------------------------------

    def build_recording_action_items(self) -> list[ft.PopupMenuItem]:
        """Erstellt aufnahme- und streambezogene Menüeinträge.

        Input:
            Keine (außer self).

        Was passiert:
            1. Erstellt Standard-Aktionen für URL-Eingabe und Hinzufügen mehrerer Quellen.
            2. Liest bis zu 8 Einträge aus dem URL-Verlauf aus und formatiert diese als klickbare Menüeinträge.
            3. Bietet eine Option zum Leeren des URL-Verlaufs an.

        Output:
            list[ft.PopupMenuItem]: Liste von Flet-Popup-Menüeinträgen für Stream-/URL-Aktionen.
        """
        items: list[ft.PopupMenuItem] = [
            ft.PopupMenuItem(
                content="URL eingeben",
                icon=ft.Icons.LINK,
                on_click=self.host.open_link_dialog,
            ),
            ft.PopupMenuItem(
                content="Mehrere Quellen",
                icon=ft.Icons.LIBRARY_ADD,
                on_click=self.host.open_multi_dialog,
            ),
        ]
        url_hist = list(getattr(self.host, "url_history", []) or [])
        if url_hist:
            items.append(ft.PopupMenuItem())
            items.append(
                ft.PopupMenuItem(
                    content=ft.Text("Zuletzt geöffnet (URLs)", size=11, color=ft.Colors.OUTLINE),
                    disabled=True,
                )
            )
            for u in url_hist[:8]:
                parsed = urlparse(u)
                clean_path = parsed.path.rstrip("/")
                display_name = f"{parsed.netloc}{clean_path}" if parsed.netloc else u
                display_name = (display_name[:30] + "...") if len(display_name) > 33 else display_name
                items.append(
                    ft.PopupMenuItem(
                        content=ft.Text(display_name, size=12),
                        icon=ft.Icons.LINK,
                        tooltip=u,
                        on_click=lambda _e, src=u: self.host.add_sources([src]),
                    )
                )
            items.append(
                ft.PopupMenuItem(
                    content=ft.Text("URL-Verlauf leeren", size=11, color=ft.Colors.RED_300),
                    icon=ft.Icons.DELETE_OUTLINE,
                    on_click=lambda _e: self.clear_url_history(),
                )
            )
        else:
            items.append(
                ft.PopupMenuItem(
                    content="URL-Verlauf",
                    icon=ft.Icons.HISTORY,
                    on_click=self.host.open_history_dialog,
                    disabled=True,
                )
            )
        return items

    def build_source_action_items(self) -> list[ft.PopupMenuItem]:
        """Kombiniert Datei- und Aufnahmeaktionen für das gemeinsame Quellen-Menü.

        Input:
            Keine (außer self).

        Was passiert:
            1. Ruft build_file_action_items() auf.
            2. Ruft build_recording_action_items() auf.
            3. Führt beide Listen zusammen.

        Output:
            list[ft.PopupMenuItem]: Kombinierte Liste aller Quellen-Menüpunkte.
        """
        return self.build_file_action_items() + self.build_recording_action_items()

    def refresh_source_button(self) -> None:
        """Aktualisiert das Dropdown-Menü des Plus-Buttons für Quellen.

        Input:
            Keine (außer self).

        Was passiert:
            1. Prüft, ob der add_source_button in der Host-Instanz vorhanden ist.
            2. Generiert die aktuellen Quellen-Aktionen über build_source_action_items().
            3. Weist die neuen Items dem Button zu.

        Output:
            None: Aktualisiert die Items des Flet-Buttons direkt.
        """
        if hasattr(self.host, "add_source_button") and self.host.add_source_button:
            self.host.add_source_button.items = self.build_source_action_items()

    def refresh_recordings_menu(self) -> None:
        """Aktualisiert das Verlauf-/Aufnahmen-Menü mit Stream-Aktionen und Schnellzugriff.

        Input:
            Keine (außer self).

        Was passiert:
            1. Generiert Basis-Stream-Aktionen über build_recording_action_items().
            2. Ergänzt Aktionen zum Laden der letzten Aufnahme bzw. der letzten 9 Aufnahmen.
            3. Weist die Menüpunkte dem recordings_menu_button der Host-Instanz zu.

        Output:
            None: Aktualisiert das Menü der Host-Instanz.
        """
        items = list(self.build_recording_action_items())
        items.append(ft.PopupMenuItem())  # divider
        items.extend([
            ft.PopupMenuItem(
                content="Letzte Aufnahme öffnen",
                icon=ft.Icons.PLAY_CIRCLE_FILLED,
                on_click=self.host.add_latest_recording,
            ),
            ft.PopupMenuItem(
                content="Letzte 9 Aufnahmen laden",
                icon=ft.Icons.GRID_VIEW,
                on_click=self.host.load_latest_recordings,
            ),
        ])
        if hasattr(self.host, "recordings_menu_button") and self.host.recordings_menu_button:
            self.host.recordings_menu_button.items = items

    # ---------------------------------------------------------
    # Downloads-Menü
    # ---------------------------------------------------------

    def toggle_download_prompt(self, _=None) -> None:
        """Schaltet die Einstellung für die Nachfrage bei Download-Abschluss um.

        Input:
            _ (Any, optional): Flet-Event-Parameter (wird ignoriert).

        Was passiert:
            1. Invertiert den aktuellen booleschen Wert von 'download_prompt_on_complete' in app_settings.
            2. Aktualisiert die zugehörige Checkbox in der UI, falls vorhanden.
            3. Speichert die geänderte Einstellung persistent über _save_app_settings ab.
            4. Aktualisiert das Download-Menü und führt page.update() aus.

        Output:
            None: Speichert die Einstellung und aktualisiert die Benutzeroberfläche.
        """
        new_value = not bool(self.host.app_settings.get("download_prompt_on_complete", False))
        if hasattr(self.host, "download_prompt_on_complete_checkbox") and self.host.download_prompt_on_complete_checkbox:
            self.host.download_prompt_on_complete_checkbox.value = new_value
        self.host._save_app_settings(download_prompt_on_complete=new_value)
        self.refresh_downloads_menu()
        if hasattr(self.host, "page") and self.host.page:
            self.host.page.update()

    def refresh_downloads_menu(self) -> None:
        """Aktualisiert die Menüeinträge des Download-Popup-Menüs.

        Input:
            Keine (außer self).

        Was passiert:
            1. Liest das konfigurierte Download-Verzeichnis und kürzt es für die Anzeige bei Bedarf.
            2. Liest den Status der Download-Abschluss-Nachfrage aus den Einstellungen.
            3. Erstellt Menüeinträge für Ordneraktionen, Abbruch/Bereinigung aktiver Downloads und Einstellungen.
            4. Weist die Menüeinträge dem downloads_menu_button der Host-Instanz zu.

        Output:
            None: Aktualisiert das Flet-Download-Menü.
        """
        prompt_on = bool(self.host.app_settings.get("download_prompt_on_complete", False))
        full_dir = str(self.host._display_download_dir())
        if len(full_dir) > 18:
            display_dir = full_dir[:8] + "..." + full_dir[-7:]
        else:
            display_dir = full_dir

        menu_items = [
            ft.PopupMenuItem(
                content="Ordner öffnen",
                icon=ft.Icons.FOLDER_OPEN,
                on_click=self.open_download_directory,
            ),
            ft.PopupMenuItem(
                content="Ordner ändern...",
                icon=ft.Icons.DRIVE_FILE_MOVE,
                on_click=self.host.choose_download_directory,
            ),
            ft.PopupMenuItem(
                content=ft.Text(f"Pfad: {display_dir}", size=11, color=ft.Colors.OUTLINE, no_wrap=True),
                icon=ft.Icons.INFO_OUTLINE,
                tooltip=full_dir,
                disabled=True,
            ),
            ft.PopupMenuItem(),  # divider
            ft.PopupMenuItem(
                content="Alle Downloads stoppen",
                icon=ft.Icons.STOP_CIRCLE,
                on_click=self.host.stop_all_downloads,
            ),
            ft.PopupMenuItem(
                content="Beendete leeren",
                icon=ft.Icons.CLEAR_ALL,
                on_click=self.host.clear_completed_downloads,
            ),
            ft.PopupMenuItem(),  # divider
            ft.PopupMenuItem(
                content="Aktion bei Abschluss",
                icon=ft.Icons.SETTINGS,
                disabled=True,
            ),
            ft.PopupMenuItem(
                content="Nachfragen",
                checked=prompt_on,
                on_click=self.toggle_download_prompt,
            ),
        ]
        if hasattr(self.host, "downloads_menu_button") and self.host.downloads_menu_button:
            self.host.downloads_menu_button.items = menu_items

    def open_download_directory(self, _=None) -> None:
        """Öffnet das konfigurierte Download-Verzeichnis im Standard-Dateimanager des Betriebssystems.

        Input:
            _ (Any, optional): Flet-Event-Parameter (wird ignoriert).

        Was passiert:
            1. Ermittelt das Download-Verzeichnis über self.host._display_download_dir().
            2. Löst den Pfad auf und prüft, ob das Verzeichnis im Dateisystem existiert.
            3. Öffnet den Pfad unter Windows via os.startfile() und aktualisiert die Statuszeile.
            4. Fängt eventuelle Dateisystemfehler ab und gibt sie in der Statuszeile aus.

        Output:
            None: Öffnet den Dateimanager und setzt den Status.
        """
        import os

        dir_str = self.host._display_download_dir()
        try:
            path = Path(dir_str).expanduser().resolve()
            if path.exists():
                os.startfile(str(path))  # type: ignore[attr-defined]
                self.host.status.value = f"Ordner geöffnet: {path}"
            else:
                self.host.status.value = "Ordner existiert nicht."
        except Exception as exc:
            self.host.status.value = f"Fehler: {exc}"
        if hasattr(self.host, "page") and self.host.page:
            self.host.page.update()

    # ---------------------------------------------------------
    # Roomcards-Menü
    # ---------------------------------------------------------

    def refresh_roomcards_menu(self) -> None:
        """Aktualisiert die Menüeinträge und den Klick-Handler des Roomcards-Menüs.

        Input:
            Keine (außer self).

        Was passiert:
            1. Prüft, ob roomcards_menu_button in der Host-Instanz existiert.
            2. Weist die on_click-Methode zum Öffnen des Roomcards-Web-UIs zu.
            3. Erstellt den PopupMenuItem-Eintrag für das Dropdown-Menü.

        Output:
            None: Konfiguriert den Flet-Roomcards-Button.
        """
        if hasattr(self.host, "roomcards_menu_button") and self.host.roomcards_menu_button:
            if hasattr(self.host.roomcards_menu_button, "on_click"):
                self.host.roomcards_menu_button.on_click = self.host.open_roomcards_web
            if hasattr(self.host.roomcards_menu_button, "items"):
                self.host.roomcards_menu_button.items = [
                    ft.PopupMenuItem(
                        content=ft.Text("Roomcards im Browser öffnen"),
                        on_click=self.host.open_roomcards_web,
                    ),
                ]
