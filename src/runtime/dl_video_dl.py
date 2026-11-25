from __future__ import annotations

from pathlib import Path

from src.runtime.video_dl.extractor import get_host_adapter
from src.runtime.video_dl.hls import download_hls


def run_video_dl_download(master_url: str, output_file: str) -> int:
    """Führt einen Video-Download über den zuständigen Host-Adapter oder den HLS-Fallback aus.

    Input:
        master_url (str): Stream- oder Video-URL des herunterzuladenden Mediums.
        output_file (str): Zieldateipfad für die gespeicherte Mediendatei.

    Was passiert:
        1. Ermittlung eines spezialisierten Host-Adapters via `get_host_adapter`.
        2. Falls ein Adapter existiert: Ausführung von `adapter.download_and_merge` in das Zielverzeichnis.
        3. Falls kein Adapter existiert: Direkter Download über `download_hls` mit dem Zielpfad.
        4. Rückgabe von Exit-Code 0 bei Erfolg oder 1 bei Fehler.

    Output:
        int: Prozess-Exit-Code (0 bei erfolgreichem Download, 1 bei Fehlern).
    """
    adapter = get_host_adapter(master_url)
    if adapter is not None:
        output_path = Path(output_file)
        result = adapter.download_and_merge(
            master_url, output_dir=str(output_path.parent)
        )
        return 0 if result else 1
    result = download_hls(master_url, output_file=output_file)
    return 0 if result else 1
