"""Download Daily Papers assets independently of edition publication."""
from datetime import datetime, timedelta
import hashlib
from http.client import HTTPSConnection, HTTPException
import logging
import os
import re
import time
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Event
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from store import database

KST = ZoneInfo("Asia/Seoul")
DIRECTORY = Path(os.getenv("WIARESEARCH_MEDIA_DIR", "/data/wiaresearch/media"))
edition_changed = Event()
EXTENSIONS = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp",
              "image/gif": "gif", "image/avif": "avif", "video/mp4": "mp4",
              "video/webm": "webm", "video/quicktime": "mov"}


def download(source):
    url = urlsplit(source)
    host = url.hostname or ""
    if (url.scheme != "https" or url.username or url.password or url.port
            or not (host == "huggingface.co" or host.endswith(".huggingface.co"))):
        raise ValueError("Unsupported media origin")
    conn = HTTPSConnection(host, timeout=30)
    temporary = None
    try:
        conn.request("GET", url.path + ("?" + url.query if url.query else ""),
                     headers={"Accept-Encoding": "identity", "User-Agent": "WiaResearch/1.0"})
        response = conn.getresponse()
        kind = response.headers.get_content_type()
        if response.status != 200 or kind not in EXTENSIONS:
            raise ValueError(f"Unexpected media response {response.status} {kind}")
        name = hashlib.sha256(source.encode()).hexdigest() + "." + EXTENSIONS[kind]
        with NamedTemporaryFile(dir=DIRECTORY, prefix=".partial-", delete=False) as out:
            temporary = Path(out.name)
            while chunk := response.read(256 * 1024):
                out.write(chunk)
            size = out.tell()
        expected = response.headers.get("Content-Length")
        if not size or (expected is not None and size != int(expected)):
            raise ValueError("Incomplete media download")
        with database() as db:
            db.execute("LOCK TABLE wiaresearch.trending IN SHARE MODE")
            if not db.execute("""
                SELECT 1 FROM wiaresearch.recent_trending t JOIN wiaresearch.papers p USING(paper_id)
                WHERE %s IN (p.thumbnail,p.media) LIMIT 1
            """, (source,)).fetchone():
                return
            temporary.replace(DIRECTORY / name)
            db.execute("""
                INSERT INTO wiaresearch.daily_media_files(source_url,file_name,content_type,byte_size)
                VALUES (%s,%s,%s,%s) ON CONFLICT(source_url) DO UPDATE SET
                file_name=excluded.file_name, content_type=excluded.content_type,
                byte_size=excluded.byte_size, cached_at=now()
            """, (source, name, kind, size))
    finally:
        conn.close()
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def cleanup(scheduled_day):
    cutoff = scheduled_day - timedelta(days=6)
    with database() as db:
        # Keep edition updates and cache publication consistent with the retained URL set.
        db.execute("LOCK TABLE wiaresearch.trending IN SHARE ROW EXCLUSIVE MODE")
        expired = db.execute("""
            DELETE FROM wiaresearch.daily_media_files f WHERE NOT EXISTS (
                SELECT 1 FROM wiaresearch.trending t JOIN wiaresearch.papers p USING(paper_id)
                WHERE t.edition_date >= %s AND f.source_url IN (p.thumbnail,p.media)
            ) AND (EXISTS (
                SELECT 1 FROM wiaresearch.trending t JOIN wiaresearch.papers p USING(paper_id)
                WHERE f.source_url IN (p.thumbnail,p.media)
            ) OR (f.cached_at AT TIME ZONE 'Asia/Seoul')::date < %s)
            RETURNING file_name
        """, (cutoff, cutoff)).fetchall()
        for row in expired:
            name = row["file_name"]
            if not re.fullmatch(r"[0-9a-f]{64}\.(?:png|jpg|gif|webp|avif|mp4|webm|mov)", name):
                raise ValueError("Unexpected cache file name")
            (DIRECTORY / name).unlink(missing_ok=True)
    return len(expired)


def schedule_cleanup():
    while True:
        now = datetime.now(KST)
        scheduled = now.replace(hour=5, minute=0, second=0, microsecond=0)
        if now < scheduled:
            scheduled -= timedelta(days=1)
        try:
            # Also catch up to the most recent 05:00 run after a service restart.
            removed = cleanup(scheduled.date())
            print(f"Daily media cleanup {scheduled.date()}: removed {removed} files", flush=True)
        except Exception:
            logging.exception("Daily media cleanup failed")
            time.sleep(300)
            continue
        time.sleep(max(0, (scheduled + timedelta(days=1) - datetime.now(KST)).total_seconds()))


def refresh():
    while True:
        edition_changed.clear()
        try:
            DIRECTORY.mkdir(parents=True, exist_ok=True)
            with database() as db:
                assets = db.execute("""
                    SELECT u.url, f.file_name, f.byte_size FROM wiaresearch.recent_trending t
                    JOIN wiaresearch.papers p USING (paper_id)
                    CROSS JOIN LATERAL (VALUES (p.thumbnail,0),(p.media,1)) u(url,priority)
                    LEFT JOIN wiaresearch.daily_media_files f ON f.source_url=u.url
                    WHERE u.url IS NOT NULL GROUP BY u.url,f.file_name,f.byte_size
                    ORDER BY max(t.edition_date) DESC,min(u.priority),min(t.position)
                """).fetchall()
            for asset in assets:
                try:
                    if asset["file_name"]:
                        path = DIRECTORY / asset["file_name"]
                        if path.is_file() and path.stat().st_size == asset["byte_size"]:
                            continue
                    download(asset["url"])
                except (HTTPException, OSError, ValueError) as exc:
                    logging.warning("Daily media download failed: %s", exc)
        except Exception:
            logging.exception("Daily media cache refresh failed")
        edition_changed.wait(300)
