"""Builder für kompakte aktive Downloadzeilen und abgeschlossene Downloadtabellen."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

import flet as ft

if TYPE_CHECKING:
    from src.player.player_grid import PlayerGridFlet


class DownloadPanelBuilder:
    """Erstellt kompakte Aktivzeilen und Tabellenzeilen für abgeschlossene Downloads."""

    def __init__(self, host: PlayerGridFlet) -> None:
        """Initialisiert den Builder mit der Host-Instanz.

        Input:
            host (PlayerGridFlet): Referenz auf die übergeordnete PlayerGrid-Anwendung.
        """
        self.host = host

    def build_download_rows(self, jobs: list[dict], tab_name: str) -> list[ft.Control]:
        """Erstellt die UI-Tabellenzeilen mit Download-Details, Status und Aktions-Buttons für die Download-Ansicht.

        Input:
            jobs (list[dict]): Liste anzuzeigender Download-Aufträge.
            tab_name (str): Aktueller Reiter ('active', 'kept', 'deleted').

        Was passiert:
            1. Leerprüfung: Liefert Hinweistexte bei leerer Auftragsliste.
            2. Kopfzeile: Aktive Downloads erhalten keine Spaltenüberschrift; abgeschlossene Listen behalten ihre Tabelle.
            3. Zeilenbau: Formatiert Aufträge absteigend nach Startzeit mit Fortschritt und passenden Aktionsschaltflächen.

        Output:
            list[ft.Control]: Liste von Flet-Controls (Zeilen) für die Tabellenanzeige.
        """
        host = self.host
        if not jobs:
            if tab_name == "kept":
                return [
                    ft.Text("Keine beibehaltenen Downloads.", color=ft.Colors.OUTLINE)
                ]
            if tab_name == "deleted":
                return [ft.Text("Keine gelöschten Downloads.", color=ft.Colors.OUTLINE)]
            return [ft.Text("Keine aktiven Downloads.", color=ft.Colors.OUTLINE)]

        header_controls = []
        if tab_name != "active":
            header_controls.extend(
                [
                    self.create_cell("Room", 190, bold=True),
                    self.create_cell("Typ", 100, bold=True),
                    self.create_cell("Geladen", 95, bold=True),
                    self.create_cell("Datei", 220, bold=True),
                    self.create_cell("", 36, bold=True),
                    self.create_cell("", 36, bold=True),
                    self.create_cell("", 36, bold=True),
                    self.create_cell("", 36, bold=True),
                    self.create_cell("", 36, bold=True),
                ]
            )

        rows: list[ft.Control] = (
            [ft.Row(height=0, spacing=0, controls=[])]
            if tab_name == "active"
            else [ft.Row(spacing=4, controls=header_controls)]
        )
        sorted_jobs = sorted(jobs, key=lambda x: x["started_at"], reverse=True)
        for job in sorted_jobs:
            file_name = "-"
            output_file: Path | None = job.get("output_file")
            if output_file:
                file_name = output_file.name
            running = job.get("returncode") is None
            playable = bool(output_file and output_file.exists())
            row_controls = []

            if tab_name == "active":
                downloaded_bytes = int(
                    job.get("downloaded_bytes", 0) or job.get("size_bytes", 0) or 0
                )
                total_bytes = int(
                    job.get("total_bytes", 0) or job.get("expected_bytes", 0) or 0
                )
                progress = (
                    min(1.0, downloaded_bytes / total_bytes)
                    if total_bytes > 0
                    else None
                )
                room_name = job.get("room_name") or job.get("room") or "-"
                speed = host._format_speed(job.get("speed_bytes_per_sec", 0.0))
                size = host._format_size(downloaded_bytes)
                duration = host._format_duration(job)
                row_controls.extend(
                    [
                        ft.Container(
                            width=6,
                            height=6,
                            border_radius=999,
                            bgcolor=ft.Colors.RED_400 if running else ft.Colors.GREEN_400,
                        ),
                        ft.Container(
                            width=130,
                            content=ft.Text(
                                f"{room_name} · {job.get('source_type') or '-'}",
                                size=10,
                                weight=ft.FontWeight.W_600,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                        ),
                        ft.Container(
                            width=210,
                            content=ft.Text(
                                file_name,
                                size=9,
                                color=ft.Colors.OUTLINE,
                                font_family="Consolas",
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                        ),
                        ft.Container(
                            expand=True,
                            content=ft.ProgressBar(
                                value=progress,
                                height=3,
                                bgcolor=ft.Colors.SURFACE_CONTAINER_HIGHEST,
                                color=ft.Colors.RED_400 if running else ft.Colors.GREEN_400,
                            ),
                        ),
                        ft.Container(
                            width=180,
                            content=ft.Text(
                                f"{speed} · {size} · {duration}",
                                size=9,
                                color=ft.Colors.OUTLINE,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                        ),
                        self.create_action_button(
                            icon=ft.Icons.PLAY_CIRCLE,
                            tooltip="Im Player starten",
                            disabled=not playable,
                            on_click=lambda _e, fp=output_file: host.play_download_file(fp),
                            width=22,
                            height=22,
                            icon_size=13,
                        ),
                        self.create_action_button(
                            icon=ft.Icons.ARTICLE_OUTLINED,
                            tooltip="Log-Datei öffnen",
                            disabled=host._download_log_path(job) is None,
                            on_click=lambda _e, current_job=job: host.open_download_log(
                                current_job
                            ),
                            width=22,
                            height=22,
                            icon_size=13,
                        ),
                        self.create_action_button(
                            icon=ft.Icons.STOP_CIRCLE,
                            tooltip="Download stoppen",
                            disabled=not running,
                            on_click=lambda _e, did=job["id"]: host.stop_download(did),
                            width=22,
                            height=22,
                            icon_size=13,
                        ),
                    ]
                )
            else:
                row_controls.extend(
                    [
                        self.create_cell(job.get("room_name") or job.get("room") or "-", 190),
                        self.create_cell(job.get("source_type") or "-", 100),
                        self.create_cell(
                            host._format_size(job.get("size_bytes", 0)),
                            95,
                            color=ft.Colors.GREEN_400,
                        ),
                        self.create_file_cell(file_name, 220),
                        ft.Container(
                            width=36,
                            content=self.create_action_button(
                                icon=ft.Icons.PLAY_CIRCLE,
                                tooltip="Im Player starten",
                                disabled=not playable,
                                on_click=lambda _e, fp=output_file: host.play_download_file(
                                    fp
                                ),
                            ),
                        ),
                        ft.Container(
                            width=36,
                            content=self.create_action_button(
                                icon=ft.Icons.CONTENT_CUT,
                                tooltip="Video schneiden / trimmen",
                                disabled=not playable,
                                icon_color=ft.Colors.AMBER_400,
                                on_click=lambda _e, fp=output_file: getattr(
                                    host, "open_manual_trim_dialog", lambda *a: None
                                )(fp),
                            ),
                        ),
                        ft.Container(
                            width=36,
                            content=self.create_action_button(
                                icon=ft.Icons.FOLDER_OPEN,
                                tooltip="Ordner im Explorer anzeigen",
                                disabled=not playable,
                                on_click=lambda _e, current_job=job: host.open_download_folder(
                                    current_job
                                ),
                            ),
                        ),
                        ft.Container(
                            width=36,
                            content=self.create_action_button(
                                icon=ft.Icons.ARTICLE_OUTLINED,
                                tooltip="Log-Datei öffnen",
                                disabled=host._download_log_path(job) is None,
                                on_click=lambda _e, current_job=job: host.open_download_log(
                                    current_job
                                ),
                            ),
                        ),
                        ft.Container(
                            width=36,
                            content=self.create_action_button(
                                icon=(
                                    ft.Icons.DELETE
                                    if tab_name == "kept"
                                    else ft.Icons.RESTORE
                                ),
                                tooltip=(
                                    "Aus Liste entfernen"
                                    if tab_name == "kept"
                                    else "Wiederherstellen"
                                ),
                                icon_color=(
                                    ft.Colors.RED_400
                                    if tab_name == "kept"
                                    else ft.Colors.GREEN_400
                                ),
                                on_click=lambda _e, did=job[
                                    "id"
                                ]: (
                                    host.remove_completed_download(did)
                                    if tab_name == "kept"
                                    else host.toggle_download_kept(did)
                                ),
                            ),
                        ),
                    ]
                )
            row_card = ft.Container(
                content=ft.Row(
                    spacing=6,
                    controls=row_controls,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                height=24 if tab_name == "active" else 26,
                bgcolor="#162032",
                border=ft.Border.all(1, "#26354A"),
                border_radius=4,
                padding=ft.Padding.symmetric(horizontal=8, vertical=0),
                margin=ft.Margin(0, 0, 0, 0) if tab_name == "active" else ft.Margin(0, 1, 0, 1),
            )
            # Proxy-Attribute für Test-Kompatibilität bereitstellen
            row_card.controls = row_controls  # type: ignore[attr-defined]
            rows.append(row_card)
        return rows

    def create_action_button(
        self,
        icon: ft.IconData,
        tooltip: str,
        on_click: Callable[..., Any],
        disabled: bool = False,
        icon_color: Any = None,
        width: int = 26,
        height: int = 26,
        icon_size: int = 15,
    ) -> ft.IconButton:
        """Erstellt eine einheitlich formatierte Icon-Schaltfläche für Download-Aktionen.

        Input:
            icon (ft.IconData): Symbol der Schaltfläche.
            tooltip (str): Quickinfo-Text.
            on_click (Callable): Klick-Handler.
            disabled (bool, optional): Deaktivierungszustand. Standard ist False.
            icon_color (Any, optional): Optionale Farbvorgabe für das Icon.

        Output:
            ft.IconButton: Fertig konfiguriertes Flet-Button-Control.
        """
        btn = ft.IconButton(
            tooltip=tooltip,
            disabled=disabled,
            width=width,
            height=height,
        )
        btn.icon = icon
        btn.icon_size = icon_size
        btn.icon_color = icon_color
        btn.style = ft.ButtonStyle(padding=0)
        btn.on_click = on_click
        return btn

    def create_cell(
        self,
        text: str,
        width: int,
        bold: bool = False,
        color: str | None = None,
        size: int = 10,
    ) -> ft.Container:
        """Erstellt eine standardisierte Tabellenzelle mit fester Breite und Textkürzung.

        Input:
            text (str): Zelleninhalt.
            width (int): Breite der Zelle in Pixeln.
            bold (bool, optional): Ob es sich um eine Kopfzeile handelt (Großbuchstaben und Fettschrift). Standard ist False.
            color (str | None, optional): Optionale Textfarbe.
            size (int, optional): Schriftgröße in Pixeln. Standard ist 10 gemäß Spezifikation.

        Output:
            ft.Container: Flet-Container mit der formatierten Tabellenzelle.
        """
        return ft.Container(
            width=width,
            content=ft.Text(
                text.upper() if bold else text,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
                weight=ft.FontWeight.W_600 if bold else None,
                color=color or (ft.Colors.OUTLINE if bold else None),
                size=size,
            ),
        )

    def create_file_cell(self, file_name: str, width: int) -> ft.Container:
        """Erstellt eine Pillen-Badge-Zelle zur Darstellung eines Download-Dateinamens.

        Input:
            file_name (str): Anzuzeigender Dateiname.
            width (int): Breite der Zelle in Pixeln.

        Output:
            ft.Container: Gestalteter Container im Pillen-Design.
        """
        if not file_name or file_name == "-":
            return self.create_cell("-", width)
        return ft.Container(
            width=width,
            content=ft.Container(
                padding=ft.Padding(5, 1, 5, 1),
                border_radius=3,
                bgcolor=ft.Colors.with_opacity(0.18, ft.Colors.BLUE_400),
                content=ft.Text(
                    file_name,
                    max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS,
                    color=ft.Colors.BLUE_200,
                    size=10,
                ),
            ),
        )
