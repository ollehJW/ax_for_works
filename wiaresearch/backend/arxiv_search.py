"""Fielded searches against the arXiv Atom API and its official subject taxonomy."""
from functools import lru_cache
from http.client import HTTPException
import json
import re
import threading
import time
from datetime import date, datetime, time as clock_time, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from collections import OrderedDict
from store import database

# Source: https://arxiv.org/category_taxonomy
groups = json.loads((Path(__file__).resolve().parents[1] / "frontend/arxiv-categories.json").read_text())
categories = {}
for group in groups:
    grouped = []
    for archive in group["archives"]:
        codes = [code for code, _ in archive["categories"]]
        categories["archive/" + archive["id"]] = codes
        for code in codes:
            categories["category/" + code] = [code]
        grouped.extend(codes)
    categories["group/" + group["id"]] = grouped

def sync_categories():
    descriptions = json.loads(Path(__file__).with_name("arxiv-category-descriptions.json").read_text())
    rows = [(code, name, descriptions[code], group["id"], group["name"], archive["id"], archive["name"])
            for group in groups for archive in group["archives"] for code,name in archive["categories"]]
    with database() as db, db.cursor() as cur:
        cur.executemany("""
            INSERT INTO wiaresearch.arxiv_categories AS c
                (code,name,description,group_id,group_name,archive_id,archive_name) VALUES (%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(code) DO UPDATE SET (name,description,group_id,group_name,archive_id,archive_name)=
                (excluded.name,excluded.description,excluded.group_id,excluded.group_name,excluded.archive_id,excluded.archive_name)
            WHERE c IS DISTINCT FROM excluded
        """, rows)


_lock = threading.Lock()
_last = 0.0
PAGE_SIZE = 20


def feed(params):
    global _last
    if not _lock.acquire(timeout=5):
        raise OSError("arXiv is busy")
    try:
        time.sleep(max(0, 3 - (time.monotonic() - _last)))
        _last = time.monotonic()
        request = Request("https://export.arxiv.org/api/query?" + urlencode(params),
                          headers={"User-Agent": "WiaResearch/1.0"})
        with urlopen(request, timeout=15) as response:
            return ElementTree.parse(response)
    finally:
        _lock.release()


def query(params):
    clauses = []
    for field, prefix in (("title","ti"), ("abstract","abs"), ("author","au"), ("journal","jr")):
        value = " ".join(params.get(field, "").split())
        if value:
            if len(value) > 250:
                raise ValueError("검색어는 항목당 250자까지 입력할 수 있습니다.")
            literal = value.replace("\\", "\\\\").replace('"', '\\"')
            clauses.append(f'{prefix}:"{literal}"')
    if key := params.get("category"):
        if key not in categories:
            raise ValueError("등록된 연구 분야를 선택하세요.")
        clauses.append("(" + " OR ".join("cat:" + c for c in categories[key]) + ")")
    if params.get("start") or params.get("end"):
        kst = timezone(timedelta(hours=9))
        first = date.fromisoformat(params.get("start") or "1991-01-01")
        last = date.fromisoformat(params.get("end") or datetime.now(kst).date().isoformat())
        if first > last or first.year < 2:
            raise ValueError("제출 기간을 확인하세요.")
        start = datetime.combine(first, clock_time.min, kst).astimezone(timezone.utc)
        end = datetime.combine(last, clock_time(23,59), kst).astimezone(timezone.utc)
        clauses.append(f"submittedDate:[{start:%Y%m%d%H%M} TO {end:%Y%m%d%H%M}]")
    if not clauses:
        raise ValueError("검색 조건을 하나 이상 입력하세요.")
    return " AND ".join(clauses)


# Cache result windows briefly so moving between pages retains the same order.
WINDOW = 100
_seen = OrderedDict()
_seen_lock = threading.Lock()


def parse_entries(result):
    with database() as db:
        names = {r["code"]:r for r in db.execute("SELECT code,name,description FROM wiaresearch.arxiv_categories")}
    papers = []
    for entry in result.findall("{*}entry"):
        identifier = urlsplit(entry.findtext("{*}id", "")).path.removeprefix("/abs/")
        pid = re.sub(r"v\d+$", "", identifier)
        if not re.fullmatch(r"(?:\d{4}\.\d{4,5}|[A-Za-z.\-]+/\d{7})", pid):
            raise OSError("Unexpected arXiv result")
        abstract = " ".join(entry.findtext("{*}summary", "").split())
        tags = [names[c.get("term")] for c in entry.findall("{*}category") if c.get("term") in names]
        papers.append({"id":pid, "title":" ".join(entry.findtext("{*}title", "").split()),
                       "abstract":abstract, "excerpt":abstract,
                       "authors":[a.text for a in entry.findall("{*}author/{*}name")],
                       "published":entry.findtext("{*}published", "")[:10],
                       "submitted_at":entry.findtext("{*}published", ""),
                       "topic_names":[t["name"] for t in tags],
                       "topic_descriptions":{t["name"]:t["description"] for t in tags}})
    return papers


def citation_counts(papers):
    identifiers = "|".join("10.48550/arxiv." + p["id"] for p in papers)
    params = {"filter": "doi:" + identifiers, "select":"doi,cited_by_count", "per_page":len(papers)}
    url = "https://api.openalex.org/works?" + urlencode(params)
    try:
        with urlopen(Request(url, headers={"User-Agent":"WiaResearch/1.0"}), timeout=5) as response:
            rows = json.load(response)["results"]
        return {r["doi"].lower().split("/arxiv.",1)[1]:r["cited_by_count"] for r in rows
                if "/arxiv." in (r.get("doi") or "").lower() and isinstance(r.get("cited_by_count"),int)}
    except (OSError, HTTPException, ValueError, KeyError):
        return {}


@lru_cache(maxsize=64)
def result_window(expression, offset, bucket):
    result = feed({"search_query":expression, "start":offset, "max_results":WINDOW,
                   "sortBy":"submittedDate", "sortOrder":"descending"})
    total = result.findtext("{*}totalResults")
    if total is None:
        raise OSError("Invalid arXiv response")
    papers = parse_entries(result)
    counts = citation_counts(papers) if papers else {}
    for p in papers:
        p["citation_count"] = counts.get(p["id"].lower())
    ranked = bool(counts) and int(total) == len(papers) and offset == 0
    if ranked:
        papers.sort(key=lambda p: p["citation_count"] if p["citation_count"] is not None else -1, reverse=True)
    with _seen_lock:
        for p in papers:
            _seen[p["id"]] = p
            _seen.move_to_end(p["id"])
        while len(_seen) > 6400:
            _seen.popitem(last=False)
    return int(total), papers, ranked


def clicked_paper(pid):
    with _seen_lock:
        paper = _seen.get(pid)
    if paper is None:
        entries = parse_entries(feed({"id_list":pid}))
        paper = next((p for p in entries if p["id"]==pid),None)
    return paper


def search(params):
    page = int(params.get("page", "1"))
    if not 1 <= page <= 500:
        raise ValueError("조회 가능한 페이지 범위를 벗어났습니다.")
    offset = (page-1)*PAGE_SIZE
    window = offset // WINDOW * WINDOW
    count, papers, ranked = result_window(query(params), window, int(time.time()//600))
    start = offset-window
    rows = papers[start:start+PAGE_SIZE]
    return {"count":count,"papers":rows,"order":"citations" if ranked else "submitted",
            "next":bool(rows) and page<500 and offset+len(rows)<count}
