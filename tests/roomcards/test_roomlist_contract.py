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

