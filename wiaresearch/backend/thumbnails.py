"""Warm the PostgreSQL cache for Papers with Code list thumbnails."""
from http.client import HTTPSConnection, HTTPException
import logging
import re
import time
from urllib.parse import urlsplit

from store import database

HOST = "paperswithcode.co"
MAX_BYTES = 5 * 1024 * 1024


def fetch_image(source):
    url = urlsplit(source)
    if url.netloc not in ("", HOST) or url.scheme not in ("", "https"):
        raise ValueError("Unexpected thumbnail origin")
    if not re.fullmatch(r"/api/thumbnails/[A-Za-z0-9._%-]+\.jpg", url.path):
        raise ValueError("Unexpected thumbnail path")
    connection = HTTPSConnection(HOST, timeout=12)
    try:
        path = url.path + ("?" + url.query if url.query else "")
        connection.request("GET", path, headers={"User-Agent": "WiaResearch/1.0"})
        response = connection.getresponse()
        if response.status != 200:
            raise ValueError(f"Thumbnail returned HTTP {response.status}")
        data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES or not data.startswith(b"\xff\xd8\xff") or not data.endswith(b"\xff\xd9"):
            raise ValueError("Invalid JPEG thumbnail")
        return data
    finally:
        connection.close()


def refresh():
    after = ""
    while True:
        try:
            with database() as db:
                batch = db.execute("""
                    SELECT p.paper_id, p.pwc_thumbnail FROM wiaresearch.papers p
                    LEFT JOIN wiaresearch.paper_thumbnails t USING (paper_id)
                    WHERE p.paper_id > %s AND p.pwc_thumbnail IS NOT NULL
                      AND t.source_url IS DISTINCT FROM p.pwc_thumbnail
                    ORDER BY p.paper_id LIMIT 20
                """, (after,)).fetchall()
            if not batch:
                after = ""
                time.sleep(60)
                continue
            for row in batch:
                after, source = row["paper_id"], row["pwc_thumbnail"]
                try:
                    data = fetch_image(source)
                    with database() as db:
                        db.execute("""
                            INSERT INTO wiaresearch.paper_thumbnails (paper_id, source_url, content_type, image_data)
                            SELECT paper_id, pwc_thumbnail, 'image/jpeg', %s FROM wiaresearch.papers
                            WHERE paper_id = %s AND pwc_thumbnail = %s
                            ON CONFLICT (paper_id) DO UPDATE SET source_url = excluded.source_url,
                                image_data = excluded.image_data, cached_at = now()
                            WHERE paper_thumbnails.source_url IS DISTINCT FROM excluded.source_url
                        """, (data, after, source))
                except (OSError, HTTPException, ValueError) as exc:
                    logging.warning("Thumbnail %s: %s", after, exc)
                time.sleep(0.25)
        except Exception:
            logging.exception("Thumbnail cache refresh failed")
            time.sleep(60)
