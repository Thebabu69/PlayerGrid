from __future__ import annotations

import sys
from pathlib import Path
from typing import Any
import flet as ft

# Projekt-Root in sys.path aufnehmen, falls __main__.py direkt als Datei ausgeführt wird
_project_root = str(Path(__file__).resolve().parent.parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from src.player.cli import parse_args
from src.player.player_grid import PlayerGridFlet


def build_app(
    initial_sources: list[str],
    initial_cols: int,
    player_only: bool = False,
    auto_record_enabled: bool = True,
    initial_download_source: str | None = None,
    initial_start_download_source: str | None = None,
    open_roomcards_on_start: bool = False,
    initial_roomcard_keywords: str = "",
    initial_roomcard_tags: str = "",
    initial_roomcard_tag_mode: str | None = None,
    initial_roomcard_feed_url: str | None = None,
    embedded_roomcards_web: bool = False,
    roomcards_web_port: int = 8001,
):
    """Erzeugt die Flet-App-Einstiegsfunktion mit den konfigurierten Startparametern.

    Input:
        initial_sources (list[str]): Liste initial zu ladender Videoquellen oder Streams.
        initial_cols (int): Anfängliche Spaltenanzahl des Spieler-Gitters.
        player_only (bool): Gibt an, ob ein minimalistisches Fenster ohne Zusatz-Panels geöffnet wird.
        initial_download_source (str | None): Optionale Quelle zum sofortigen Öffnen des Download-Dialogs.
        initial_start_download_source (str | None): Optionale Quelle zum direkten Starten eines Downloads.
        open_roomcards_on_start (bool): Öffnet Roomcards beim Anwendungsstart.
        initial_roomcard_keywords (str): Vorausgewählte Stichwörter für den Roomcard-Filter.
        initial_roomcard_tags (str): Vorausgewählte Tags für den Roomcard-Filter.
        initial_roomcard_tag_mode (str | None): Filtermodus ('any' oder 'all') für Roomcard-Tags.
        initial_roomcard_feed_url (str | None): Optionale Feed-URL für die Roomcards.
        embedded_roomcards_web (bool): Startet den eingebetteten Roomcards-Web-Server parallel.
        roomcards_web_port (int): Port für den Roomcards-Web-Server.

    Was passiert:
        1. Prüfung / Validierung: Übernimmt und schließt die Startparameter in den Closure-Scope ein.
        2. Kernverarbeitung / Logik: Definiert die innere App-Funktion, die bei Flet-Start die Page initialisiert,
           den FilePicker registriert und die PlayerGridFlet-Instanz aufbaut.
        3. Abschluss / Rückgabe: Startet bei Bedarf den eingebetteten Web-Server und gibt die 'app'-Callback-Funktion zurück.

    Output:
        Callable[[ft.Page], None]: Flet-Einstiegsfunktion für ft.run().
    """
    def app(page: ft.Page):
        """Initialisiert die Page-Services, das PlayerGridFlet-Hauptfenster und optionale Web-Server.

        Input:
            page (ft.Page): Die Flet-Hauptseite des Fensters.

        Was passiert:
            1. Prüfung / Validierung: Registriert den Dateidialog (FilePicker) in den Page-Services.
            2. Kernverarbeitung / Logik: Instanziiert PlayerGridFlet mit allen übergebenen Startparametern
               und verknüpft den FilePicker mit der Instanz.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Startet bei aktiviertem embedded_roomcards_web
               den Roomcards-Web-Server im Hintergrund und fängt eventuelle Serverfehler ab.

        Output:
            None.
        """
        file_picker = ft.FilePicker()
        page.services.append(file_picker)

        player = PlayerGridFlet(
            page,
            initial_sources=initial_sources,
            initial_cols=initial_cols,
            player_only=player_only,
            auto_record_enabled=auto_record_enabled,
            initial_download_source=initial_download_source,
            initial_start_download_source=initial_start_download_source,
            open_roomcards_on_start=open_roomcards_on_start and not embedded_roomcards_web,
            initial_roomcard_keywords=initial_roomcard_keywords,
            initial_roomcard_tags=initial_roomcard_tags,
            initial_roomcard_tag_mode=initial_roomcard_tag_mode,
            initial_roomcard_feed_url=initial_roomcard_feed_url,
        )
        player._file_picker = file_picker

        if embedded_roomcards_web:
            from src.roomcards.web_server import open_roomcards_web_ui

            try:
                open_roomcards_web_ui(
                    port=roomcards_web_port,
                    on_open_room=player._open_roomcard_in_grid,
                    on_download_room=player._open_roomcard_download_dialog,
                )
            except Exception as e:
                print(f"[WARN] Roomcards-Web-Server (embedded) konnte nicht gestartet werden: {e}")

    return app


def main():
    """Haupteinstiegspunkt für PlayerGrid (unterstützt GUI-Start, Standalone-Recorder und CLI-Modi).

    Input:
        Keine (liest sys.argv über parse_args aus).

    Was passiert:
        1. Prüfung / Validierung: Parst die Befehlszeilenargumente und prüft auf erforderliche Parameter
           für Spezialmodi (z. B. Recorder, HLS-Download, Selftest, Video-DL, Roomcards).
        2. Kernverarbeitung / Logik: Verzweigt je nach gesetzten Flags direkt in Subprozess-Workflows
           (z. B. run_download_job, download_master_playlist_async, run_dist2_selftest, launch_roomcards_web)
           oder bereitet den regulären GUI-Start vor.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Beendet bei Subprozessen die Ausführung via SystemExit
           oder startet die Flet-Desktopanwendung via ft.run().

    Output:
        None.
    """
    parsed_args = parse_args(sys.argv[1:])

    if parsed_args.run_recorder:
        from src.runtime.dl_cb import run_download_job

        room_url = parsed_args.sources[0] if parsed_args.sources else ""
        if not room_url:
            raise SystemExit("Bitte eine Room-URL für den Recorder angeben.")
        if not parsed_args.output_dir:
            raise SystemExit("Bitte --output-dir für den Recorder angeben.")
        raise SystemExit(
            run_download_job(
                room_url,
                parsed_args.output_dir,
                log_file=parsed_args.log_file,
                output_file=parsed_args.output_file,
                parent_pid=getattr(parsed_args, "parent_pid", 0),
            )
        )

    if parsed_args.run_hls_download:
            from src.runtime.hls_download import download_master_playlist_async

            if not parsed_args.master_url or not parsed_args.output_file:
                raise SystemExit(
                    "Bitte --master-url und --output-file für HLS-Downloads angeben."
                )
                
            # HIER: Ein leeres Dummy-Dict für das ui_tracker-Argument mitsenden
            dummy_tracker: dict[str, Any] = {"status": "CLI-Mode", "size_mb": 0.0}
            
            download_master_playlist_async(
                parsed_args.master_url, 
                parsed_args.output_file,
                ui_tracker=dummy_tracker  # <--- Beseitigt den Pylance-Fehler sofort!
            )
            raise SystemExit(0)


    if parsed_args.run_dist2_selftest:
        from src.player.player_grid import run_dist2_selftest

        if not parsed_args.roomlist_url or not parsed_args.master_url:
            raise SystemExit("Bitte --roomlist-url und --master-url für den Selftest angeben.")
        raise SystemExit(
            run_dist2_selftest(
                parsed_args.roomlist_url,
                parsed_args.master_url,
                evidence_file=parsed_args.evidence_file,
            )
        )

    if parsed_args.run_video_dl:
        from src.runtime.dl_video_dl import run_video_dl_download

        if not parsed_args.master_url or not parsed_args.output_file:
            raise SystemExit("Bitte --master-url und --output-file angeben.")
        raise SystemExit(
            run_video_dl_download(parsed_args.master_url, parsed_args.output_file)
        )

    if parsed_args.run_roomcards_web_server:
        from src.roomcards.web_server import run_web_server

        run_web_server(
            port=parsed_args.web_port,
            roomcard_feed_url=parsed_args.roomcard_feed_url,
        )
        raise SystemExit(0)

    if parsed_args.roomcards_only:
        from src.roomcards.web_launcher import launch_roomcards_web

        launch_roomcards_web(
            port=parsed_args.web_port,
            roomcard_feed_url=parsed_args.roomcard_feed_url,
            keywords=parsed_args.roomcard_keywords or "",
            tags=parsed_args.roomcard_tags or "",
            tag_mode=parsed_args.roomcard_tag_mode,
            private=True,
        )
        raise SystemExit(0)

    # Web-UI ist seit 2026-08-19 der Default fuer --open-roomcards, analog zum
    # interaktiven Menue-Button (open_roomcards_web). --roomcards-web ist dafuer
    # nicht mehr noetig, bleibt aber ein no-op statt entfernt zu werden (Flag
    # wird an keiner anderen Stelle in diesem Pfad ausgewertet). Der Flet-Dialog
    # (open_roomcards_dialog) bleibt als Fallback im Code, wird hier aber nicht
    # mehr automatisch ausgeloest — s. Nutzer-Entscheidung, Review 2026-08-19.
    embedded_roomcards_web = bool(parsed_args.open_roomcards)

    ft.run(
        build_app(
            parsed_args.sources,
            parsed_args.cols,
            player_only=parsed_args.player_only,
            auto_record_enabled=not getattr(parsed_args, "no_record", False),
            initial_download_source=parsed_args.open_download_source,
            initial_start_download_source=parsed_args.start_download_source,
            open_roomcards_on_start=parsed_args.open_roomcards,
            initial_roomcard_keywords=parsed_args.roomcard_keywords or "",
            initial_roomcard_tags=parsed_args.roomcard_tags or "",
            initial_roomcard_tag_mode=parsed_args.roomcard_tag_mode,
            initial_roomcard_feed_url=parsed_args.roomcard_feed_url,
            embedded_roomcards_web=embedded_roomcards_web,
            roomcards_web_port=parsed_args.web_port,
        )
    )


if __name__ == "__main__":
    main()
