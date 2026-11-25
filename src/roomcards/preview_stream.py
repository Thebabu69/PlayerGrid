# src/roomcards/preview_stream.py
"""
Preview-Room row3: JPEG-Streaming + Handoff-Übergabe.

JpegStreamer   – zieht periodisch JPEG-Frames aus einer aufgelösten Stream-URL
                 per ffmpeg und liefert sie als bytes zurück.
PreviewHandoff – verpackt die für den Player-Start benötigten Stream-Metadaten
                 und übergibt sie als einfaches Dict.
"""

from __future__ import annotations

import re
import subprocess
from src.runtime.core import spawn_supervised_process
import threading
from dataclasses import dataclass, field
from typing import Any, Callable
from urllib.parse import urljoin
from urllib.request import Request, urlopen

# ---------------------------------------------------------------------------
# JPEG-Streamer
# ---------------------------------------------------------------------------


class JpegStreamer:
    """Extrahiert kontinuierlich JPEG-Frames aus einer HLS/RTMP/HTTP-Stream-URL mittels ffmpeg.

    Aufgabe:
        Startet einen ffmpeg-Subprozess, der Videobilder aus dem Stream dekodiert,
        in JPEG-Frames konvertiert und diese sequenziell an einen Callback übergibt.

    Attribute:
        stream_url (str): Die Quell-URL des Videostreams.
        on_frame (Callable[[bytes], None]): Callback-Funktion für jeden empfangenen Frame.
        fps (float): Gewünschte Bildrate in Frames pro Sekunde.
        ffmpeg_bin (str): Pfad zur ausführbaren ffmpeg-Datei.
    """

    def __init__(
        self,
        stream_url: str,
        on_frame: Callable[[bytes], None],
        fps: float = 3.0,
        ffmpeg_bin: str | None = None,
    ) -> None:
        """Initialisiert den JPEG-Streamer mit Quell-URL, Frame-Callback, FPS-Rate und ffmpeg-Pfad.

        Input:
            stream_url (str): Die Quell-URL des HLS/HTTP-Streams.
            on_frame (Callable[[bytes], None]): Callback, der die extrahierten JPEG-Bytes erhält.
            fps (float): Zu extrahierende Bildrate in Bildern pro Sekunde (Standard: 3.0).
            ffmpeg_bin (str | None): Optionaler Pfad zu ffmpeg; falls None, wird ffmpeg automatisch aufgelöst.

        Was passiert:
            1. Prüfung / Validierung: Speichert Stream-URL, Callback und Bildrate; ermittelt den ffmpeg-Pfad via resolve_command().
            2. Kernverarbeitung / Logik / Seiteneffekte: Initialisiert Thread- und Stop-Event-Referenzen.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Instanz ist für den Aufruf von start() vorbereitet.

        Output:
            None: Keine Rückgabe.
        """
        from src.runtime.core import resolve_command

        self.stream_url = stream_url
        self.on_frame = on_frame
        self.fps = fps
        self.ffmpeg_bin = ffmpeg_bin or resolve_command("ffmpeg")

        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Startet die Frame-Extraktion in einem separaten Hintergrund-Thread.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob bereits ein aktiver Thread läuft; bricht in diesem Fall vorzeitig ab.
            2. Kernverarbeitung / Logik / Seiteneffekte: Setzt das Stop-Event zurück, erstellt einen Daemon-Thread mit Ziel _run() und startet diesen.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Startet die asynchrone Frame-Verarbeitung.

        Output:
            None: Keine Rückgabe.
        """
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self, wait: bool = False, timeout: float = 5.0) -> None:
        """Beendet den ffmpeg-Prozess und entkoppelt das Warten auf den Hintergrund-Thread.

        Input:
            wait (bool): Ob synchron auf das Beenden des Hintergrund-Threads gewartet werden soll (Standard: False).
            timeout (float): Maximale Wartezeit in Sekunden (Standard: 5.0).

        Was passiert:
            1. Prüfung / Validierung: Setzt das interne Stop-Event (_stop_event).
            2. Kernverarbeitung / Logik / Seiteneffekte: Beendet den aktiven ffmpeg-Subprozess hart via proc.kill().
            3. Abschluss / Rückgabe / Fehlerbehandlung: Wartet synchron via join(), falls wait=True und keine laufende asyncio-Loop aktiv ist; lagert das Warten andernfalls in einen separaten Cleanup-Thread aus, um UI-Threads nicht zu blockieren.

        Output:
            None: Keine Rückgabe.
        """
        self._stop_event.set()

        proc = getattr(self, "_proc", None)
        if proc:
            self._proc = None
            try:
                proc.kill()
            except Exception:
                pass

        thread = self._thread
        self._thread = None

        if thread and thread.is_alive():
            has_running_loop = False
            try:
                import asyncio
                asyncio.get_running_loop()
                has_running_loop = True
            except RuntimeError:
                has_running_loop = False

            if wait and not has_running_loop:
                thread.join(timeout=timeout)
            else:
                cleanup_thread = threading.Thread(
                    target=lambda: thread.join(timeout=timeout),
                    daemon=True,
                    name="preview-stream-cleanup",
                )
                cleanup_thread.start()

    async def stop_async(self, timeout: float = 5.0) -> None:
        """Asynchroner Stop, der das Warten auf den Hintergrund-Thread in asyncio.to_thread kapselt.

        Input:
            timeout (float): Maximale Wartezeit in Sekunden für thread.join (Standard: 5.0).

        Was passiert:
            1. Prüfung / Validierung: Setzt das Stop-Event und ermittelt die laufenden Prozess- und Thread-Objekte.
            2. Kernverarbeitung / Logik / Seiteneffekte: Bricht den Subprozess hart ab und setzt die internen Referenzen zurück.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Führt das thread.join() nicht-blockierend über asyncio.to_thread aus.

        Output:
            None: Keine Rückgabe.
        """
        import asyncio

        self._stop_event.set()

        proc = getattr(self, "_proc", None)
        if proc:
            self._proc = None
            try:
                proc.kill()
            except Exception:
                pass

        thread = self._thread
        self._thread = None

        if thread and thread.is_alive():
            await asyncio.to_thread(thread.join, timeout)

    def is_running(self) -> bool:
        """Prüft, ob der Streaming-Thread und der Extraktionsprozess aktiv laufen.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Überprüft, ob das Thread-Objekt existiert und is_alive() True liefert.
            2. Kernverarbeitung / Logik / Seiteneffekte: Wertet den Lebenszyklusstatus aus.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das Ergebnis als booleschen Wert zurück.

        Output:
            bool: True, wenn der Streaming-Thread aktiv läuft; andernfalls False.
        """
        return bool(self._thread and self._thread.is_alive())

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _build_command(self) -> list[str]:
        """Baut den ffmpeg-Kommandozeilenaufruf zur JPEG-Bildextrahierung über stdout zusammen.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Verwendet die hinterlegte ffmpeg-Binärdatei, Bildrate und Stream-URL.
            2. Kernverarbeitung / Logik / Seiteneffekte: Konfiguriert Parameter für Low-Latency-Decoding (-nobuffer, -flags low_delay, -analyzeduration 0, -vf fps=..., -f image2pipe, -vcodec mjpeg).
            3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt die Argumentenliste für den Subprozess zurück.

        Output:
            list[str]: Liste der Kommandozeilenargumente für ffmpeg.
        """
        # -vf fps=N  → genau N Frames pro Sekunde extrahieren
        # pipe:1     → JPEG-Daten auf stdout schreiben
        return [
            self.ffmpeg_bin,
            "-loglevel",
            "error",
            "-fflags",
            "+nobuffer+genpts",
            "-flags",
            "low_delay",
            "-probesize",
            "32000",
            "-analyzeduration",
            "0",
            "-i",
            self.stream_url,
            "-vf",
            f"fps={self.fps}",
            "-q:v",
            "3",
            "-f",
            "image2pipe",
            "-vcodec",
            "mjpeg",
            "pipe:1",
        ]

    def _run(self) -> None:
        """Startet den ffmpeg-Subprozess und liest die generierten Videobilder in einer Schleife aus.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Prüft, ob das Stop-Event bereits gesetzt ist; baut das Kommando via _build_command().
            2. Kernverarbeitung / Logik / Seiteneffekte: Startet den Subprozess via spawn_supervised_process() (unter Windows mit CREATE_NO_WINDOW) und ruft _read_frames() auf.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Beendet und bereinigt im finally-Block den Subprozess zuverlässig und schließt geöffnete Pipes; fängt fehlendes ffmpeg (FileNotFoundError) still ab.

        Output:
            None: Keine Rückgabe.
        """
        if self._stop_event.is_set():
            return
        cmd = self._build_command()
        try:
            kwargs = {}
            import sys
            if sys.platform.startswith("win"):
                kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW

            proc = spawn_supervised_process(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                **kwargs
            )
        except FileNotFoundError:
            # ffmpeg nicht gefunden – still beenden
            return
            
        self._proc = proc

        try:
            self._read_frames(proc)
        finally:
            self._proc = None
            try:
                proc.kill()
                proc.wait(timeout=1.0)
            except Exception:
                pass
            try:
                if proc.stdout:
                    proc.stdout.close()
            except Exception:
                pass

    def _read_frames(self, proc: subprocess.Popen[Any]) -> None:
        """Liest MJPEG-Frames blockweise aus der Standardausgabe von ffmpeg und übergibt sie an den Callback.

        Input:
            proc (subprocess.Popen[Any]): Der aktive ffmpeg-Subprozess mit geöffneter stdout-Pipe.

        Was passiert:
            1. Prüfung / Validierung: Überprüft die stdout-Pipe und liest Chunks von je 4096 Bytes in einen internen Puffer ein.
            2. Kernverarbeitung / Logik / Seiteneffekte: Erkennt vollständige JPEG-Bilder anhand der Start- (FF D8) und End-Marker (FF D9) und extrahiert diese.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Übergibt jeden vollständigen Frame an self.on_frame() und fängt Callback-Ausnahmen sicher ab.

        Output:
            None: Keine Rückgabe.
        """
        buf = b""
        SOI = b"\xff\xd8"
        EOI = b"\xff\xd9"

        assert proc.stdout is not None
        while not self._stop_event.is_set():
            chunk = proc.stdout.read(4096)
            if not chunk:
                break
            buf += chunk

            # Suche vollständige JPEG-Frames im Puffer
            while True:
                start = buf.find(SOI)
                if start == -1:
                    buf = b""
                    break
                end = buf.find(EOI, start + 2)
                if end == -1:
                    buf = buf[start:]
                    break
                frame = buf[start : end + 2]
                buf = buf[end + 2 :]
                try:
                    self.on_frame(frame)
                except Exception:
                    pass


# ---------------------------------------------------------------------------
# Video-Vorschau ohne Neu-Kodierung (fragmentiertes MP4)
# ---------------------------------------------------------------------------

PREVIEW_TARGET_HEIGHT = 480
_PREVIEW_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
_STREAM_INF_RESOLUTION_RE = re.compile(r"RESOLUTION=(\d+)x(\d+)", re.IGNORECASE)


def parse_hls_variants(master_text: str, base_url: str) -> list[tuple[int, str]]:
    """Liest (Höhe, absolute URL) je Videovariante aus einer HLS-Master-Playlist.

    Input:
        master_text (str): Roher M3U8-Text der Master-Playlist.
        base_url (str): Basis-URL zur Auflösung relativer Varianten-Pfade.

    Was passiert:
        1. Prüfung / Validierung: Durchläuft zeilenweise den Text der Master-Playlist und ignoriert leere Zeilen.
        2. Kernverarbeitung / Logik / Seiteneffekte: Sucht nach '#EXT-X-STREAM-INF' mit Auflösungsattribut (RESOLUTION=WxH) und merkt sich die vertikale Pixelhöhe. Löst die nachfolgende URI über urljoin() absolut auf.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Aggregiert alle gefundenen Varianten als Liste von Tupeln (Höhe, absolute URL).

    Output:
        list[tuple[int, str]]: Liste von Tupeln bestehend aus Video-Höhe (in Pixeln) und absoluter URL.
    """
    variants: list[tuple[int, str]] = []
    pending_height: int | None = None
    for raw_line in master_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#EXT-X-STREAM-INF"):
            match = _STREAM_INF_RESOLUTION_RE.search(line)
            pending_height = int(match.group(2)) if match else 0
            continue
        if line.startswith("#"):
            continue
        if pending_height is not None:
            variants.append((pending_height, urljoin(base_url, line)))
            pending_height = None
    return variants


def choose_preview_variant(
    variants: list[tuple[int, str]], target_height: int = PREVIEW_TARGET_HEIGHT
) -> str | None:
    """Wählt die gewünschte Variante nach ``target_height``.

    Input:
        variants (list[tuple[int, str]]): Liste von verfügbaren Varianten als (Höhe, URL)-Tupel.
        target_height (int): Gewünschte Zielhöhe in Pixeln (Standard: PREVIEW_TARGET_HEIGHT / 480).

    Was passiert:
        1. Prüfung / Validierung: Filtert Varianten mit bekannter Höhe (> 0) heraus. Ist keine bekannt, wird die erste vorhandene Variante zurückgegeben.
        2. Kernverarbeitung / Logik / Seiteneffekte: Bei target_height <= 0 oder >= 1080 wird die maximale Auflösung gewählt. Andernfalls wird die kleinste Variante gewählt, deren Höhe mindestens target_height beträgt.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt die passende Stream-URL zurück, oder None, falls keine Varianten existieren.

    Output:
        str | None: URL der ausgewählten Variante oder None bei leerer Liste.
    """
    known = [item for item in variants if item[0] > 0]
    if not known:
        return variants[0][1] if variants else None
    if target_height is None or target_height <= 0 or target_height >= 1080:
        return max(known, key=lambda x: x[0])[1]
    at_least = sorted((item for item in known if item[0] >= target_height), key=lambda x: x[0])
    if at_least:
        return at_least[0][1]
    return max(known, key=lambda x: x[0])[1]


def _default_fetch_hls(url: str, timeout: float = 8.0) -> str:
    """Ruft die Master-Playlist via HTTP ab.

    Input:
        url (str): URL der abzurufenden HLS-Master-Playlist.

    Was passiert:
        1. Prüfung / Validierung: Erstellt ein Request-Objekt mit Standard-User-Agent-Header.
        2. Kernverarbeitung / Logik / Seiteneffekte: Führt urlopen() mit dem konfigurierten Timeout aus und liest die Response.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Dekodiert die Antwort als UTF-8 mit Fehlerersetzung.

    Output:
        str: Der Textinhalt der Master-Playlist.
    """
    request = Request(url, headers={"User-Agent": _PREVIEW_USER_AGENT})
    with urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", errors="replace")


def pick_preview_variant(
    master_url: str,
    target_height: int = PREVIEW_TARGET_HEIGHT,
    fetch: Callable[[str], str] | None = None,
    timeout: float = 8.0,
) -> str:
    """Liefert die URL der Vorschau-Variante; bei jedem Fehler die Master-URL selbst.

    Input:
        master_url (str): URL der Master-Playlist oder direkte Stream-URL.
        target_height (int): Gewünschte Zielhöhe in Pixeln (Standard: PREVIEW_TARGET_HEIGHT).
        fetch (Callable[[str], str] | None): Optionale Funktion zum Abrufen des Playlist-Inhalts; Standard ist _default_fetch_hls.
        timeout (float): Timeout in Sekunden für den Standard-HTTP-Abruf.

    Was passiert:
        1. Prüfung / Validierung: Prüft, ob '.m3u8' in der URL enthalten ist; falls nicht, wird master_url direkt zurückgegeben.
        2. Kernverarbeitung / Logik / Seiteneffekte: Ruft den Playlist-Text ab, parst die Varianten und wählt die passende Zielauflösung via choose_preview_variant().
        3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt alle Ausnahmen ab und gibt im Fehlerfall unverändert master_url zurück.

    Output:
        str: Die aufgelöste Varianten-URL oder die ursprüngliche Master-URL.
    """
    if ".m3u8" not in master_url.lower():
        return master_url

    try:
        text = fetch(master_url) if fetch else _default_fetch_hls(master_url, timeout=timeout)
        chosen = choose_preview_variant(
            parse_hls_variants(text, master_url), target_height
        )
    except Exception:
        return master_url
    return chosen or master_url


class Mp4CopyStreamer(JpegStreamer):
    """Kopiert den H.264-Videostream (ohne Ton) verlustfrei als fragmentiertes MP4 (fMP4).

    Aufgabe:
        Remuxt einen HLS-Videostream ohne Re-Encoding mittels ffmpeg direkt in fragmentiertes MP4
        und reicht die Datenblöcke mit minimaler CPU-Last und nativer Bildrate an den Callback weiter.

    Attribute:
        stream_url (str): Die Quell-URL des Videostreams.
        on_frame (Callable[[bytes], None]): Callback, der rohe MP4-Byteblöcke empfängt.
        ffmpeg_bin (str): Pfad zur ausführbaren ffmpeg-Datei.
    """

    def __init__(
        self,
        stream_url: str,
        on_frame: Callable[[bytes], None],
        ffmpeg_bin: str | None = None,
    ) -> None:
        """Initialisiert den MP4-Stream-Kopierer für ressourcenschonendes Stream-Passthrough.

        Input:
            stream_url (str): Die Quell-URL des HLS-Streams.
            on_frame (Callable[[bytes], None]): Callback für MP4-Byte-Pakete.
            ffmpeg_bin (str | None): Optionaler Pfad zu ffmpeg.

        Was passiert:
            1. Prüfung / Validierung: Ruft den Basisklassen-Konstruktor mit fps=0.0 auf.
            2. Kernverarbeitung / Logik / Seiteneffekte: Initialisiert Parameter für Passthrough-Remuxing.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Instanz ist startbereit.

        Output:
            None: Keine Rückgabe.
        """
        super().__init__(stream_url, on_frame, fps=0.0, ffmpeg_bin=ffmpeg_bin)

    def _build_command(self) -> list[str]:
        """Baut den ffmpeg-Befehl zum verlustfreien Remuxen nach fragmentiertem MP4 via stdout.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Konfiguriert Quell-URL und Zielformat.
            2. Kernverarbeitung / Logik / Seiteneffekte: Setzt Video-Codec auf copy (-c:v copy), deaktiviert Audio (-an) und aktiviert fragmentiertes MP4 (-movflags frag_keyframe+empty_moov+default_base_moof).
            3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt die Argumentenliste für den Subprozess zurück.

        Output:
            list[str]: Liste der Kommandozeilenargumente für ffmpeg.
        """
        return [
            self.ffmpeg_bin,
            "-loglevel",
            "error",
            "-fflags",
            "+nobuffer",
            "-probesize",
            "32000",
            "-analyzeduration",
            "0",
            "-i",
            self.stream_url,
            "-map",
            "0:v:0",
            "-an",
            "-c:v",
            "copy",
            "-flush_packets",
            "1",
            "-f",
            "mp4",
            "-movflags",
            "frag_keyframe+empty_moov+default_base_moof",
            "pipe:1",
        ]

    def _read_frames(self, proc: subprocess.Popen[bytes]) -> None:
        """Reicht die fragmentierte MP4-Ausgabe von ffmpeg blockweise an den Callback weiter.

        Input:
            proc (subprocess.Popen[bytes]): Der aktive ffmpeg-Subprozess mit stdout-Stream.

        Was passiert:
            1. Prüfung / Validierung: Stellt sicher, dass proc.stdout vorhanden ist, und wählt read1 bzw. read.
            2. Kernverarbeitung / Logik / Seiteneffekte: Liest bis zu 65536 Bytes je Block in einer Schleife, solange das Stop-Event nicht gesetzt ist.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Leitet jeden Datenblock an self.on_frame() weiter und fängt etwaige Callback-Fehler ab.

        Output:
            None: Keine Rückgabe.
        """
        assert proc.stdout is not None
        reader = getattr(proc.stdout, "read1", proc.stdout.read)
        while not self._stop_event.is_set():
            chunk = reader(65536)
            if not chunk:
                break
            try:
                self.on_frame(chunk)
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Preview → Player Handoff
# ---------------------------------------------------------------------------


@dataclass
class StreamHandoff:
    """Träger-Objekt für die Übergabe vom Preview-Room an den Player.

    Aufgabe:
        Bündelt Raumidentifikator, Anzeigename, aufgelöste Stream-URL und Metadaten
        zur nahtlosen Übergabe an die Player-Grid-Wiedergabe.

    Attribute:
        room_id (str): Eindeutige Kennung des Raums.
        room_name (str): Anzeigename des Raums.
        resolved_url (str): Aufgelöste HLS-Wiedergabe-URL.
        stream_meta (dict[str, str]): Zusätzliche Metadaten zum Stream.
    """

    room_id: str
    room_name: str
    resolved_url: str
    stream_meta: dict[str, str] = field(default_factory=dict)
    def as_dict(self) -> dict[str, str]:
        """Konvertiert die Handoff-Metadaten in ein flaches Wörterbuch für den Player-Start.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Liest room_id, room_name und resolved_url aus.
            2. Kernverarbeitung / Logik / Seiteneffekte: Verschmilzt die Felder mit stream_meta in einem neuen Wörterbuch.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das serialisierbare Dictionary zurück.

        Output:
            dict[str, str]: Wörterbuch mit allen Handoff-Parametern.
        """
        return {
            "room_id": self.room_id,
            "room_name": self.room_name,
            "resolved_url": self.resolved_url,
            **self.stream_meta,
        }


class PreviewHandoff:
    """Verwaltet die Handoff-Übergabe aus dem Preview-Room an den Player.

    Aufgabe:
        Nimmt die aus dem Vorschaufenster ermittelten Stream-Daten entgegen,
        speichert sie zwischen und benachrichtigt registrierte Listener über den Übergabestart.

    Attribute:
        _current (StreamHandoff | None): Das aktuell vorbereitete Übergabe-Objekt.
        _callbacks (list[Callable[[StreamHandoff], None]]): Registrierte Listener-Callbacks.
    """

    def __init__(self) -> None:
        """Initialisiert die Handoff-Verwaltung mit leerem Übergabezustand.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Bereitet den internen Zustand vor.
            2. Kernverarbeitung / Logik / Seiteneffekte: Setzt _current auf None und initialisiert die Callback-Liste.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Instanz ist einsatzbereit.

        Output:
            None: Keine Rückgabe.
        """
        self._current: StreamHandoff | None = None
        self._callbacks: list[Callable[[StreamHandoff], None]] = []

    def on_handoff(self, callback: Callable[[StreamHandoff], None]) -> None:
        """Registriert einen Callback, der bei jeder neuen Übergabe aufgerufen wird.

        Input:
            callback (Callable[[StreamHandoff], None]): Aufzurufende Funktion bei Übergabe.

        Was passiert:
            1. Prüfung / Validierung: Nimmt die Callback-Referenz entgegen.
            2. Kernverarbeitung / Logik / Seiteneffekte: Fügt den Callback an self._callbacks an.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Schließt die Registrierung ab.

        Output:
            None: Keine Rückgabe.
        """
        self._callbacks.append(callback)

    def prepare(
        self,
        room_id: str,
        room_name: str,
        resolved_url: str,
        stream_meta: dict[str, str] | None = None,
    ) -> StreamHandoff:
        """Bereitet das StreamHandoff-Objekt vor und benachrichtigt alle registrierten Listener.

        Input:
            room_id (str): Eindeutige Kennung des Raums.
            room_name (str): Name des Raums.
            resolved_url (str): Aufgelöste Stream-URL.
            stream_meta (dict[str, str] | None): Optionale zusätzliche Metadaten.

        Was passiert:
            1. Prüfung / Validierung: Erstellt ein neues StreamHandoff-Objekt mit den übergebenen Parametern.
            2. Kernverarbeitung / Logik / Seiteneffekte: Speichert das Objekt in self._current und iteriert über alle registrierten Callbacks.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt Ausnahmen in Callbacks ab und gibt das vorbereitete Objekt zurück.

        Output:
            StreamHandoff: Das erstellte Übergabe-Objekt.
        """
        self._current = StreamHandoff(
            room_id=room_id,
            room_name=room_name,
            resolved_url=resolved_url,
            stream_meta=stream_meta or {},
        )
        for cb in self._callbacks:
            try:
                cb(self._current)
            except Exception:
                pass
        return self._current

    def get_payload(self) -> StreamHandoff | None:
        """Liefert das aktuell vorbereitete Übergabe-Objekt oder None.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Liest self._current aus.
            2. Kernverarbeitung / Logik / Seiteneffekte: Holt den gespeicherten Zustand.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das StreamHandoff-Objekt oder None zurück.

        Output:
            StreamHandoff | None: Das aktuelle Übergabe-Objekt oder None, falls keines vorliegt.
        """
        return self._current

    def clear(self) -> None:
        """Setzt das aktuelle Übergabe-Objekt zurück.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Greift auf self._current zu.
            2. Kernverarbeitung / Logik / Seiteneffekte: Setzt _current auf None.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt den gehaltenen Zustand frei.

        Output:
            None: Keine Rückgabe.
        """
        self._current = None
