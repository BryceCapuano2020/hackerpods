import pytest

from hackerpods.links import classify, find_episode_links


@pytest.mark.parametrize(
    "url,key,canonical",
    [
        (
            "https://open.spotify.com/episode/3UsNk9fkFVjRbQp1Hen4Dp?si=abc",
            "spotify:3UsNk9fkFVjRbQp1Hen4Dp",
            "https://open.spotify.com/episode/3UsNk9fkFVjRbQp1Hen4Dp",
        ),
        (
            "https://open.spotify.com/intl-de/episode/7vHp4ZkduVxVhrVTgbieuW",
            "spotify:7vHp4ZkduVxVhrVTgbieuW",
            "https://open.spotify.com/episode/7vHp4ZkduVxVhrVTgbieuW",
        ),
        (
            "https://podcasts.apple.com/gb/podcast/some-show/id1056200096?i=1000757668473&l=fr-FR",
            "apple:1000757668473",
            "https://podcasts.apple.com/us/podcast/id1056200096?i=1000757668473",
        ),
        (
            "https://pca.st/episode/0a1b2c3d-1111-2222-3333-444455556666",
            "pocketcasts:0a1b2c3d-1111-2222-3333-444455556666",
            "https://pca.st/episode/0a1b2c3d-1111-2222-3333-444455556666",
        ),
        ("https://overcast.fm/+AbC12xyz/1:23", "overcast:AbC12xyz", "https://overcast.fm/+AbC12xyz"),
    ],
)
def test_classify_episode_urls(url, key, canonical):
    assert classify(url) == (key, canonical)


@pytest.mark.parametrize(
    "url",
    [
        "https://podcasts.apple.com/us/podcast/odd-lots/id1056200096",
        "https://open.spotify.com/show/2MAi0BvDc6GTFvKFPXnkCL",
        "https://example.com/podcast/episode-1",
        "https://www.youtube.com/watch?v=abc",
    ],
)
def test_classify_rejects_shows_and_other_hosts(url):
    assert classify(url) is None


def test_find_episode_links_unescapes_hn_html_and_dedupes():
    text = (
        'Great one: <a href="https:&#x2F;&#x2F;open.spotify.com&#x2F;episode&#x2F;AAAAAAAAAAAAAAAAAAAAAA">'
        "https:&#x2F;&#x2F;open.spotify.com&#x2F;episode&#x2F;AAAAAAAAAAAAAAAAAAAAAA</a> and "
        "https://podcasts.apple.com/us/podcast/x/id1?i=1000000000001."
    )
    assert find_episode_links(text) == [
        ("spotify:AAAAAAAAAAAAAAAAAAAAAA", "https://open.spotify.com/episode/AAAAAAAAAAAAAAAAAAAAAA"),
        ("apple:1000000000001", "https://podcasts.apple.com/us/podcast/id1?i=1000000000001"),
    ]
