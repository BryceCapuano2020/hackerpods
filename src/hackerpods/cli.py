import argparse
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

from hackerpods import hn, rank, resolve, site, spotify, store

HN_EPOCH = 1160418111
REFRESH_SECONDS = 14 * 86400
RESOLVE_LIMIT = 400
MIN_KARMA = 10
SITE_ROWS = 200
WINDOWS = {"week": 7, "month": 30, "year": 365, "all": None}


def update(data: Path, now: int) -> None:
    state = store.load_state(data / "state.json")
    since = state["last_fetched_at"] - REFRESH_SECONDS if "last_fetched_at" in state else HN_EPOCH
    mentions = [m for hit in hn.fetch_hits(since, now) for m in hn.extract_mentions(hit)]
    store.upsert_mentions(data / "mentions.jsonl", mentions)
    store.save_state(data / "state.json", {"last_fetched_at": now})
    stored = store.load_mentions(data / "mentions.jsonl")
    karma = store.load_state(data / "authors.json")
    unknown = {m.author for m in stored if m.author not in karma}
    recheck = {m.author for m in mentions if karma.get(m.author, 0) < MIN_KARMA}
    karma |= hn.fetch_karma(unknown | recheck)
    store.save_state(data / "authors.json", karma)
    episodes = store.load_episodes(data / "episodes.json")
    todo = {}
    known = rank.trusted(stored, karma, MIN_KARMA)
    for m in sorted(known, key=lambda m: m.created_at, reverse=True):
        if m.episode_key not in episodes and len(todo) < RESOLVE_LIMIT:
            todo.setdefault(m.episode_key, m.url)
    resolved, retry = resolve.resolve_many(list(todo.items()))
    store.save_episodes(data / "episodes.json", episodes | resolved)
    print(f"{len(mentions)} mentions, {len(resolved)} resolved, {len(retry)} to retry")


def tabs(data: Path, now: int) -> dict:
    karma = store.load_state(data / "authors.json")
    mentions = rank.trusted(store.load_mentions(data / "mentions.jsonl"), karma, MIN_KARMA)
    episodes = store.load_episodes(data / "episodes.json")
    return {name: rank.rank(mentions, episodes, now, days) for name, days in WINDOWS.items()}


def build(data: Path, out: Path, now: int) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, page in site.render_site({name: rows[:SITE_ROWS] for name, rows in tabs(data, now).items()}, now).items():
        (out / name).write_text(page)


def http(method, url, headers, body):
    request = urllib.request.Request(url, body.encode() if body else None, headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as error:
        return error.code, {}


def playlist(data: Path, now: int) -> None:
    ranked = tabs(data, now)
    seen = {r.episode.key for r in ranked["month"]}
    candidates = ranked["month"] + [r for r in ranked["all"] if r.episode.key not in seen]
    topics = [t.strip() for t in os.environ.get("HACKERPODS_TOPICS", "").split(",") if t.strip()]
    client = spotify.SpotifyClient(http)
    client.refresh_access_token(
        os.environ["SPOTIFY_CLIENT_ID"], os.environ["SPOTIFY_CLIENT_SECRET"], os.environ["SPOTIFY_REFRESH_TOKEN"]
    )
    ids = spotify.run_playlist(candidates, topics, os.environ["SPOTIFY_PLAYLIST_ID"], client)
    print(f"playlist set to {len(ids)} episodes")


def main() -> None:
    parser = argparse.ArgumentParser(prog="hackerpods")
    parser.add_argument("command", choices=["update", "build", "playlist"])
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--out", type=Path, default=Path("site"))
    args = parser.parse_args()
    now = int(time.time())
    if args.command == "update":
        update(args.data, now)
    elif args.command == "build":
        build(args.data, args.out, now)
    else:
        playlist(args.data, now)
