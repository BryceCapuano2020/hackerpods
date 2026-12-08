from hackerpods import cli, hn, resolve
from hackerpods.model import Episode

DAY = 86400
NOW = 1_800_000_000


def story(object_id, created_at, points):
    return {
        "_tags": ["story"],
        "objectID": object_id,
        "author": f"user{object_id}",
        "title": "Great episode",
        "url": "https://open.spotify.com/episode/AAAAAAAAAAAAAAAAAAAAAA",
        "points": points,
        "created_at_i": created_at,
    }


def test_update_then_build_produces_ranked_pages_and_refreshes_points(tmp_path, monkeypatch):
    hits = [story("1", NOW - DAY, 12)]
    calls = []
    monkeypatch.setattr(hn, "fetch_hits", lambda since, until: calls.append(since) or iter(hits))
    monkeypatch.setattr(
        resolve,
        "resolve_many",
        lambda items: ({k: Episode(k, url, "Synthetic Episode", "Synthetic Show", None, k.split(":")[1]) for k, url in items}, set()),
    )

    cli.update(tmp_path, NOW)
    hits = [story("1", NOW - DAY, 40)]
    cli.update(tmp_path, NOW)
    cli.build(tmp_path, tmp_path / "site", NOW)

    assert calls == [cli.HN_EPOCH, NOW - cli.REFRESH_SECONDS]
    week = (tmp_path / "site" / "index.html").read_text()
    assert "Synthetic Episode" in week and ">40<" in week
    assert (tmp_path / "mentions.jsonl").read_text().count("\n") == 1


def test_update_retries_transient_failures_and_caps_new_work(tmp_path, monkeypatch):
    hits = [story(str(i), NOW - i, 1) | {"url": f"https://open.spotify.com/episode/{i:0>22}"} for i in range(1, 6)]
    monkeypatch.setattr(hn, "fetch_hits", lambda since, until: iter(hits))
    monkeypatch.setattr(cli, "RESOLVE_LIMIT", 3)
    asked = []

    def flaky(items):
        asked.append([k for k, _ in items])
        return {k: None for k, _ in items[1:]}, {items[0][0]}

    monkeypatch.setattr(resolve, "resolve_many", flaky)
    cli.update(tmp_path, NOW)
    cli.update(tmp_path, NOW)

    newest = [f"spotify:{i:0>22}" for i in range(1, 6)]
    assert asked[0] == newest[:3]
    assert asked[1] == [newest[0]] + newest[3:5]
