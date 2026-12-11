"""Prepare USPTO drawings ahead of page views. Run --watch for ongoing imports."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import logging
from time import monotonic, sleep
from urllib.error import HTTPError

import pymupdf

from google_patent_worker import sheets
from store import database
from us_drawing_sheets import IncompleteGazette, cached_pdf, open_drawing_prefix


def pending(limit):
    with database() as db:
        return db.execute("""
            SELECT h.patent_id,h.publication_number,
                   coalesce(jsonb_array_length(c.search_result->'figures'),0)>0 AS has_figures
            FROM wiaresearch.us_patent_html h
            JOIN wiaresearch.patents p ON p.patent_id=h.patent_id AND p.disclosed_on=h.published_on
            LEFT JOIN wiaresearch.google_patent_candidates c USING(publication_number)
            LEFT JOIN wiaresearch.us_drawing_imports i USING(publication_number)
            WHERE i.completed_at IS NULL AND (i.retry_at IS NULL OR i.retry_at<=now())
              AND NOT EXISTS (SELECT 1 FROM wiaresearch.us_patent_html earlier
                              WHERE earlier.patent_id=h.patent_id AND earlier.published_on=h.published_on
                                AND earlier.publication_number<h.publication_number)
            ORDER BY md5(h.publication_number) LIMIT %s
        """, (limit,)).fetchall()


def render(page, width):
    scale = min(2.5, width / max(page.rect.width, page.rect.height))
    return page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False).tobytes("png")


def store_sheets(row):
    pub = row["publication_number"]
    try:
        path = cached_pdf(pub)
    except IncompleteGazette as exc:
        with open_drawing_prefix(pub, exc.prefix) as doc:
            result = save_document_drawings(row, doc, require_all_markers=True)
        logging.info("%s: verified all numbered drawing sheets from a partial transfer", pub)
        return result
    with pymupdf.open(path) as doc:
        return save_document_drawings(row, doc)


def save_document_drawings(row, doc, require_all_markers=False):
    pid, pub = row["patent_id"], row["publication_number"]
    url = "https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/" + pub[2:-2]
    with database() as db:
        db.execute("SELECT pg_advisory_xact_lock(%s)", (pid,))
        if db.execute("""SELECT 1 FROM wiaresearch.us_drawing_imports
                         WHERE publication_number=%s AND completed_at IS NOT NULL""", (pub,)).fetchone():
            return 0, 0
        # Google can list the cover as D00000 even when the specification starts on page 2.
        sections = [(title.strip().lower(), page) for level, title, page in doc.get_toc() if level == 1]
        cover_only = sections[:2] == [("front page", 1), ("specification", 2)] and not any(
            title in ("drawing", "drawings") for title, _ in sections)
        pages = sheets(doc, require_all_markers or (row["has_figures"] and not cover_only))
        existing = db.execute("""SELECT array_agg(f.page_number ORDER BY f.ordinal) AS pages,
                sum(octet_length(f.image_data)) AS image_bytes
            FROM wiaresearch.patent_figure_sets s JOIN wiaresearch.patent_figures f USING(patent_id)
            WHERE s.patent_id=%s AND s.source_url=%s""", (pid, url)).fetchone()
        thumbnail = render(doc[pages[0]-1], 360) if pages else None
        size = len(thumbnail) if thumbnail else 0
        if existing["pages"] == list(pages):
            size += existing["image_bytes"]
        else:
            db.execute("""INSERT INTO wiaresearch.patent_figure_sets(patent_id,source_url) VALUES (%s,%s)
                          ON CONFLICT(patent_id) DO UPDATE SET source_url=excluded.source_url""", (pid, url))
            db.execute("DELETE FROM wiaresearch.patent_figures WHERE patent_id=%s", (pid,))
            for ordinal, page_no in enumerate(pages, 1):
                png = render(doc[page_no-1], 1800)
                size += len(png)
                db.execute("""INSERT INTO wiaresearch.patent_figures
                    (patent_id,ordinal,label,page_number,image_data) VALUES (%s,%s,%s,%s,%s)""",
                    (pid, ordinal, f"도면 {ordinal}", page_no, png))
        db.execute("""INSERT INTO wiaresearch.us_drawing_imports AS i
            (publication_number,completed_at,sheet_count,image_bytes,thumbnail,attempts)
            VALUES (%s,now(),%s,%s,%s,1) ON CONFLICT(publication_number) DO UPDATE SET
            completed_at=now(),sheet_count=excluded.sheet_count,image_bytes=excluded.image_bytes,
            thumbnail=excluded.thumbnail,attempts=i.attempts+1,retry_at=NULL,last_error=NULL""",
            (pub, len(pages), size, thumbnail))
        return len(pages), size


def process(row):
    try:
        return store_sheets(row)
    except Exception as exc:
        retry_seconds = 60
        if isinstance(exc, HTTPError) and exc.headers.get("Retry-After", "").isdigit():
            retry_seconds = max(retry_seconds, int(exc.headers["Retry-After"]))
        message = f"{type(exc).__name__}: {exc}"[:240]
        with database() as db:
            db.execute("""INSERT INTO wiaresearch.us_drawing_imports AS i
                (publication_number,attempts,retry_at,last_error)
                VALUES (%s,1,now()+%s*interval '1 second',%s)
                ON CONFLICT(publication_number) DO UPDATE SET attempts=i.attempts+1,
                retry_at=now()+greatest(%s,least(3600,60*(2^least(i.attempts,6))))*interval '1 second',
                last_error=excluded.last_error WHERE i.completed_at IS NULL""",
                (row["publication_number"], retry_seconds, message, retry_seconds))
        logging.warning("%s %s", row["publication_number"], message)
        return 0, 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        while True:
            rows = pending(args.limit)
            started = monotonic()
            results = list(pool.map(process, rows))
            if rows:
                print(f"Processed {len(rows)} publications, {sum(r[0] for r in results)} sheets, "
                      f"{sum(r[1] for r in results)} bytes in {monotonic()-started:.1f}s", flush=True)
            if not args.watch:
                break
            if len(rows) < args.limit:
                sleep(30)
