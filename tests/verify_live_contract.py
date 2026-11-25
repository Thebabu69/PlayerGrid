#!/usr/bin/env python3
"""Opt-in-Prüfung gegen die aktuell erreichbare Roomlist-API.

Dieser Lauf ist bewusst nicht Teil des stabilen lokalen Headless-Laufs:
Netzwerk, Rate-Limits und die Verfügbarkeit des Fremddienstes sind externe
Voraussetzungen. Er prüft jedoch den echten Response-Vertrag und die Felder,
die PlayerGrid im Browser tatsächlich verwendet.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.roomcards.roomlist_client import (
    ParsedRoomlistURL,
    RoomlistFilters,
    fetch_roomlist_page,
)


def main() -> int:
    try:
        payload = fetch_roomlist_page(
            ParsedRoomlistURL(
                source_url="https://chaturbate.com/female-cams/",
                filters=RoomlistFilters(genders=["f"]),
            ),
            page=1,
            limit=1,
            timeout=10,
        )
        rooms = payload.get("rooms", [])
    except Exception as exc:
        print(f"LIVE CONTRACT FAIL: API-Abruf fehlgeschlagen: {exc}", file=sys.stderr)
        return 1
    if not isinstance(rooms, list):
        print("LIVE CONTRACT FAIL: rooms ist keine Liste", file=sys.stderr)
        return 1
    if not rooms:
        print("LIVE CONTRACT PASS: API erreichbar, aktuell keine Rooms geliefert")
        return 0
    room = rooms[0]
    required = {"username", "current_show", "num_users", "tags"}
    missing = sorted(required - room.keys())
    if missing:
        print(
            "LIVE CONTRACT FAIL: Pflichtfelder fehlen: " + ", ".join(missing),
            file=sys.stderr,
        )
        return 1
    image_field = next(
        (field for field in ("img", "image", "thumbnail") if room.get(field)),
        None,
    )
    if image_field is None:
        print("LIVE CONTRACT FAIL: kein Thumbnail-Feld mit Inhalt", file=sys.stderr)
        return 1
    print(
        "LIVE CONTRACT PASS: "
        f"{len(rooms)} Room(s), Thumbnail-Feld={image_field}, "
        f"Username={room['username']!r}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
