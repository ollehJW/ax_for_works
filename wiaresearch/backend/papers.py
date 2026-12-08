"""Mirror Hugging Face's public Daily Papers edition, including its card media."""
import json
import logging
import os
import re
import threading
import time
from functools import lru_cache
from xml.etree import ElementTree
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

DATA = Path(os.environ.get("WIARESEARCH_DATA", "/data/wiaresearch/editions"))
SOURCE = "https://huggingface.co/papers"
query_lock = threading.Lock()
last_query = 0.0


@lru_cache(maxsize=512)
def pdf_link(paper_id):
    global last_query
    with query_lock:
        wait = 3 - (time.monotonic() - last_query)
        if wait > 0:
            time.sleep(wait)
        last_query = time.monotonic()
        with urlopen("https://export.arxiv.org/api/query?id_list=" + paper_id, timeout=12) as reply:
            feed = ElementTree.parse(reply)
    for link in feed.findall(".//{*}entry/{*}link[@title='pdf']"):
        url = urlsplit(link.get("href", ""))
        if url.hostname == "arxiv.org" and re.fullmatch(
            "/pdf/" + re.escape(paper_id) + r"(?:v\d+)?(?:\.pdf)?", url.path
        ):
            return "https://arxiv.org" + url.path
    raise ValueError("No matching arXiv PDF")


class EditionParser(HTMLParser):
    edition = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if attributes.get("data-target") == "DailyPapers":
            self.edition = json.loads(attributes["data-props"])


def media_url(value):
    if isinstance(value, str):
        url = urlsplit(value)
        if url.scheme == "https" and url.hostname and (
            url.hostname == "huggingface.co" or url.hostname.endswith(".huggingface.co")
        ):
            return value
    return None


def card(row):
    paper = row["paper"]
    submitter = row.get("submittedBy") or {}
    org = row.get("organization") or {}
    media = row.get("mediaUrls") or paper.get("mediaUrls") or []
    return {
        "id": paper["id"], "title": row["title"], "votes": paper.get("upvotes", 0),
        "media": next((url for item in media if (url := media_url(item))), None),
        "thumbnail": media_url(row.get("thumbnail")),
        "submitter": submitter.get("name"), "avatar": media_url(submitter.get("avatarUrl")),
        "organization": org.get("name"), "comments": row.get("numComments", 0),
        "stars": paper.get("githubStars"),
        "abstract": paper.get("summary") or row.get("summary"),
        "shortSummary": paper.get("ai_summary"),
    }


def sync():
    request = Request(SOURCE, headers={"User-Agent": "WiaResearch/1.0 (Daily Papers)"})
    with urlopen(request, timeout=30) as response:
        parser = EditionParser()
        parser.feed(response.read().decode("utf-8"))
    edition = parser.edition
    day = date.fromisoformat(edition["dateString"]).isoformat()
    cards = [card(row) for row in edition["dailyPapers"]]
    if not cards:
        raise ValueError("Empty edition")
    snapshot = {"date": day, "collectedAt": datetime.now(timezone.utc).isoformat(), "papers": cards}
    temporary = DATA / "edition.tmp"
    temporary.write_text(json.dumps(snapshot, ensure_ascii=False), encoding="utf-8")
    temporary.replace(DATA / (day + ".json"))


def refresh():
    while True:
        try:
            sync()
            delay = 3600
        except Exception:
            logging.exception("Daily Papers refresh failed")
            delay = 300
        threading.Event().wait(delay)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        download = re.fullmatch(r"/api/pdf/(\d{4}-\d{2}-\d{2})/(\d{4}\.\d{4,5}(?:v\d+)?)", path)
        if download:
            day, paper_id = download.groups()
            edition = DATA / (day + ".json")
            if not edition.is_file() or not any(p["id"] == paper_id for p in json.loads(edition.read_text())["papers"]):
                self.send_error(404)
                return
            try:
                url = pdf_link(paper_id)
            except (OSError, ValueError, ElementTree.ParseError):
                self.send_error(502, "arXiv PDF lookup failed")
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"url": url}).encode())
            return
        days = sorted((p.stem for p in DATA.glob("????-??-??.json")), reverse=True)
        if path == "/api/papers" and not days:
            self.send_error(503, "Awaiting first edition")
            return
        if path == "/api/papers":
            day = days[0]
        elif re.fullmatch(r"/api/papers/[0-9]{4}-[0-9]{2}-[0-9]{2}", path) and path[12:] in days:
            day = path[12:]
        else:
            self.send_error(404)
            return
        snapshot = json.loads((DATA / (day + ".json")).read_text())
        body = json.dumps({**snapshot, "dates": days}, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    DATA.mkdir(parents=True, exist_ok=True)
    threading.Thread(target=refresh, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", int(os.getenv("BACKEND_PORT", "1019"))), Handler).serve_forever()
