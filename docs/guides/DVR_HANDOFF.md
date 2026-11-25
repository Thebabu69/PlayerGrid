# DVR Live-Cache Segment Handoff

## Kurzfassung

Das vorbereitete DVR-Verfahren funktioniert so:

- Der Recorder schreibt ein Segment zunächst als `.part`.
- Danach wird es atomar in die endgültige Datei umbenannt.
- Eine Heartbeat-Datei informiert den Player, dass ein neues Segment
  vollständig verfügbar ist.
- Der Player kann dadurch eine laufende Aufnahme sicher lesen, ohne eine
  gerade geschriebene Datei zu öffnen.

Das ist **nicht** der derzeit aktive Live-Aufnahmepfad. Der aktive Pfad
schreibt Live-Streams direkt in eine wachsende MKV. Dieses Modul bleibt als
Vorbereitung für einen späteren DVR-Clip- oder Ringpuffer-Modus erhalten.

> **DVR** steht für _Digital Video Recorder_ — gemeint ist die vom Fernsehen
> bekannte Fähigkeit, in einen laufenden Livestream zurückzuspulen. Dafür muss
> der bereits aufgenommene Teil lesbar sein, während weiter geschrieben wird.
>
> **Status (2026-08-18): implementiert und getestet, aber nicht eingehängt.**
> `src/runtime/dvr_handoff.py` wird von keinem Aufrufer verwendet; die
> Regressionstests in `tests/verify_player_grid.py` prüfen das Modul isoliert.
> Diese Datei bleibt daher als Vorlage für die ausstehende Integration bestehen
> — siehe [FA-DL-13](../active/FUNKTIONALE_ANFORDERUNGEN.md#fa-dl-13) und Phase 5 in
> [`docs/active/TODO.md`](../active/TODO.md).

## Übersicht

`src/runtime/dvr_handoff.py` bietet einen atomaren Segment-Publishing-Mechanismus für Live-Stream-Aufnahmen. Dies ermöglicht es dem Recorder-Prozess, konsistente Video-Segmente an den Player zu übergeben, ohne Race-Conditions durch gleichzeitiges Schreiben/Lesen.

## Konzept

**Problem:** Während eine Live-Aufnahme läuft (z.B. via `hls_download.py` oder `dl_cb.py`), wächst die Ausgabedatei kontinuierlich. Der Player-Prozess kann jederzeit versuchen, diese Datei zu lesen (z.B. für DVR-Clip-Buffer), könnte aber eine unvollständige oder noch-geschriebene Version erwischen.

**Lösung:**

1. Recorder schreibt in temporäre `.part`-Datei
2. Nach jedem Segment/Flush: **Atomares Rename** in finale Zieldatei via `os.replace()`
3. **Heartbeat-Datei** wird aktualisiert (JSON mit Timestamp, Pfad, Größe)
4. Player liest Heartbeat → prüft Freshness → greift auf stabile Datei zu

## API

### `publish_live_cache_segment(recording_key: str, src_path: Path, dest_path: Path) -> None`

Atomares Rename einer Temp-Datei in die finale Position + Heartbeat-Update.

```python
from src.runtime.dvr_handoff import publish_live_cache_segment
from pathlib import Path

# Recorder hat Segment in .part geschrieben
tmp_file = Path("/tmp/segment_001.mkv.part")
final_file = Path("C:/Videos/stream_001.mkv")

# Atomar verschieben + Heartbeat signalisieren
publish_live_cache_segment("room_alice_session123", tmp_file, final_file)
```

### `touch_live_cache_heartbeat(recording_key: str, segment_path: Path, file_size: int | None = None) -> None`

Publish Heartbeat (Segment ist bereit zum Lesen).

```python
dvr_handoff.touch_live_cache_heartbeat("room_alice_session123", Path("C:/Videos/stream_001.mkv"))
```

### `read_live_cache_heartbeat(recording_key: str) -> dict | None`

Lese Heartbeat für eine Recording-Session.

```python
hb = dvr_handoff.read_live_cache_heartbeat("room_alice_session123")
if hb:
    segment_path = Path(hb["segment_path"])
    file_size = hb["file_size"]
    timestamp = hb["timestamp"]  # ISO-8601 UTC
```

### `heartbeat_is_fresh(recording_key: str, max_age_seconds: int = 3) -> bool`

Prüfe ob Heartbeat aktuell ist (Standard: 3s für Live-Streams).

```python
if dvr_handoff.heartbeat_is_fresh("room_alice_session123", max_age_seconds=3):
    # Segment wurde kürzlich aktualisiert
    segment = dvr_handoff.get_live_cache_segment_path(...)
```

### `get_live_cache_segment_path(recording_key: str) -> Path | None`

Hole aktuellen Segment-Pfad aus Heartbeat.

```python
segment = dvr_handoff.get_live_cache_segment_path("room_alice_session123")
if segment and segment.exists():
    # Segment ist verfügbar und konsistent
    with open(segment, "rb") as f:
        # DVR-Clip-Export, etc.
        pass
```

### `cleanup_dvr_heartbeat(recording_key: str) -> None`

Entferne Heartbeat wenn Aufnahme endet.

```python
dvr_handoff.cleanup_dvr_heartbeat("room_alice_session123")
```

## Integration mit Downloadern

### Für `hls_download.py` (HLS-Master/Nicht-CB)

Nach jedem Segment-Write:

```python
from src.runtime.dvr_handoff import publish_live_cache_segment

# ... nach ffmpeg segment wird abgeschlossen
dest_path = Path(output_file)  # finale .ts/.mkv
tmp_path = dest_path.with_suffix(dest_path.suffix + ".part")

# Segment als .part schreiben
# ... ffmpeg writes to tmp_path ...

# Dann atomar publishen
publish_live_cache_segment(recording_key, tmp_path, dest_path)
```

### Für `dl_cb.py` (Chaturbate)

Analog zu `hls_download.py` — verwende `recording_key = f"{room_url}_{timestamp}"` als eindeutigen Schlüssel.

## Verzeichnisse

- **`DVR_HEARTBEAT_DIR`** (Standard): `~/.app_data/PlayerGrid/data/.dvr_heartbeat/`
  - Enthält JSON-Dateien pro Recording-Session
  - Automatisch erstellt

- **`DVR_CACHE_DIR`** (reserviert): `~/.app_data/PlayerGrid/data/.dvr_cache/`
  - Für zukünftige Multi-Segment-Buffer-Implementierung

## Tests

Alle Tests in `tests/verify_player_grid.py`:

- ✅ `dvr_handoff: atomic segment publishing`
- ✅ `dvr_handoff: heartbeat write and read`
- ✅ `dvr_handoff: heartbeat freshness check`
- ✅ `dvr_handoff: retrieve segment path from heartbeat`
- ✅ `dvr_handoff: heartbeat cleanup`

Ausführen: `python .\tests\verify_player_grid.py`

## Future Work

- Multi-Segment-Ringbuffer für längere DVR-Archive
- Automatisches Cleanup nach Session-Ende
- Integration in `player_recording_mixin.py` für DVR-Clip-Export-Dialog
