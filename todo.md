# Open Source Checklist

## Done

- [x] `.gitignore` — excludes `.env`, `transcripts/`, `*.db`, `__pycache__`
- [x] `.env.example` — documents `PROXY_USERNAME`, `PROXY_PASSWORD`, `DATABASE_URL`
- [x] `requirements.txt` — all Python deps in one place
- [x] `youtube_utils.py` — clean utility: get video IDs from any channel
- [x] `transcript.py` — proxy credentials are required args, no hardcoded channel ID
- [x] `main.py` — CLI scraper; `channel_id`, `--proxy-username`, `--proxy-password` are required args
- [x] `backend/init_db.py` — SQLite schema (videos, transcript_lines, video_metadata, FTS5)
- [x] `backend/ingest.py` — load transcript files from `transcripts/` into the DB
- [x] `backend/fetch_metadata.py` — enrich videos with titles/thumbnails; channel ID as CLI arg
- [x] `backend/main.py` — FastAPI server (browse, search, transcript detail endpoints)
- [x] `frontend/index.html`
- [x] `frontend/app.js`
- [x] `frontend/style.css`
- [x] `README.md` — setup instructions, usage examples, project structure
