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
:root{--page:#F6F4EF;--band:#EDE9E0;--hairline:#D9D5CC;--ink:#0A0A0A;--rest:#3D3A36;--meta:#6B6660;--accent:#C2410C}
@media (prefers-color-scheme:dark){:root{--page:#0E0D0C;--band:#1C1B19;--hairline:#2B2926;--ink:#EDE9E1;--rest:#A8A29A;--meta:#8A847B;--accent:#E2683A}}
*{box-sizing:border-box}
body{margin:0;background:var(--page);color:var(--ink);font:400 17px/1.4 Newsreader,Georgia,serif;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration:none}
.wrap{max-width:760px;margin:0 auto;padding:48px 16px 40px}
h1{font-weight:500;font-size:39px;letter-spacing:-.3px;line-height:1.1;margin:0}
.label,.tagline,nav a,.rank,.meta,.stat span,summary,footer{font:400 12px/1.5 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:2px;text-transform:uppercase;color:var(--meta)}
.tagline{margin:10px 0 28px}
nav{display:flex;gap:24px;margin-bottom:6px}
nav a{position:relative;padding:6px 0}
nav a:hover{color:var(--ink)}
nav a[aria-current]{color:var(--ink)}
nav a[aria-current]::before{content:"";position:absolute;left:-10px;top:30%;height:40%;width:3px;background:var(--accent)}
ol{list-style:none;margin:0;padding:0;border-top:1px solid var(--hairline)}
li{position:relative;padding:16px 0;border-bottom:1px solid var(--hairline)}
li:hover{background:var(--band);box-shadow:-16px 0 0 var(--band),16px 0 0 var(--band)}
li:hover::before{content:"";position:absolute;left:-10px;top:22px;height:26px;width:3px;background:var(--accent)}
.row{display:flex;gap:14px;align-items:baseline}
.rank{width:2.2rem;flex:none;text-align:right;letter-spacing:0;font-variant-numeric:tabular-nums}
.main{flex:1;min-width:0}
.title{display:block;font-weight:500;font-size:22px;line-height:1.25;color:var(--rest);overflow-wrap:anywhere}
li:hover .title{color:var(--ink)}
.meta{margin-top:4px;overflow-wrap:anywhere}
.stats{display:flex;gap:20px;flex:none}
.stat{display:flex;flex-direction:column;align-items:flex-end;min-width:3.2rem}
.stat span{font-size:10px;letter-spacing:1.5px}
.stat b{font-weight:500;font-size:22px;font-variant-numeric:tabular-nums}
details{margin:8px 0 0 calc(2.2rem + 14px)}
summary{cursor:pointer;list-style:none}
summary::-webkit-details-marker{display:none}
summary::after{content:" \\2192"}
details[open] summary::after{content:" \\2193"}
summary:hover{color:var(--ink)}
.mention{margin:12px 0;padding-left:14px;border-left:1px solid var(--hairline)}
.mention p{margin:0 0 4px;color:var(--rest);overflow-wrap:anywhere}
.mention .meta a{color:var(--accent)}
.empty{padding:32px 0;color:var(--rest)}
footer{margin-top:32px}
footer p{margin:4px 0}
footer details{margin:0}
footer details p{font:400 15px/1.45 Newsreader,Georgia,serif;letter-spacing:0;text-transform:none;color:var(--rest)}
@media (max-width:520px){h1{font-size:32px}.row{flex-wrap:wrap}.main{flex-basis:calc(100% - 2.2rem - 14px)}.stats{margin-left:calc(2.2rem + 14px)}.stat{align-items:flex-start}.title{font-size:20px}}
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
    meta = escape(episode.show) + (f" &middot; {escape(episode.published[:10])}" if episode.published else "")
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
