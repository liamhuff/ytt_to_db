import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "transcripts.db")


def init_db(db_path: str = DB_PATH):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS videos (
            video_id   TEXT PRIMARY KEY,
            index_num  INTEGER,
            full_text  TEXT
        );

        CREATE TABLE IF NOT EXISTS transcript_lines (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            video_id   TEXT NOT NULL REFERENCES videos(video_id),
            timestamp  REAL,
            text       TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_lines_video_id ON transcript_lines(video_id);

        CREATE TABLE IF NOT EXISTS video_metadata (
            video_id        TEXT PRIMARY KEY REFERENCES videos(video_id),
            title           TEXT,
            description     TEXT,
            duration        TEXT,
            view_count      TEXT,
            published_time  TEXT,
            thumbnail_url   TEXT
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


if __name__ == "__main__":
    init_db()
    print(f"Database initialized at {DB_PATH}")
