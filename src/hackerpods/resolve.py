import html
import json
import re
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from html.parser import HTMLParser

from hackerpods.model import Episode

USER_AGENT = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148"
TIMEOUT_SECONDS = 15
RETRY_BACKOFF_SECONDS = 1
_GENERIC_TITLES = {
    "spotify",
    "spotify – web player",
    "apple podcasts",
    "pocket casts",
    "pocket casts plus",
    "overcast",
}
ITUNES_LOOKUP = "https://itunes.apple.com/lookup?id={show_id}&entity=podcastEpisode&limit=200"

_APPLE_SHOW_ID = re.compile(r"/id(\d+)")
_POCKETCASTS_SHOW = re.compile(r'data-testid="podcast-title"[^>]*>([^<]+)<')
_POCKETCASTS_PUBLISHED = re.compile(r'\\"published\\",\\"(\d{4}-\d{2}-\d{2})')
_OVERCAST_DATE = re.compile(r'class="margintop05 lighttext">\s*([A-Z][a-z]+ \d{1,2}, \d{4})')


class _Meta(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = {}

    def handle_starttag(self, tag, attrs):
        if tag != "meta":
            return
        found = dict(attrs)
        name = found.get("property") or found.get("name")
        if name and found.get("content") is not None:
            self.tags.setdefault(name, found["content"].strip())


def _meta(page: str) -> dict:
    parser = _Meta()
    parser.feed(page)
    return parser.tags


def _iso_date(value: str | None) -> str | None:
    return value[:10] if value else None


def _spotify(page: str) -> dict | None:
    tags = _meta(page)
    if not tags.get("og:title"):
        return None
    show = tags.get("og:description", "").removesuffix(" · Episode")
    return {"title": tags["og:title"], "show": show, "published": _iso_date(tags.get("music:release_date"))}


def _apple(page: str) -> dict | None:
    tags = _meta(page)
    if not tags.get("og:title"):
        return None
    parts = tags.get("og:description", "").split(" · ")
    show = parts[1] if len(parts) > 1 else ""
    return {"title": tags["og:title"], "show": show, "published": None}


def _pocketcasts(page: str) -> dict | None:
    tags = _meta(page)
    if not tags.get("og:title"):
        return None
    show = _POCKETCASTS_SHOW.search(page)
    published = _POCKETCASTS_PUBLISHED.search(page)
    return {
        "title": tags["og:title"],
        "show": html.unescape(show[1]) if show else "",
        "published": published[1] if published else None,
    }


def _overcast_iso(text: str) -> str | None:
    for form in ("%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(text, form).date().isoformat()
        except ValueError:
            pass
    return None


def _overcast(page: str) -> dict | None:
    heading = _meta(page).get("og:title")
    if not heading:
        return None
    title, _, show = html.unescape(heading).rpartition(" — ")
    date = _OVERCAST_DATE.search(page)
    published = _overcast_iso(date[1]) if date else None
    return {"title": title or show, "show": show if title else "", "published": published}


_PARSERS = {"spotify": _spotify, "apple": _apple, "pocketcasts": _pocketcasts, "overcast": _overcast}


def parse_meta(key: str, html: str) -> dict | None:
    parser = _PARSERS.get(key.partition(":")[0])
    meta = parser(html) if parser else None
    if not meta or not meta["show"].strip() or meta["title"].strip().lower() in _GENERIC_TITLES:
        return None
    return meta


class TransientFetchError(Exception):
    pass


def _fetch_once(url: str) -> str | None:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        if error.code == 429 or error.code >= 500:
            raise TransientFetchError(str(error)) from error
        return None
    except (urllib.error.URLError, OSError) as error:
        raise TransientFetchError(str(error)) from error
    except ValueError:
        return None


def fetch_text(url: str) -> str | None:
    try:
        return _fetch_once(url)
    except TransientFetchError:
        time.sleep(RETRY_BACKOFF_SECONDS)
        return _fetch_once(url)


def _apple_published(key: str, url: str, fetch) -> str | None:
    show_id = _APPLE_SHOW_ID.search(url)
    try:
        body = fetch(ITUNES_LOOKUP.format(show_id=show_id[1])) if show_id else None
    except TransientFetchError:
        return None
    if not body:
        return None
    try:
        results = json.loads(body).get("results", [])
    except (ValueError, AttributeError):
        return None
    track_id = key.partition(":")[2]
    return next((_iso_date(r.get("releaseDate")) for r in results if str(r.get("trackId")) == track_id), None)


def resolve(key: str, url: str, fetch_text=fetch_text) -> Episode | None:
    page = fetch_text(url)
    meta = parse_meta(key, page) if page else None
    if not meta:
        return None
    kind, _, ident = key.partition(":")
    published = meta["published"]
    if kind == "apple" and not published:
        published = _apple_published(key, url, fetch_text)
    return Episode(
        key=key,
        url=url,
        title=meta["title"],
        show=meta["show"],
        published=published,
        spotify_id=ident if kind == "spotify" else None,
    )


class _Pacer:
    def __init__(self, per_second: float):
        self.interval = 1 / per_second
        self.lock = threading.Lock()
        self.next_slot = 0.0

    def wait(self):
        with self.lock:
            now = time.monotonic()
            slot = max(now, self.next_slot)
            self.next_slot = slot + self.interval
        time.sleep(slot - now)


def resolve_many(items, fetch_text=fetch_text, workers: int = 8, per_second: float = 5.0) -> tuple[dict, set]:
    pacer = _Pacer(per_second)

    def paced_fetch(url):
        pacer.wait()
        return fetch_text(url)

    def attempt(item):
        try:
            return resolve(item[0], item[1], paced_fetch), False
        except TransientFetchError:
            return None, True
        except Exception:
            return None, False

    with ThreadPoolExecutor(max_workers=workers) as pool:
        outcomes = list(pool.map(attempt, items))
    episodes = {key: episode for (key, _), (episode, transient) in zip(items, outcomes) if not transient}
    retry = {key for (key, _), (_, transient) in zip(items, outcomes) if transient}
    return episodes, retry
