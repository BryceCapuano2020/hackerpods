import re
from collections import defaultdict

from hackerpods.model import Episode, Mention, Ranked

DAY_SECONDS = 86400
RECOMMENDER_WEIGHT = 3


def normalize(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", "", text.casefold()).split())


def story_points(mentions: list[Mention]) -> int:
    best: dict[str, int] = {}
    for m in mentions:
        if m.kind == "story":
            best[m.story_id] = max(best.get(m.story_id, 0), m.points)
    return sum(best.values())


def trusted(mentions: list[Mention], karma: dict[str, int], min_karma: int) -> list[Mention]:
    return [m for m in mentions if karma.get(m.author, 0) >= min_karma]


def representative(group: dict[str, list[Mention]], episodes: dict[str, Episode]) -> Episode:
    spotify = [k for k in group if episodes[k].spotify_id]
    pool = spotify or list(group)
    return episodes[max(pool, key=lambda k: len(group[k]))]


def rank(
    mentions: list[Mention],
    episodes: dict[str, Episode],
    now: int,
    window_days: int | None,
) -> list[Ranked]:
    cutoff = None if window_days is None else now - window_days * DAY_SECONDS
    groups: dict[tuple[str, str], dict[str, list[Mention]]] = defaultdict(lambda: defaultdict(list))
    for m in mentions:
        episode = episodes.get(m.episode_key)
        if episode is None or (cutoff is not None and m.created_at < cutoff):
            continue
        identity = (normalize(episode.show), normalize(episode.title))
        groups[identity][m.episode_key].append(m)

    ranked = []
    for group in groups.values():
        entry_mentions = sorted(
            (m for ms in group.values() for m in ms), key=lambda m: m.created_at, reverse=True
        )
        recommenders = len({m.author for m in entry_mentions})
        points = story_points(entry_mentions)
        ranked.append(
            Ranked(
                episode=representative(group, episodes),
                score=points + RECOMMENDER_WEIGHT * recommenders,
                recommenders=recommenders,
                points=points,
                last_seen=entry_mentions[0].created_at,
                mentions=entry_mentions,
            )
        )
    return sorted(ranked, key=lambda r: (r.score, r.last_seen), reverse=True)
