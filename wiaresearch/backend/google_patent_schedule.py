"""Collect the previous Monday–Sunday's USPTO publications at 05:00 Monday in Seoul."""
from calendar import monthrange
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
import json
import logging
import os
from pathlib import Path
import time
from urllib.parse import urlencode
from urllib.request import urlopen
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

from collect_google_patent_candidates import Search
from collect_us_patent_html import collect_one
from store import database

ROOT = Path("/data/wiaresearch/serpapi/weekly")
SEOUL = ZoneInfo("Asia/Seoul")
FIRST_WEEK = date(2026, 12, 14)
WEEK = timedelta(weeks=1)


def due_time(start):
    return datetime.combine(start + WEEK, datetime.min.time(), SEOUL).replace(hour=5)


def month_parts(start):
    end = start + timedelta(days=6)
    while start <= end:
        last = min(end, start.replace(day=monthrange(start.year, start.month)[1]))
        yield start.replace(day=1), start.day, last.day
        start = last + timedelta(days=1)


def search_week(start, directory):
    query = urlencode({"api_key": os.environ["SERPAPI_KEY"]})
    with urlopen("https://serpapi.com/account.json?" + query, timeout=30) as response:
        remaining = int(json.load(response)["total_searches_left"])
    with database() as db:
        codes = [row["code"] for row in db.execute("""SELECT DISTINCT code
            FROM wiaresearch.patent_area_classifications WHERE scheme='CPC' ORDER BY code""")]
    if not codes:
        raise ValueError("Missing CPC mapping")
    for month, first, last in month_parts(start):
        search = Search(month, directory, remaining)
        search.collect(codes, first, last)
        remaining = search.budget


def import_details(start):
    with database() as db:
        rows = db.execute("""SELECT c.publication_number,c.published_on,
            c.search_result->>'patent_link' patent_link,c.search_result->>'filing_date' filed_on
            FROM wiaresearch.google_patent_candidates c LEFT JOIN wiaresearch.us_patent_html h USING(publication_number)
            WHERE c.published_on >= %s AND c.published_on < %s AND h.publication_number IS NULL
            ORDER BY c.publication_number""", (start, start + WEEK)).fetchall()
    with ThreadPoolExecutor(max_workers=6) as pool:
        saved = sum(pool.map(collect_one, rows))
    with database() as db:
        for month, _, _ in month_parts(start):
            db.execute("SELECT wiaresearch.mark_publication_duplicates('US',%s)", (month,))
    return saved == len(rows)


def collect_week(start, directory):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    searched = directory / "search.complete"
    try:
        if not searched.exists():
            search_week(start, directory)
            searched.touch()
    finally:
        # Import pages already received even if the search quota ran out mid-week.
        complete = import_details(start)
    if complete:
        (directory / "complete").touch()


def tick(now):
    start = FIRST_WEEK
    while due_time(start) <= now:
        directory = ROOT / start.isoformat()
        retry = directory / "attempt"
        if not (directory / "complete").exists() and (
                not retry.exists() or now.timestamp() - retry.stat().st_mtime >= 3600):
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            retry.touch()
            try:
                collect_week(start, directory)
            except Exception as exc:
                logging.warning("USPTO week %s will retry: %s", start, type(exc).__name__)
            return 0
        start += WEEK
    return min(3600, (due_time(start) - now).total_seconds())


if __name__ == "__main__":
    load_dotenv(ROOT.parents[1] / "google-search.env")
    while True:
        try:
            time.sleep(tick(datetime.now(SEOUL)))
        except Exception as exc:
            logging.warning("Weekly scheduler will retry: %s", type(exc).__name__)
            time.sleep(60)
