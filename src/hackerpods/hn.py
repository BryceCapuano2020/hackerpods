import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor

from hackerpods.links import find_episode_links
from hackerpods.model import Mention

ENDPOINT = "https://hn.algolia.com/api/v1/search_by_date"
USER_ENDPOINT = "https://hacker-news.firebaseio.com/v0/user/{}.json"
QUERIES = ("open.spotify.com/episode", "podcasts.apple.com", "pca.st", "overcast.fm")
TAGS = ("story", "comment")
PAGE_SIZE = 100
EXCERPT_LENGTH = 280
RETRY_STATUSES = {429, 500, 502, 503, 504}

_TAG = re.compile(r"<[^>]*>")
_URL = re.compile(r"https?://\S+")
_SPACE = re.compile(r"\s+")

GetJson = Callable[[str, dict], dict]


def plain_text(markup: str) -> str:
    return _SPACE.sub(" ", html.unescape(_TAG.sub(" ", markup))).strip()


def comment_excerpt(markup: str) -> str:
    text = _SPACE.sub(" ", _URL.sub("", plain_text(markup))).strip()
    if len(text) <= EXCERPT_LENGTH:
        return text
    cut = text[: EXCERPT_LENGTH + 1]
    return cut[: cut.rfind(" ")].rstrip() if " " in cut else cut[:EXCERPT_LENGTH]


def extract_mentions(hit: dict) -> list[Mention]:
    author = hit.get("author")
    if not author:
        return []
    is_story = "story" in hit.get("_tags", [])
    if is_story:
        source = f"{hit.get('url') or ''} {hit.get('story_text') or ''}"
        story_id, points, excerpt = hit["objectID"], hit.get("points") or 0, hit.get("title") or ""
    else:
        source = hit.get("comment_text") or ""
        story_id, points, excerpt = str(hit.get("story_id") or ""), 0, comment_excerpt(source)
    return [
        Mention(
            episode_key=key,
            url=url,
            item_id=hit["objectID"],
            story_id=story_id,
            kind="story" if is_story else "comment",
            author=author,
            points=points,
            created_at=hit["created_at_i"],
            excerpt=excerpt,
        )
        for key, url in find_episode_links(source)
    ]


def default_get_json(url: str, params: dict, attempts: int = 4) -> dict:
    request = urllib.request.Request(
        f"{url}?{urllib.parse.urlencode(params)}", headers={"User-Agent": "hackerpods"}
    )
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code not in RETRY_STATUSES or attempt == attempts - 1:
                raise
        time.sleep(2**attempt)
    raise RuntimeError("unreachable")


def fetch_hits(since: int, until: int, get_json: GetJson = default_get_json) -> Iterator[dict]:
    seen: set[str] = set()
    for query in QUERIES:
        for tags in TAGS:
            window_end = until
            while window_end > since:
                hits = get_json(
                    ENDPOINT,
                    {
                        "query": query,
                        "tags": tags,
                        "numericFilters": f"created_at_i>{since},created_at_i<={window_end}",
                        "hitsPerPage": PAGE_SIZE,
                    },
                )["hits"]
                for hit in hits:
                    if hit["objectID"] not in seen:
                        seen.add(hit["objectID"])
                        yield hit
                if not hits:
                    break
                oldest = min(hit["created_at_i"] for hit in hits)
                window_end = oldest if oldest < window_end else window_end - 1


def fetch_karma(authors: Iterable[str], get_json: GetJson = default_get_json) -> dict[str, int]:
    def karma(author: str) -> tuple[str, int] | None:
        try:
            return author, (get_json(USER_ENDPOINT.format(author), {}) or {}).get("karma", 0)
        except OSError:
            return None

    with ThreadPoolExecutor(8) as pool:
        return dict(found for found in pool.map(karma, authors) if found)
