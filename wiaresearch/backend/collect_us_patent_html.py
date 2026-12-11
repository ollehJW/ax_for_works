"""Read the saved US candidates' Google Patents HTML. Reruns skip committed publications."""
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
import gzip
import re
import threading
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from lxml import html
from psycopg.types.json import Jsonb

from store import database
from us_patent_documents import structured_document


# Coordinate workers so a rate-limit response pauses the whole import.
request_lock = threading.Lock()
next_request = 0.0


def reserve_request():
    global next_request
    while True:
        with request_lock:
            delay = next_request - time.monotonic()
            if delay <= 0:
                next_request = time.monotonic() + 0.33
                return
        time.sleep(delay)


def pause_requests(response, attempt):
    global next_request
    retry = response.headers.get("Retry-After", "")
    delay = 60 * 2**attempt
    if retry.isdigit():
        delay = max(delay, int(retry))
    elif retry:
        delay = max(delay, parsedate_to_datetime(retry).timestamp() - time.time())
    with request_lock:
        next_request = max(next_request, time.monotonic() + delay)
    print(f"Upstream HTTP {response.code}, pausing for {delay:.0f}s", flush=True)


def publication_title(root):
    title = " ".join(root.xpath('string((//meta[@name="DC.title"]/@content)[1])').split())
    if not title:
        raise ValueError("Missing publication title")
    return title


def extract(candidate):
    pub = candidate["publication_number"]
    url = candidate["patent_link"]
    if not re.fullmatch(r"US\d{11}A\d", pub) or url != f"https://patents.google.com/patent/{pub}/en":
        raise ValueError("Unexpected Google Patents URL")
    with urlopen(Request(url, headers={"Accept-Encoding": "gzip"}), timeout=60) as response:
        if urlsplit(response.geturl()).hostname != "patents.google.com":
            raise ValueError("Unexpected document host")
        stream = gzip.GzipFile(fileobj=response) if response.headers.get("Content-Encoding") == "gzip" else response
        page = stream.read(100_000_001)
    if len(page) > 100_000_000:
        raise ValueError("Document exceeds size limit")
    root = html.fromstring(page, parser=html.HTMLParser(encoding="utf-8"))
    document = structured_document(root, pub)

    def fields(key):
        return [" ".join(n.text_content().split()) for n in root.xpath('//dd[@itemprop=$key]', key=key)]

    application, = fields("applicationNumber")
    if not re.fullmatch(r"US\d{2}/\d{3},\d{3}", application):
        raise ValueError("Unrecognized application number")
    published = root.xpath('string((//time[@itemprop="publicationDate"]/@datetime)[1])')
    if published != str(candidate["published_on"]):
        raise ValueError("Publication date mismatch")
    classification_path = ('//*[@itemprop="classifications"][meta[@itemprop="IsCPC" and @content="true"]]'
                           '/span[@itemprop="Code"]/text()')
    cpc = sorted(set(root.xpath(classification_path)))
    if not cpc:
        raise ValueError("Missing CPC classifications")
    abstract = " ".join(root.xpath('string(//section[@itemprop="abstract"]//div[@class="abstract"])').split())
    return (publication_title(root), application, fields("assigneeOriginal"), fields("inventor"), abstract, cpc, document)


def collect_one(candidate):
    pub = candidate["publication_number"]
    try:
        for attempt in range(4):
            reserve_request()
            try:
                title, application, applicants, inventors, abstract, cpc, document = extract(candidate)
                break
            except HTTPError as exc:
                if exc.code not in (429, 503):
                    raise
                pause_requests(exc, attempt)
                if attempt == 3:
                    raise
        publication_date = candidate["published_on"]
        reference = {pub: {"record_url": candidate["patent_link"], "publication_number": pub}}
        with database() as db:
            row = db.execute("""INSERT INTO wiaresearch.patents AS p
                (authority,application_number,application_number_raw,filed_on,first_published_on,disclosed_on,
                 title,abstract,applicants,inventors,ipc_codes,ipc_subclasses,source,source_records,language)
                VALUES ('US',%s,%s,%s,%s,%s,%s,%s,%s,%s,'{}','{}','Google Patents',%s,'en')
                ON CONFLICT (authority, application_number) DO UPDATE SET
                  source_records=excluded.source_records||p.source_records,
                  disclosed_on=least(p.disclosed_on,excluded.disclosed_on),
                  first_published_on=least(p.first_published_on,excluded.first_published_on),
                  title=CASE WHEN excluded.disclosed_on<=p.disclosed_on THEN excluded.title ELSE p.title END,
                  abstract=CASE WHEN excluded.disclosed_on<=p.disclosed_on THEN coalesce(nullif(excluded.abstract,''),p.abstract) ELSE p.abstract END
                RETURNING patent_id""",
                (re.sub(r"\D", "", application), application, candidate["filed_on"], publication_date,
                 publication_date, title, abstract, applicants, inventors, Jsonb(reference))).fetchone()
            db.execute("UPDATE wiaresearch.google_patent_candidates SET title=%s WHERE publication_number=%s AND title IS DISTINCT FROM %s",
                       (title, pub, title))
            db.execute("""INSERT INTO wiaresearch.us_patent_html
                (publication_number,patent_id,published_on,patent_link,cpc_codes,document)
                VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (publication_number) DO NOTHING""",
                (pub, row["patent_id"], publication_date, candidate["patent_link"], cpc, Jsonb(document)))
        return True
    except Exception as exc:
        print(pub, type(exc).__name__, str(exc)[:120], flush=True)
        return False


if __name__ == "__main__":
    with database() as db:
        rows = db.execute("""SELECT c.publication_number,c.published_on,c.title,
            c.search_result->>'patent_link' patent_link,c.search_result->>'filing_date' filed_on
            FROM wiaresearch.google_patent_candidates c LEFT JOIN wiaresearch.us_patent_html h USING(publication_number)
            WHERE h.publication_number IS NULL ORDER BY c.publication_number""").fetchall()
    done = 0
    with ThreadPoolExecutor(max_workers=6) as workers:
        for index, saved in enumerate(workers.map(collect_one, rows), 1):
            done += saved
            if index % 250 == 0:
                print(index, len(rows), done, flush=True)
    with database() as db:
        months = db.execute("""SELECT DISTINCT date_trunc('month',published_on)::date AS month
                               FROM wiaresearch.us_patent_html ORDER BY month""").fetchall()
        for row in months:
            db.execute("SELECT wiaresearch.mark_publication_duplicates('US',%s)", (row["month"],))
    print("saved", done, "of", len(rows), flush=True)
    raise SystemExit(int(done != len(rows)))
