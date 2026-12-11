"""Collect publication lists, then filter all Hyundai Wia IPC subclasses in one pass.

Run with the WiaResearch backend interpreter. Use --kipris for Korean open
publications and --ops for US/WO, or pass DOCDB bibliographic XML/ZIP files.
"""
import argparse
import base64
import io
import json
import time
from datetime import date, timedelta
from itertools import islice
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlencode
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from psycopg.types.json import Jsonb
from store import database

IPC = """B21D B21F B21K B22D B23B B23C B23F B23K B23P B23Q B24B B25B B25J
B60B B60G B60H B60K B60L B60T B60W B62B B62D B65D B65G B66C B66F C21D C23C E04H
F01M F01N F01P F02B F02D F02F F02M F04B F04C F04D F16C F16D F16F F16H F16J F16K F16N
F25B F28D F28F F28G G01B G01C G01F G01H G01K G01L G01M G01N G01P G01R G01S
G05B G05D G06F G06K G06N G06Q G06T G06V G08G G10K H01M H02K H02M H02P H04N H05K""".split()
UPSERT = """
WITH records AS (
    SELECT DISTINCT ON (authority,publication_number,kind_code) *
    FROM jsonb_to_recordset(%s) AS r(authority text,publication_number text,kind_code text,
        published_on date,application_number text,filed_on date,title text,abstract text,
        applicants text[],ipc_codes text[],ipc_subclasses text[],details jsonb,source text)
    WHERE published_on BETWEEN %s AND %s AND ipc_subclasses && %s::text[]
    ORDER BY authority,publication_number,kind_code
)
INSERT INTO wiaresearch.patent_publications AS old
(authority,publication_number,kind_code,published_on,application_number,filed_on,title,abstract,
 applicants,ipc_codes,ipc_subclasses,details,source)
SELECT * FROM records
ON CONFLICT (authority,publication_number,kind_code) DO UPDATE SET
 published_on=excluded.published_on,application_number=coalesce(excluded.application_number,old.application_number),
 filed_on=coalesce(excluded.filed_on,old.filed_on),title=coalesce(excluded.title,old.title),
 abstract=coalesce(excluded.abstract,old.abstract),
 applicants=CASE WHEN cardinality(excluded.applicants)>0 THEN excluded.applicants ELSE old.applicants END,
 ipc_codes=excluded.ipc_codes,ipc_subclasses=excluded.ipc_subclasses,
 details=old.details||excluded.details,source=excluded.source
"""


def ipc_fields(values):
    # DOCDB fixed-width symbols may include dates and attributes after the subgroup.
    codes = set()
    for value in values:
        match = re.match(r"^([A-H]\s*\d{2}\s*[A-Z])\s*(\d+\s*/\s*\d+)", value.upper().strip())
        if match:
            codes.add(" ".join(re.sub(r"\s+", "", group) for group in match.groups()))
    return {"ipc_codes": sorted(codes), "ipc_subclasses": sorted({c[:4] for c in codes})}


def iso_date(value):
    digits = re.sub(r"\D", "", value or "")[:8]
    return date.fromisoformat(digits).isoformat() if digits and digits != "00000000" else None


def field(node, path):
    return (node.findtext(path) or "").strip()


def weekly_kr(start, end, key):
    day = start
    while day <= end:
        last = min(day + timedelta(days=6), end)
        seen = set()
        expected = None
        page = 1
        while True:
            params = {"openDate":f"{day:%Y%m%d}~{last:%Y%m%d}", "patent":"true","utility":"false",
                      "pageNo":page,"numOfRows":500,"sortSpec":"OPD","ServiceKey":key}
            url = "https://plus.kipris.or.kr/kipo-api/kipi/patUtiModInfoSearchSevice/getAdvancedSearch?"
            with urlopen(url + urlencode(params), timeout=90) as resp:
                root = ET.parse(resp).getroot()
            if field(root,"header/resultCode") != "00":
                raise RuntimeError("KIPRISPlus rejected request: " + field(root,"header/resultCode"))
            total = int(field(root,".//totalCount"))
            items = root.findall(".//items/item")
            if expected is not None and expected != total:
                raise RuntimeError(f"KIPRIS results changed during pagination for {day}; retry range")
            expected = total
            if not items and len(seen) < total:
                raise RuntimeError(f"Incomplete KIPRIS page {page} for {day}")
            for item in items:
                row = {el.tag:(el.text or "").strip() for el in item}
                number = row["openNumber"].replace("-", "")
                if not number.isdigit() or not iso_date(row["openDate"]):
                    raise ValueError("Invalid Korean publication number or open date")
                if number in seen:
                    raise RuntimeError(f"Duplicate publication in KIPRIS pagination for {day}")
                seen.add(number)
                yield dict(authority="KR",publication_number=number,kind_code="A",
                           published_on=iso_date(row["openDate"]),filed_on=iso_date(row.get("applicationDate")),
                           application_number=row.get("applicationNumber"),title=row.get("inventionTitle"),
                           abstract=row.get("astrtCont"),applicants=[v.strip() for v in row.get("applicantName","").split("|") if v.strip()],
                           **ipc_fields(row.get("ipcNumber","").split("|")),source="KIPRISPlus",details={
                               k:v for k,v in row.items() if v and k in ("drawing","bigDrawing","registerStatus",
                                   "registerNumber","registerDate","publicationDate","publicationNumber")})
            if len(seen) > total:
                raise RuntimeError("KIPRIS count does not match returned publications")
            if len(seen) == total:
                break
            page += 1
        day = last + timedelta(days=1)


def docdb_rows(stream):
    stack = []
    documents = 0
    for event, node in ET.iterparse(stream, events=("start","end")):
        if event == "start":
            node.tag = node.tag.rsplit("}",1)[-1]
            stack.append(node)
            continue
        if node.tag == "exchange-document":
            documents += 1
            country, kind = node.get("country"), node.get("kind","")
            if country in {"KR","WO","US"} and kind.startswith("A"):
                bib = node.find("bibliographic-data")
                pub = None if bib is None else bib.find("publication-reference/document-id")
                if pub is None:
                    raise ValueError("Missing DOCDB publication reference")
                app = bib.find("application-reference/document-id")
                titles = bib.findall("invention-title")
                abstracts = node.findall("abstract")
                codes = []
                for entry in bib.findall("classifications-ipcr/classification-ipcr"):
                    symbol = field(entry,"text")
                    if not symbol and field(entry,"subgroup"):
                        symbol = "".join(field(entry,k) for k in ("section","class","subclass","main-group")) + "/" + field(entry,"subgroup")
                    codes.append(symbol)
                codes += [el.text or "" for el in bib.findall("classification-ipc/main-classification")]
                codes += [el.text or "" for el in bib.findall("classification-ipc/further-classification")]
                number = field(pub,"doc-number")
                # DOCDB KR serials often omit the domestic patent-type prefix.
                if country == "US" and len(number) == 10 and number.isdigit():
                    number = number[:4] + "0" + number[4:]
                if country == "KR" and len(number) == 11 and number.isdigit():
                    number = "10" + number
                if not number or not field(pub,"date"):
                    raise ValueError("Incomplete DOCDB publication identity")
                yield dict(authority=country,publication_number=number,kind_code=kind,
                           published_on=iso_date(field(pub,"date")),
                           application_number=field(app,"doc-number") if app is not None else None,
                           filed_on=iso_date(field(app,"date")) if app is not None else None,
                           title=preferred_text(titles),abstract=preferred_text(abstracts),
                           applicants=sorted({n.text.strip() for n in bib.findall("parties/applicants/applicant/applicant-name/name") if n.text}),
                           **ipc_fields(codes),source="DOCDB",details={})
            if len(stack)>1:
                stack[-2].remove(node)
            node.clear()
        stack.pop()
    if documents == 0:
        raise ValueError("No DOCDB exchange documents in input")


def preferred_text(nodes):
    for lang in ("ko","en",None):
        for node in nodes:
            if lang is None or node.get("lang")==lang:
                return " ".join(" ".join(node.itertext()).split()) or None


class OpsSearch:
    base = "https://ops.epo.org/3.2/rest-services/published-data/search/biblio"

    def __init__(self, consumer, secret):
        self.auth = base64.b64encode(f"{consumer}:{secret}".encode()).decode()
        self.token = None
        self.expires = self.next_call = 0

    def search(self, query, offset):
        # OPS allows at most 2,000 hits per search and 100 per page.
        for attempt in range(4):
            time.sleep(max(0, self.next_call-time.monotonic()))
            if time.monotonic() >= self.expires:
                token_request = Request("https://ops.epo.org/3.2/auth/accesstoken",
                    data=b"grant_type=client_credentials", headers={"Authorization":"Basic "+self.auth})
                with urlopen(token_request, timeout=30) as response:
                    payload = json.load(response)
                self.token = payload["access_token"]
                self.expires = time.monotonic()+int(payload["expires_in"])-30
            request = Request(self.base+"?"+urlencode({"q":query,"Range":f"{offset}-{offset+99}"}),
                              headers={"Authorization":"Bearer "+self.token,"Accept":"application/xml"})
            self.next_call = time.monotonic()+6.1
            try:
                with urlopen(request, timeout=90) as response:
                    data = response.read()
                break
            except HTTPError as error:
                if error.code == 404 and b"CLIENT.NoResults" in error.read():
                    return 0, []
                if error.code not in (429,502,503,504) or attempt==3:
                    raise
                self.next_call = time.monotonic()+max(30*(attempt+1),int(error.headers.get("Retry-After","0")))
        root = ET.fromstring(data)
        result = root.find(".//{*}biblio-search")
        if result is None:
            raise ValueError("Missing OPS search results")
        total = int(result.attrib["total-result-count"])
        documents = root.findall(".//{*}exchange-document")
        if 0 < total <= 2000 and len(documents) != min(100,total-offset+1):
            raise ValueError("Incomplete OPS result page")
        return total, data

    def rows(self, country, start, end, prefix=""):
        number = country+prefix+"*" if prefix else country
        query = f'pn={number} and pd within "{start:%Y%m%d} {end:%Y%m%d}"'
        total, data = self.search(query, 1)
        if total > 2000:
            if start < end:
                middle = start+(end-start)//2
                yield from self.rows(country,start,middle)
                yield from self.rows(country,middle+timedelta(days=1),end)
            else:
                # US and WO application publications have year-prefixed numbers.
                prefix = prefix or str(start.year)
                if len(prefix)>=11:
                    raise ValueError("Cannot partition oversized OPS result")
                for digit in "0123456789":
                    yield from self.rows(country,start,end,prefix+digit)
            return
        for offset in range(1,total+1,100):
            if offset>1:
                observed,data = self.search(query,offset)
                if observed != total:
                    raise RuntimeError("OPS results changed during pagination; retry this range")
            for row in docdb_rows(io.BytesIO(data)):
                if row["authority"] == country:
                    row["source"] = "EPO OPS"
                    yield row


def from_file(path):
    if path.suffix.lower()==".zip":
        with ZipFile(path) as archive:
            names = [n for n in archive.namelist() if n.lower().endswith(".xml")]
            if not names:
                raise ValueError("Archive contains no XML")
            for name in names:
                with archive.open(name) as stream:
                    yield from docdb_rows(stream)
    else:
        with path.open("rb") as stream:
            yield from docdb_rows(stream)


def collect(db, rows, start, end):
    read = written = 0
    while batch := list(islice(rows,500)):
        for record in batch:
            if record["authority"] == "US":
                compact = re.sub(r"[\s/-]", "", record["publication_number"]).upper()
                match = re.fullmatch(r"(?:US)?(\d{11})(A\d)?", compact)
                kind = record["kind_code"].upper()
                if match and re.fullmatch(r"A\d", kind):
                    if match[2] and match[2] != kind:
                        raise ValueError("Conflicting publication kind code")
                    record.update(publication_number="US"+match[1]+kind, kind_code=kind)
        with db.transaction():
            written += db.execute(UPSERT,(Jsonb(batch),start,end,IPC)).rowcount
        read += len(batch)
    print(f"Read {read} application publications; matched/upserted {written}.", flush=True)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start",type=date.fromisoformat,required=True)
    parser.add_argument("--end",type=date.fromisoformat,required=True)
    parser.add_argument("--ops",action="store_true")
    parser.add_argument("--kipris",action="store_true")
    parser.add_argument("docdb",nargs="*",type=Path)
    args=parser.parse_args()
    if args.end<args.start or not (args.kipris or args.ops or args.docdb):
        parser.error("Supply a valid inclusive range and a collection source")
    with database() as db:
        db.autocommit=True
        for path in args.docdb:
            collect(db,from_file(path),args.start,args.end)
        missing = []
        if args.kipris:
            if not os.getenv("KIPRIS_SERVICE_KEY"):
                missing.append("KIPRIS_SERVICE_KEY")
            else:
                collect(db,weekly_kr(args.start,args.end,os.environ["KIPRIS_SERVICE_KEY"]),args.start,args.end)
        if args.ops:
            if os.getenv("EPO_CONSUMER_KEY") and os.getenv("EPO_CONSUMER_SECRET"):
                ops = OpsSearch(os.environ["EPO_CONSUMER_KEY"],os.environ["EPO_CONSUMER_SECRET"])
                for country in ("US","WO"):
                    collect(db,ops.rows(country,args.start,args.end),args.start,args.end)
            else:
                missing.append("EPO_CONSUMER_KEY/EPO_CONSUMER_SECRET")
        if missing:
            sys.exit("Missing collection credentials: "+", ".join(missing))
