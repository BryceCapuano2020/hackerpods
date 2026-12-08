import io
import json
import urllib.error
from pathlib import Path

import pytest

from hackerpods import resolve as resolve_module
from hackerpods.model import Episode
from hackerpods.resolve import TransientFetchError, fetch_text, parse_meta, resolve, resolve_many

FIXTURES = Path(__file__).parent / "fixtures" / "resolve"
SPOTIFY_KEY = "spotify:" + "a" * 22
APPLE_KEY = "apple:1000000001"
APPLE_URL = "https://podcasts.apple.com/us/podcast/id777?i=1000000001"
POCKETCASTS_KEY = "pocketcasts:00000000-0000-0000-0000-000000000000"
OVERCAST_KEY = "overcast:ABCdef12345"


def fixture(name):
    return (FIXTURES / name).read_text()


def test_spotify():
    assert parse_meta(SPOTIFY_KEY, fixture("spotify.html")) == {
        "title": "Fixing the Flux Capacitor: A Field Guide",
        "show": "Example Garage Radio",
        "published": "2026-03-14",
    }


def test_spotify_shell_without_meta_is_none():
    assert parse_meta(SPOTIFY_KEY, fixture("spotify_shell.html")) is None


def test_apple_has_no_date_and_unescapes():
    assert parse_meta(APPLE_KEY, fixture("apple.html")) == {
        "title": "Pruning Fig Trees & Other Stories",
        "show": "Example Garden Hour",
        "published": None,
    }


def test_apple_removed_is_none():
    assert parse_meta(APPLE_KEY, fixture("apple_removed.html")) is None


def test_pocketcasts():
    assert parse_meta(POCKETCASTS_KEY, fixture("pocketcasts.html")) == {
        "title": "Why Toasters Dream",
        "show": "Example Appliance Talk",
        "published": "2026-10-23",
    }


def test_pocketcasts_removed_is_none():
    assert parse_meta(POCKETCASTS_KEY, fixture("pocketcasts_removed.html")) is None


def test_overcast_splits_show_from_last_dash():
    assert parse_meta(OVERCAST_KEY, fixture("overcast.html")) == {
        "title": "Robots — Dancing",
        "show": "Example Robot Hour",
        "published": "2026-09-03",
    }


def test_unknown_host_is_none():
    assert parse_meta("other:1", fixture("spotify.html")) is None


def test_resolve_spotify_sets_spotify_id():
    url = "https://open.spotify.com/episode/" + "a" * 22
    episode = resolve(SPOTIFY_KEY, url, lambda u: fixture("spotify.html"))
    assert episode == Episode(
        key=SPOTIFY_KEY,
        url=url,
        title="Fixing the Flux Capacitor: A Field Guide",
        show="Example Garage Radio",
        published="2026-03-14",
        spotify_id="a" * 22,
    )


def test_resolve_none_when_fetch_fails():
    assert resolve(SPOTIFY_KEY, "u", lambda u: None) is None


def test_resolve_none_when_page_has_no_title():
    assert resolve(SPOTIFY_KEY, "u", lambda u: fixture("spotify_shell.html")) is None


def test_resolve_apple_reads_date_from_lookup():
    urls = []

    def fetch(url):
        urls.append(url)
        return fixture("apple_lookup.json") if "itunes.apple.com" in url else fixture("apple.html")

    episode = resolve(APPLE_KEY, APPLE_URL, fetch)
    assert episode.published == "2026-03-14"
    assert episode.spotify_id is None
    assert "id=777" in urls[1] and "entity=podcastEpisode" in urls[1]


def test_resolve_apple_falls_back_to_none_date():
    def fetch(url):
        return None if "itunes.apple.com" in url else fixture("apple.html")

    assert resolve(APPLE_KEY, APPLE_URL, fetch).published is None


def test_resolve_apple_survives_bad_lookup_json():
    def fetch(url):
        return "not json" if "itunes.apple.com" in url else fixture("apple.html")

    assert resolve(APPLE_KEY, APPLE_URL, fetch).published is None


def test_resolve_apple_episode_missing_from_lookup():
    lookup = json.dumps({"results": [{"trackId": 5, "releaseDate": "2026-01-01T00:00:00Z"}]})

    def fetch(url):
        return lookup if "itunes.apple.com" in url else fixture("apple.html")

    assert resolve(APPLE_KEY, APPLE_URL, fetch).published is None


def test_resolve_many_maps_every_key():
    pages = {"u1": fixture("spotify.html"), "u2": None}
    items = [(SPOTIFY_KEY, "u1"), ("spotify:" + "b" * 22, "u2")]
    result, transient = resolve_many(items, pages.get, workers=4, per_second=1000)
    assert transient == set()
    assert set(result) == {SPOTIFY_KEY, "spotify:" + "b" * 22}
    assert result[SPOTIFY_KEY].title.startswith("Fixing")
    assert result["spotify:" + "b" * 22] is None


def test_resolve_many_swallows_any_exception():
    def fetch(url):
        if url == "u2":
            raise RuntimeError("boom")
        return fixture("spotify.html")

    items = [(SPOTIFY_KEY, "u1"), ("spotify:" + "b" * 22, "u2")]
    result, transient = resolve_many(items, fetch, per_second=1000)
    assert result["spotify:" + "b" * 22] is None
    assert result[SPOTIFY_KEY].show == "Example Garage Radio"
    assert transient == set()


def test_resolve_many_collects_transient_keys():
    def fetch(url):
        if url == "u2":
            raise TransientFetchError("503")
        return fixture("spotify.html")

    key = "spotify:" + "b" * 22
    result, transient = resolve_many([(SPOTIFY_KEY, "u1"), (key, "u2")], fetch, per_second=1000)
    assert transient == {key}
    assert set(result) == {SPOTIFY_KEY}


def test_apple_lookup_transient_failure_is_not_transient():
    def fetch(url):
        if "itunes.apple.com" in url:
            raise TransientFetchError("timeout")
        return fixture("apple.html")

    result, transient = resolve_many([(APPLE_KEY, APPLE_URL)], fetch, per_second=1000)
    assert transient == set()
    assert result[APPLE_KEY].published is None


def test_overcast_abbreviated_month():
    page = fixture("overcast.html").replace("September 3, 2026", "Sep 3, 2026")
    assert parse_meta(OVERCAST_KEY, page)["published"] == "2026-09-03"


def test_overcast_unparseable_date_is_none():
    page = fixture("overcast.html").replace("September 3, 2026", "Foo 3, 2026")
    assert parse_meta(OVERCAST_KEY, page)["published"] is None


@pytest.mark.parametrize("key", [SPOTIFY_KEY, APPLE_KEY, POCKETCASTS_KEY, OVERCAST_KEY])
@pytest.mark.parametrize(
    "title",
    ["Spotify", " spotify – web player ", "Apple Podcasts", "POCKET CASTS", "Pocket Casts Plus", "overcast"],
)
def test_generic_title_is_none(key, title):
    page = f'<meta property="og:title" content="{title}"><meta property="og:description" content="x · Show · y">'
    assert parse_meta(key, page) is None


def test_missing_show_is_none():
    page = '<meta property="og:title" content="Real Title"><meta property="og:description" content="">'
    assert parse_meta(SPOTIFY_KEY, page) is None
    assert parse_meta(APPLE_KEY, page) is None


class _Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _patch_urlopen(monkeypatch, outcomes):
    calls = []
    sleeps = []

    def urlopen(request, timeout):
        calls.append(request)
        outcome = outcomes[min(len(calls) - 1, len(outcomes) - 1)]
        if isinstance(outcome, Exception):
            raise outcome
        return _Response(outcome)

    monkeypatch.setattr(resolve_module.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(resolve_module.time, "sleep", sleeps.append)
    return calls, sleeps


def _http(code):
    return urllib.error.HTTPError("u", code, "x", {}, None)


@pytest.mark.parametrize("code", [404, 410, 403])
def test_fetch_text_definitive_4xx_is_none(monkeypatch, code):
    calls, _ = _patch_urlopen(monkeypatch, [_http(code)])
    assert fetch_text("https://example.test/") is None
    assert len(calls) == 1


@pytest.mark.parametrize("error", [_http(429), _http(503), TimeoutError(), urllib.error.URLError("down"), ConnectionResetError()])
def test_fetch_text_transient_retries_then_raises(monkeypatch, error):
    calls, sleeps = _patch_urlopen(monkeypatch, [error])
    with pytest.raises(TransientFetchError):
        fetch_text("https://example.test/")
    assert len(calls) == 2
    assert sleeps == [1]


def test_fetch_text_retry_recovers(monkeypatch):
    _patch_urlopen(monkeypatch, [_http(500), b"ok"])
    assert fetch_text("https://example.test/") == "ok"
