"""Verify queued US Google Patents publications and import matched gazettes atomically."""
from email.utils import parsedate_to_datetime
import logging
import os
import re
import time
from urllib.error import HTTPError
from urllib.request import urlopen

from lxml import html
import pymupdf
from psycopg.types.json import Jsonb

from collect_patents import interest_ipc, UPSERT
from store import database
from us_patent_documents import attach_pdf_text, document_layout, drawing_pages
from us_pdf_text import column

log = logging.getLogger(__name__)
PDF_PREFIX = "https://patentimages.storage.googleapis.com/"
SYMBOL = re.compile(r"\b([A-H][\dOI]{2}[A-Z])\s*(\d{1,4}\s*/\s*\d{2,})\b")
YEAR = re.compile(r"\(\s*\d{4}\s*\.\s*\d{2}\s*\)")


class Pending(Exception):
    pass


def download(url, maximum):
    with urlopen(url, timeout=60) as response:
        data = response.read(maximum + 1)
    if len(data) > maximum:
        raise Pending("oversize_document")
    return data


def read_classification(left, right, pub):
    compact = re.sub(r"[^A-Z0-9]", "", (left + right).upper())
    if pub[:-2] not in compact:
        raise Pending("cover_identity_unclear")
    codes = set()
    for text in (left, right):
        start = re.search(r"\bInt\s*\.?\s*C[lIi1]\b\s*\.?", text, re.I)
        if not start:
            continue
        field = text[start.end():]
        end = re.search(r"\(\s*52\s*\)|U\.?\s*S\.?\s*C[lIi1]\b|\bCPC\b", field, re.I)
        if not end:
            raise Pending("ipc_continued_or_unclear")
        field = field[:end.start()].upper().strip()
        symbols = SYMBOL.findall(field)
        if not symbols or len(symbols) != len(YEAR.findall(field)):
            raise Pending("ipc_unclear")
        remainder = YEAR.sub("", SYMBOL.sub("", field))
        if re.search(r"[A-Z0-9]", remainder):
            raise Pending("ipc_unclear")
        for subclass, group in symbols:
            subclass = subclass[0] + subclass[1:3].translate(str.maketrans("OI","01")) + subclass[3]
            group = re.sub(r"\s+","",group)
            codes.add(subclass + " " + group)
    if not codes:
        raise Pending("ipc_field_missing")
    return sorted(codes)


def ipc_symbols(pdf, pub, google_codes):
    readings = []
    reason = "ipc_unclear"
    for force_ocr, width in ((False,2600),(True,3100)):
        left,right = (column(pdf[0],s,cover=True,force_ocr=force_ocr,width=width) for s in (0,1))
        try:
            codes = read_classification(left,right,pub)
        except Pending as exc:
            reason = str(exc)
            continue
        if all(code.replace(" ","") in google_codes for code in codes) or codes in readings:
            return codes
        readings.append(codes)
        reason = "ipc_needs_corroboration"
    raise Pending(reason)


def sheet_marker(page, expected=None):
    rect = page.rect
    clip = pymupdf.Rect(0, 0, rect.width, rect.height * .17)
    text = page.get_text(clip=clip)
    pattern = r"\bSheet\s+(\d+)\s+of\s+(\d+)"
    match = re.search(pattern,text,re.I)
    if match:
        marker = tuple(map(int,match.groups()))
        if expected is None or expected == marker:
            return marker
    scale = 2100 / rect.width
    pix = page.get_pixmap(matrix=pymupdf.Matrix(scale,scale),clip=clip)
    tessdata = os.getenv("TESSDATA_PREFIX","/data/wiaresearch/tessdata")
    with pymupdf.open(stream=pix.pdfocr_tobytes(tessdata=tessdata),filetype="pdf") as header:
        text = header[0].get_text()
    match = re.search(pattern,text,re.I)
    return tuple(map(int,match.groups())) if match else None


def sheets(pdf, has_figures):
    try:
        pages = drawing_pages(pdf)
        if pages or not has_figures:
            return pages
    except ValueError:
        pass
    for index in range(1,min(6,len(pdf))):
        marker = sheet_marker(pdf[index])
        if marker and marker[0] == 1:
            total = marker[1]
            if total > 0 and index + total <= len(pdf) and all(
                sheet_marker(pdf[index+i],(i+1,total)) == (i+1,total) for i in range(1,total)
            ):
                return range(index+1,index+total+1)
            raise Pending("drawing_range_unclear")
    if has_figures:
        raise Pending("drawing_range_unclear")
    return ()


def process(row):
    pub = row["publication_number"]
    if not re.fullmatch(r"US\d{11}A\d", pub):
        raise Pending("publication_number_invalid")
    record_url = f"https://patents.google.com/patent/{pub}/en"
    page = download(record_url,30_000_000)
    root = html.fromstring(page, parser=html.HTMLParser(encoding="utf-8"))
    def fields(key):
        return [" ".join(n.text_content().split()) for n in root.xpath('//dd[@itemprop=$key]',key=key)]
    if fields("publicationNumber") != [pub]:
        raise Pending("publication_mismatch")
    links = root.xpath('//meta[@name="citation_pdf_url"]/@content | //a[contains(@href,".pdf")]/@href')
    url = next((u for u in links if re.fullmatch(re.escape(PDF_PREFIX)+r"[a-zA-Z0-9/_.-]+/"+pub+r"\.pdf",u)),None)
    if not url:
        raise Pending("google_pdf_missing")
    raw = download(url,150_000_000)
    if not raw.startswith(b"%PDF"):
        raise Pending("invalid_pdf")
    with pymupdf.open(stream=raw,filetype="pdf") as pdf:
        google_codes = set(root.xpath('//span[@itemprop="Code"]/text()'))
        codes = ipc_symbols(pdf,pub,google_codes)
        subclasses = sorted({c[:4] for c in codes})
        with database() as db:
            interest = interest_ipc(db)
        if not set(interest).intersection(subclasses):
            return "outside_ipc", codes
        layout = attach_pdf_text(document_layout(page,pub),pdf)
        pages = sheets(pdf,bool(root.xpath('//*[@itemprop="thumbnail"]')))
        title = " ".join((root.xpath('string(//meta[@name="DC.title"]/@content)') or layout["pdf_title"] or "").split())
        apps = fields("applicationNumber")
        applicants = fields("assigneeOriginal")
        if not title or not applicants or len(apps)!=1 or not re.fullmatch(r"US\d{2}/\d{3},\d{3}",apps[0]):
            raise Pending("bibliography_unclear")
        number = re.sub(r"\D","",apps[0])
        filed = root.xpath('string((//time[@itemprop="filingDate"]/@datetime)[1])')
        published = root.xpath('string((//time[@itemprop="publicationDate"]/@datetime)[1])')
        if published != str(row["published_on"]) or not filed:
            raise Pending("dates_unclear")
        abstract = " ".join(root.xpath('string(//section[@itemprop="abstract"]//div[@class="abstract"])').split())
        reference = {"record_url":record_url,"ipc_source":url,"publication_number":pub}
        notice = dict(authority="US",publication_number=pub,kind_code=pub[-2:],published_on=published,
                      application_number=number,filed_on=filed,title=title,abstract=abstract,applicants=applicants,
                      ipc_codes=codes,ipc_subclasses=subclasses,details=reference,source="Google Patents")
        with database() as db:
            db.execute(UPSERT,(Jsonb([notice]),published,published,interest))
            saved = db.execute("""INSERT INTO wiaresearch.patents AS p(authority,application_number,application_number_raw,
                filed_on,first_published_on,disclosed_on,title,abstract,language,applicants,inventors,ipc_codes,
                ipc_subclasses,source,source_records,us_document,specification_url)
                VALUES('US',%s,%s,%s,%s,%s,%s,%s,'en',%s,%s,%s,%s,'Google Patents',%s,%s,%s)
                ON CONFLICT(authority,application_number) DO UPDATE SET source_records=p.source_records||excluded.source_records,
                    ipc_codes=ARRAY(SELECT DISTINCT v FROM unnest(p.ipc_codes||excluded.ipc_codes) v ORDER BY v),
                    ipc_subclasses=ARRAY(SELECT DISTINCT v FROM unnest(p.ipc_subclasses||excluded.ipc_subclasses) v ORDER BY v),
                    first_published_on=least(p.first_published_on,excluded.first_published_on),
                    last_checked_at=now() RETURNING patent_id, specification_url,disclosed_on,us_document IS NULL AS needs_detail""",
                (number,apps[0],filed,published,published,title,abstract,applicants,fields("inventor"),codes,
                 subclasses,Jsonb({pub:reference}),Jsonb(layout),url)).fetchone()
            pid = saved["patent_id"]
            previous_month = saved["disclosed_on"].replace(day=1)
            current_month = row["published_on"].replace(day=1)
            replace_detail = (row["published_on"] < saved["disclosed_on"] or
                              (row["published_on"] == saved["disclosed_on"] and saved["needs_detail"]))
            if replace_detail:
                db.execute("""UPDATE wiaresearch.patents SET disclosed_on=%s,title=%s,abstract=%s,applicants=%s,
                    inventors=%s,us_document=%s,specification_url=%s WHERE patent_id=%s""",
                    (published,title,abstract,applicants,fields("inventor"),Jsonb(layout),url,pid))
            if replace_detail or saved["specification_url"] == url:
                if replace_detail and saved["specification_url"] != url:
                    db.execute("DELETE FROM wiaresearch.patent_figure_sets WHERE patent_id=%s",(pid,))
                db.execute("""INSERT INTO wiaresearch.patent_figure_sets VALUES (%s,%s)
                    ON CONFLICT(patent_id) DO UPDATE SET source_url=excluded.source_url""",(pid,url))
                for ordinal,n in enumerate(pages,1):
                    sheet = pdf[n-1]
                    scale = min(2.5,1800/max(sheet.rect.width,sheet.rect.height))
                    png = sheet.get_pixmap(matrix=pymupdf.Matrix(scale,scale)).tobytes("png")
                    db.execute("""INSERT INTO wiaresearch.patent_figures VALUES (%s,%s,%s,%s,%s)
                        ON CONFLICT(patent_id,ordinal) DO NOTHING""",(pid,ordinal,f"시트 {ordinal}",n,png))
            for month in sorted({previous_month,current_month}):
                db.execute("SELECT wiaresearch.mark_publication_duplicates('US',%s)",(month,))
    return "matched", codes


def one():
    # A lease survives a crash. Publication and figure writes are idempotent on replay.
    with database() as db:
        row = db.execute("""WITH next AS (SELECT publication_number FROM wiaresearch.google_patent_candidates
            WHERE next_check_at<=now() ORDER BY next_check_at,publication_number LIMIT 1 FOR UPDATE SKIP LOCKED)
            UPDATE wiaresearch.google_patent_candidates c SET next_check_at=now()+interval '2 hours', attempts=attempts+1
            FROM next WHERE c.publication_number=next.publication_number RETURNING c.publication_number,c.published_on""").fetchone()
    if not row:
        return 60
    delay = 3
    try:
        state,codes = process(row)
    except HTTPError as e:
        state,codes = f"http_{e.code}",[]
        if e.code in (403,429,503):
            retry = e.headers.get("Retry-After","")
            delay = 1800
            if retry.isdigit():
                delay = max(delay,int(retry))
            elif retry:
                try:
                    delay = max(delay,int(parsedate_to_datetime(retry).timestamp()-time.time()))
                except (ValueError,TypeError):
                    pass
    except Pending as e:
        state,codes = str(e),[]
    except Exception as e:
        log.warning("%s: %s",row["publication_number"],type(e).__name__)
        state,codes = "processing_error",[]
    with database() as db:
        db.execute("""UPDATE wiaresearch.google_patent_candidates SET verification_status=%s,checked_at=now(),
            verified_ipc=%s,next_check_at=CASE WHEN %s IN ('matched','outside_ipc') THEN NULL
              WHEN %s IN ('google_pdf_missing','http_404') THEN now()+interval '7 days'
              ELSE now()+interval '1 day' END WHERE publication_number=%s""",
            (state,codes,state,state,row["publication_number"]))
    return delay


if __name__ == "__main__":
    while True:
        time.sleep(one())
