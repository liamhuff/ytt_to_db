"""
Populates video_metadata for all videos in the DB.

Strategy:
  1. Scrapetube (channel page) — full metadata for currently-public videos.
  2. YouTube oEmbed API — title + thumbnail for older/unlisted videos that
     scrapetube can't reach.

Usage:
    python fetch_metadata.py <channel_id> [--force]
"""

import argparse
import json
import sqlite3
import time
import urllib.error
import urllib.request

import scrapetube

from init_db import DB_PATH, init_db

OEMBED_URL = "https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
OEMBED_DELAY = 0.15


def _extract_scrapetube(video: dict) -> dict:
    thumbnail_url = None
    thumbs = video.get("thumbnail", {}).get("thumbnails", [])
    if thumbs:
        thumbnail_url = max(thumbs, key=lambda t: t.get("width", 0)).get("url")

    title = None
    title_runs = video.get("title", {}).get("runs", [])
    if title_runs:
        title = title_runs[0].get("text")

    description = None
    desc_runs = video.get("descriptionSnippet", {}).get("runs", [])
    if desc_runs:
        description = " ".join(r.get("text", "") for r in desc_runs)

    return {
        "video_id": video["videoId"],
        "title": title,
        "description": description,
        "duration": video.get("lengthText", {}).get("simpleText"),
        "view_count": video.get("viewCountText", {}).get("simpleText"),
        "published_time": video.get("publishedTimeText", {}).get("simpleText"),
        "thumbnail_url": thumbnail_url,
    }


def _fetch_oembed(video_id: str) -> dict | None:
    url = OEMBED_URL.format(video_id=video_id)
    try:
        with urllib.request.urlopen(url, timeout=8) as resp:
            data = json.loads(resp.read())
            return {
                "video_id": video_id,
                "title": data.get("title"),
                "description": None,
                "duration": None,
                "view_count": None,
                "published_time": None,
                "thumbnail_url": data.get("thumbnail_url"),
            }
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    except Exception:
        return None


def _upsert(cursor: sqlite3.Cursor, meta: dict):
    cursor.execute(
        """
        INSERT INTO video_metadata
            (video_id, title, description, duration, view_count, published_time, thumbnail_url)
        VALUES
            (:video_id, :title, :description, :duration, :view_count, :published_time, :thumbnail_url)
        ON CONFLICT(video_id) DO UPDATE SET
            title          = excluded.title,
            description    = coalesce(excluded.description, video_metadata.description),
            duration       = coalesce(excluded.duration,    video_metadata.duration),
            view_count     = excluded.view_count,
            published_time = coalesce(excluded.published_time, video_metadata.published_time),
            thumbnail_url  = excluded.thumbnail_url
        """,
        meta,
    )


def fetch_metadata(channel_id: str, force: bool = False):
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    all_video_ids = [
        r[0] for r in cursor.execute("SELECT video_id FROM videos").fetchall()
    ]

    already_fetched: set[str] = set()
    if not force:
        already_fetched = {
            r[0] for r in cursor.execute("SELECT video_id FROM video_metadata").fetchall()
        }

    # Pass 1: scrapetube for currently-public channel videos
    print("Pass 1: fetching channel listing via scrapetube...")
    channel_meta: dict[str, dict] = {}
    for raw in scrapetube.get_channel(channel_id):
        meta = _extract_scrapetube(raw)
        channel_meta[meta["video_id"]] = meta

    scrapetube_inserted = scrapetube_updated = 0
    for vid, meta in channel_meta.items():
        if vid in already_fetched and not force:
            continue
        _upsert(cursor, meta)
        if vid in already_fetched:
            scrapetube_updated += 1
        else:
            scrapetube_inserted += 1

    conn.commit()
    print(f"  Scrapetube: {scrapetube_inserted} inserted, {scrapetube_updated} updated "
          f"({len(channel_meta)} total channel videos)")

    # Pass 2: oEmbed for transcript videos not covered by scrapetube
    need_oembed = [
        vid for vid in all_video_ids
        if vid not in channel_meta and (force or vid not in already_fetched)
    ]
    print(f"\nPass 2: fetching {len(need_oembed)} transcript videos via oEmbed...")

    oembed_inserted = oembed_updated = oembed_failed = 0
    for i, vid in enumerate(need_oembed, 1):
        meta = _fetch_oembed(vid)
        if meta:
            _upsert(cursor, meta)
            if vid in already_fetched:
                oembed_updated += 1
            else:
                oembed_inserted += 1
        else:
            oembed_failed += 1

        if i % 100 == 0:
            conn.commit()
            print(f"  {i}/{len(need_oembed)} processed...")

        time.sleep(OEMBED_DELAY)

    conn.commit()
    conn.close()
    print(
        f"\nDone.\n"
        f"  oEmbed: {oembed_inserted} inserted, {oembed_updated} updated, "
        f"{oembed_failed} unavailable (video gone/private)"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fetch video metadata for all ingested videos")
    parser.add_argument("channel_id", help="YouTube channel ID (e.g. UCxxxxxxxx)")
    parser.add_argument("--force", action="store_true", help="Re-fetch all metadata")
    args = parser.parse_args()
    fetch_metadata(args.channel_id, force=args.force)
