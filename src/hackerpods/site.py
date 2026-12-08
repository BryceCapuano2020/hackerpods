from html import escape
from time import gmtime, strftime

from hackerpods.model import Mention, Ranked

PAGES = {"week": ("index.html", "This week"), "month": ("month.html", "This month"), "all": ("all.html", "All time")}
EMPTY = {"week": "Nothing new this week.", "month": "Nothing new this month.", "all": "Nothing here yet."}
ITEM_URL = "https://news.ycombinator.com/item?id="

CSS = """
:root{--bg:#faf8f5;--surface:#fff;--text:#1f1d1a;--muted:#78736b;--line:#e8e3da;--accent:#b4521f}
@media (prefers-color-scheme:dark){:root{--bg:#161513;--surface:#1e1d1a;--text:#ece8e1;--muted:#9a948a;--line:#2e2c28;--accent:#e08a5a}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
a{color:var(--accent);text-decoration:none}
a:hover{text-decoration:underline}
.wrap{max-width:720px;margin:0 auto;padding:24px 16px}
h1{font-size:1.4rem;margin:0}
.tagline{margin:4px 0 16px;color:var(--muted)}
nav{display:flex;gap:16px;border-bottom:1px solid var(--line);margin-bottom:8px}
nav a{padding:8px 0;color:var(--muted);border-bottom:2px solid transparent}
nav a[aria-current]{color:var(--accent);border-color:var(--accent);font-weight:600}
ol{list-style:none;margin:0;padding:0}
li{padding:12px 0;border-bottom:1px solid var(--line)}
.row{display:flex;gap:12px;align-items:flex-start}
.rank{width:1.6rem;flex:none;color:var(--muted);text-align:right;font-variant-numeric:tabular-nums}
.main{flex:1;min-width:0}
.title{font-weight:600;overflow-wrap:anywhere}
.show,.date{color:var(--muted);font-size:.875rem;overflow-wrap:anywhere}
.stats{display:flex;gap:16px;flex:none}
.stat{display:flex;flex-direction:column;align-items:center;min-width:3rem}
.stat span{font-size:.65rem;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.stat b{font-size:1.1rem;font-variant-numeric:tabular-nums}
details{margin:8px 0 0 2.4rem;font-size:.875rem}
summary{cursor:pointer;color:var(--muted)}
.mention{margin:8px 0;padding-left:12px;border-left:2px solid var(--line)}
.mention p{margin:0 0 2px;overflow-wrap:anywhere}
.meta{color:var(--muted);font-size:.8rem}
.empty{padding:24px 0;color:var(--muted)}
footer{margin-top:24px;color:var(--muted);font-size:.8rem}
footer p{margin:4px 0}
@media (max-width:480px){.row{flex-wrap:wrap}.stats{margin-left:2.4rem}}
"""


def short_date(epoch: int) -> str:
    return strftime("%b %-d, %Y", gmtime(epoch))


def render_mention(mention: Mention) -> str:
    link = f"{ITEM_URL}{escape(mention.item_id, quote=True)}"
    return (
        f'<div class="mention"><p>{escape(mention.excerpt)}</p>'
        f'<div class="meta">{escape(mention.author)} &middot; {short_date(mention.created_at)} &middot; '
        f'<a href="{link}">View on HN</a></div></div>'
    )


def stat(label: str, value: int) -> str:
    return f'<div class="stat"><span>{label}</span><b>{value}</b></div>'


def render_row(rank: int, ranked: Ranked) -> str:
    episode = ranked.episode
    published = f'<div class="date">{escape(episode.published[:10])}</div>' if episode.published else ""
    mentions = "".join(render_mention(m) for m in ranked.mentions)
    return (
        f'<li><div class="row"><div class="rank">{rank}</div><div class="main">'
        f'<a class="title" href="{escape(episode.url, quote=True)}">{escape(episode.title)}</a>'
        f'<div class="show">{escape(episode.show)}</div>{published}</div>'
        f'<div class="stats">{stat("Mentions", ranked.recommenders)}{stat("Points", ranked.points)}</div></div>'
        f"<details><summary>Details</summary>{mentions}</details></li>"
    )


def render_nav(current: str) -> str:
    links = []
    for key, (filename, label) in PAGES.items():
        mark = ' aria-current="page"' if key == current else ""
        links.append(f'<a{mark} href="{filename}">{label}</a>')
    return f"<nav>{''.join(links)}</nav>"


def render_footer(generated_at: int) -> str:
    stamp = strftime("%Y-%m-%d %H:%M UTC", gmtime(generated_at))
    return (
        f"<footer><p>Generated {stamp}</p><details><summary>How ranking works</summary>"
        "<p>Score is story points plus 3 per distinct recommender. "
        "Links from accounts with under 10 karma are ignored.</p></details></footer>"
    )


def render_page(key: str, items: list[Ranked], generated_at: int) -> str:
    body = (
        f'<ol>{"".join(render_row(i, r) for i, r in enumerate(items, 1))}</ol>'
        if items
        else f'<p class="empty">{EMPTY[key]}</p>'
    )
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="color-scheme" content="light dark">'
        f"<title>Hackerpods</title><style>{CSS}</style></head><body><div class=\"wrap\">"
        '<h1>Hackerpods</h1><p class="tagline">Podcast episodes Hacker News keeps recommending.</p>'
        f"{render_nav(key)}{body}{render_footer(generated_at)}</div></body></html>"
    )


def render_site(tabs: dict[str, list[Ranked]], generated_at: int) -> dict[str, str]:
    return {PAGES[key][0]: render_page(key, tabs.get(key, []), generated_at) for key in PAGES}
