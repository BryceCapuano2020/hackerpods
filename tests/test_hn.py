from hackerpods.hn import extract_mentions, fetch_hits, fetch_karma

SPOTIFY = "https://open.spotify.com/episode/4rOoJ6Egrf8K2IrywzwOMk"
OVERCAST = "https://overcast.fm/+AbCdEf123"


def story(**overrides):
    hit = {
        "_tags": ["story"],
        "objectID": "100",
        "author": "alice",
        "points": 42,
        "created_at_i": 1000,
        "title": "A great episode",
        "url": SPOTIFY,
        "story_text": None,
    }
    return hit | overrides


def comment(text, **overrides):
    hit = {
        "_tags": ["comment"],
        "objectID": "200",
        "story_id": 100,
        "author": "bob",
        "created_at_i": 2000,
        "comment_text": text,
    }
    return hit | overrides


def test_story_mention():
    [m] = extract_mentions(story())
    assert (m.episode_key, m.url) == ("spotify:4rOoJ6Egrf8K2IrywzwOMk", SPOTIFY)
    assert (m.item_id, m.story_id, m.kind) == ("100", "100", "story")
    assert (m.author, m.points, m.created_at) == ("alice", 42, 1000)
    assert m.excerpt == "A great episode"


def test_story_missing_points_and_link_in_story_text():
    hit = story(url=None, points=None, story_text=f'<p>Listen <a href="{OVERCAST}">here</a></p>')
    [m] = extract_mentions(hit)
    assert m.episode_key == "overcast:AbCdEf123"
    assert m.points == 0


def test_comment_with_escaped_link():
    text = f'Try this one: <a href="{SPOTIFY}" rel="nofollow">{SPOTIFY.replace("/", "&#x2F;")}</a>'
    [m] = extract_mentions(comment(text))
    assert m.episode_key == "spotify:4rOoJ6Egrf8K2IrywzwOMk"
    assert (m.kind, m.points, m.story_id, m.item_id) == ("comment", 0, "100", "200")
    assert m.excerpt == "Try this one:"


def test_comment_with_multiple_links():
    text = f"<p>One {SPOTIFY}</p><p>Two {OVERCAST}</p>"
    keys = [m.episode_key for m in extract_mentions(comment(text))]
    assert keys == ["spotify:4rOoJ6Egrf8K2IrywzwOMk", "overcast:AbCdEf123"]


def test_comment_excerpt_trimmed_at_word_boundary():
    words = " ".join(["lorem"] * 100)
    [m] = extract_mentions(comment(f"{words} {SPOTIFY}"))
    assert len(m.excerpt) <= 280
    assert len(m.excerpt) > 250
    assert m.excerpt.endswith("lorem")
    assert "http" not in m.excerpt


def test_no_author_skipped():
    assert extract_mentions(story(author=None)) == []
    assert extract_mentions(comment(SPOTIFY, author="")) == []


def test_no_links_gives_nothing():
    assert extract_mentions(comment("nothing here")) == []


class FakeApi:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def __call__(self, url, params):
        self.calls.append(params)
        return {"hits": self.pages(params)}


def hit(object_id, created_at):
    return {"objectID": str(object_id), "created_at_i": created_at}


def corpus_api(corpus, query="pca.st", tags="comment", cap=37):
    def pages(params):
        if params["query"] != query or params["tags"] != tags:
            return []
        bounds = params["numericFilters"].split(",")
        low = int(bounds[0].split(">")[1])
        high = int(bounds[1].split("<=")[1])
        return sorted((h for h in corpus if low < h["created_at_i"] <= high), key=lambda h: -h["created_at_i"])[:cap]

    return FakeApi(pages)


def test_fetch_hits_requests_every_query_and_tag():
    api = FakeApi(lambda params: [])
    assert list(fetch_hits(10, 20, api)) == []
    pairs = {(c["query"], c["tags"]) for c in api.calls}
    assert len(api.calls) == len(pairs) == 8
    assert ("pca.st", "comment") in pairs
    assert api.calls[0]["numericFilters"] == "created_at_i>10,created_at_i<=20"
    assert api.calls[0]["hitsPerPage"] == 100


def test_fetch_hits_survives_truncated_pages():
    corpus = [hit(i, 10_000 - i * 7) for i in range(1, 501)]
    got = {h["objectID"] for h in fetch_hits(0, 20_000, corpus_api(corpus))}
    assert len(got) == 500


def test_fetch_hits_keeps_hits_sharing_a_page_boundary_timestamp():
    corpus = [hit(i, 5000 - i) for i in range(1, 37)] + [hit(100 + i, 4000) for i in range(10)]
    got = {h["objectID"] for h in fetch_hits(0, 6000, corpus_api(corpus))}
    assert len(got) == 46


def test_fetch_hits_respects_since():
    corpus = [hit(i, 1000 + i) for i in range(100)]
    got = {h["created_at_i"] for h in fetch_hits(1050, 2000, corpus_api(corpus))}
    assert min(got) == 1051 and len(got) == 49


def test_fetch_hits_dedupes_across_queries():
    corpus = [hit(1, 15), hit(2, 16)]
    api = FakeApi(lambda params: [h for h in corpus if h["created_at_i"] <= int(params["numericFilters"].split("<=")[1])])
    got = list(fetch_hits(10, 20, api))
    assert sorted(h["objectID"] for h in got) == ["1", "2"]


def test_fetch_karma_reads_firebase_users_and_treats_missing_as_zero():
    def get_json(url, params):
        return {"karma": 42} if url.endswith("/user/veteran.json") else None

    assert fetch_karma(["veteran", "ghost"], get_json) == {"veteran": 42, "ghost": 0}


def test_fetch_karma_skips_authors_whose_lookup_fails():
    def get_json(url, params):
        if "flaky" in url:
            raise OSError("connection reset")
        return {"karma": 7}

    assert fetch_karma(["steady", "flaky"], get_json) == {"steady": 7}
