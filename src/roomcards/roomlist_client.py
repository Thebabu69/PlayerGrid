#!/usr/bin/env python3
"""
Roomlist API client for authorized/public roomlist pages.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
import html
from urllib.parse import parse_qs, unquote, urlparse
import re

import requests

ROOMLIST_API_URL = "https://chaturbate.com/api/ts/roomlist/room-list/"
DEFAULT_LIMIT = 90
MAX_LIMIT = 90
REQUEST_TIMEOUT = 20
TAG_MATCH_MODE_VALUES = {"any", "all"}

AJAX_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://chaturbate.com",
    "X-Requested-With": "XMLHttpRequest",
}

GENDER_NAME_TO_SYMBOL = {
    "male": "m",
    "female": "f",
    "couple": "c",
    "trans": "t",
}

PATH_TO_GENDER = {
    "male-cams": "m",
    "female-cams": "f",
    "couple-cams": "c",
    "trans-cams": "t",
}

PATH_TO_REGION = {
    "north-american-cams": "NA",
    "south-american-cams": "SA",
    "asian-cams": "AS",
    "euro-russian-cams": "ER",
    "other-region-cams": "O",
}

PATH_TO_AGE_RANGE = {
    "teen-cams": (18, 20),
    "18to21-cams": (18, 22),
    "20to30-cams": (20, 31),
    "30to50-cams": (30, 51),
    "mature-cams": (50, 100),
    "18to20-cams": (18, 21),
    "21to35-cams": (21, 36),
}

PRIVATE_PRICE_BUCKETS = {
    "6": ["6"],
    "12-18": ["12", "18"],
    "30-42": ["30", "42"],
    "60-72": ["60", "72"],
    "90": [
        "90",
        "120",
        "150",
        "180",
        "240",
        "360",
        "480",
        "720",
        "960",
        "1200",
        "1440",
        "1920",
    ],
}

SPY_PRICE_BUCKETS = {
    "6": ["6"],
    "12-18": ["12", "18"],
    "30-42": ["30", "42"],
    "54-66": ["54", "66"],
    "90": ["90", "120", "150", "180", "240", "360"],
}

PATH_TO_PRIVATE_PRICE_BUCKET = {
    "6-tokens-per-minute-private-cams": "6",
    "12-18-tokens-per-minute-private-cams": "12-18",
    "30-42-tokens-per-minute-private-cams": "30-42",
    "60-72-tokens-per-minute-private-cams": "60-72",
    "90-tokens-per-minute-private-cams": "90",
}

PATH_TO_SHOW_FLAG = {
    "spy-on-cams": "private",
    "new-cams": "new_cams",
    "gaming-cams": "gaming",
    "followed-cams": "follow",
    "exhibitionist-cams": "exhib",
}


@dataclass
class RoomlistFilters:
    """Beschreibt die vom Roomlist-API und der Clientfilterung verwendeten Filterparameter.

    Aufgabe:
        Hält strukturierte Filterkriterien wie Geschlecht, Hashtags, Regionen,
        Altersbereiche, Preise und Sortierkriterien für die Chaturbate-Roomlist.

    Attribute:
        genders (list[str]): Liste normalisierter Geschlechtscodes (m, f, c, t).
        hashtags (list[str]): Liste bereinigter Hashtags.
        tag_match_mode (str | None): Filtermodus für Tags ('all' oder 'any').
        regions (list[str]): Regions-Codes (NA, SA, AS, ER, O).
        private_prices (list[str]): Preisstufen für Private-Shows.
        spy_show_prices (list[str]): Preisstufen für Spy-Shows.
        from_age (int | None): Mindestalter.
        to_age (int | None): Höchstalter.
        room_size (str | None): Raumgrößenfilter.
        keywords (str | None): Freitext-Suchbegriffe.
        show_flag (str | None): Statusfilter (z. B. private, follow, gaming, new_cams).
        sort (str | None): Sortierkriterium der Hauptübersicht.
        search_sort (str | None): Sortierkriterium bei Freitextsuche.
    """

    genders: list[str] = field(default_factory=list)
    hashtags: list[str] = field(default_factory=list)
    tag_match_mode: str | None = None
    regions: list[str] = field(default_factory=list)
    private_prices: list[str] = field(default_factory=list)
    spy_show_prices: list[str] = field(default_factory=list)
    from_age: int | None = None
    to_age: int | None = None
    room_size: str | None = None
    keywords: str | None = None
    show_flag: str | None = None
    sort: str | None = None
    search_sort: str | None = None


@dataclass
class ParsedRoomlistURL:
    """Enthält eine analysierte Roomlist-URL samt Filtern und Seitennummer.

    Aufgabe:
        Kapselt die ursprüngliche Quell-URL zusammen mit den daraus extrahierten
        Filterkriterien und der Seitennummer für API-Anfragen.

    Attribute:
        source_url (str): Die ursprüngliche Chaturbate-URL.
        filters (RoomlistFilters): Die extrahierten Filterobjekte.
        page (int): 1-basierte Seitennummer (Standard: 1).
    """

    source_url: str
    filters: RoomlistFilters
    page: int = 1


def _unique(values: list[str]) -> list[str]:
    """Entfernt Duplikate aus einer Liste von Strings unter Beibehaltung der ursprünglichen Reihenfolge.

    Input:
        values (list[str]): Eingabeliste von Zeichenketten.

    Was passiert:
        1. Prüfung / Validierung: Initialisiert ein 'seen'-Set zur Nachverfolgung bereits gefundener Elemente.
        2. Kernverarbeitung / Logik / Seiteneffekte: Iteriert über die Liste und fügt jedes bisher ungesehene Element der Ergebnisliste und dem Set hinzu.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt die deduplizierte Ergebnisliste zurück.

    Output:
        list[str]: Deduplizierte Liste von Strings in Originalreihenfolge.
    """
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result


def _split_csv(values: list[str]) -> list[str]:
    """Teilt kommagetrennte Strings in eine deduplizierte Liste getrimmter Teilstrings auf.

    Input:
        values (list[str]): Liste von Strings, die kommagetrennte Werte enthalten können.

    Was passiert:
        1. Prüfung / Validierung: Durchläuft jedes Listenelement und teilt es am Trennzeichen Komma.
        2. Kernverarbeitung / Logik / Seiteneffekte: Entfernt führende und nachgestellte Leerzeichen aller Abschnitte und ignoriert leere Einträge.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Dedupliziert die Einträge via _unique() und gibt die Liste zurück.

    Output:
        list[str]: Liste bereinigter und deduplizierter Teilstrings.
    """
    result: list[str] = []
    for value in values:
        result.extend(part.strip() for part in value.split(",") if part.strip())
    return _unique(result)


def _normalize_gender(value: str) -> str | None:
    """Normalisiert Geschlechtsbezeichnungen auf das einstellige API-Symbol (m, f, c, t).

    Input:
        value (str): Rohe Geschlechtsbezeichnung (z. B. 'female', 'f', 'male', 'couple').

    Was passiert:
        1. Prüfung / Validierung: Bereinigt den String und wandelt ihn in Kleinbuchstaben um. Ist der Wert leer, wird None zurückgegeben.
        2. Kernverarbeitung / Logik / Seiteneffekte: Prüft, ob der Wert bereits ein gültiges Symbol (m, f, c, t) ist, oder schlägt ihn in GENDER_NAME_TO_SYMBOL nach.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das normalisierte Symbol oder None zurück.

    Output:
        str | None: Einstelliger Geschlechtscode oder None bei unbekanntem Wert.
    """
    cleaned = value.strip().lower()
    if not cleaned:
        return None
    if cleaned in GENDER_NAME_TO_SYMBOL.values():
        return cleaned
    return GENDER_NAME_TO_SYMBOL.get(cleaned)


def _normalize_positive_int(value: str, default: int = 1) -> int:
    """Konvertiert einen Eingabewert in eine positive Ganzzahl größer oder gleich dem Standardwert.

    Input:
        value (str): Der zu konvertierende Wert als String.
        default (int): Fallback-Wert und Mindestgrenze (Standard: 1).

    Was passiert:
        1. Prüfung / Validierung: Versucht, den String in ein int umzuwandeln.
        2. Kernverarbeitung / Logik / Seiteneffekte: Ermittelt das Maximum aus dem Standardwert und dem ganzzahligen Wert.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Fängt TypeError und ValueError ab und liefert in diesem Fall default zurück.

    Output:
        int: Die validierte positive Ganzzahl.
    """
    try:
        return max(default, int(value))
    except (TypeError, ValueError):
        return default


def _normalize_tag_match_mode(value: str | None) -> str | None:
    """Normalisiert den Tag-Filtermodus auf any, all oder exclude.

    Input:
        value (str | None): Der Eingabemodus (z. B. 'all', 'any' oder 'exclude').

    Was passiert:
        1. Prüfung / Validierung: Bereinigt die Zeichenkette und wandelt sie in Kleinbuchstaben um; liefert None bei leerem Wert.
        2. Kernverarbeitung / Logik / Seiteneffekte: Prüft UND-, ODER- und Ausschlussvarianten.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt den normalisierten Modus oder None bei unbekanntem Format zurück.

    Output:
        str | None: 'all', 'any' oder None.
    """
    cleaned = (value or "").strip().lower()
    if not cleaned:
        return None
    if cleaned in {"all", "and", "alle"}:
        return "all"
    if cleaned in {"any", "or", "mindestens_ein", "mindestens-ein"}:
        return "any"
    if cleaned in {"exclude", "none", "not", "ohne", "exclude_any"}:
        return "exclude"
    return None


def _expand_price_buckets(
    values: list[str], bucket_map: dict[str, list[str]]
) -> list[str]:
    """Löst symbolische Preisspannen-Kategorien über ein Mapping in konkrete API-Preise auf.

    Input:
        values (list[str]): Liste von Preis- oder Spannenbezeichnungen (z. B. ['12-18', '90']).
        bucket_map (dict[str, list[str]]): Zuordnungs-Wörterbuch von Spannenname zu Token-Preiswerten.

    Was passiert:
        1. Prüfung / Validierung: Bereinigt jeden Eintrag aus values um Leerzeichen.
        2. Kernverarbeitung / Logik / Seiteneffekte: Ersetzt bekannte Bucket-Schlüssel durch deren Einzelpreise; übernimmt unbekannte nicht-leere Werte unverändert.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Dedupliziert die Ergebnisliste über _unique().

    Output:
        list[str]: Liste aufgelöster, deduplizierter Preisstrings.
    """
    expanded: list[str] = []
    for value in values:
        bucket = value.strip()
        if bucket in bucket_map:
            expanded.extend(bucket_map[bucket])
        elif bucket:
            expanded.append(bucket)
    return _unique(expanded)


def parse_roomlist_url(url: str) -> ParsedRoomlistURL:
    """Parst eine Chaturbate-Webseiten-URL in ein strukturiertes Roomlist-Filterobjekt.

    Input:
        url (str): Die zu analysierende Chaturbate-URL (z. B. 'https://chaturbate.com/tag/latina/female/').

    Was passiert:
        1. Prüfung / Validierung: Zerlegt die URL mit urlparse in Pfadsegmente und Query-Parameter.
        2. Kernverarbeitung / Logik / Seiteneffekte: Extrahiert Tags, Geschlecht, Regionen, Altersgruppen, Show-Flags und Preise sowohl aus den Pfadsegmenten als auch aus den Query-Parametern.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Dedupliziert die Filterlisten, ermittelt die Seitennummer und gibt ein ParsedRoomlistURL-Objekt zurück.

    Output:
        ParsedRoomlistURL: Das erzeugte Datenobjekt mit allen ermittelten Filtern und Paging-Informationen.
    """
    parsed = urlparse(url)
    segments = [segment for segment in parsed.path.split("/") if segment]
    filters = RoomlistFilters()

    if len(segments) >= 2 and segments[0] == "tag":
        filters.hashtags.append(segments[1].lower())
        if len(segments) >= 3:
            gender = _normalize_gender(segments[2])
            if gender:
                filters.genders.append(gender)
    elif segments:
        first = segments[0].lower()
        if first in PATH_TO_GENDER:
            filters.genders.append(PATH_TO_GENDER[first])
        if first in PATH_TO_REGION:
            filters.regions.append(PATH_TO_REGION[first])
        if first in PATH_TO_AGE_RANGE:
            filters.from_age, filters.to_age = PATH_TO_AGE_RANGE[first]
        if first in PATH_TO_PRIVATE_PRICE_BUCKET:
            filters.private_prices.extend(
                _expand_price_buckets(
                    [PATH_TO_PRIVATE_PRICE_BUCKET[first]], PRIVATE_PRICE_BUCKETS
                )
            )
        if first in PATH_TO_SHOW_FLAG:
            filters.show_flag = PATH_TO_SHOW_FLAG[first]

    query = parse_qs(parsed.query)

    gender_values = _split_csv(
        query.get("genders", []) + query.get("gender", []) + query.get("g", [])
    )
    filters.genders.extend(
        gender for value in gender_values if (gender := _normalize_gender(value))
    )
    filters.hashtags.extend(
        tag.lower()
        for tag in _split_csv(query.get("hashtags", []) + query.get("tag", []))
    )
    filters.regions.extend(_split_csv(query.get("regions", [])))
    filters.private_prices.extend(
        _expand_price_buckets(
            _split_csv(query.get("private_prices", [])), PRIVATE_PRICE_BUCKETS
        )
    )
    filters.spy_show_prices.extend(
        _expand_price_buckets(
            _split_csv(query.get("spy_prices", []) + query.get("spy_show_prices", [])),
            SPY_PRICE_BUCKETS,
        )
    )

    if room_size := query.get("room_size", [None])[0]:
        filters.room_size = room_size
    if keywords := query.get("keywords", [None])[0]:
        filters.keywords = keywords.strip() or None
    if tag_match_mode := query.get("tag_match_mode", []) + query.get("tag_mode", []):
        filters.tag_match_mode = _normalize_tag_match_mode(tag_match_mode[0])
    if sort := query.get("sort", [None])[0]:
        filters.sort = sort
    if search_sort := query.get("search_sort", [None])[0]:
        filters.search_sort = search_sort

    if from_age := query.get("from_age", [None])[0]:
        filters.from_age = _normalize_positive_int(from_age)
    if to_age := query.get("to_age", [None])[0]:
        filters.to_age = _normalize_positive_int(to_age)

    for show_flag in (
        "private",
        "follow",
        "offline",
        "new_cams",
        "gaming",
        "exhib",
        "hidden",
    ):
        if query.get(show_flag, [None])[0] is not None:
            filters.show_flag = show_flag
            break

    filters.genders = _unique(filters.genders)
    filters.hashtags = _unique(filters.hashtags)
    filters.regions = _unique(filters.regions)
    filters.private_prices = _unique(filters.private_prices)
    filters.spy_show_prices = _unique(filters.spy_show_prices)

    page = _normalize_positive_int(query.get("page", ["1"])[0])
    return ParsedRoomlistURL(source_url=url, filters=filters, page=page)


def clean_tag(raw: Any) -> str:
    """Bereinigt einen Tag von HTML-Markup, Slashes, URLs/hrefs und Doppelkreuzen.

    Input:
        raw (Any): Der rohe Tag-Eingabewert (String, Tag-Fragment oder None).

    Was passiert:
        1. Prüfung / Validierung: Wandelt die Eingabe in String um, unescaped HTML-Entities und bricht bei leerem Inhalt ab.
        2. Kernverarbeitung / Logik / Seiteneffekte: Extrahiert Tag-Bezeichnungen aus URLs (/tags/..., ?tag=...) via Regex oder entfernt HTML-Tags und URL-Präfixe.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Konvertiert in Kleinbuchstaben und entfernt führende '#'- und abschließende '/'-Zeichen.

    Output:
        str: Der bereinigte, kleingeschriebene Tag-Name oder ein leerer String.
    """
    s = html.unescape(str(raw or "").strip())
    if not s:
        return ""
    match = (
        re.search(r"/(?:tags?|hashtags)/([^/\"' >?#]+)", s, re.IGNORECASE)
        or re.search(r"[?&](?:tags?|hashtags)=([^&\"' >#]+)", s, re.IGNORECASE)
        or re.search(r"^(?:tags?|hashtags):([^/\"' >?#]+)", s, re.IGNORECASE)
    )
    if match:
        tag = unquote(match.group(1))
    else:
        text = re.sub(r"<[^>]+>", "", s).strip()
        if text.startswith(("http://", "https://", "www.")) or "/" in text or "href=" in text:
            parts = [p for p in re.split(r"[/\s]+", text) if p and not p.startswith("href=")]
            tag = parts[-1] if parts else text
        else:
            tag = text
    return tag.strip().lower().lstrip("#").rstrip("/").strip()



def strip_html(value: Any) -> str:
    """Entfernt HTML-Tags und dekodiert HTML-Entities aus einer Zeichenkette.

    Input:
        value (Any): Der zu bereinigende Textwert.

    Was passiert:
        1. Prüfung / Validierung: Prüft, ob der Wert vorhanden ist; liefert bei falsy-Werten einen leeren String.
        2. Kernverarbeitung / Logik / Seiteneffekte: Entfernt reguläre HTML-Tags (<[^>]+>) und wandelt HTML-Entities via html.unescape() um.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Entfernt führende und nachgestellte Whitespaces und liefert den Plaintext zurück.

    Output:
        str: Der bereinigte Text ohne HTML-Tags.
    """
    if not value:
        return ""
    clean = re.sub(r"<[^>]+>", "", str(value))
    return html.unescape(clean).strip()


def room_matches_hashtags(
    room: dict[str, Any], hashtags: list[str], tag_match_mode: str | None = None
) -> bool:
    """Prüft, ob die Tags eines Raums die gewünschten Hashtags gemäß gewähltem Match-Modus erfüllen.

    Input:
        room (dict[str, Any]): Wörterbuch der Raumdaten mit 'tags'-Liste.
        hashtags (list[str]): Liste der gesuchten Hashtags.
        tag_match_mode (str | None): 'all', 'any' oder 'exclude'.

    Was passiert:
        1. Prüfung / Validierung: Bereinigt die Such-Hashtags via clean_tag(). Sind keine gültigen Tags vorgegeben, wird True zurückgegeben.
        2. Kernverarbeitung / Logik / Seiteneffekte: Erstellt ein Set bereinigter Tags des Raums.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Prüft positive Treffer nach 'all'/'any' oder schließt Räume mit ausgewählten Tags aus.

    Output:
        bool: True, wenn die Tags gemäß Modus übereinstimmen; andernfalls False.
    """
    selected = [clean_tag(tag) for tag in hashtags if clean_tag(tag)]
    if not selected:
        return True
    room_tags = {
        clean_tag(tag) for tag in room.get("tags", []) if clean_tag(tag)
    }
    mode = _normalize_tag_match_mode(tag_match_mode)
    if mode == "exclude":
        return not any(tag in room_tags for tag in selected)
    if not room_tags:
        return False
    if mode == "all":
        return all(tag in room_tags for tag in selected)
    return any(tag in room_tags for tag in selected)


def filter_rooms_by_hashtags(
    rooms: list[dict[str, Any]],
    hashtags: list[str],
    tag_match_mode: str | None = None,
) -> list[dict[str, Any]]:
    """Filtert eine Liste von Räumen clientseitig anhand der angegebenen Hashtags.

    Input:
        rooms (list[dict[str, Any]]): Liste von Raum-Wörterbüchern.
        hashtags (list[str]): Gesuchte Hashtags.
        tag_match_mode (str | None): Filtermodus ('all', 'any' oder 'exclude').

    Was passiert:
        1. Prüfung / Validierung: Iteriert über die übergebene Raumliste.
        2. Kernverarbeitung / Logik / Seiteneffekte: Bewertet jeden Raum mittels room_matches_hashtags().
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt eine neue Liste mit den passenden Räumen zurück.

    Output:
        list[dict[str, Any]]: Liste der Räume, die den Hashtag-Kriterien entsprechen.
    """
    return [
        room
        for room in rooms
        if room_matches_hashtags(room, hashtags, tag_match_mode=tag_match_mode)
    ]


def build_roomlist_params(
    parsed_url: ParsedRoomlistURL, page: int | None = None, limit: int = DEFAULT_LIMIT
) -> dict[str, str]:
    """Erstellt das Query-Parameter-Dictionary für den Aufruf der Chaturbate-Roomlist-API.

    Input:
        parsed_url (ParsedRoomlistURL): Das geparste URL- und Filterobjekt.
        page (int | None): Optionale Überschreibung der Seitennummer (Standard: aus parsed_url).
        limit (int): Anzahl der Räume pro Seite (Standard: DEFAULT_LIMIT / 90).

    Was passiert:
        1. Prüfung / Validierung: Berechnet den Offset anhand der Seitennummer und begrenzt das Seitenlimit auf 1 bis MAX_LIMIT.
        2. Kernverarbeitung / Logik / Seiteneffekte: Wandelt Filterlisten (Geschlecht, Tags, Regionen, Preise) in kommagetrennte Strings um und setzt Flags sowie Sortierparameter.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das fertige Parameter-Wörterbuch für den HTTP-Request zurück.

    Output:
        dict[str, str]: Wörterbuch mit Parametern für die GET-Anfrage an die Roomlist-API.
    """
    page_number = (
        parsed_url.page if page is None else _normalize_positive_int(str(page))
    )
    page_limit = max(1, min(MAX_LIMIT, int(limit)))
    offset = (page_number - 1) * page_limit

    params: dict[str, str] = {
        "offset": str(offset),
        "limit": str(page_limit),
    }

    filters = parsed_url.filters
    if filters.genders:
        params["genders"] = ",".join(filters.genders)
    if filters.hashtags:
        params["hashtags"] = ",".join(filters.hashtags)
    if filters.regions:
        params["regions"] = ",".join(filters.regions)
    if filters.private_prices:
        params["private_prices"] = ",".join(filters.private_prices)
    if filters.spy_show_prices:
        params["spy_show_prices"] = ",".join(filters.spy_show_prices)
    if filters.from_age is not None:
        params["from_age"] = str(filters.from_age)
    if filters.to_age is not None:
        params["to_age"] = str(filters.to_age)
    if filters.room_size:
        params["room_size"] = filters.room_size
    if filters.keywords:
        params["keywords"] = filters.keywords
    if filters.sort:
        params["sort"] = filters.sort
    if filters.search_sort:
        params["search_sort"] = filters.search_sort
    if filters.show_flag:
        params[filters.show_flag] = "true"

    return params


def fetch_roomlist_page(
    url_or_parsed: str | ParsedRoomlistURL,
    page: int | None = None,
    limit: int = DEFAULT_LIMIT,
    session: requests.Session | None = None,
    timeout: int = REQUEST_TIMEOUT,
) -> dict[str, Any]:
    """Ruft eine einzelne Ergebnisseite der Roomlist-API ab und bereinigt Tags und Titel.

    Input:
        url_or_parsed (str | ParsedRoomlistURL): Quell-URL oder bereits geparstes ParsedRoomlistURL-Objekt.
        page (int | None): Optionale Seitennummer.
        limit (int): Maximale Anzahl von Räumen (Standard: DEFAULT_LIMIT).
        session (requests.Session | None): Optionale bestehende HTTP-Session.
        timeout (int): Request-Timeout in Sekunden (Standard: REQUEST_TIMEOUT).

    Was passiert:
        1. Prüfung / Validierung: Parst bei Bedarf die Quell-URL und bereitet die AJAX- und Referer-Header als Strings vor.
        2. Kernverarbeitung / Logik / Seiteneffekte: Sendet eine HTTP-GET-Anfrage an die ROOMLIST_API_URL und prüft den Statuscode mit raise_for_status().
        3. Abschluss / Rückgabe / Fehlerbehandlung: Bereinigt bei allen zurückgegebenen Räumen die Tags via clean_tag() und entfernt HTML-Markup aus Titeln und Betreffzeilen via strip_html(). Gibt das JSON-Payload zurück.

    Output:
        dict[str, Any]: Das von der API empfangene und bereinigte JSON-Antwortobjekt.
    """
    parsed = (
        parse_roomlist_url(url_or_parsed)
        if isinstance(url_or_parsed, str)
        else url_or_parsed
    )
    # FIX HIER: Sichere Konvertierung aller Keys/Values zu Strings, 
    # falls AJAX_HEADERS Byte-Strings enthält.
    headers: dict[str, str] = {
        (k.decode("utf-8", errors="replace") if isinstance(k, bytes) else str(k)): 
        (v.decode("utf-8", errors="replace") if isinstance(v, bytes) else str(v))
        for k, v in dict(AJAX_HEADERS).items()
    }
    
    # Jetzt akzeptiert Pylance die String-Zuweisung ohne Fehlermeldung!
    headers["Referer"] = str(parsed.source_url or "").strip()

    client = session or requests.Session()
    response = client.get(
        ROOMLIST_API_URL,
        params=build_roomlist_params(parsed, page=page, limit=limit),
        headers=headers,
        timeout=timeout,
    )

    response.raise_for_status()
    payload = response.json()
    if isinstance(payload, dict) and isinstance(payload.get("rooms"), list):
        for room in payload["rooms"]:
            if isinstance(room, dict):
                if "tags" in room and isinstance(room["tags"], list):
                    room["tags"] = [clean_tag(t) for t in room["tags"] if clean_tag(t)]
                for key in ("subject", "topic", "room_subject"):
                    if key in room and isinstance(room[key], str):
                        room[key] = strip_html(room[key])
    return payload



def fetch_all_roomlist_results(
    url_or_parsed: str | ParsedRoomlistURL,
    start_page: int | None = None,
    limit: int = DEFAULT_LIMIT,
    max_pages: int | None = None,
    timeout: int = REQUEST_TIMEOUT,
) -> dict[str, Any]:
    """Ruft mehrere Ergebnisseiten der Roomlist-API ab und aggregiert die gefundenen Räume.

    Input:
        url_or_parsed (str | ParsedRoomlistURL): Quell-URL oder geparstes URL-Objekt.
        start_page (int | None): Startseite für das Paging (Standard: 1).
        limit (int): Gewünschte Gesamtzahl von Räumen (0 für unbegrenzt).
        max_pages (int | None): Maximale Anzahl abzurufender Seiten.
        timeout (int): HTTP-Timeout pro Request.

    Was passiert:
        1. Prüfung / Validierung: Initialisiert Zähler und Sammelliste für Räume in einer requests.Session.
        2. Kernverarbeitung / Logik / Seiteneffekte: Ruft in einer Schleife paginierte Einzelseiten über fetch_roomlist_page() ab, aggregiert die Räume und aktualisiert 'total_count'.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Bricht ab, sobald das Limit, max_pages oder das Ende des Feeds erreicht ist. Ermittelt das 'has_more'-Flag und liefert das aggregierte Wörterbuch zurück.

    Output:
        dict[str, Any]: Wörterbuch mit 'source_url', 'pages_fetched', 'limit', 'total_count', 'rooms' und 'has_more'.
    """
    parsed = (
        parse_roomlist_url(url_or_parsed)
        if isinstance(url_or_parsed, str)
        else url_or_parsed
    )
    page_number = (
        parsed.page if start_page is None else _normalize_positive_int(str(start_page))
    )

    pages_fetched = 0
    rooms: list[dict[str, Any]] = []
    total_count: int | None = None
    page_limit = MAX_LIMIT if limit <= 0 else min(MAX_LIMIT, max(1, int(limit)))
    has_more = False
    with requests.Session() as session:
        while True:
            payload = fetch_roomlist_page(
                parsed, page=page_number, limit=page_limit, session=session, timeout=timeout
            )
            batch = payload.get("rooms", [])
            if not isinstance(batch, list):
                raise RuntimeError("Unerwartetes API-Format: 'rooms' ist keine Liste.")
            try:
                value = payload.get("total_count")
                if value is not None:
                    total_count = int(value)
            except (TypeError, ValueError):
                pass

            rooms.extend(batch)
            pages_fetched += 1

            if not batch or len(batch) < page_limit:
                has_more = False
                break
            if limit > 0 and len(rooms) >= limit:
                rooms = rooms[:limit]
                if total_count is not None:
                    has_more = ((page_number - 1) * page_limit + len(batch)) < total_count
                else:
                    has_more = len(batch) >= page_limit
                break
            if max_pages is not None and pages_fetched >= max_pages:
                if total_count is not None:
                    has_more = ((page_number - 1) * page_limit + len(batch)) < total_count
                else:
                    has_more = len(batch) >= page_limit
                break
            page_number += 1

    return {
        "source_url": parsed.source_url,
        "pages_fetched": pages_fetched,
        "limit": 0 if limit <= 0 else min(MAX_LIMIT, max(1, int(limit))),
        "total_count": total_count if total_count is not None else len(rooms),
        "rooms": rooms,
        "has_more": has_more,
    }


def matches_quality(room: dict[str, Any], quality: str = "all") -> bool:
    """Prüft, ob ein Room der gewählten Mindestqualität (all, 1080p+, fhd, hd) entspricht.

    Input:
        room (dict[str, Any]): Raum-Wörterbuch mit Feldern wie 'is_hd', 'tags', 'subject'.
        quality (str): Gewünschte Mindestqualität (Standard: 'all').

    Was passiert:
        1. Prüfung / Validierung: Prüft, ob quality 'all' oder leer ist; liefert in dem Fall sofort True.
        2. Kernverarbeitung / Logik / Seiteneffekte: Durchsucht Tags und Titel nach FHD-/4K-Indikatoren ('1080p', '4k', 'uhd', '60fps') bzw. HD-Indikatoren ('720p', 'hd' oder is_hd-Flag).
        3. Abschluss / Rückgabe / Fehlerbehandlung: Liefert True, wenn die Qualitätsanforderungen erfüllt sind, andernfalls False.

    Output:
        bool: True bei Qualitätsübereinstimmung; andernfalls False.
    """
    if not quality or quality == "all":
        return True
    is_hd = bool(room.get("is_hd"))
    tags = [str(t).lower() for t in (room.get("tags") or [])]
    subject = str(room.get("subject") or room.get("room_subject") or "").lower()
    fhd_indicators = {"1080p", "1080", "1080p+", "4k", "2k", "1440p", "1440", "60fps", "uhd"}
    hd_indicators = {"720p", "720", "hd"}.union(fhd_indicators)

    q = quality.strip().lower()
    if q in ("fhd", "1080p", "1080", "1080p+", "fullhd", "4k"):
        if any(ind in tags for ind in fhd_indicators) or any(ind in subject for ind in fhd_indicators):
            return True
        return False
    elif q in ("hd", "720p", "720"):
        if is_hd:
            return True
        if any(ind in tags for ind in hd_indicators) or any(ind in subject for ind in hd_indicators):
            return True
        return False
    return True


REGION_KEYWORDS: dict[str, list[str]] = {
    "asian": ["asian", "japan", "korea", "china", "philippines", "thai", "asia", "filipina", "vietnamese"],
    "ebony": ["ebony", "black", "african"],
    "latina": ["latina", "colombia", "brazil", "mexico", "spanish", "latin", "south american"],
    "white": ["white", "caucasian", "european", "russian", "german", "czech", "american"],
}


def matches_region(room: dict[str, Any], region: str = "") -> bool:
    """Prüft, ob ein Room der gewählten Region/Ethnie entspricht.

    Input:
        room (dict[str, Any]): Raum-Wörterbuch mit Feldern wie 'username', 'subject', 'location', 'country', 'tags'.
        region (str): Gesuchte Region oder Ethnie (z. B. 'asian', 'latina', 'white', 'ebony').

    Was passiert:
        1. Prüfung / Validierung: Ist keine Region angegeben, wird True zurückgegeben.
        2. Kernverarbeitung / Logik / Seiteneffekte: Ermittelt relevante Schlagwörter aus REGION_KEYWORDS für die Region und durchsucht den kombinierten Raumtext.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt True zurück, wenn mindestens ein regionsspezifisches Schlagwort gefunden wird, sonst False.

    Output:
        bool: True, wenn der Raum zur Region passt; andernfalls False.
    """
    if not region:
        return True
    reg = region.strip().lower()
    keywords = REGION_KEYWORDS.get(reg, [reg])
    room_text = " ".join([
        str(room.get("username") or room.get("room_name") or ""),
        str(room.get("subject") or room.get("room_subject") or ""),
        str(room.get("location") or ""),
        str(room.get("country") or ""),
        " ".join(str(t) for t in (room.get("tags") or [])),
    ]).lower()
    return any(kw in room_text for kw in keywords)


class RoomlistClient:
    """Schlanker Client zur Abfrage von Live-Räumen für die Web-API.

    Aufgabe:
        Kapselt die modulweiten Raumlisten-Helfer, um Räume wahlweise über die
        öffentliche Chaturbate-Roomlist-API oder benutzerdefinierte Feed-URLs abzufragen,
        inklusive Filterung nach Keywords, Tags, Regionen und Videoqualität.

    Attribute:
        feed_url (str | None): Benutzerdefinierte Quell-URL oder None für den Standardfeed.
        last_has_more (bool): Status, ob bei der letzten Anfrage weitere Ergebnisse vorlagen.
        last_total_count (int | None): Gesamtanzahl der verfügbaren Räume der letzten Anfrage.
    """

    def __init__(self, feed_url: str | None = None) -> None:
        """Initialisiert den Client mit einer optionalen benutzerdefinierten Feed-URL.

        Input:
            feed_url (str | None): Optionale Chaturbate-URL zur Vorfilterung.

        Was passiert:
            1. Prüfung / Validierung: Speichert feed_url oder setzt sie auf None.
            2. Kernverarbeitung / Logik / Seiteneffekte: Initialisiert Statusvariablen last_has_more und last_total_count.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Instanz ist abfragebereit.

        Output:
            None: Keine Rückgabe.
        """
        self.feed_url = feed_url or None
        self.last_has_more: bool = False
        self.last_total_count: int | None = None

    def fetch_rooms(
        self,
        keywords: str = "",
        tags: list[str] | None = None,
        page: int = 1,
        limit: int = DEFAULT_LIMIT,
        tag_match_mode: str | None = None,
        quality: str = "all",
        region: str = "",
    ) -> list[dict[str, Any]]:
        """Fragt Live-Räume anhand von Paging-, Tag-, Regions- und Mindestqualitätsfiltern ab.

        Input:
            keywords (str): Suchbegriffe zur Freitextsuche.
            tags (list[str] | None): Liste von Filter-Tags.
            page (int): Abzurufende Seitennummer (Standard: 1).
            limit (int): Maximale Anzahl von Räumen (Standard: DEFAULT_LIMIT).
            tag_match_mode (str | None): Verknüpfungsmodus ('all', 'any' oder 'exclude').
            quality (str): Mindestqualität ('all', 'hd', 'fhd').
            region (str): Filter für Region oder Ethnie.

        Was passiert:
            1. Prüfung / Validierung: Parst Quell-Feed-URL oder initialisiert Standard-URL ('female-cams'); bereinigt und normalisiert Tags und Match-Modus.
            2. Kernverarbeitung / Logik / Seiteneffekte: Führt bei mehreren Tags im ODER-Modus Einzelanfragen je Tag aus und fusioniert die Ergebnisse nach Zuschauerzahl; im UND-Modus wird der erste Tag an die API gesendet und der Rest clientseitig gefiltert. Wendet regions- und qualitätsbasierte Filter an.
            3. Abschluss / Rückgabe / Fehlerbehandlung: Begrenzt die Ergebnisliste auf das gewünschte Limit, aktualisiert Status-Attribute (last_has_more, last_total_count) und gibt die Räume zurück.

        Output:
            list[dict[str, Any]]: Liste der gefundenen und gefilterten Raum-Wörterbücher.
        """
        tags = tags or []
        if self.feed_url:
            parsed = parse_roomlist_url(self.feed_url)
        else:
            parsed = ParsedRoomlistURL(
                source_url="https://chaturbate.com/female-cams/",
                filters=RoomlistFilters(genders=["f"]),
            )
        if keywords:
            parsed.filters.keywords = keywords.strip() or None
        cleaned_tags: list[str] = []
        norm_mode = _normalize_tag_match_mode(tag_match_mode) if tag_match_mode else "any"
        if tags:
            cleaned_tags = _unique(
                [clean_tag(tag) for tag in tags if clean_tag(tag)]
            )
        if tag_match_mode:
            parsed.filters.tag_match_mode = norm_mode

        needed_pages = None if limit <= 0 else max(1, (limit + MAX_LIMIT - 1) // MAX_LIMIT)

        if cleaned_tags and norm_mode == "exclude":
            # Ausschlüsse müssen clientseitig auf einer ungefilterten API-Seite erfolgen.
            parsed.filters.hashtags = []
            result = fetch_all_roomlist_results(
                parsed, start_page=page, limit=limit, max_pages=needed_pages
            )
            self.last_has_more = bool(result.get("has_more", False))
            self.last_total_count = result.get("total_count")
            rooms = filter_rooms_by_hashtags(
                result.get("rooms", []), cleaned_tags, "exclude"
            )
        elif len(cleaned_tags) > 1 and norm_mode != "all":
            # OR-Modus (any): Für jeden Tag gezielt bei der API anfragen und Ergebnisse vereinigen
            combined_rooms: dict[str, dict[str, Any]] = {}
            any_has_more = False
            for tag in cleaned_tags:
                tag_parsed = parse_roomlist_url(parsed.source_url) if self.feed_url else ParsedRoomlistURL(
                    source_url="https://chaturbate.com/female-cams/",
                    filters=RoomlistFilters(genders=["f"], keywords=parsed.filters.keywords),
                )
                tag_parsed.filters.hashtags = [tag]
                tag_res = fetch_all_roomlist_results(tag_parsed, start_page=page, limit=limit, max_pages=needed_pages)
                if tag_res.get("has_more"):
                    any_has_more = True
                for room in tag_res.get("rooms", []):
                    rk = str(room.get("username") or room.get("room_name") or room.get("id") or "").strip().lower()
                    if rk and rk not in combined_rooms:
                        combined_rooms[rk] = room
            self.last_has_more = any_has_more
            rooms = filter_rooms_by_hashtags(list(combined_rooms.values()), cleaned_tags, "any")
            rooms.sort(key=lambda r: int(r.get("num_users") or 0), reverse=True)
        elif len(cleaned_tags) > 1 and norm_mode == "all":
            # AND-Modus (all): Ersten Tag an API schicken, Rest clientseitig filtern
            parsed.filters.hashtags = [cleaned_tags[0]]
            result = fetch_all_roomlist_results(parsed, start_page=page, limit=limit, max_pages=needed_pages)
            self.last_has_more = bool(result.get("has_more", False))
            self.last_total_count = result.get("total_count")
            rooms = result.get("rooms", [])
            rooms = filter_rooms_by_hashtags(rooms, cleaned_tags, "all")
        else:
            parsed.filters.hashtags = cleaned_tags if len(cleaned_tags) == 1 else []
            result = fetch_all_roomlist_results(parsed, start_page=page, limit=limit, max_pages=needed_pages)
            self.last_has_more = bool(result.get("has_more", False))
            self.last_total_count = result.get("total_count")
            rooms = result.get("rooms", [])
            if cleaned_tags:
                rooms = filter_rooms_by_hashtags(rooms, cleaned_tags, parsed.filters.tag_match_mode)

        if region:
            rooms = [r for r in rooms if matches_region(r, region)]

        if quality and quality != "all":
            rooms = [r for r in rooms if matches_quality(r, quality)]

        if limit > 0:
            rooms = rooms[:limit]
        return rooms


def main() -> None:
    """CLI-Einstiegspunkt zum Abfragen und Ausgeben der Roomlist über die Konsole.

    Input:
        Keine (liest sys.argv über argparse aus).

    Was passiert:
        1. Prüfung / Validierung: Definiert und parst Kommandozeilenargumente (--url, --page, --limit, --all-pages, --max-pages, --json-out).
        2. Kernverarbeitung / Logik / Seiteneffekte: Ruft je nach Schalter fetch_all_roomlist_results() oder fetch_roomlist_page() auf und formatiert das Ergebnis als JSON.
        3. Abschluss / Rückgabe / Fehlerbehandlung: Gibt das JSON auf stdout aus und speichert es optional in eine Ausgabedatei (--json-out).

    Output:
        None: Keine Rückgabe.
    """
    parser = argparse.ArgumentParser(
        description="Fetch roomlist API results for authorized/public roomlist URLs."
    )
    parser.add_argument(
        "--url",
        required=True,
        help="Roomlist URL, e.g. https://chaturbate.com/tag/latina/female/",
    )
    parser.add_argument("--page", type=int, help="1-based page number override")
    parser.add_argument(
        "--limit", type=int, default=DEFAULT_LIMIT, help="Page size (max 90)"
    )
    parser.add_argument(
        "--all-pages",
        action="store_true",
        help="Fetch all paginated pages until exhausted",
    )
    parser.add_argument(
        "--max-pages", type=int, help="Optional page cap when using --all-pages"
    )
    parser.add_argument("--json-out", help="Optional output file for the JSON result")
    args = parser.parse_args()

    if args.all_pages:
        result = fetch_all_roomlist_results(
            args.url, start_page=args.page, limit=args.limit, max_pages=args.max_pages
        )
    else:
        parsed = parse_roomlist_url(args.url)
        result = fetch_roomlist_page(parsed, page=args.page, limit=args.limit)

    payload = json.dumps(result, indent=2, ensure_ascii=False)
    print(payload)

    if args.json_out:
        Path(args.json_out).write_text(payload, encoding="utf-8")


if __name__ == "__main__":
    main()
