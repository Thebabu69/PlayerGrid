import struct
from typing import Any, Optional


def parse_byte_range(range_info: Any) -> Optional[tuple[int, int]]:
    """Parst und validiert Start- und End-Byte-Offsets aus einem Dictionary.

    Input:
        range_info (Any): Datenobjekt oder Dictionary mit 'start'- und 'end'-Schlüsseln.

    Was passiert:
        1. Prüfung / Validierung: Prüft, ob range_info ein Dictionary ist und beide Schlüssel 'start' und 'end' enthält.
        2. Kernverarbeitung / Logik / Seiteneffekte: Konvertiert beide Werte mit int() in Ganzzahlen.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das Tuple (start, end) zurück oder None bei ungültigen Eingaben/Typfehlern.

    Output:
        Optional[tuple[int, int]]: Tuple aus Start- und End-Byte-Offset oder None bei fehlerhaften Angaben.
    """
    if not isinstance(range_info, dict):
        return None

    start = range_info.get("start")
    end = range_info.get("end")
    if start is None or end is None:
        return None

    try:
        return int(start), int(end)
    except (TypeError, ValueError):
        return None


def parse_sidx_data(data: bytes) -> Optional[list[dict[str, float | int]]]:
    """Parst eine ISO-BMFF 'sidx'-Box (Segment Index Box) und extrahiert Chunk-Metadaten.

    Input:
        data (bytes): Binärdaten, die mit einer ISO-BMFF sidx-Box beginnen.

    Was passiert:
        1. Prüfung / Validierung: Validiert Mindestlänge (>= 12 Bytes), Box-Typ ('sidx') und Version (0 oder 1).
        2. Kernverarbeitung / Logik / Seiteneffekte: Extrahiert Timescale sowie Referenzanzahl und iteriert über alle Subsegment-Referenzen; berechnet Byte-Grenzen (start_byte, end_byte) und Dauern (ms, sec).
        3. Abschluss / Rückgabe / Fehlerbehandlung: Baut Metadaten-Dictionaries je Chunk auf; bei unzureichender Datenlänge oder fehlerhafter Box wird None zurückgegeben.

    Output:
        Optional[list[dict[str, float | int]]]: Liste der Chunk-Metadaten oder None bei Parsing-Fehlern.
    """
    # Parse a sidx box from the provided bytes and return a list of chunk metadata.
    if len(data) < 12:
        # too short
        return None

    if data[4:8] != b"sidx":
        return None

    version = data[8]

    if version not in (0, 1):
        return None

    timescale_offset = 16
    ref_count_offset = 30 if version == 0 else 38

    if len(data) < ref_count_offset + 2:
        return None

    timescale = struct.unpack_from(">I", data, timescale_offset)[0]
    ref_count = struct.unpack_from(">H", data, ref_count_offset)[0]

    chunks = []
    current_offset = ref_count_offset + 2

    max_refs = (len(data) - current_offset) // 12
    num_refs = min(ref_count, max_refs)

    # Compute running byte offsets for each reference so callers can map to absolute ranges
    running_offset = 0

    for i in range(num_refs):
        first_word = struct.unpack_from(">I", data, current_offset)[0]
        size = first_word & 0x7FFFFFFF
        duration = struct.unpack_from(">I", data, current_offset + 4)[0]
        duration_sec = duration / timescale if timescale else 0

        start_byte = running_offset
        end_byte = running_offset + size - 1 if size > 0 else running_offset

        chunks.append(
            {
                "chunk_index": i + 1,
                "size_bytes": size,
                "start_byte": start_byte,
                "end_byte": end_byte,
                "duration_ms": duration_sec * 1000,
                "duration_sec": round(duration_sec, 3),
            }
        )

        running_offset += size
        current_offset += 12

    return chunks
