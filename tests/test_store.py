import json

from hackerpods.model import Episode, Mention
from hackerpods.store import (
    append_mentions,
    load_episodes,
    load_mentions,
    load_state,
    save_episodes,
    save_state,
    upsert_mentions,
)


def mention(item="1", key="a"):
    return Mention(key, "https://x/a", item, "s1", "comment", "u1", 3, 100, "text")


def test_mentions_round_trip_and_missing_file(tmp_path):
    path = tmp_path / "mentions.jsonl"
    assert load_mentions(path) == []
    append_mentions(path, [mention("1"), mention("2")])
    assert load_mentions(path) == [mention("1"), mention("2")]


def test_append_is_idempotent(tmp_path):
    path = tmp_path / "mentions.jsonl"
    append_mentions(path, [mention("1")])
    append_mentions(path, [mention("1"), mention("2"), mention("2")])
    assert load_mentions(path) == [mention("1"), mention("2")]
    assert path.read_text().endswith("\n")


def test_same_item_different_episode_is_kept(tmp_path):
    path = tmp_path / "mentions.jsonl"
    append_mentions(path, [mention("1", "a"), mention("1", "b")])
    assert len(load_mentions(path)) == 2


def test_episodes_round_trip_keeps_none(tmp_path):
    path = tmp_path / "episodes.json"
    episodes = {"z": None, "a": Episode("a", "https://x/a", "T", "S", "2024-01-01", "sp")}
    save_episodes(path, episodes)
    assert load_episodes(path) == episodes
    text = path.read_text()
    assert text.endswith("\n")
    assert list(json.loads(text)) == ["a", "z"]
    assert "\n  " in text


def test_missing_episodes_is_empty(tmp_path):
    assert load_episodes(tmp_path / "none.json") == {}


def test_state_round_trip(tmp_path):
    path = tmp_path / "state.json"
    assert load_state(path) == {}
    save_state(path, {"last_created_at": 42})
    assert load_state(path) == {"last_created_at": 42}
    assert path.read_text().endswith("\n")


def test_upsert_replaces_matching_mentions_and_keeps_others(tmp_path):
    path = tmp_path / "mentions.jsonl"
    append_mentions(path, [mention("1"), mention("2")])
    fresher = Mention("a", "https://x/a", "1", "s1", "story", "u1", 40, 100, "text")
    upsert_mentions(path, [fresher, mention("3")])
    assert load_mentions(path) == [fresher, mention("2"), mention("3")]
