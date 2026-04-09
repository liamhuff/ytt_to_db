# TranscriptsOS

Turn any YouTube channel into a searchable transcript database.

## How it works

1. **Scrape** — fetch transcripts for every video in a channel and save them as flat text files
2. **Ingest** — load those files into a local SQLite database with full-text search
3. **Enrich** — pull titles, thumbnails, and metadata from YouTube
4. **Serve** — browse and search transcripts through a web UI

## Setup

```bash
pip install -r requirements.txt
```

You need a [Webshare](https://webshare.io) proxy account. Pass credentials directly as CLI arguments (see usage below).

## Usage

### 1. Scrape transcripts

```bash
python main.py <channel_id> \
  --proxy-username YOUR_USERNAME \
  --proxy-password YOUR_PASSWORD
```

Options:
- `--out-dir` — output directory (default: `transcripts/`)
- `--sleep` — seconds between requests (default: `2`)

The channel ID is the `UC...` string from the channel URL.

### 2. Ingest into SQLite

```bash
cd backend
python ingest.py
# or specify a custom directory:
python ingest.py --transcripts-dir ../transcripts
```

### 3. Fetch video metadata

```bash
cd backend
python fetch_metadata.py <channel_id>
# re-fetch everything:
python fetch_metadata.py <channel_id> --force
```

### 4. Start the API + UI

```bash
cd backend
uvicorn main:app --reload
```

Open [http://localhost:8000](http://localhost:8000).

### (Optional) Migrate to PostgreSQL

If you want to move from SQLite to a hosted Postgres database (e.g. [Neon](https://neon.tech)):

```bash
cd backend
python migrate_to_neon.py postgresql://user:password@host/db
```

## Project structure

```
main.py               # scraper CLI
transcript.py         # transcript fetching via youtube-transcript-api
youtube_utils.py      # get video IDs from a channel via scrapetube
backend/
  init_db.py          # SQLite schema
  ingest.py           # load transcript files into the DB
  fetch_metadata.py   # enrich videos with titles/thumbnails
  main.py             # FastAPI server
  migrate_to_neon.py  # migrate SQLite → PostgreSQL
frontend/
  index.html
  app.js
  style.css
```

## API

| Endpoint | Description |
|---|---|
| `GET /api/transcripts` | Paginated list of all videos |
| `GET /api/transcripts/count` | Total video count |
| `GET /api/transcripts/{video_id}` | Full transcript for one video |
| `GET /api/search?q=...` | Full-text search across all transcripts |
| `GET /api/search?video_id=...` | Look up a specific video |
