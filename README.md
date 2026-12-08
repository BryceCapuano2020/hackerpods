# hackerpods

Podcast episodes Hacker News keeps recommending.

A daily GitHub Action searches every HN story and comment for Spotify, Apple Podcasts, Pocket Casts and Overcast episode links. It reads each episode's public page for the title and show, ranks them, and publishes a static site to GitHub Pages.

## Ranking

Score is story points plus 3 for each distinct person who linked the episode. An episode needs 2 recommenders or 5 points to appear, which keeps out spam. The same episode on two platforms counts once.

## Run it locally

```bash
uv sync
uv run hackerpods update
uv run hackerpods build --out site
```

The first `update` backfills all of HN history. Later runs fetch the last two weeks again so points stay current.

## Private playlist

The Action can also fill a private Spotify playlist with the top 10 unplayed episodes that match your topics.

1. Create an app at developer.spotify.com with the redirect URI `http://127.0.0.1:8888/callback`. Dev mode needs Spotify Premium.
2. Run `SPOTIFY_CLIENT_ID=... SPOTIFY_CLIENT_SECRET=... uv run python -m hackerpods.auth` and copy the refresh token it prints.
3. Add repository secrets `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, `SPOTIFY_REFRESH_TOKEN` and `SPOTIFY_PLAYLIST_ID`.
4. Add a repository variable `HACKERPODS_TOPICS` with comma separated topics, like `databases, compilers, startups`.

Refresh tokens expire after six months. Run step 2 again when the playlist stops updating.
