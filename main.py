"""
Scrape all transcripts from a YouTube channel directly into SQLite.

Usage:
    python main.py <channel_id> --proxy-username USER --proxy-password PASS
                   [--db PATH] [--sleep SECONDS]
"""

import argparse
import os
import sqlite3
from time import sleep

from transcript import get_transcript_from_video_id
from youtube_utils import get_videoIDs_from_channel

DEFAULT_DB_PATH = os.path.join(os.path.dirname(__file__), "backend", "transcripts.db")


def init_db(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS videos (
            video_id  TEXT PRIMARY KEY,
            index_num INTEGER,
            full_text TEXT
        );
        CREATE TABLE IF NOT EXISTS transcript_lines (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            video_id  TEXT NOT NULL REFERENCES videos(video_id),
            timestamp REAL,
            text      TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_lines_video_id ON transcript_lines(video_id);
        CREATE TABLE IF NOT EXISTS video_metadata (
            video_id       TEXT PRIMARY KEY REFERENCES videos(video_id),
            title          TEXT,
            description    TEXT,
            duration       TEXT,
            view_count     TEXT,
            published_time TEXT,
            thumbnail_url  TEXT
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS transcripts_fts USING fts5(
            video_id UNINDEXED,
            full_text,
            content='videos',
            content_rowid='rowid'
        );
        CREATE TRIGGER IF NOT EXISTS videos_ai AFTER INSERT ON videos BEGIN
            INSERT INTO transcripts_fts(rowid, video_id, full_text)
            VALUES (new.rowid, new.video_id, new.full_text);
        END;
        CREATE TRIGGER IF NOT EXISTS videos_ad AFTER DELETE ON videos BEGIN
            INSERT INTO transcripts_fts(transcripts_fts, rowid, video_id, full_text)
            VALUES ('delete', old.rowid, old.video_id, old.full_text);
        END;
        CREATE TRIGGER IF NOT EXISTS videos_au AFTER UPDATE ON videos BEGIN
            INSERT INTO transcripts_fts(transcripts_fts, rowid, video_id, full_text)
            VALUES ('delete', old.rowid, old.video_id, old.full_text);
            INSERT INTO transcripts_fts(rowid, video_id, full_text)
            VALUES (new.rowid, new.video_id, new.full_text);
        END;
    """)
    conn.commit()
    conn.close()


def scrape(channel_id: str, proxy_username: str, proxy_password: str, db_path: str, delay: float) -> None:
    init_db(db_path)
    conn = sqlite3.connect(db_path)

    video_ids = get_videoIDs_from_channel(channel_id)
    print(f"Found {len(video_ids)} videos in channel {channel_id}")

    inserted = skipped = errors = 0

    for i, video_id in enumerate(video_ids):
        if conn.execute("SELECT 1 FROM videos WHERE video_id = ?", (video_id,)).fetchone():
            skipped += 1
            continue

        sleep(delay)
        try:
            segments = get_transcript_from_video_id(video_id, proxy_username, proxy_password).to_raw_data()
        except Exception as e:
            print(f"[{i}] {video_id} — failed: {e}")
            errors += 1
            continue

        lines = [(video_id, seg["start"], seg["text"]) for seg in segments]
        full_text = " ".join(seg["text"] for seg in segments)

        conn.execute(
            "INSERT INTO videos (video_id, index_num, full_text) VALUES (?, ?, ?)",
            (video_id, i, full_text),
        )
        conn.executemany(
            "INSERT INTO transcript_lines (video_id, timestamp, text) VALUES (?, ?, ?)",
            lines,
        )
        conn.commit()
        inserted += 1
        print(f"[{i}] {video_id} — ok")

    conn.close()
    print(f"\nDone. Inserted: {inserted}, Skipped: {skipped}, Errors: {errors}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scrape YouTube channel transcripts into SQLite")
    parser.add_argument("channel_id", help="YouTube channel ID (e.g. UCxxxxxxxx)")
    parser.add_argument("--proxy-username", required=True, help="Webshare proxy username")
    parser.add_argument("--proxy-password", required=True, help="Webshare proxy password")
    parser.add_argument("--db", default=DEFAULT_DB_PATH, help=f"Path to SQLite database (default: {DEFAULT_DB_PATH})")
    parser.add_argument("--sleep", type=float, default=2.0, help="Seconds between requests (default: 2)")
    args = parser.parse_args()
    scrape(args.channel_id, args.proxy_username, args.proxy_password, args.db, args.sleep)
