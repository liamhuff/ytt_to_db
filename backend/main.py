"""
FastAPI server for browsing and searching the transcript database.

Usage:
    uvicorn main:app --reload
"""

from contextlib import asynccontextmanager
from typing import Optional
import sqlite3
import os

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

DB_PATH = os.path.join(os.path.dirname(__file__), "transcripts.db")
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not os.path.exists(DB_PATH):
        raise RuntimeError(f"Database not found at {DB_PATH}. Run ingest.py first.")
    yield


app = FastAPI(title="Transcripts API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class VideoMetadata(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    duration: Optional[str] = None
    view_count: Optional[str] = None
    published_time: Optional[str] = None
    thumbnail_url: Optional[str] = None

class VideoSummary(BaseModel):
    video_id: str
    index_num: int
    metadata: Optional[VideoMetadata] = None

class TranscriptLine(BaseModel):
    timestamp: float
    text: str

class VideoDetail(BaseModel):
    video_id: str
    index_num: int
    metadata: Optional[VideoMetadata] = None
    lines: list[TranscriptLine]

class SearchResult(BaseModel):
    video_id: str
    index_num: int
    metadata: Optional[VideoMetadata] = None
    snippet: str
    matching_lines: list[TranscriptLine]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_META_COLS = "m.title, m.description, m.duration, m.view_count, m.published_time, m.thumbnail_url"
_META_JOIN = "LEFT JOIN video_metadata m ON m.video_id = v.video_id"

def _meta(row) -> Optional[dict]:
    if row["title"] is None and row["thumbnail_url"] is None:
        return None
    return {
        "title": row["title"],
        "description": row["description"],
        "duration": row["duration"],
        "view_count": row["view_count"],
        "published_time": row["published_time"],
        "thumbnail_url": row["thumbnail_url"],
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/api/transcripts", response_model=list[VideoSummary])
def list_transcripts(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    """Paginated list of all videos ordered by index_num."""
    offset = (page - 1) * page_size
    with get_conn() as conn:
        rows = conn.execute(
            f"""
            SELECT v.video_id, v.index_num, {_META_COLS}
            FROM videos v {_META_JOIN}
            ORDER BY v.index_num
            LIMIT ? OFFSET ?
            """,
            (page_size, offset),
        ).fetchall()
    return [{"video_id": r["video_id"], "index_num": r["index_num"], "metadata": _meta(r)} for r in rows]


@app.get("/api/transcripts/count")
def transcript_count():
    with get_conn() as conn:
        row = conn.execute("SELECT COUNT(*) AS total FROM videos").fetchone()
    return {"total": row["total"]}


@app.get("/api/transcripts/{video_id}", response_model=VideoDetail)
def get_transcript(video_id: str):
    """Full transcript with metadata for a single video."""
    with get_conn() as conn:
        video = conn.execute(
            f"""
            SELECT v.video_id, v.index_num, {_META_COLS}
            FROM videos v {_META_JOIN}
            WHERE v.video_id = ?
            """,
            (video_id,),
        ).fetchone()
        if not video:
            raise HTTPException(status_code=404, detail="Video not found")

        lines = conn.execute(
            "SELECT timestamp, text FROM transcript_lines WHERE video_id = ? ORDER BY timestamp",
            (video_id,),
        ).fetchall()

    return {
        "video_id": video["video_id"],
        "index_num": video["index_num"],
        "metadata": _meta(video),
        "lines": [dict(l) for l in lines],
    }


@app.get("/api/search", response_model=list[SearchResult])
def search(
    q: Optional[str] = Query(None, description="Full-text keyword search"),
    video_id: Optional[str] = Query(None, description="Exact video ID lookup"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    """Search transcripts by keyword (FTS5) or exact video_id."""
    if not q and not video_id:
        raise HTTPException(status_code=400, detail="Provide 'q' or 'video_id'")

    offset = (page - 1) * page_size

    with get_conn() as conn:
        if video_id:
            rows = conn.execute(
                f"""
                SELECT v.video_id, v.index_num, v.full_text AS snippet, {_META_COLS}
                FROM videos v {_META_JOIN}
                WHERE v.video_id = ?
                LIMIT ? OFFSET ?
                """,
                (video_id, page_size, offset),
            ).fetchall()
        else:
            rows = conn.execute(
                f"""
                SELECT v.video_id, v.index_num,
                       snippet(transcripts_fts, 1, '<mark>', '</mark>', '…', 20) AS snippet,
                       {_META_COLS}
                FROM transcripts_fts f
                JOIN videos v ON v.rowid = f.rowid
                {_META_JOIN}
                WHERE transcripts_fts MATCH ?
                ORDER BY rank
                LIMIT ? OFFSET ?
                """,
                (q, page_size, offset),
            ).fetchall()

        results = []
        for row in rows:
            if q:
                matching_lines = conn.execute(
                    """
                    SELECT timestamp, text FROM transcript_lines
                    WHERE video_id = ? AND text LIKE ?
                    ORDER BY timestamp
                    """,
                    (row["video_id"], f"%{q}%"),
                ).fetchall()
            else:
                matching_lines = conn.execute(
                    "SELECT timestamp, text FROM transcript_lines WHERE video_id = ? ORDER BY timestamp LIMIT 5",
                    (row["video_id"],),
                ).fetchall()

            results.append({
                "video_id": row["video_id"],
                "index_num": row["index_num"],
                "metadata": _meta(row),
                "snippet": row["snippet"] or "",
                "matching_lines": [dict(l) for l in matching_lines],
            })

    return results


# ---------------------------------------------------------------------------
# Serve frontend
# ---------------------------------------------------------------------------

if os.path.isdir(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def serve_frontend():
        return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))
