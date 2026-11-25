from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional


class HostAdapter(ABC):
    """Abstrakte Basisklasse und Schnittstellendefinition für host-spezifische Video-Downloader."""

    @abstractmethod
    def supports(self, video_url: str) -> bool:
        """Prüft, ob dieser Host-Adapter die angegebene Video-URL unterstützt.

        Input:
            video_url (str): Zu prüfende Quell-URL des Videos.

        Was passiert:
            1. Prüfung / Validierung: Analysiert Domain oder Muster der URL.
            2. Kernverarbeitung / Logik / Seiteneffekte: Gleicht die URL gegen unterstützte Host-Kriterien ab.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt True zurück bei Übereinstimmung, andernfalls False.

        Output:
            bool: True, wenn die URL von diesem Adapter verarbeitet werden kann, sonst False.
        """

    @abstractmethod
    def get_stream_url(self, video_url: str, target_itag: int) -> Optional[str]:
        """Ermittelt die direkte HTTP-Streaming-URL für ein bestimmtes Stream-Format bzw. itag.

        Input:
            video_url (str): Quell-URL des Videos.
            target_itag (int): Format-Identifikator (z. B. YouTube itag).

        Was passiert:
            1. Prüfung / Validierung: Validiert Video-URL und Formatkennung.
            2. Kernverarbeitung / Logik / Seiteneffekte: Fragt Metadaten ab und sucht den passenden Stream-Link.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt die gefundene Stream-URL zurück oder None, falls nicht auffindbar.

        Output:
            Optional[str]: Direkte Medien-Stream-URL oder None bei Nichterreichbarkeit.
        """

    @abstractmethod
    def get_ranges(
        self, video_url: str, target_itag: int
    ) -> Optional[dict[str, tuple[int, int]]]:
        """Liefert Byte-Bereiche für Initialisierungs- und Index-Segmente für chunked Streaming.

        Input:
            video_url (str): Quell-URL des Videos.
            target_itag (int): Format-Identifikator (itag).

        Was passiert:
            1. Prüfung / Validierung: Überprüft Vorhandensein von Segmentierungsangaben für das Zielformat.
            2. Kernverarbeitung / Logik / Seiteneffekte: Extrahiert Start- und End-Offsets für Init- und Indexbereiche.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Baut ein Dictionary mit Bereichstupeln auf oder liefert None.

        Output:
            Optional[dict[str, tuple[int, int]]]: Dictionary mit Byte-Range-Tupeln oder None.
        """

    @abstractmethod
    def download_and_merge(
        self,
        video_url: str,
        output_dir: str = "downloads",
        referer: Optional[str] = None,
        cookies: Optional[str] = None,
        container: str = "mkv",
        **kwargs,
    ) -> Optional[str]:
        """Lädt Audio- und Video-Streams herunter und führt sie im Zielcontainer zusammen.

        Input:
            video_url (str): Quell-URL des herunterzuladenden Videos.
            output_dir (str): Zielverzeichnis für die Ausgabedatei (Standard: "downloads").
            referer (Optional[str]): Optionaler Referer-Header für HTTP-Anfragen.
            cookies (Optional[str]): Optionale Cookie-Angabe oder Pfad zur Cookie-Datei.
            container (str): Ziel-Containerformat (z. B. "mkv" oder "mp4").
            **kwargs: Zusätzliche host-spezifische Download-Optionen.

        Was passiert:
            1. Prüfung / Validierung: Prüft Zielordner und Erreichbarkeit der Quellmedien.
            2. Kernverarbeitung / Logik / Seiteneffekte: Lädt getrennte Audio- und Videospuren herunter und führt sie mittels FFmpeg zusammen.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Bereinigt temporäre Teildateien und liefert den Pfad der fertigen Datei zurück.

        Output:
            Optional[str]: Absoluter oder relativer Dateipfad der erstellten Videodatei oder None bei Fehler.
        """


class HostAdapterRegistry:
    """Verwaltet eine Sammlung registrierter Host-Adapter und löst URLs auf passende Adapter auf."""

    def __init__(self) -> None:
        """Initialisiert eine neue, leere HostAdapterRegistry.

        Input:
            Keine.

        Was passiert:
            1. Prüfung / Validierung: Keine Vorbedingungen erforderlich.
            2. Kernverarbeitung / Logik / Seiteneffekte: Initialisiert eine leere interne Liste für HostAdapter-Instanzen.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Instanz ist einsatzbereit.

        Output:
            None.
        """
        self._adapters: list[HostAdapter] = []

    def register(self, adapter: HostAdapter) -> None:
        """Registriert einen neuen Host-Adapter in der internen Liste.

        Input:
            adapter (HostAdapter): Zu registrierende Instanz eines Host-Adapters.

        Was passiert:
            1. Prüfung / Validierung: Empfängt eine HostAdapter-Instanz.
            2. Kernverarbeitung / Logik / Seiteneffekte: Fügt den Adapter an das Ende der internen Adapterliste an.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Registry wurde erweitert.

        Output:
            None.
        """
        self._adapters.append(adapter)

    def resolve(self, video_url: str) -> Optional[HostAdapter]:
        """Ermittelt den ersten passenden Host-Adapter für die gegebene Video-URL.

        Input:
            video_url (str): Zu untersuchende Video-URL.

        Was passiert:
            1. Prüfung / Validierung: Iteriert über alle in der Registry gespeicherten Adapter.
            2. Kernverarbeitung / Logik / Seiteneffekte: Ruft adapter.supports(video_url) für jeden Kandidaten auf.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert die erste unterstützende Adapter-Instanz zurück oder None, wenn kein Adapter passt.

        Output:
            Optional[HostAdapter]: Gefundene HostAdapter-Instanz oder None.
        """
        for adapter in self._adapters:
            if adapter.supports(video_url):
                return adapter
        return None
