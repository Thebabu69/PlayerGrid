import pytest


def test_roomlist_request_uses_real_api_contract_fields():
    from src.roomcards import roomlist_client

    captured = {}

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "rooms": [
                    {
                        "username": "alice",
                        "img": "https://img.example/alice.jpg",
                        "current_show": "public",
                        "tags": ["latina"],
                    }
                ],
                "total_count": 1,
            }

    class Session:
        def get(self, url, **kwargs):
            captured["url"] = url
            captured["kwargs"] = kwargs
            return Response()

    parsed = roomlist_client.ParsedRoomlistURL(
        source_url="https://chaturbate.com/female-cams/",
        filters=roomlist_client.RoomlistFilters(genders=["f"], hashtags=["latina"]),
    )
    payload = roomlist_client.fetch_roomlist_page(
        parsed, page=1, limit=30, session=Session(), timeout=7
    )

    assert payload["rooms"][0]["username"] == "alice"
    assert captured["url"] == roomlist_client.ROOMLIST_API_URL
    assert captured["kwargs"]["timeout"] == 7
    assert captured["kwargs"]["headers"]["Referer"] == parsed.source_url
    assert captured["kwargs"]["params"]["genders"] == "f"
    assert captured["kwargs"]["params"]["hashtags"] == "latina"
    assert captured["kwargs"]["params"]["limit"] == "30"


def test_roomlist_contract_rejects_non_list_rooms_payload(monkeypatch):
    from src.roomcards import roomlist_client

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"rooms": {"username": "not-a-list"}}

    class Session:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def get(self, *_args, **_kwargs):
            return Response()

    monkeypatch.setattr(roomlist_client.requests, "Session", lambda: Session())
    parsed = roomlist_client.ParsedRoomlistURL(
        source_url="https://chaturbate.com/female-cams/",
        filters=roomlist_client.RoomlistFilters(genders=["f"]),
    )
    with pytest.raises(RuntimeError, match="keine Liste"):
        roomlist_client.fetch_all_roomlist_results(
            parsed, limit=30, max_pages=1, timeout=1
        )


def test_clean_tag_extracts_tag_names_from_hrefs_and_urls():
    from src.roomcards.roomlist_client import clean_tag

    assert clean_tag("deutsch") == "deutsch"
    assert clean_tag("#deutsch") == "deutsch"
    assert clean_tag('<a href="/tag/deutsch/">deutsch</a>') == "deutsch"
    assert clean_tag('<a href="/tag/deutsch/">https://chaturbate.com/tag/deutsch/</a>') == "deutsch"
    assert clean_tag("https://chaturbate.com/tag/latina/") == "latina"
    assert clean_tag('href="/tag/ebony/"') == "ebony"
    assert clean_tag('href="https://site.com/tag/german/"') == "german"
    assert clean_tag("https://site.com/cams/blonde/") == "blonde"
    assert clean_tag("tag:milf") == "milf"
    assert clean_tag("https://site.com/?tag=cosplay") == "cosplay"


def test_exclude_mode_removes_every_room_with_a_selected_tag():
    from src.roomcards.roomlist_client import filter_rooms_by_hashtags

    rooms = [
        {"username": "keep", "tags": ["music", "blonde"]},
        {"username": "blocked-one", "tags": ["latina", "music"]},
        {"username": "blocked-two", "tags": ["latina"]},
        {"username": "untagged", "tags": []},
    ]

    filtered = filter_rooms_by_hashtags(
        rooms,
        ["latina", "asian"],
        tag_match_mode="exclude",
    )

    assert [room["username"] for room in filtered] == ["keep", "untagged"]


def test_exclude_mode_does_not_send_selected_hashtags_upstream(monkeypatch):
    from src.roomcards import roomlist_client

    captured = {}
    rooms = [
        {"username": "keep", "tags": ["music"]},
        {"username": "excluded", "tags": ["latina"]},
    ]

    def fake_fetch(parsed, **kwargs):
        captured["hashtags"] = list(parsed.filters.hashtags)
        captured["tag_match_mode"] = parsed.filters.tag_match_mode
        return {"rooms": rooms, "has_more": False, "total_count": len(rooms)}

    monkeypatch.setattr(roomlist_client, "fetch_all_roomlist_results", fake_fetch)

    client = roomlist_client.RoomlistClient()
    filtered = client.fetch_rooms(
        tags=["latina", "asian"],
        tag_match_mode="exclude",
        limit=90,
    )

    assert captured["hashtags"] == []
    assert captured["tag_match_mode"] == "exclude"
    assert [room["username"] for room in filtered] == ["keep"]

