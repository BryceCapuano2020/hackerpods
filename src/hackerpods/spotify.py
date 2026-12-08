import base64
import json
import re
import time
from dataclasses import replace
from urllib.parse import urlencode

from hackerpods.model import Episode, Ranked

API = "https://api.spotify.com/v1"
TOKEN_URL = "https://accounts.spotify.com/api/token"
CANDIDATES = 50
SEARCH_LIMIT = 10
RETRIES = 3


def normalize(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def matches_topics(episode: Episode, topics: list[str]) -> bool:
    if not topics:
        return True
    haystack = f"{episode.title} | {episode.show}".lower()
    return any(re.search(rf"(?<!\w){re.escape(topic.lower())}(?!\w)", haystack) for topic in topics)


def pick(ranked: list[Ranked], topics: list[str], played: set[str], n: int = 10) -> list[str]:
    ids = [
        r.episode.spotify_id
        for r in ranked
        if r.episode.spotify_id and r.episode.spotify_id not in played and matches_topics(r.episode, topics)
    ]
    return ids[:n]


class SpotifyClient:
    def __init__(self, http, token: str | None = None, sleep=time.sleep):
        self.http = http
        self.sleep = sleep
        self.token = token
        self.episodes: dict[str, dict | None] = {}

    def request(self, method, url, body=None, ok=(200,)):
        headers = {"Authorization": f"Bearer {self.token}"}
        if body is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(body)
        status, data = self.http(method, url, headers, body)
        for attempt in range(RETRIES):
            if status != 429 and status < 500:
                break
            self.sleep(2**attempt)
            status, data = self.http(method, url, headers, body)
        if status not in ok:
            raise RuntimeError(f"spotify {method} {url} returned {status}")
        return status, data

    def refresh_access_token(self, client_id: str, client_secret: str, refresh_token: str) -> str:
        credentials = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
        headers = {
            "Authorization": f"Basic {credentials}",
            "Content-Type": "application/x-www-form-urlencoded",
        }
        body = urlencode({"grant_type": "refresh_token", "refresh_token": refresh_token})
        status, data = self.http("POST", TOKEN_URL, headers, body)
        if status != 200:
            raise RuntimeError(f"spotify token refresh returned {status}")
        self.token = data["access_token"]
        return self.token

    def episode(self, episode_id: str) -> dict | None:
        if episode_id not in self.episodes:
            status, data = self.request("GET", f"{API}/episodes/{episode_id}", ok=(200, 404))
            self.episodes[episode_id] = data if status == 200 else None
        return self.episodes[episode_id]

    def played_ids(self, ids) -> set[str]:
        played = set()
        for episode_id in ids:
            try:
                data = self.episode(episode_id) or {}
            except RuntimeError:
                continue
            if data.get("resume_point", {}).get("fully_played"):
                played.add(episode_id)
        return played

    def find_spotify_id(self, episode: Episode) -> str | None:
        query = urlencode({"q": f"{episode.title} {episode.show}", "type": "episode", "limit": SEARCH_LIMIT})
        try:
            _, data = self.request("GET", f"{API}/search?{query}")
        except RuntimeError:
            return None
        title = normalize(episode.title)
        for item in (data.get("episodes") or {}).get("items") or []:
            if not item or normalize(item.get("name", "")) != title:
                continue
            try:
                show = item.get("show") or (self.episode(item["id"]) or {}).get("show") or {}
            except RuntimeError:
                continue
            if normalize(show.get("name", "")) == normalize(episode.show):
                return item["id"]
        return None

    def replace_playlist(self, playlist_id: str, episode_ids: list[str]) -> None:
        uris = [f"spotify:episode:{episode_id}" for episode_id in episode_ids]
        self.request("PUT", f"{API}/playlists/{playlist_id}/items", {"uris": uris})


def run_playlist(ranked: list[Ranked], topics: list[str], playlist_id: str, client: SpotifyClient) -> list[str]:
    candidates = [r for r in ranked if matches_topics(r.episode, topics)][:CANDIDATES]
    filled = [
        r if r.episode.spotify_id else replace(r, episode=replace(r.episode, spotify_id=client.find_spotify_id(r.episode)))
        for r in candidates
    ]
    played = client.played_ids([r.episode.spotify_id for r in filled if r.episode.spotify_id])
    ids = pick(filled, topics, played)
    if not ids:
        return []
    client.replace_playlist(playlist_id, ids)
    return ids
