# src/roomcards/roomcards_state.py
"""Zustands- und Filterkonstanten sowie Hilfsfunktionen für Roomcards."""

from __future__ import annotations

from typing import Any

from .roomlist_client import clean_tag

ROOMCARD_FETCH_LIMIT = 90
ROOMCARD_FETCH_LIMIT_OPTIONS = [
    ("30", 30),
    ("60", 60),
    ("90", 90),
    ("120", 120),
    ("180", 180),
    ("200", 200),
    ("360", 360),
    ("alle", 0),
]
ROOMCARD_REFRESH_INTERVAL_OPTIONS = [
    ("Aus", 0),
    ("5 s", 5),
    ("10 s", 10),
    ("15 s", 15),
    ("30 s", 30),
    ("60 s", 60),
    ("120 s", 120),
]
DEFAULT_ROOMCARD_REFRESH_INTERVAL_SECONDS = 15
ROOMCARD_TAG_MATCH_MODE_OPTIONS = [
    ("any", "or"),
    ("all", "and"),
]
DEFAULT_ROOMCARD_TAG_MATCH_MODE = "any"
ROOMCARD_TAG_OPTIONS = [
    "teen", "milf", "mature", "bigboobs", "bigtits", "anal", "squirt", "blonde",
    "brunette", "feet", "new", "lush", "lovense", "petite", "bigass",
    "curvy", "tattoo", "piercing", "heels", "cosplay", "oil", "smoke", "toy",
    "dildo", "deepthroat", "cum", "natural", "hairy", "shaved", "lingerie"
]

ROOMCARD_FULL_TAG_CATALOG = [
    # Top Praktiken, Spielzeuge & Aussehen (ohne Ethnie/Region, da separat wählbar)
    "anal", "squirt", "teen", "milf", "mature",
    "bigboobs", "bigtits", "smalltits", "natural", "bigass", "petite", "curvy",
    "blonde", "brunette", "redhead", "bbw", "chubby", "skinny", "fit", "muscle",
    "lush", "lovense", "toy", "toys", "dildo", "interactive",
    "feet", "oil", "smoke", "heels", "stockings", "lingerie", "cosplay", "glasses",
    "tattoo", "piercing", "hairy", "shaved", "deepthroat", "cum", "orgasm",
    "bdsm", "femdom", "dominant", "submissive", "spanking", "bondage",
    "new", "amateur", "verified", "couple", "trans", "c2c", "pvt", "vr"
]


def matches_keywords(room: dict[str, Any], keywords: str | None) -> bool:
    """Prüft, ob die Eigenschaften eines Raums (Name, Titel, Ort, Tags) mit den Suchbegriffen übereinstimmen.

    Input:
        room (dict[str, Any]): Wörterbuch mit den Raumdaten (z. B. username, subject, location, country, tags).
        keywords (str | None): Suchbegriffe als Freitext-String, getrennt durch Leerzeichen, oder None.

    Was passiert:
        1. Prüfung / Validierung: Prüft, ob der Suchbegriff leer ist. Falls ja, wird sofort True zurückgegeben.
        2. Kernverarbeitung / Logik / Seiteneffekte: Extrahiert Raumname, Betreff, Ort, Land und bereinigte Tags in einen gemeinsamen Suchtext (Haystack) und konvertiert alles in Kleinbuchstaben.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Prüft, ob alle Token aus dem Suchbegriff im Suchtext enthalten sind, und gibt das boolesche Ergebnis zurück.

    Output:
        bool: True, wenn alle Suchbegriff-Token im Raum gefunden wurden oder kein Suchbegriff vorlag; andernfalls False.
    """
    query = (keywords or "").strip().lower()
    if not query:
        return True
    haystack_parts = [
        str(room.get("username") or ""),
        str(room.get("subject") or room.get("room_subject") or ""),
        str(room.get("location") or ""),
        str(room.get("country") or ""),
        " ".join(clean_tag(tag) for tag in room.get("tags", []) if clean_tag(tag)),
    ]
    haystack = " ".join(part.strip().lower() for part in haystack_parts if part).strip()
    if not haystack:
        return False
    return all(token in haystack for token in query.split())

