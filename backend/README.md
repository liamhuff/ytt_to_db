# Backend API

Served via FastAPI. Start with:

```bash
cd backend
uvicorn main:app --reload
```

## Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/transcripts?page=1&page_size=50` | Paginated list of all videos |
| GET | `/api/transcripts/count` | Total video count |
| GET | `/api/transcripts/{video_id}` | Full transcript for one video |
| GET | `/api/search?q=keyword` | Full-text search across all transcripts |
| GET | `/api/search?video_id=abc123` | Look up a specific video by ID |

## Search

The `/api/search?q=...` endpoint uses SQLite FTS5 for full-text search. It returns:
- A highlighted snippet of the matching transcript
- The individual transcript lines that match the query
- Video metadata (title, duration, etc.) if available

Pagination is supported on all list endpoints via `page` and `page_size` query params.
