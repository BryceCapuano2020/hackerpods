# hackerpods

Podcast episodes linked on Hacker News, ranked and published daily to GitHub Pages.

Live: https://brycecapuano2020.github.io/hackerpods/

## Run

```bash
uv sync
uv run hackerpods update
uv run hackerpods build --out site
```

## Test

```bash
uv run pytest
```

## Playlist

Optional secrets `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, `SPOTIFY_REFRESH_TOKEN`, `SPOTIFY_PLAYLIST_ID` and variable `HACKERPODS_TOPICS`.
