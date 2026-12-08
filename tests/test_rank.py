from hackerpods.model import Episode, Mention
from hackerpods.rank import rank, trusted

NOW = 10_000_000
DAY = 86400


def mention(key="a", item="1", story="s1", kind="comment", author="u1", points=0, age=0):
    return Mention(key, f"https://x/{key}", item, story, kind, author, points, NOW - age, "")


def episode(key="a", title="Title", show="Show", spotify_id=None):
    return Episode(key, f"https://x/{key}", title, show, None, spotify_id)


def test_window_filters_old_mentions():
    mentions = [mention(item="1", author="u1", age=DAY), mention(item="2", author="u2", age=10 * DAY)]
    episodes = {"a": episode()}
    assert rank(mentions, episodes, NOW, 7)[0].recommenders == 1
    result = rank(mentions, episodes, NOW, None)
    assert result[0].recommenders == 2


def test_window_boundary_is_inclusive():
    mentions = [mention(item="1", author="u1", age=7 * DAY), mention(item="2", author="u2", age=7 * DAY)]
    assert len(rank(mentions, {"a": episode()}, NOW, 7)) == 1


def test_single_recommender_appears():
    assert len(rank([mention()], {"a": episode()}, NOW, None)) == 1


def test_trusted_keeps_only_authors_at_or_above_min_karma():
    mentions = [mention(item="1", author="veteran"), mention(item="2", author="spammer"), mention(item="3", author="unknown")]
    kept = trusted(mentions, {"veteran": 10, "spammer": 1}, 10)
    assert [m.author for m in kept] == ["veteran"]


def test_unknown_and_unresolved_episodes_dropped():
    mentions = [mention(key="a", kind="story", points=9), mention(key="b", kind="story", points=9, item="2")]
    assert rank(mentions, {"b": None}, NOW, None) == []


def test_scoring_points_use_max_per_story_and_sum_across_stories():
    mentions = [
        mention(item="1", story="s1", kind="story", points=10, author="u1"),
        mention(item="2", story="s1", kind="story", points=7, author="u2"),
        mention(item="3", story="s2", kind="story", points=4, author="u2"),
        mention(item="4", story="s3", kind="comment", points=99, author="u3"),
    ]
    entry = rank(mentions, {"a": episode()}, NOW, None)[0]
    assert entry.points == 14
    assert entry.recommenders == 3
    assert entry.score == 14 + 9


def test_cross_platform_merge_prefers_spotify():
    episodes = {
        "a": episode("a", "The Big Episode!", "My  Show"),
        "b": episode("b", "the big episode", "my show", spotify_id="sp1"),
    }
    mentions = [
        mention(key="a", item="1", author="u1"),
        mention(key="a", item="2", author="u2"),
        mention(key="b", item="3", author="u3"),
    ]
    result = rank(mentions, episodes, NOW, None)
    assert len(result) == 1
    assert result[0].episode.key == "b"
    assert result[0].recommenders == 3
    assert len(result[0].mentions) == 3


def test_cross_platform_merge_without_spotify_uses_most_mentions():
    episodes = {"a": episode("a", "Same", "Show"), "b": episode("b", "same.", "SHOW")}
    mentions = [
        mention(key="a", item="1", author="u1"),
        mention(key="b", item="2", author="u2"),
        mention(key="b", item="3", author="u3"),
    ]
    assert rank(mentions, episodes, NOW, None)[0].episode.key == "b"


def test_different_shows_do_not_merge():
    episodes = {"a": episode("a", "Same", "One"), "b": episode("b", "Same", "Two")}
    mentions = [mention(key=k, item=k + str(i), author=f"u{i}") for k in "ab" for i in (1, 2)]
    assert len(rank(mentions, episodes, NOW, None)) == 2


def test_order_by_score_then_last_seen_and_mentions_newest_first():
    episodes = {"a": episode("a", "A"), "b": episode("b", "B"), "c": episode("c", "C")}
    mentions = [
        mention(key="a", item="1", author="u1", age=5),
        mention(key="a", item="2", author="u2", age=50),
        mention(key="b", item="3", author="u3", age=1),
        mention(key="b", item="4", author="u4", age=2),
        mention(key="c", item="5", author="u5", kind="story", points=20, age=900),
        mention(key="c", item="6", author="u6", age=901),
    ]
    result = rank(mentions, episodes, NOW, None)
    assert [r.episode.key for r in result] == ["c", "b", "a"]
    assert result[1].last_seen == NOW - 1
    assert [m.item_id for m in result[2].mentions] == ["1", "2"]
