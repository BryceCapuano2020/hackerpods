import json
from urllib.parse import parse_qs, urlparse

import pytest

from hackerpods.model import Episode, Ranked
from hackerpods.spotify import SpotifyClient, matches_topics, pick, run_playlist


def ep(title="Rust internals", show="Systems Weekly", spotify_id=None, key="k"):
    return Episode(key=key, url="https://example.com/" + key, title=title, show=show, spotify_id=spotify_id)


def ranked(*episodes):
    return [Ranked(episode=e, score=1.0, recommenders=1, points=1, last_seen=0) for e in episodes]


class FakeHttp:
    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url, headers, body))
        parsed = urlparse(url)
        key = (method, parsed.path)
        handler = self.routes.get(key)
        if handler is None:
            return 404, {}
        return handler(parse_qs(parsed.query), body)


def test_topic_word_boundaries():
    assert matches_topics(ep(title="Maintaining systems"), ["ai"]) is False
    assert matches_topics(ep(title="AI for builders"), ["ai"]) is True


def test_topic_phrase_and_case_and_show():
    assert matches_topics(ep(title="On distributed systems"), ["Distributed Systems"]) is True
    assert matches_topics(ep(title="Hello", show="The Rust Show"), ["rust"]) is True
    assert matches_topics(ep(title="Distributed", show="Systems"), ["distributed systems"]) is False


def test_empty_topics_match_everything():
    assert matches_topics(ep(title="Anything"), []) is True


def test_pick_keeps_rank_order_and_filters():
    items = ranked(
        ep("Rust one", spotify_id="a"),
        ep("Rust two", spotify_id=None),
        ep("Cooking", spotify_id="c"),
        ep("Rust three", spotify_id="d"),
        ep("Rust four", spotify_id="e"),
    )
    assert pick(items, ["rust"], {"d"}) == ["a", "e"]


def test_pick_limits_to_n():
    items = ranked(*[ep(f"Rust {i}", spotify_id=f"id{i}", key=str(i)) for i in range(5)])
    assert pick(items, [], set(), n=3) == ["id0", "id1", "id2"]


def search_route(items):
    return lambda q, b: (200, {"episodes": {"items": items}})


def episode_route(table):
    def handler(path_id):
        return table.get(path_id)

    return handler


def test_find_accepts_only_exact_title_and_show():
    http = FakeHttp(
        {
            ("GET", "/v1/search"): search_route(
                [
                    {"id": "close", "name": "Rust internals part 2"},
                    {"id": "wrongshow", "name": "Rust Internals"},
                    {"id": "good", "name": "rust  internals!"},
                ]
            ),
            ("GET", "/v1/episodes/wrongshow"): lambda q, b: (200, {"show": {"name": "Other Show"}}),
            ("GET", "/v1/episodes/good"): lambda q, b: (200, {"show": {"name": "systems weekly"}}),
        }
    )
    client = SpotifyClient(http, "tok")
    assert client.find_spotify_id(ep()) == "good"
    search = [c for c in http.calls if c[1].startswith("https://api.spotify.com/v1/search")][0]
    query = parse_qs(urlparse(search[1]).query)
    assert query["type"] == ["episode"]
    assert query["q"] == ["Rust internals Systems Weekly"]
    assert int(query["limit"][0]) <= 10
    assert search[2]["Authorization"] == "Bearer tok"


def test_find_returns_none_without_exact_match():
    http = FakeHttp({("GET", "/v1/search"): search_route([{"id": "x", "name": "Different"}])})
    assert SpotifyClient(http, "tok").find_spotify_id(ep()) is None


def test_find_uses_inline_show_when_present():
    http = FakeHttp(
        {("GET", "/v1/search"): search_route([{"id": "x", "name": "Rust internals", "show": {"name": "Systems Weekly"}}])}
    )
    assert SpotifyClient(http, "tok").find_spotify_id(ep()) == "x"
    assert len(http.calls) == 1


def test_played_ids_one_request_per_episode():
    played = {"a": True, "b": False, "c": True}
    http = FakeHttp({})
    for episode_id, flag in played.items():
        http.routes[("GET", f"/v1/episodes/{episode_id}")] = lambda q, b, flag=flag: (
            200,
            {"resume_point": {"fully_played": flag}},
        )
    client = SpotifyClient(http, "tok")
    assert client.played_ids(["a", "b", "c", "missing"]) == {"a", "c"}
    urls = [c[1] for c in http.calls]
    assert not any("/episodes?" in u for u in urls)
    assert len(urls) == 4


def test_played_ids_reuses_cached_episode():
    http = FakeHttp({("GET", "/v1/episodes/a"): lambda q, b: (200, {"resume_point": {"fully_played": True}})})
    client = SpotifyClient(http, "tok")
    client.played_ids(["a"])
    client.played_ids(["a"])
    assert len(http.calls) == 1


def test_replace_playlist_call_shape():
    http = FakeHttp({("PUT", "/v1/playlists/pl1/items"): lambda q, b: (200, {"snapshot_id": "s"})})
    SpotifyClient(http, "tok").replace_playlist("pl1", ["a", "b"])
    method, url, headers, body = http.calls[0]
    assert method == "PUT"
    assert url == "https://api.spotify.com/v1/playlists/pl1/items"
    assert headers["Authorization"] == "Bearer tok"
    assert headers["Content-Type"] == "application/json"
    assert json.loads(body) == {"uris": ["spotify:episode:a", "spotify:episode:b"]}


def test_refresh_access_token_shape():
    http = FakeHttp({("POST", "/api/token"): lambda q, b: (200, {"access_token": "new", "expires_in": 3600})})
    client = SpotifyClient(http)
    assert client.refresh_access_token("cid", "secret", "rt") == "new"
    method, url, headers, body = http.calls[0]
    assert url == "https://accounts.spotify.com/api/token"
    assert headers["Authorization"].startswith("Basic ")
    assert headers["Content-Type"] == "application/x-www-form-urlencoded"
    assert parse_qs(body) == {"grant_type": ["refresh_token"], "refresh_token": ["rt"]}
    assert client.token == "new"


def test_run_playlist_end_to_end():
    items = ranked(
        ep("Rust one", "Show A", spotify_id="a", key="1"),
        ep("Rust two", "Show A", key="2"),
        ep("Rust three", "Show A", spotify_id="c", key="3"),
        ep("Cooking", "Show A", spotify_id="z", key="4"),
    )
    sent = {}
    http = FakeHttp(
        {
            ("GET", "/v1/search"): search_route([{"id": "b", "name": "Rust two", "show": {"name": "Show A"}}]),
            ("GET", "/v1/episodes/a"): lambda q, b: (200, {"resume_point": {"fully_played": True}}),
            ("GET", "/v1/episodes/b"): lambda q, b: (200, {"resume_point": {"fully_played": False}}),
            ("GET", "/v1/episodes/c"): lambda q, b: (200, {"resume_point": {"fully_played": False}}),
            ("PUT", "/v1/playlists/pl/items"): lambda q, b: (sent.update(body=json.loads(b)) or 200, {}),
        }
    )
    result = run_playlist(items, ["rust"], "pl", SpotifyClient(http, "tok"))
    assert result == ["b", "c"]
    assert sent["body"] == {"uris": ["spotify:episode:b", "spotify:episode:c"]}


def sequence_route(*responses):
    queue = list(responses)
    return lambda q, b: queue.pop(0) if len(queue) > 1 else queue[0]


def test_request_retries_429_and_5xx_with_backoff():
    sleeps = []
    http = FakeHttp({("GET", "/v1/episodes/a"): sequence_route((429, {}), (503, {}), (500, {}), (200, {"id": "a"}))})
    client = SpotifyClient(http, "tok", sleep=sleeps.append)
    assert client.episode("a") == {"id": "a"}
    assert sleeps == [1, 2, 4]
    assert len(http.calls) == 4


def test_request_raises_after_three_retries():
    sleeps = []
    http = FakeHttp({("GET", "/v1/episodes/a"): lambda q, b: (429, {})})
    client = SpotifyClient(http, "tok", sleep=sleeps.append)
    with pytest.raises(RuntimeError):
        client.episode("a")
    assert len(http.calls) == 4
    assert sleeps == [1, 2, 4]


def test_request_does_not_retry_client_errors():
    http = FakeHttp({("GET", "/v1/search"): lambda q, b: (400, {})})
    client = SpotifyClient(http, "tok", sleep=lambda s: None)
    with pytest.raises(RuntimeError):
        client.request("GET", "https://api.spotify.com/v1/search")
    assert len(http.calls) == 1


def test_played_ids_skips_failing_episode():
    http = FakeHttp(
        {
            ("GET", "/v1/episodes/a"): lambda q, b: (500, {}),
            ("GET", "/v1/episodes/b"): lambda q, b: (200, {"resume_point": {"fully_played": True}}),
        }
    )
    client = SpotifyClient(http, "tok", sleep=lambda s: None)
    assert client.played_ids(["a", "b"]) == {"b"}


def test_find_skips_failing_episode_lookup():
    http = FakeHttp(
        {
            ("GET", "/v1/search"): search_route([{"id": "x", "name": "Rust internals"}, {"id": "y", "name": "Rust internals", "show": {"name": "Systems Weekly"}}]),
            ("GET", "/v1/episodes/x"): lambda q, b: (500, {}),
        }
    )
    assert SpotifyClient(http, "tok", sleep=lambda s: None).find_spotify_id(ep()) == "y"


def test_find_returns_none_when_search_fails():
    http = FakeHttp({("GET", "/v1/search"): lambda q, b: (503, {})})
    assert SpotifyClient(http, "tok", sleep=lambda s: None).find_spotify_id(ep()) is None


def test_find_handles_null_entries_and_containers():
    items = [None, {"id": "x", "name": "Rust internals", "show": {"name": "Systems Weekly"}}]
    assert SpotifyClient(FakeHttp({("GET", "/v1/search"): search_route(items)}), "tok").find_spotify_id(ep()) == "x"
    for payload in ({"episodes": None}, {"episodes": {"items": None}}):
        http = FakeHttp({("GET", "/v1/search"): lambda q, b, p=payload: (200, p)})
        assert SpotifyClient(http, "tok").find_spotify_id(ep()) is None


def test_run_playlist_leaves_playlist_when_nothing_picked():
    http = FakeHttp({("PUT", "/v1/playlists/pl/items"): lambda q, b: (200, {})})
    assert run_playlist(ranked(ep("Cooking", spotify_id="z")), ["rust"], "pl", SpotifyClient(http, "tok")) == []
    assert http.calls == []
