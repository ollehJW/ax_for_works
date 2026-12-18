"""Mirror Hugging Face's public Daily Papers edition, including its card media."""
import json
import logging
import os
import re
import threading
import time
from http.cookies import CookieError, SimpleCookie
from uuid import UUID
from psycopg.types.json import Jsonb
import store
import subjects
from us_drawing_sheets import render_sheet
import patent_trends
import thumbnails
import admin_stats
import arxiv_search
import daily_media
import paper_reports
from functools import lru_cache
from xml.etree import ElementTree
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit
from urllib.request import Request, urlopen

DATA = Path(os.environ.get("WIARESEARCH_DATA", "/data/wiaresearch/editions"))
SOURCE = "https://huggingface.co/papers"


@lru_cache(maxsize=512)
def pdf_link(paper_id):
    feed = arxiv_search.feed({"id_list": paper_id})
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
        "id": paper["id"], "title": row["title"],
        "media": next((url for item in media if (url := media_url(item))), None),
        "thumbnail": media_url(row.get("thumbnail")),
        "submitter": submitter.get("name"), "avatar": media_url(submitter.get("avatarUrl")),
        "organization": org.get("name"),
        "authors": [a["name"] for a in paper.get("authors", []) if a.get("name")],
        "publishedAt": paper.get("publishedAt"),
        "abstract": paper.get("summary") or row.get("summary"),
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
    with store.database() as db:
        store.save_edition(db, snapshot)
    daily_media.edition_changed.set()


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
    def user(self):
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get("Cookie", ""))
        except CookieError:
            pass
        cookie = cookies.get("ax_platform_session")
        if cookie and 0 < len(cookie.value) <= 256:
            with store.database() as db:
                user = store.session_user(db, cookie.value)
            if user:
                return user["user_id"]
        self.send_error(401)
        return None

    def storage(self, user_id, save=False, remove=False):
        paper_id = dict(parse_qsl(urlsplit(self.path).query)).get("paper_id")
        with store.database() as db:
            if remove:
                if not paper_id:
                    return self.send_error(400)
                db.execute("DELETE FROM wiaresearch.storage WHERE user_id=%s AND paper_id=%s", (user_id,paper_id))
                payload = {"saved":False}
            elif save:
                row = db.execute("""INSERT INTO wiaresearch.storage(user_id,paper_id)
                    SELECT %s,paper_id FROM wiaresearch.papers WHERE paper_id=%s
                    ON CONFLICT DO NOTHING RETURNING paper_id""",(user_id,paper_id)).fetchone()
                if not row and not db.execute("""SELECT 1 FROM wiaresearch.storage
                    WHERE user_id=%s AND paper_id=%s""",(user_id,paper_id)).fetchone():
                    return self.send_error(404)
                payload = {"saved":True}
            elif paper_id:
                payload = {"saved":bool(db.execute("""SELECT 1 FROM wiaresearch.storage
                    WHERE user_id=%s AND paper_id=%s""",(user_id,paper_id)).fetchone())}
            else:
                rows = db.execute("""SELECT p.paper_id AS storage_id,p.title,p.abstract,p.authors,p.organization,
                    p.topic_names,p.published_at::date::text AS published,s.saved_at::text AS saved_at
                    FROM wiaresearch.storage s JOIN wiaresearch.papers p USING(paper_id)
                    WHERE s.user_id=%s ORDER BY s.saved_at DESC,p.paper_id""",(user_id,)).fetchall()
                for p in rows:
                    key = p["storage_id"]
                    p["id"] = None if key.startswith("pwc:") else key
                    if not p["id"]:
                        p["catalogUrl"] = subjects.BASE + "/paper/" + key[4:]
                    p["excerpt"] = p["abstract"]
                reports = db.execute("""SELECT h.paper_id,p.title,
                        to_char(h.requested_at AT TIME ZONE 'Asia/Seoul','YYYY.MM.DD HH24:MI') AS requested_at
                    FROM wiaresearch.paper_report_history h
                    JOIN wiaresearch.paper_report r USING (paper_id)
                    JOIN wiaresearch.papers p USING (paper_id)
                    WHERE h.user_id=%s AND r.status='ready'
                    ORDER BY h.requested_at DESC,h.paper_id""", (user_id,)).fetchall()
                payload = {"papers":rows, "reports":reports}
        self.send_response(200)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Cache-Control","private, no-store")
        self.end_headers()
        self.wfile.write(json.dumps(payload,ensure_ascii=False).encode())

    def report(self, path, user_id, start=False):
        match = re.fullmatch(r"/api/report/(\d{4}\.\d{4,5}(?:v\d+)?|[A-Za-z.-]+/\d{7})(/download)?", unquote(path))
        if not match:
            return self.send_error(404)
        pid, download = match.groups()
        if download:
            if start:
                return self.send_error(405)
            with store.database() as db:
                row = db.execute("SELECT html FROM wiaresearch.paper_report WHERE paper_id=%s AND status='ready'", (pid,)).fetchone()
            if not row:
                return self.send_error(404)
            body = row["html"].encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="WiaResearch-{pid.replace("/", "-")}.html"')
        else:
            status = paper_reports.request_report(pid, start, pdf_link, user_id)
            if start and status in ("generating", "ready"):
                with store.database() as db:
                    if status == "ready":
                        db.execute("INSERT INTO wiaresearch.report_reuse(user_id,paper_id) VALUES (%s,%s)", (user_id,pid))
                    db.execute("""INSERT INTO wiaresearch.paper_report_history (user_id,paper_id)
                        VALUES (%s,%s) ON CONFLICT (user_id,paper_id)
                        DO UPDATE SET requested_at=GREATEST(paper_report_history.requested_at,excluded.requested_at)""",
                        (user_id,pid))
            body = json.dumps({"status": status}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        path = urlsplit(self.path).path
        if path.startswith("/api/report/"):
            user_id = self.user()
            if user_id is not None:
                self.report(path, user_id, start=True)
            return
        if path in ("/api/storage","/api/storage/remove"):
            user_id = self.user()
            if user_id is not None:
                self.storage(user_id, save=path == "/api/storage", remove=path == "/api/storage/remove")
            return
        event = re.fullmatch(r"/api/events/(view|download)/((?:pwc:)?[\w./-]{1,80})", unquote(self.path))
        if not event:
            return self.send_error(404)
        try:
            event_id = UUID(self.headers.get("X-Event-Id", ""))
            search_id = UUID(self.headers["X-Search-Id"]) if self.headers.get("X-Search-Id") else None
        except ValueError:
            return self.send_error(400)
        user_id = self.user()
        if user_id is None:
            return
        kind, paper_id = event.groups()
        with store.database() as db:
            if search_id:
                if not db.execute("SELECT 1 FROM wiaresearch.search_paper WHERE search_id=%s AND user_id=%s",
                                  (search_id,user_id)).fetchone():
                    return self.send_error(404)
                if kind == "view" and not db.execute("SELECT 1 FROM wiaresearch.papers WHERE paper_id=%s",
                                                      (paper_id,)).fetchone():
                    try:
                        paper = arxiv_search.clicked_paper(paper_id)
                    except (OSError, ElementTree.ParseError):
                        return self.send_error(503)
                    if not paper:
                        return self.send_error(404)
                    db.execute("""INSERT INTO wiaresearch.papers(paper_id,title,abstract,authors,published_at,citation_count,topic_names)
                        VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(paper_id) DO NOTHING""",
                        (paper_id,paper["title"],paper["abstract"],paper["authors"],paper["submitted_at"],paper.get("citation_count"),paper.get("topic_names")))
            status = store.record_event(db, kind, user_id, paper_id, event_id)
            if kind == "view" and status == 204:
                source = "search" if search_id else self.headers.get("X-View-Source")
                if source not in ("daily","subjects","storage","search"):
                    source = None
                db.execute("""INSERT INTO wiaresearch.view_paper(event_id,search_id,user_id,paper_id,event_time,source)
                    SELECT event_id,%s,user_id,paper_id,event_time,%s FROM wiaresearch.paper_views
                    WHERE event_id=%s AND user_id=%s AND paper_id=%s ON CONFLICT DO NOTHING""",
                    (search_id,source,event_id,user_id,paper_id))
                viewers = db.execute("""SELECT count(DISTINCT user_id) AS n FROM wiaresearch.view_paper
                    WHERE paper_id=%s""",(paper_id,)).fetchone()["n"]
            elif search_id and status == 204:
                db.execute("""UPDATE wiaresearch.paper_downloads SET search_id=%s
                    WHERE event_id=%s AND user_id=%s AND paper_id=%s AND search_id IS NULL""",
                    (search_id,event_id,user_id,paper_id))
        if kind == "view" and status == 204:
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"viewers":viewers}).encode())
            return
        self.send_response(status)
        self.end_headers()

    def do_GET(self):
        user_id = self.user()
        if user_id is None:
            return
        path = urlsplit(self.path).path
        if path.startswith("/api/admin/"):
            params = dict(parse_qsl(urlsplit(self.path).query))
            days = params.get("days", "7")
            try:
                with store.database() as db:
                    rows = admin_stats.read(db, user_id, path.removeprefix("/api/admin/"), days, params.get("kind","all"), params.get("page","1"))
            except PermissionError:
                return self.send_error(403)
            except ValueError:
                return self.send_error(400)
            body = json.dumps(rows, default=str).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "private, no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if path.startswith("/api/report/"):
            return self.report(path, user_id)
        if path == "/api/storage":
            return self.storage(user_id)
        if path == "/api/arxiv-search":
            try:
                params = dict(parse_qsl(urlsplit(self.path).query))
                search_id = UUID(params.pop("search_id")) if "search_id" in params else None
                conditions = {k:params[k] for k in ("title","abstract","author","journal","category","start","end") if params.get(k)}
                arxiv_search.query(conditions)
                if search_id:
                    with store.database() as db:
                        db.execute("""INSERT INTO wiaresearch.search_paper(search_id,user_id,conditions)
                            VALUES (%s,%s,%s) ON CONFLICT DO NOTHING""",(search_id,user_id,Jsonb(conditions)))
                data = arxiv_search.search(params)
            except ValueError as exc:
                self.send_response(400)
                data = {"error": str(exc)}
            except (OSError, ElementTree.ParseError):
                self.send_response(503)
                data = {"error": "arXiv 검색에 연결하지 못했습니다. 잠시 후 다시 시도하세요."}
            else:
                self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(data, ensure_ascii=False).encode())
            return
        daily_asset = re.fullmatch(r"/api/daily-media/([\w./-]{1,80})/(media|thumbnail)", unquote(path))
        if daily_asset:
            paper_id, kind = daily_asset.groups()
            with store.database() as db:
                row = db.execute("""
                    SELECT p.media, p.thumbnail, f.file_name, f.byte_size, f.content_type
                    FROM wiaresearch.papers p LEFT JOIN wiaresearch.daily_media_files f
                    ON f.source_url=CASE WHEN %s='media' THEN p.media ELSE p.thumbnail END
                    WHERE paper_id=%s AND EXISTS (
                        SELECT 1 FROM wiaresearch.recent_trending WHERE paper_id=%s
                    )
                """, (kind, paper_id, paper_id)).fetchone()
            url = media_url(row[kind]) if row else None
            if not url:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"url": url, "file": row["file_name"], "size": row["byte_size"],
                                         "type": row["content_type"]}).encode())
            return
        figure = re.fullmatch(r"/api/patent-figures/(\d{1,18})(?:/(thumbnail|\d{1,6}))?", path)
        if figure:
            patent_id, part = figure.groups()
            with store.database() as db:
                if part is None:
                    rows = db.execute("""SELECT ordinal,label,page_number FROM wiaresearch.patent_figures
                        WHERE patent_id=%s ORDER BY ordinal""", (patent_id,)).fetchall()
                    body, content_type = json.dumps(rows).encode(), "application/json"
                else:
                    if part == "thumbnail":
                        image = db.execute("""SELECT i.thumbnail AS image_data
                            FROM wiaresearch.patent_trend_entries p JOIN wiaresearch.us_drawing_imports i
                            ON i.publication_number=p.html_publication WHERE p.patent_id=%s""", (patent_id,)).fetchone()
                    else:
                        image = db.execute("""SELECT f.image_data,f.page_number,i.publication_number,i.sheet_count
                            FROM wiaresearch.patent_figures f
                            LEFT JOIN wiaresearch.patent_trend_entries p USING(patent_id)
                            LEFT JOIN wiaresearch.us_drawing_imports i ON i.publication_number=p.html_publication
                            WHERE f.patent_id=%s AND f.ordinal=%s""", (patent_id,part)).fetchone()
                    if not image or not (image["image_data"] or image.get("publication_number")):
                        return self.send_error(404)
                    body, content_type = image["image_data"], "image/png"
            if body is None:
                try:
                    body = render_sheet(image["publication_number"], image["page_number"], int(part), image["sheet_count"])
                except Exception:
                    logging.exception("USPTO drawing unavailable for patent %s", patent_id)
                    return self.send_error(502, "USPTO drawing temporarily unavailable")
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        thumbnail = re.fullmatch(r"/api/thumbnails/([\w./-]{1,80})", unquote(path))
        if thumbnail:
            with store.database() as db:
                image = db.execute("""
                    SELECT content_type, image_data FROM wiaresearch.paper_thumbnails WHERE paper_id=%s
                """, (thumbnail.group(1),)).fetchone()
            if not image:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", image["content_type"])
            self.send_header("Content-Length", str(len(image["image_data"])))
            self.send_header("Cache-Control", "private, max-age=3600")
            self.end_headers()
            self.wfile.write(image["image_data"])
            return
        subject = re.fullmatch(r"/api/subjects/([a-z0-9-]+)/(papers|benchmarks|detail)", path)
        if path in ("/api/subjects", "/api/patent-trends") or subject:
            try:
                params = dict(parse_qsl(urlsplit(self.path).query))
                if path == "/api/patent-trends":
                    data = (patent_trends.specification(int(params["id"])) if "id" in params
                            else patent_trends.dashboard(params))
                elif not subject:
                    data = subjects.list_subjects()
                elif subject.group(2) == "detail":
                    data = subjects.detail(subject.group(1),params.get("id",""))
                else:
                    data = subjects.fetch_page(*subject.groups(),params)
            except KeyError:
                return self.send_error(404)
            except ValueError:
                return self.send_error(400)
            except OSError:
                return self.send_error(503, "Research catalog temporarily unavailable")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(data, ensure_ascii=False).encode())
            return
        download = re.fullmatch(r"/api/pdf/(?:\d{4}-\d{2}-\d{2}/)?(\d{4}\.\d{4,5}(?:v\d+)?|[A-Za-z.-]+/\d{7})", unquote(path))
        if download:
            paper_id = download.group(1)
            with store.database() as db:
                exists = db.execute("SELECT 1 FROM wiaresearch.papers WHERE paper_id=%s", (paper_id,)).fetchone()
            if not exists:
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
        if path == "/api/papers":
            day = None
        elif re.fullmatch(r"/api/papers/[0-9]{4}-[0-9]{2}-[0-9]{2}", path):
            day = path[12:]
        else:
            self.send_error(404)
            return
        snapshot = store.edition(day)
        if not snapshot:
            return self.send_error(404 if day else 503)
        body = json.dumps(snapshot, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    store.migrate(DATA)
    arxiv_search.sync_categories()
    threading.Thread(target=refresh, daemon=True).start()
    threading.Thread(target=daily_media.schedule_cleanup, daemon=True).start()
    threading.Thread(target=daily_media.refresh, daemon=True).start()
    threading.Thread(target=thumbnails.refresh, daemon=True).start()
    threading.Thread(target=subjects.refresh, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", int(os.getenv("BACKEND_PORT", "1019"))), Handler).serve_forever()
