from pathlib import Path

from hackerpods.model import Episode, Mention, Ranked
from hackerpods.site import render_site

OUT = Path("/private/tmp/claude-501/s/272449104790/scratchpad/preview")
NOW = 1_780_000_000
TITLES = [
    ("Why Our Database Fell Over at 3am", "Backend Hours"),
    ("The Case for Boring Technology", "Stack Talk"),
    ("Inside a Compiler Rewrite in Rust", "Systems Weekly"),
    ("Scaling a Two Person Startup", "Small Team Show"),
    ("What Postgres Gets Right", "Backend Hours"),
    ("Debugging Production Without Fear", "Ops Stories"),
    ("A Decade of Open Source Maintenance", "Commit Log"),
    ("How Search Engines Actually Rank", "Stack Talk"),
    ("Memory Safety Beyond Rust", "Systems Weekly"),
    ("The Hidden Cost of Microservices", "Ops Stories"),
    ("Building a Tiny Operating System", "Commit Log"),
    ("Hiring Engineers Without Whiteboards", "Small Team Show"),
    ("Type Systems for Working Programmers", "Systems Weekly"),
    ("Life Inside a Large Monorepo", "Ops Stories"),
    ("Why Everyone Is Learning Zig", "Commit Log"),
]


def entry(i: int, title: str, show: str) -> Ranked:
    episode = Episode(f"k{i}", f"https://open.spotify.com/episode/fake{i}", title, show, f"2026-0{1 + i % 9}-1{i % 9}" if i % 4 else None)
    mentions = [
        Mention(f"k{i}", "u", str(40000000 + i * 10 + n), "1", "comment", f"user{n}", 20 + n, NOW - i * 86400 - n * 3600, f"Great listen, the part about {title.lower()} stuck with me.")
        for n in range(1 + i % 4)
    ]
    return Ranked(episode, 100.0 - i * 5, len(mentions), 120 - i * 7, NOW - i * 86400, mentions)


ranked = [entry(i, t, s) for i, (t, s) in enumerate(TITLES)]
pages = render_site({"week": ranked[:6], "month": ranked[:11], "all": ranked}, NOW)
OUT.mkdir(parents=True, exist_ok=True)
for name, html in pages.items():
    (OUT / name).write_text(html)
print(OUT)
