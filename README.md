# YTTranscriptsDB

Turn any YouTube channel into a searchable transcript database website -- Open Source!

## Setup

**Requirements:** Python 3.10+, SQLite (included with Python)

```bash
pip install -r requirements.txt
```

You need a [Webshare](https://webshare.io) proxy account. Pass credentials directly as CLI arguments (see usage below).

## Usage

### 1. Scrape transcripts into SQLite

```bash
python main.py <channel_id> \
  --proxy-username YOUR_USERNAME \
  --proxy-password YOUR_PASSWORD
```

The channel ID is the `UC...` string from the channel URL. This fetches every video's transcript and writes it directly into `backend/transcripts.db`.

Options:

- `--db` — custom database path (default: `backend/transcripts.db`)
- `--sleep` — seconds between requests (default: `2`)

### 2. Fetch video metadata (titles, thumbnails, etc.)

```bash
cd backend
python fetch_metadata.py <channel_id>
```

This enriches the database with titles, thumbnails, duration, and view counts. Use `--force` to re-fetch everything.

### 3. Start the website

```bash
cd backend
uvicorn main:app --reload
```

Open [http://localhost:8000](http://localhost:8000) to browse and search all transcripts.

## Project structure

```
main.py               # scraper — channel transcripts → SQLite
transcript.py         # fetch a single video's transcript
youtube_utils.py      # get video IDs from a channel
backend/
  init_db.py          # SQLite schema (FTS5 full-text search)
  ingest.py           # bulk-load transcript files (optional)
  fetch_metadata.py   # enrich videos with titles/thumbnails
  main.py             # FastAPI server + frontend
frontend/
  index.html
  app.js
  style.css
```
