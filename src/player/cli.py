from __future__ import annotations

import argparse


def parse_args(argv: list[str]) -> argparse.Namespace:
    """Parst die Befehlszeilenargumente für den Start der PlayerGrid-Desktopanwendung.

    Input:
        argv (list[str]): Liste der Befehlszeilenargumente (typischerweise sys.argv[1:]).

    Was passiert:
        1. Prüfung / Validierung: Initialisiert einen ArgumentParser mit definierten Parametern
           für Videoquellen, Spaltenanzahl und Betriebsmodi (z. B. minimales Fenster, Web-Server, Hilfsprozesse).
        2. Kernverarbeitung / Logik: Definiert Flags für Recorder-, HLS-, Video-DL- und Roomcards-Subprozesse
           sowie Parameter für Port, URLs und Ausgabepfade.
        3. Abschluss / Rückgabe: Wertet die übergebenen Argumente über parser.parse_args(argv) aus
           und liefert das resultierende Namespace-Objekt zurück.

    Output:
        argparse.Namespace: Geparste Befehlszeilenargumente als Namespace-Objekt.
    """
    parser = argparse.ArgumentParser(
        description="Open a window with multiple video player instances."
    )
    parser.add_argument(
        "sources",
        nargs="*",
        help="Video files, file URIs, or stream URLs to open on startup.",
    )
    parser.add_argument(
        "--cols",
        type=int,
        default=3,
        choices=[1, 2, 3, 4],
        help="Initial grid column count.",
    )
    parser.add_argument(
        "--player-only",
        action="store_true",
        help="Open a minimal window that contains only the player grid.",
    )
    parser.add_argument(
        "--no-record",
        action="store_true",
        help="Deaktiviert automatische Aufnahme für geöffnete Quellen.",
    )
    parser.add_argument("--run-recorder", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument(
        "--run-hls-download", action="store_true", help=argparse.SUPPRESS
    )
    parser.add_argument("--run-video-dl", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument(
        "--run-dist2-selftest", action="store_true", help=argparse.SUPPRESS
    )
    parser.add_argument("--parent-pid", type=int, default=0, help=argparse.SUPPRESS)
    parser.add_argument("--output-dir", help=argparse.SUPPRESS)
    parser.add_argument("--log-file", help=argparse.SUPPRESS)
    parser.add_argument("--open-download-source", help=argparse.SUPPRESS)
    parser.add_argument("--start-download-source", help=argparse.SUPPRESS)
    parser.add_argument("--open-roomcards", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--roomcards-only", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--roomcard-keywords", help=argparse.SUPPRESS)
    parser.add_argument("--roomcard-tags", help=argparse.SUPPRESS)
    parser.add_argument("--roomcard-tag-mode", help=argparse.SUPPRESS)
    parser.add_argument("--roomcard-feed-url", help=argparse.SUPPRESS)
    parser.add_argument("--roomcards-web", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--roomcards-private", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--web-port", type=int, default=8001, help=argparse.SUPPRESS)
    parser.add_argument("--run-roomcards-web-server", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--roomlist-url", help=argparse.SUPPRESS)
    parser.add_argument("--master-url", help=argparse.SUPPRESS)
    parser.add_argument("--output-file", help=argparse.SUPPRESS)
    parser.add_argument("--evidence-file", help=argparse.SUPPRESS)
    return parser.parse_args(argv)
