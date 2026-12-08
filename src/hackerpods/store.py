import json
from dataclasses import asdict
from pathlib import Path

from hackerpods.model import Episode, Mention


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


def load_mentions(path: Path) -> list[Mention]:
    path = Path(path)
    if not path.exists():
        return []
    return [Mention(**json.loads(line)) for line in path.read_text().splitlines() if line.strip()]


def append_mentions(path: Path, mentions: list[Mention]) -> None:
    path = Path(path)
    existing = load_mentions(path)
    seen = {(m.item_id, m.episode_key) for m in existing}
    fresh = []
    for m in mentions:
        identity = (m.item_id, m.episode_key)
        if identity not in seen:
            seen.add(identity)
            fresh.append(m)
    lines = [json.dumps(asdict(m), sort_keys=True, ensure_ascii=False) for m in existing + fresh]
    path.write_text("".join(line + "\n" for line in lines))


def upsert_mentions(path: Path, mentions: list[Mention]) -> None:
    path = Path(path)
    fresh = {(m.item_id, m.episode_key): m for m in mentions}
    merged = [fresh.pop((m.item_id, m.episode_key), m) for m in load_mentions(path)]
    lines = [json.dumps(asdict(m), sort_keys=True, ensure_ascii=False) for m in merged + list(fresh.values())]
    path.write_text("".join(line + "\n" for line in lines))


def load_episodes(path: Path) -> dict[str, Episode | None]:
    path = Path(path)
    if not path.exists():
        return {}
    raw = json.loads(path.read_text())
    return {key: None if value is None else Episode(**value) for key, value in raw.items()}


def save_episodes(path: Path, episodes: dict[str, Episode | None]) -> None:
    write_json(Path(path), {k: None if v is None else asdict(v) for k, v in episodes.items()})


def load_state(path: Path) -> dict:
    path = Path(path)
    return json.loads(path.read_text()) if path.exists() else {}


def save_state(path: Path, state: dict) -> None:
    write_json(Path(path), state)
