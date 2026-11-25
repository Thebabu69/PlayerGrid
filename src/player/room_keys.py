from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any


def _is_chaturbate_source(src: Any) -> bool:
    """Prüft, ob eine Quelle von Chaturbate stammt (und keine lokale Datei ist)."""
    if not isinstance(src, str):
        return False
    cleaned = src.strip().lower()
    if cleaned.startswith("file://") or ":\\" in cleaned or cleaned.startswith(("/", "\\")):
        return False
    if not cleaned.startswith(("http://", "https://")):
        return False
    try:
        from urllib.parse import urlparse

        host = urlparse(cleaned).netloc.split(":", 1)[0]
        return host == "chaturbate.com" or host.endswith(".chaturbate.com") or "mmcdn.com" in host
    except Exception:
        return False


def entry_room_key(
    entry: Mapping[str, Any] | None,
    room_name_from_url: Callable[[str], str],
) -> str | None:
    """Ermittelt den normalisierten Raumschlüssel für einen Grid-Eintrag.

    Input:
        entry (Mapping[str, Any] | None): Dictionary oder Mapping mit den Metadaten des Grid-Eintrags.
        room_name_from_url (Callable[[str], str]): Callback zur Extraktion des Raumnamens aus einer URL.

    Was passiert:
        1. Prüfung / Validierung: Prüft, ob ein Eintrag vorhanden ist; bricht andernfalls mit None ab.
        2. Kernverarbeitung / Logik: Sucht zuerst in den 'room'-Metadaten nach einem gültigen Benutzernamen.
           Falls nicht vorhanden, wird die Quell-URL ('original_src' oder 'src') über den Callback ausgewertet,
           sofern es sich um eine Chaturbate-Quelle und keine lokale Datei handelt.
        3. Abschluss / Rückgabe: Gibt den bereinigten, kleingeschriebenen Raumschlüssel zurück oder None.

    Output:
        str | None: Normalisierter Raumschlüssel in Kleinbuchstaben oder None bei Fehlschlag.
    """
    if not entry:
        return None
    room = entry.get("room")
    if isinstance(room, Mapping):
        username = str(room.get("username") or "").strip().lower()
        if username:
            return username
    room_url = None
    for candidate in (entry.get("original_src"), entry.get("src")):
        if isinstance(candidate, str) and candidate:
            if _is_chaturbate_source(candidate):
                room_url = candidate
                break
    if room_url:
        room_name = room_name_from_url(room_url).strip().lower()
        if room_name:
            return room_name
    return None


def download_job_room_key(
    job: Mapping[str, Any] | None,
    room_name_from_url: Callable[[str], str],
) -> str | None:
    """Ermittelt den normalisierten Raumschlüssel für einen Download-Auftrag.

    Input:
        job (Mapping[str, Any] | None): Dictionary oder Mapping mit den Daten des Download-Auftrags.
        room_name_from_url (Callable[[str], str]): Callback zur Extraktion des Raumnamens aus einer URL.

    Was passiert:
        1. Prüfung / Validierung: Prüft, ob ein Job übergeben wurde; bricht andernfalls mit None ab.
        2. Kernverarbeitung / Logik: Prüft nacheinander 'room_metadata.username', das Feld 'room_name'
           und leitet hilfsweise aus 'original_source' oder 'room' via URL-Callback einen Namen ab,
           sofern es sich um eine Chaturbate-Quelle handelt.
        3. Abschluss / Rückgabe: Bereinigt gefundene Namen und gibt den kleingeschriebenen Schlüssel zurück.

    Output:
        str | None: Bereinigter Raumschlüssel in Kleinbuchstaben oder None.
    """
    if not job:
        return None
    room_metadata = job.get("room_metadata")
    if isinstance(room_metadata, Mapping):
        username = str(room_metadata.get("username") or "").strip().lower()
        if username:
            return username
    room_url = str(job.get("original_source") or job.get("room") or "").strip()
    if room_url and _is_chaturbate_source(room_url):
        room_name = str(job.get("room_name") or "").strip().lower()
        if room_name:
            return room_name
        derived_name = room_name_from_url(room_url).strip().lower()
        if derived_name:
            return derived_name
    elif not room_url:
        room_name = str(job.get("room_name") or "").strip().lower()
        if room_name:
            return room_name
    return None

