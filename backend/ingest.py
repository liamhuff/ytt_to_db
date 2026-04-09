"""
Ingests transcript files from the transcripts/ directory into the SQLite DB.

Usage:
    python ingest.py [--transcripts-dir DIR]

Each filename must match: {index}_{video_id}.txt
Each line in the file:    {timestamp_seconds} {text}
"""

import argparse
import os
import re
import sqlite3

from init_db import DB_PATH, init_db

DEFAULT_TRANSCRIPTS_DIR = os.path.join(os.path.dirname(__file__), "..", "transcripts")

FILENAME_RE = re.compile(r"^(\d+)_([A-Za-z0-9_\-]+)\.txt$")
LINE_RE = re.compile(r"^(\d+(?:\.\d+)?)\s+(.+)$")


def parse_filename(name: str):
    """Return (index_num, video_id) or None if the name doesn't match."""
    m = FILENAME_RE.match(name.strip())
    if not m:
        return None
    return int(m.group(1)), m.group(2)


def ingest(transcripts_dir: str = DEFAULT_TRANSCRIPTS_DIR):
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    files = sorted(os.listdir(transcripts_dir))
    inserted = skipped = errors = 0

    for raw_name in files:
        parsed = parse_filename(raw_name)
        if parsed is None:
            errors += 1
            print(f"  SKIP (bad filename): {repr(raw_name)}")
            continue

        index_num, video_id = parsed

        cursor.execute("SELECT 1 FROM videos WHERE video_id = ?", (video_id,))
        if cursor.fetchone():
            skipped += 1
            continue

        path = os.path.join(transcripts_dir, raw_name)
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                raw_lines = f.readlines()
        except OSError as e:
            print(f"  ERROR reading {repr(raw_name)}: {e}")
            errors += 1
            continue

        lines = []
        text_parts = []
        for raw_line in raw_lines:
            raw_line = raw_line.rstrip("\n")
            m = LINE_RE.match(raw_line)
            if m:
                ts = float(m.group(1))
                text = m.group(2).strip()
                lines.append((video_id, ts, text))
                text_parts.append(text)
            else:
                stripped = raw_line.strip()
                if stripped:
                    text_parts.append(stripped)

        full_text = " ".join(text_parts)

        cursor.execute(
            "INSERT INTO videos (video_id, index_num, full_text) VALUES (?, ?, ?)",
            (video_id, index_num, full_text),
        )
        cursor.executemany(
            "INSERT INTO transcript_lines (video_id, timestamp, text) VALUES (?, ?, ?)",
            lines,
        )
        inserted += 1

        if inserted % 100 == 0:
            conn.commit()
            print(f"  {inserted} videos inserted...")

    conn.commit()
    conn.close()
    print(f"\nDone. Inserted: {inserted}, Skipped (already exist): {skipped}, Errors: {errors}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest transcript files into SQLite")
    parser.add_argument(
        "--transcripts-dir",
        default=DEFAULT_TRANSCRIPTS_DIR,
        help="Directory containing transcript .txt files (default: ../transcripts/)",
    )
    args = parser.parse_args()
    ingest(args.transcripts_dir)
