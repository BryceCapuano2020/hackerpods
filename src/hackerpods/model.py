from dataclasses import dataclass, field


@dataclass(frozen=True)
class Mention:
    episode_key: str
    url: str
    item_id: str
    story_id: str
    kind: str
    author: str
    points: int
    created_at: int
    excerpt: str


@dataclass(frozen=True)
class Episode:
    key: str
    url: str
    title: str
    show: str
    published: str | None = None
    spotify_id: str | None = None


@dataclass(frozen=True)
class Ranked:
    episode: Episode
    score: float
    recommenders: int
    points: int
    last_seen: int
    mentions: list[Mention] = field(default_factory=list)
