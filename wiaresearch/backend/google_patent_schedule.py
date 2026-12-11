"""Search closed months on Seoul time and revisit Google indexing gaps."""
from calendar import monthrange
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
from store import database

ROOT = Path("/data/wiaresearch/serpapi")
FIRST_MONTH = date(2026,11,1)


def tick():
    today = datetime.now(ZoneInfo("Asia/Seoul")).date()
    month = (today.replace(day=1)-timedelta(days=1)).replace(day=1)
    with database() as db:
        while month >= FIRST_MONTH:
            db.execute("""INSERT INTO wiaresearch.google_patent_search_weeks(publication_month,start_day)
                SELECT %s,unnest(ARRAY[1,8,15,22]) ON CONFLICT DO NOTHING""",(month,))
            month = (month-timedelta(days=1)).replace(day=1)
        week = db.execute("""SELECT * FROM wiaresearch.google_patent_search_weeks WHERE next_search_at<=now()
            ORDER BY publication_month DESC,next_search_at,start_day LIMIT 1""").fetchone()
    if not week:
        return 3600
    query = urlencode({"api_key":os.environ["SERPAPI_KEY"]})
    with urlopen("https://serpapi.com/account.json?"+query,timeout=30) as res:
        remaining = int(json.load(res)["total_searches_left"])
    if remaining <= 0:
        return 6*3600
    month,start = week["publication_month"],week["start_day"]
    end = monthrange(month.year,month.month)[1] if start==22 else start+6
    directory = ROOT / ("us-nov26-pages" if month==FIRST_MONTH else f"US-{month:%Y-%m}-pages")
    search = Search(month,directory,remaining)
    search.force_root = week["needs_probe"]
    refresh = week["refresh_before"]
    stamp = time.time()
    observed = search.page(" OR ".join(search.codes),start,end,1)["total_results"]
    if week["root_count"] is not None and observed != week["root_count"]:
        refresh = stamp
    with database() as db:
        db.execute("""UPDATE wiaresearch.google_patent_search_weeks SET root_count=%s,refresh_before=%s,
            needs_probe=false WHERE publication_month=%s AND start_day=%s""",(observed,refresh,month,start))
    search.force_root = False
    search.refresh_before = refresh
    search.collect(search.codes,start,end)
    # Keep empty weeks open indefinitely. Recheck recently indexed positive weeks too.
    days = 7 if not observed or (today-month).days < 90 else 90
    with database() as db:
        db.execute("""UPDATE wiaresearch.google_patent_search_weeks SET next_search_at=now()+%s*interval '1 day',
            needs_probe=true WHERE publication_month=%s AND start_day=%s""",(days,month,start))
    return 1


if __name__ == "__main__":
    load_dotenv(ROOT.parent / "google-search.env")
    while True:
        try:
            delay = tick()
        except Exception as exc:
            logging.warning("Google monthly search retry: %s",type(exc).__name__)
            delay = 3600
        time.sleep(delay)
