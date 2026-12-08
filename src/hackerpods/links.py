import html
import re

_URL = re.compile(r"https?://[^\s\"'<>]+")
_SPOTIFY = re.compile(r"^https?://open\.spotify\.com/(?:intl-[a-z-]+/)?episode/([A-Za-z0-9]{22})")
_APPLE = re.compile(r"^https?://podcasts\.apple\.com/[a-z]{2}/podcast/(?:[^/?#]+/)?id(\d+)\?(?:[^#]*&)?i=(\d+)")
_POCKETCASTS = re.compile(r"^https?://pca\.st/episode/([0-9a-f-]{36})")
_OVERCAST = re.compile(r"^https?://overcast\.fm/\+([A-Za-z0-9_-]+)")


def classify(url: str) -> tuple[str, str] | None:
    if m := _SPOTIFY.match(url):
        return f"spotify:{m[1]}", f"https://open.spotify.com/episode/{m[1]}"
    if m := _APPLE.match(url):
        return f"apple:{m[2]}", f"https://podcasts.apple.com/us/podcast/id{m[1]}?i={m[2]}"
    if m := _POCKETCASTS.match(url):
        return f"pocketcasts:{m[1]}", f"https://pca.st/episode/{m[1]}"
    if m := _OVERCAST.match(url):
        return f"overcast:{m[1]}", f"https://overcast.fm/+{m[1]}"
    return None


def find_episode_links(text: str) -> list[tuple[str, str]]:
    found = {}
    for url in _URL.findall(html.unescape(text)):
        if hit := classify(url.rstrip(".,;:)]")):
            found.setdefault(hit[0], hit)
    return list(found.values())
