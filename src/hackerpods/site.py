from html import escape
from time import gmtime, strftime

from hackerpods.model import Mention, Ranked

PAGES = {"week": ("index.html", "This week"), "month": ("month.html", "This month"), "year": ("year.html", "This year"), "all": ("all.html", "All time")}
EMPTY = {"week": "Nothing new this week.", "month": "Nothing new this month.", "year": "Nothing new this year.", "all": "Nothing here yet."}
ITEM_URL = "https://news.ycombinator.com/item?id="

FONTS = (
    "https://fonts.googleapis.com/css2?family=IBM+Plex+Mono&family=Newsreader:opsz,wght@6..72,400;6..72,500"
    "&display=swap"
)

CSS = """
:root{--page:#F6F4EF;--hairline:#D9D5CC;--ink:#0A0A0A;--rest:#3D3A36;--meta:#6B6660;--accent:#C2410C}
@media (prefers-color-scheme:dark){:root{--page:#0E0D0C;--hairline:#2B2926;--ink:#EDE9E1;--rest:#A8A29A;--meta:#8A847B;--accent:#E2683A}}
*{box-sizing:border-box}
body{margin:0;background:var(--page);color:var(--ink);font:400 17px/1.45 Newsreader,Georgia,serif;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration:none}
.wrap{max-width:720px;margin:0 auto;padding:40px 16px}
h1{font-weight:500;font-size:34px;letter-spacing:-.3px;line-height:1.1;margin:0}
.tagline{margin:6px 0 20px;color:var(--meta)}
nav{display:flex;gap:20px;border-bottom:1px solid var(--hairline)}
nav a{padding:8px 0;color:var(--meta);border-bottom:2px solid transparent;margin-bottom:-1px}
nav a:hover{color:var(--ink)}
nav a[aria-current]{color:var(--ink);border-color:var(--accent)}
ol{list-style:none;margin:0;padding:0}
li{padding:16px 0;border-bottom:1px solid var(--hairline)}
.row{display:flex;gap:14px;align-items:baseline}
.rank{width:1.6rem;flex:none;text-align:right;color:var(--meta);font-variant-numeric:tabular-nums}
.main{flex:1;min-width:0}
.title{font-weight:500;font-size:20px;line-height:1.3;overflow-wrap:anywhere}
.title:hover{color:var(--accent)}
.meta{display:flex;flex-wrap:wrap;align-items:baseline;column-gap:14px;margin-top:2px;color:var(--meta);overflow-wrap:anywhere}
.stats{display:flex;gap:20px;flex:none}
.stat{display:flex;flex-direction:column;align-items:center;min-width:3.4rem}
.stat span,summary,.date{font:400 11px/1.6 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:1.5px;text-transform:uppercase;color:var(--meta)}
.stat b{font-weight:500;font-size:20px;font-variant-numeric:tabular-nums}
details{margin:6px 0 0 calc(1.6rem + 14px)}
summary{cursor:pointer;list-style:none;display:inline-block}
summary::-webkit-details-marker{display:none}
summary:hover{color:var(--ink)}
.mention{margin:10px 0;padding-left:14px;border-left:1px solid var(--hairline)}
.mention p{margin:0 0 2px;color:var(--rest);overflow-wrap:anywhere}
.mention .meta{font-size:14px}
.mention .meta a{color:var(--accent)}
.empty{padding:32px 0;color:var(--meta)}
footer{margin-top:28px;color:var(--meta);font-size:14px}
footer p{margin:4px 0}
footer details{margin:0}
footer summary{font:inherit;letter-spacing:0;text-transform:none}
@media (max-width:520px){h1{font-size:30px}.row{flex-wrap:wrap}.main{flex-basis:calc(100% - 1.6rem - 14px)}.stats{margin-left:calc(1.6rem + 14px)}.stat{align-items:flex-start}}
"""


def short_date(epoch: int) -> str:
    return strftime("%b %-d, %Y", gmtime(epoch))


def render_mention(mention: Mention) -> str:
    link = f"{ITEM_URL}{escape(mention.item_id, quote=True)}"
    return (
        f'<div class="mention"><p>{escape(mention.excerpt)}</p>'
        f'<div class="meta"><span>{escape(mention.author)}</span><span class="date">{short_date(mention.created_at)}</span>'
        f'<a href="{link}">View on HN</a></div></div>'
    )


def stat(label: str, value: int) -> str:
    return f'<div class="stat"><span>{label}</span><b>{value}</b></div>'


def render_row(rank: int, ranked: Ranked) -> str:
    episode = ranked.episode
    meta = f"<span>{escape(episode.show)}</span>" + (
        f'<span class="date">{escape(episode.published[:10])}</span>' if episode.published else ""
    )
    mentions = "".join(render_mention(m) for m in ranked.mentions)
    return (
        f'<li><div class="row"><div class="rank">{rank}</div><div class="main">'
        f'<a class="title" href="{escape(episode.url, quote=True)}">{escape(episode.title)}</a>'
        f'<div class="meta">{meta}</div></div>'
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
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        f'<link rel="stylesheet" href="{FONTS}">'
        f"<title>Hackerpods</title><style>{CSS}</style></head><body><div class=\"wrap\">"
        '<h1>Hackerpods</h1><p class="tagline">Podcast episodes Hacker News keeps recommending.</p>'
        f"{render_nav(key)}{body}{render_footer(generated_at)}</div></body></html>"
    )


def render_site(tabs: dict[str, list[Ranked]], generated_at: int) -> dict[str, str]:
    return {PAGES[key][0]: render_page(key, tabs.get(key, []), generated_at) for key in PAGES}
