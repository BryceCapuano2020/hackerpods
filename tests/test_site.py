from hackerpods.model import Episode, Mention, Ranked
from hackerpods.site import render_site


def mention(item_id="101", author="alice", excerpt="Worth your time."):
    return Mention("k", "u", item_id, "1", "comment", author, 10, 1_700_000_000, excerpt)


def ranked(title="Deep Dive", show="Show One", published="2024-05-01", mentions=None):
    episode = Episode("k", "https://open.spotify.com/episode/abc", title, show, published)
    return Ranked(episode, 12.0, 3, 40, 1_700_000_000, mentions if mentions is not None else [mention()])


def render(tabs=None):
    return render_site(tabs or {"week": [ranked()], "month": [ranked()], "all": [ranked()]}, 1_700_000_000)


def test_three_pages_produced():
    assert set(render()) == {"index.html", "month.html", "year.html", "all.html"}


def test_tabs_in_order_with_this_year():
    nav = render()["year.html"]
    assert nav.index("This month") < nav.index("This year") < nav.index("All time")
    assert 'aria-current="page" href="year.html"' in nav
    assert "Nothing new this year." in render({"week": [], "month": [], "year": [], "all": []})["year.html"]


def test_active_tab_marked_per_page():
    pages = render()
    assert pages["index.html"].count('aria-current="page"') == 1
    assert 'aria-current="page" href="index.html"' in pages["index.html"]
    assert 'aria-current="page" href="month.html"' in pages["month.html"]
    assert 'aria-current="page" href="all.html"' in pages["all.html"]


def test_hostile_text_is_escaped():
    hostile = ranked(title="<script>alert(1)</script>", show="<b>x</b>", mentions=[mention(author="<i>a</i>", excerpt="<img src=x>")])
    html = render({"week": [hostile], "month": [], "all": []})["index.html"]
    assert "<script>alert" not in html
    assert "<img src=x>" not in html
    assert "&lt;script&gt;" in html


def test_details_links_use_item_id():
    html = render({"week": [ranked(mentions=[mention(item_id="987654")])], "month": [], "all": []})["index.html"]
    assert 'href="https://news.ycombinator.com/item?id=987654"' in html
    assert "<details" in html
    assert "Details" in html


def test_listen_link_and_stats():
    html = render()["index.html"]
    assert 'href="https://open.spotify.com/episode/abc"' in html
    assert "Mentions" in html and "Points" in html


def test_empty_state_per_tab():
    pages = render({"week": [], "month": [], "all": []})
    assert "Nothing new this week." in pages["index.html"]
    assert "Nothing new this month." in pages["month.html"]


def test_no_dashes_in_output():
    for html in render().values():
        assert "—" not in html and "–" not in html


def test_no_tagline_or_ranking_note():
    html = render()["index.html"]
    assert "keeps recommending" not in html
    assert "How ranking works" not in html
    assert "karma" not in html
    assert "Generated" in html


def test_uses_paper_palette_and_type():
    html = render_site({"week": [], "month": [], "all": []}, 0)["index.html"]
    for token in ("#F6F4EF", "#0E0D0C", "#C2410C", "#E2683A", "Newsreader", "IBM Plex Mono"):
        assert token in html


def test_never_uses_centered_dots():
    pages = render()
    for html in pages.values():
        assert "·" not in html and "&middot;" not in html and "&#183;" not in html
    assert '<span class="date">2024-05-01</span>' in pages["index.html"]
