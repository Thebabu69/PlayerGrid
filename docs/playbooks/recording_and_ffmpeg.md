# Playbook: Recording, Downloads & FFmpeg

Dieses Playbook enthält das destillierte Praxiswissen über die Download- und Recording-Pipeline in PlayerGrid.

---

## 1. Engine & Subprozess-Architektur

- **Kommandozeile:** Downloads laufen über `src/runtime/dl_cb.py` bzw. `subprocess.Popen([sys.executable, "-m", "src.runtime.dl_cb", ...])`.
- **Exit-Codes von `dl_cb`:**
  - `0`: Erfolgreich beendet oder sauber vom Nutzer gestoppt.
  - `1`: Kritischer Abbruch (z. B. Stream offline oder Format nicht verfügbar).
- **Log-Dateien:** Werden nach dem Schema `logs/dl_cb_<YYYYMMDD>_<HHMMSS>.log` geschrieben.

---

## 2. Best Practices gegen UI-Freezes & Lags

### A. Format-Fehler-Erkennung (Keine Retry-Kaskaden)

- **Problem:** Sender ohne 1080p/2K brechen sofort ab.
- **Regel:** Prüfe das Log auf folgende Schlüsselwörter:
  - `"Es werden nur 1080p und 2K unterstützt"`
  - `"Requested format is not available"`
  - `"Unsupported URL"`
- **Verhalten:** Bei Auftreten dieser Meldungen MUSS der Job sofort in den Zustand `error` versetzt werden. **Keine Retries!**

### B. Retry-Policies nach Zuständigkeit

- **Stream-Player-Reconnect:** `src/player/stream_reconnect_manager.py` verwendet `PLAYER_RECONNECT_INTERVALS_SECONDS` aus `src/player/player_grid.py`: höchstens 3 Wiederverbindungsversuche mit 5, 10 und 20 Sekunden Abstand. Permanente Stream-Zustände werden nicht erneut verbunden.
- **Live-Aufnahme-/Download-Reconnect:** `src/player/player_download_mixin.py` (`PlayerDownloadMixin`) begrenzt Wiederholungen auf 5 Versuche. Der Abstand wird mit `min(60, 5 * 2 ** retry_count)` berechnet: 5, 10, 20, 40 und 60 Sekunden. Permanente Fehler werden nicht erneut gestartet.
- **yt-dlp-URL-Auflösung:** `src/runtime/dl_cb.py` erlaubt bei erkannten transienten Fehlern höchstens 3 Versuche mit exponentiellem Backoff ab 2 Sekunden (typisch 2 und 4 Sekunden Wartezeit).
- Diese Werte gelten für unterschiedliche Schichten. Sie sind keine globale Retry-Regel; insbesondere sind FFmpeg-Transfer-Retries separat zu beurteilen.

Der allgemeine Review- und Testablauf steht zentral im
[`aktiven QA-Runbook`](../active/RUNBOOK_REVIEW_AND_TESTING.md); dieses Playbook
enthält nur die auf Recording und FFmpeg bezogenen Details.

---

## 3. Verlustfreier Schnitt (FFmpeg Stream-Copy)

- **Single-Cut:**

  ```powershell
  ffmpeg -ss <start> -to <end> -i <input> -c copy -avoid_negative_ts make_zero <output>
  ```

- **Multi-Cut (Concat-Demuxer ohne Re-Encoding):**
  1. Schnitte als temporäre Segmente verlustfrei extrahieren.
  2. `concat`-Liste erstellen:

     ```text
     file 'seg1.mkv'
     file 'seg2.mkv'
     ```

  3. Zusammenfügen mit `-f concat -safe 0 -c copy`.
  4. Temporäre Segmente löschen.
  - **Dauer:** < 1 Sekunde auch bei 4GB-Dateien.
