from __future__ import annotations

from datetime import datetime
from typing import Any

MEDIA_TYPES = {"video", "image", "none"}


class MediaStateTracker:
    """Trackt Video-/Bild-/Offline-Zustandswechsel und die daraus entstehenden Lücken (Gaps).

    Attribute:
        media_type (str): Aktueller normalisierter Medientyp ('video', 'image', 'none').
        gaps (list[dict[str, Any]]): Liste aller abgeschlossenen Unterbrechungs-Intervalle.
        _open_gap (dict[str, Any] | None): Aktuell noch offenes Lücken-Intervall oder None.
    """

    def __init__(
        self,
        media_type: str = "video",
        gaps: list[dict[str, Any]] | None = None,
        open_gap: dict[str, Any] | None = None,
    ) -> None:
        """Initialisiert einen Tracker mit dem bekannten Medientyp und optionalen bestehenden Gaps.

        Input:
            media_type (str): Initialer Medientyp (Standard: 'video').
            gaps (list[dict[str, Any]] | None): Optionale Liste bestehender Lücken.
            open_gap (dict[str, Any] | None): Optionales bereits offenes Lücken-Intervall.

        Was passiert:
            1. Normalisierung des initialen Medientyps über `_normalize`.
            2. Sicheres Kopieren der übergebenen Gaps und des offenen Gaps zur Entkopplung.
            3. Zuweisung an die internen Instanzattribute.

        Output:
            None: Initialisiert die Instanz.
        """
        self.media_type = self._normalize(media_type)
        self.gaps = [dict(gap) for gap in gaps or [] if isinstance(gap, dict)]
        self._open_gap: dict[str, Any] | None = (
            dict(open_gap) if isinstance(open_gap, dict) else None
        )

    @staticmethod
    def _normalize(media_type: str) -> str:
        """Normalisiert einen Medientyp auf den unterstützten Zustandsraum.

        Input:
            media_type (str): Roher Medientyp-String.

        Was passiert:
            1. Konvertierung in Kleinbuchstaben und Entfernen führender/nachfolgender Leerzeichen.
            2. Abgleich mit der Menge erlaubter Typen (`MEDIA_TYPES`).
            3. Rückgabe des normalisierten Strings oder Fallback auf 'none'.

        Output:
            str: Normalisierter Medientyp ('video', 'image' oder 'none').
        """
        value = str(media_type or "").strip().lower()
        return value if value in MEDIA_TYPES else "none"

    def observe(
        self,
        media_type: str,
        at: datetime | None = None,
        reason: str = "media_type_changed",
    ) -> dict[str, Any]:
        """Verarbeitet einen Medientypwechsel, protokolliert Gaps und liefert die Transition.

        Input:
            media_type (str): Neuer beobachteter Medientyp.
            at (datetime | None): Optionaler Zeitpunkt des Wechsels (Standard: aktuelle Zeit).
            reason (str): Begründung für den Zustandswechsel (Standard: 'media_type_changed').

        Was passiert:
            1. Normalisierung des neuen Medientyps und Ermittlung des Zeitpunkts.
            2. Prüfung auf Zustandsänderung; bei unverändertem Zustand sofortige Rückgabe.
            3. Öffnen eines neuen Gaps bei Wechsel zu 'image' bzw. Schließen des offenen Gaps bei Wechsel zu 'video' oder 'none'.
            4. Aktualisierung von `self.media_type` und Rückgabe des Transition-Wörterbuchs.

        Output:
            dict[str, Any]: Wörterbuch mit Details zur Zustandsänderung ('from', 'to', 'changed').
        """
        normalized = self._normalize(media_type)
        timestamp = at or datetime.now()
        previous = self.media_type
        transition = {
            "from": previous,
            "to": normalized,
            "changed": previous != normalized,
        }
        if previous == normalized:
            return transition

        if normalized == "image" and self._open_gap is None:
            self._open_gap = {
                "start": timestamp,
                "reason": reason,
                "media_type": "image",
            }
        elif normalized in {"video", "none"} and self._open_gap is not None:
            gap = dict(self._open_gap)
            gap["end"] = timestamp
            gap["ended_by"] = normalized
            self.gaps.append(gap)
            self._open_gap = None

        self.media_type = normalized
        return transition

    def close(self, at: datetime | None = None, ended_by: str = "none") -> None:
        """Schließt ein eventuell noch offenes Gap beim Entfernen oder Beenden des Eintrags.

        Input:
            at (datetime | None): Optionaler Endzeitpunkt (Standard: aktuelle Zeit).
            ended_by (str): Beendigungsgrund bzw. abschließender Medientyp (Standard: 'none').

        Was passiert:
            1. Prüfung, ob ein offenes Gap existiert; falls nicht, früher Abbruch.
            2. Setzen des Endzeitpunkts und des normalisierten Beendigungsgrunds.
            3. Anhängen des abgeschlossenen Gaps an `self.gaps` und Zurücksetzen von `self._open_gap`.

        Output:
            None: Aktualisiert die internen Lücken-Listen.
        """
        if self._open_gap is None:
            return
        gap = dict(self._open_gap)
        gap["end"] = at or datetime.now()
        gap["ended_by"] = self._normalize(ended_by)
        self.gaps.append(gap)
        self._open_gap = None

    @property
    def open_gap(self) -> dict[str, Any] | None:
        """Liefert eine Kopie des aktuell offenen Gaps für die persistente Statusstruktur.

        Input:
            Keine (Property-Getter).

        Was passiert:
            1. Prüfung, ob `self._open_gap` gesetzt ist.
            2. Erstellung einer flachen Kopie des Wörterbuchs zur Vermeidung externer Mutationen.
            3. Rückgabe der Kopie oder `None`.

        Output:
            dict[str, Any] | None: Wörterbuch des offenen Gaps oder None, wenn kein Gap aktiv ist.
        """
        return dict(self._open_gap) if self._open_gap is not None else None
