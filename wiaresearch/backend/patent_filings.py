"""Collect patent publications in the configured IPC subclasses."""
import argparse
import calendar
from http.client import IncompleteRead
from datetime import date, datetime, timedelta
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen
from xml.etree import ElementTree

from psycopg.types.json import Jsonb
from zoneinfo import ZoneInfo

from collect_patents import interest_ipc, ipc_fields, iso_date
from store import database
import patent_figures
from patent_text import backfill

KST = ZoneInfo("Asia/Seoul")
# This recurring job uses KIPRISPlus. US SerpApi searches are run on demand.
FIRST_MONTH = {"KR": date(2026, 12, 1)}


def search_page(path, params):
    url = "https://plus.kipris.or.kr/" + path + "?" + urlencode(params)
    for attempt in range(4):
        try:
            with urlopen(url, timeout=90) as response:
                return ElementTree.parse(response)
        except HTTPError as error:
            if error.code not in (429, 502, 503, 504) or attempt == 3:
                raise
            delay = error.headers.get("Retry-After", "")
            time.sleep(int(delay) if delay.isdigit() else 3 * 2**attempt)
        except (ConnectionError, IncompleteRead, TimeoutError, URLError):
            if attempt == 3:
                raise
            time.sleep(3 * 2**attempt)


def rows(country, start, end):
    period = f"{start:%Y%m%d}~{end:%Y%m%d}"
    key = os.environ["KIPRIS_SERVICE_KEY"]
    page_size = 500 if country == "KR" else 100
    if country == "KR":
        path = "kipo-api/kipi/patUtiModInfoSearchSevice/getAdvancedSearch"
        params = dict(openDate=period, patent="true", utility="false",
                      ServiceKey=key, numOfRows=page_size)
        page_key, count_tag, item_tag = "pageNo", "totalCount", "item"
    else:
        path = "openapi/rest/ForeignPatentAdvencedSearchService/freeSearch"
        params = dict(free=f"OPD=[{period}]", collectionValues="US", accessKey=key, docsCount=page_size)
        page_key, count_tag, item_tag = "currentPage", "totalSearchCount", "searchResult"
    seen = set()
    expected = None
    page = 1
    while True:
        params[page_key] = page
        root = search_page(path, params)
        code = root.findtext(".//resultCode")
        if code not in (("", "00") if country == "US" else ("00",)):
            raise RuntimeError(f"{country} API error: {code}")
        total = int(root.findtext(".//" + count_tag))
        if expected is not None and expected != total:
            raise ValueError("Search total changed during collection")
        expected = total
        items = root.findall(".//items/" + item_tag)
        if len(items) != min(page_size, total-len(seen)):
            raise ValueError(f"Incomplete {country} results on page {page}")
        for elem in items:
            record = {n.tag: (n.text or "").strip() for n in elem}
            identity = record.get("ltrtno") or record["applicationNumber"]
            if identity in seen or (country == "US" and record.get("countryCode") != "US"):
                raise ValueError(f"Unexpected page identity for {country}")
            published = date.fromisoformat(iso_date(record["openDate"]))
            if not start <= published <= end:
                raise ValueError("API did not honor publication date")
            seen.add(identity)
            yield record
        if len(seen) == total:
            return
        page += 1
        time.sleep(0.25)


def names(value):
    return list(dict.fromkeys(v.strip() for v in (value or "").split("|") if v.strip()))


def save(db, country, row, interest):
    if not iso_date(row.get("openDate")):
        return None
    ipc = ipc_fields(re.findall(r"[A-H]\s*\d{2}\s*[A-Z]\s*\d+\s*/\s*\d+", row.get("ipcNumber") or row.get("ipc", ""), re.I))
    if not interest.intersection(ipc["ipc_subclasses"]):
        return None
    raw = row.get("applicationNumber") or row["applicationNo"]
    number = re.sub(r"[-/ ,]", "", raw)
    if not number.isdigit():
        raise ValueError("Invalid application number")
    publication = row.get("ltrtno") or row.get("openNumber") or row.get("registerNumber") or number
    # Drop transport-only fields and never persist credential-bearing URLs.
    record = {k:v for k,v in row.items() if v and k != "indexNo"
              and not re.search(r"(accesskey|servicekey)=", v, re.I)}
    priority = {"number":row.get("priorityNo"), "date":row.get("priorityDate")}
    db.execute("""
        INSERT INTO wiaresearch.patents AS p
          (authority,application_number,application_number_raw,filed_on,first_published_on,disclosed_on,registered_on,
           title,abstract,language,applicants,inventors,ipc_codes,ipc_subclasses,family_id,priority_claims,source_records)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        ON CONFLICT(authority,application_number) DO UPDATE SET
          first_published_on=least(p.first_published_on,excluded.first_published_on),
          disclosed_on=least(p.disclosed_on,excluded.disclosed_on),
          registered_on=coalesce(excluded.registered_on,p.registered_on),
          title=coalesce(excluded.title,p.title), abstract=coalesce(excluded.abstract,p.abstract),
          applicants=ARRAY(SELECT DISTINCT unnest(p.applicants||excluded.applicants)),
          inventors=ARRAY(SELECT DISTINCT unnest(p.inventors||excluded.inventors)),
          ipc_codes=ARRAY(SELECT DISTINCT unnest(p.ipc_codes||excluded.ipc_codes)),
          ipc_subclasses=ARRAY(SELECT DISTINCT unnest(p.ipc_subclasses||excluded.ipc_subclasses)),
          family_id=coalesce(excluded.family_id,p.family_id),
          priority_claims=coalesce(excluded.priority_claims,p.priority_claims),
          source_records=p.source_records||excluded.source_records,last_checked_at=now()
    """, (country, number, raw, iso_date(row["applicationDate"]),
          iso_date(row.get("openDate")), iso_date(row.get("openDate")), iso_date(row.get("registerDate")),
          row.get("inventionTitle") or row.get("inventionName"), row.get("astrtCont") or None,
          "ko" if country=="KR" else "en", names(row.get("applicantName") or row.get("applicant")),
          names(row.get("inventors")), ipc["ipc_codes"], ipc["ipc_subclasses"], row.get("familyNo") or None,
          Jsonb([priority]) if any(priority.values()) else None, Jsonb({publication: record})))
    # Keep the publication identifiable when the API supplies a publication number.
    # A Korean registration-only result does not have an application publication number.
    published = row.get("openNumber")
    published_on = iso_date(row.get("openDate"))
    kind = "A" if country == "KR" else row.get("ltrtno", "")[-2:]
    if published and published_on and re.fullmatch(r"A[0-9]?", kind):
        db.execute("""
            INSERT INTO wiaresearch.patent_publications
              (authority,publication_number,kind_code,published_on,application_number,filed_on,
               title,abstract,applicants,ipc_codes,ipc_subclasses,details,source)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'KIPRISPlus')
            ON CONFLICT(authority,publication_number,kind_code) DO NOTHING
        """, (country, published, kind, published_on, number, iso_date(row["applicationDate"]),
              row.get("inventionTitle") or row.get("inventionName"), row.get("astrtCont") or None,
              names(row.get("applicantName") or row.get("applicant")), ipc["ipc_codes"],
              ipc["ipc_subclasses"], Jsonb(record)))
    return number


def collect(country, month):
    end = month.replace(day=calendar.monthrange(month.year, month.month)[1])
    with database() as db:
        db.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"patents:{country}:{month}",))
        interest = set(interest_ipc(db))
        matched = set()
        candidates = 0
        for record in rows(country, month, end):
            candidates += 1
            number = save(db, country, record, interest)
            if number:
                matched.add(number)
        retained = db.execute("SELECT wiaresearch.mark_publication_duplicates(%s,%s) AS n",
                              (country,month)).fetchone()["n"]
        db.execute("""
          INSERT INTO wiaresearch.patent_publication_runs (authority,publication_month,candidates,matched_applications,retained_applications)
          VALUES (%s,%s,%s,%s,%s) ON CONFLICT(authority,publication_month) DO UPDATE SET
          candidates=excluded.candidates,matched_applications=excluded.matched_applications,retained_applications=excluded.retained_applications,checked_at=now()
        """, (country, month, candidates, len(matched), retained))
    print(f"{country} {month:%Y-%m} candidates={candidates} matched={len(matched)} retained={retained}", flush=True)


def scheduled():
    while True:
        today = datetime.now(KST).date()
        current = today.replace(day=1)
        month = (current - timedelta(days=1)).replace(day=1)
        try:
            # Catch up missing closed publication months, most recent first.
            while month >= min(FIRST_MONTH.values()):
                for country, first_month in FIRST_MONTH.items():
                    if month < first_month:
                        continue
                    with database() as db:
                        done = db.execute("""SELECT 1 FROM wiaresearch.patent_publication_runs
                            WHERE authority=%s AND publication_month=%s""",
                            (country, month)).fetchone()
                    if not done:
                        collect(country, month)
                month = (month - timedelta(days=1)).replace(day=1)
            if current > min(FIRST_MONTH.values()):
                backfill()
                patent_figures.backfill()
        except Exception as exc:
            # HTTP exceptions can contain the credential-bearing URL.
            print(f"Monthly patent collection will retry: {type(exc).__name__}", flush=True)
        time.sleep(3600)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--month", type=date.fromisoformat)
    args = parser.parse_args()
    if args.month:
        if args.month.day != 1:
            parser.error("Use the first day of the publication month")
        for authority in FIRST_MONTH:
            collect(authority, args.month)
    else:
        scheduled()
