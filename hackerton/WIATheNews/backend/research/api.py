"""Research API for the same SQLite workspace as the newsletter studio."""
import json
import re
import time
import os
from datetime import date, timedelta
from threading import Thread
from urllib.parse import urlencode
from urllib.request import Request as URLRequest, urlopen

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from backend.core.auth import database
from . import arxiv, reports, media
from .catalog import GROUPS, TASKS, paper_query

router=APIRouter(prefix="/research/api")
router.include_router(media.router)
ID=re.compile(r"(?:\d{4}\.\d{4,5}|[a-zA-Z.-]+/\d{7})(?:v\d+)?")
PWC="https://paperswithcode.co/api/v1/"


def init_research():
    with database() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS research_media(url TEXT PRIMARY KEY,mime TEXT,body BLOB,edition TEXT);
        CREATE TABLE IF NOT EXISTS research_cache(key TEXT PRIMARY KEY,data TEXT NOT NULL,updated REAL);
        CREATE TABLE IF NOT EXISTS research_papers(id TEXT PRIMARY KEY,data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS research_saved(id TEXT PRIMARY KEY REFERENCES research_papers(id),created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS research_events(id TEXT PRIMARY KEY,kind TEXT,paper_id TEXT,source TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS research_searches(id TEXT PRIMARY KEY,criteria TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS research_reports(paper_id TEXT PRIMARY KEY REFERENCES research_papers(id),title TEXT,status TEXT,html TEXT,
           input_tokens INTEGER,output_tokens INTEGER,requested_at TEXT DEFAULT CURRENT_TIMESTAMP);
        UPDATE research_reports SET status='failed' WHERE status='generating';
        """)


def cached(url, ttl=21600):
    with database() as db:
        row=db.execute("SELECT * FROM research_cache WHERE key=?",(url,)).fetchone()
    if row and time.time()-row["updated"]<ttl:
        return json.loads(row["data"])
    try:
        with urlopen(URLRequest(url,headers={"User-Agent":"WIATheNews/1.0"}),timeout=15) as resp:
            data=json.load(resp)
    except (OSError,ValueError) as exc:
        if row:
            return json.loads(row["data"])
        raise HTTPException(502,"외부 논문 서비스에 연결하지 못했습니다.") from exc
    with database() as db:
        db.execute("INSERT OR REPLACE INTO research_cache VALUES (?,?,?)",(url,json.dumps(data,ensure_ascii=False),time.time()))
    return data


def remember(items):
    with database() as db:
        for p in items:
            pid=p.get("id") or p.get("storage_id")
            if not pid:
                continue
            old=db.execute("SELECT data FROM research_papers WHERE id=?",(pid,)).fetchone()
            merged=json.loads(old[0]) if old else {}
            merged.update({k:v for k,v in p.items() if v is not None})
            db.execute("INSERT OR REPLACE INTO research_papers VALUES (?,?)",(pid,json.dumps(merged,ensure_ascii=False)))


@router.get("/papers")
@router.get("/papers/{day}")
def daily(day:str|None=None):
    url="https://huggingface.co/api/daily_papers"
    latest=cached(url,3600)
    latest_day=max((p["paper"]["submittedOnDailyAt"][:10] for p in latest if p["paper"].get("submittedOnDailyAt")), default=date.today().isoformat())
    last=date.fromisoformat(latest_day)
    dates=[(last-timedelta(days=i)).isoformat() for i in range(7)]
    if day and day not in dates:
        raise HTTPException(400,"최근 7일 중 선택하세요.")
    chosen=day or latest_day
    rows=latest if chosen==latest_day else cached(url+"?date="+chosen,3600)
    items=[]
    for row in rows:
        paper=row["paper"]
        urls=row.get("mediaUrls") or paper.get("mediaUrls") or []
        items.append(dict(id=paper["id"],edition=chosen,title=row["title"],abstract=paper.get("summary"),thumbnail=row.get("thumbnail"),
            media=next(iter(urls),None),publishedAt=paper.get("publishedAt"),authors=[a["name"] for a in paper.get("authors",[])],
            organization=(row.get("organization") or {}).get("name")))
    remember(items)
    return {"date":chosen,"dates":dates,"papers":items}


@router.get("/arxiv-search")
def search(request:Request):
    params=dict(request.query_params)
    try:
        result=arxiv.search(params)
    except ValueError as exc:
        raise HTTPException(400,str(exc)) from exc
    except OSError as exc:
        raise HTTPException(502,"arXiv 응답을 받지 못했습니다.") from exc
    remember(result["papers"])
    with database() as db:
        db.execute("INSERT OR IGNORE INTO research_searches(id,criteria) VALUES (?,?)",(params.get("search_id"),json.dumps(params,ensure_ascii=False)))
    return result


@router.get("/subjects")
def subjects():
    rows=[]
    available={}
    page=1
    while page:
        batch=cached(PWC+"tasks/?"+urlencode({"page":page,"page_size":100}))
        available.update({r["slug"]:r for r in batch["results"]})
        page=batch.get("next_page")
    for group,name,desc,slugs in GROUPS:
        rows.append(dict(subject_id=group,name=name,description=desc))
        for slug in slugs.split():
            t=available.get(slug,{})
            rows.append(dict(subject_id=slug,parent_id=group,name=t.get("name",slug),description=t.get("description",""),
                image_url=t.get("image_url"),paper_count=t.get("paper_count",0),benchmark_count=t.get("benchmark_count",0)))
    return rows


@router.get("/subjects/{slug}/{section}")
def task(slug:str,section:str,request:Request):
    if slug not in TASKS:
        raise HTTPException(404)
    if section=="benchmarks":
        return cached(PWC+f"tasks/{slug}/trending-benchmarks?limit=100&min_recent_papers=0")
    if section=="detail":
        key=request.query_params.get("id","")
        if not re.fullmatch(r"[A-Za-z0-9./-]{1,80}",key) or ".." in key:raise HTTPException(400)
        info=cached(PWC+"papers/"+key)
        result={"id":info.get("arxiv_id"),"title":info["title"],"abstract":info.get("abstract"),"storage_id":info.get("arxiv_id") or "pwc:"+key,"catalogUrl":"https://paperswithcode.co/paper/"+key}
        remember([result])
        return result
    if section!="papers":raise HTTPException(404)
    try:params=paper_query(dict(request.query_params))
    except ValueError as exc:raise HTTPException(400,str(exc)) from exc
    data=cached(PWC+"papers/?"+urlencode(dict(params,task=slug)))
    items=[dict(id=r.get("arxiv_id"),title=r["title"],excerpt=r.get("tldr") or r.get("abstract"),authors=r.get("authors",[]),
        published=r.get("published"),citation_count=r.get("citation_count"),pwc_thumbnail=r.get("thumbnail_url"),
        topic_names=[t["name"] for t in r.get("tasks") or []]) for r in data["results"]]
    remember(items)
    return {"papers":items,"count":data["count"],"next":data.get("next_page")}


@router.get("/storage")
def storage(paper_id:str|None=None):
    with database() as db:
        if paper_id:return {"saved":bool(db.execute("SELECT 1 FROM research_saved WHERE id=?",(paper_id,)).fetchone())}
        items=[json.loads(r[0]) for r in db.execute("SELECT data FROM research_saved JOIN research_papers USING(id) ORDER BY created DESC,research_saved.rowid DESC")]
        for p in items:p["excerpt"]=p.get("abstract") or p.get("excerpt")
        history=[dict(r) for r in db.execute("SELECT paper_id,title,requested_at FROM research_reports WHERE status='ready' ORDER BY requested_at DESC")]
        return {"papers":items,"reports":history}


@router.post("/storage")
def save(paper_id:str):
    with database() as db:
        if not db.execute("SELECT 1 FROM research_papers WHERE id=?",(paper_id,)).fetchone():raise HTTPException(404)
        db.execute("INSERT OR IGNORE INTO research_saved(id) VALUES (?)",(paper_id,))
    return {"saved":True}


@router.post("/storage/remove")
def remove(paper_id:str):
    with database() as db:db.execute("DELETE FROM research_saved WHERE id=?",(paper_id,))
    return {"saved":False}


@router.post("/events/{kind}/{pid:path}")
def event(kind:str,pid:str,request:Request):
    if kind not in {"view","download"}:raise HTTPException(404)
    with database() as db:db.execute("INSERT OR IGNORE INTO research_events(id,kind,paper_id,source) VALUES (?,?,?,?)",
        (request.headers.get("X-Event-Id"),kind,pid,request.headers.get("X-View-Source")))
    return {"viewers":1}


@router.get("/pdf/{pid:path}")
def pdf(pid:str):
    if not ID.fullmatch(pid):raise HTTPException(404)
    return {"url":"/research/api/document/"+pid}


@router.get("/document/{pid:path}")
def document(pid:str):
    if not ID.fullmatch(pid):raise HTTPException(404)
    response=urlopen("https://arxiv.org/pdf/"+pid,timeout=30)
    def chunks():
        with response:
            while chunk:=response.read(262144):yield chunk
    return StreamingResponse(chunks(),media_type="application/pdf")


@router.api_route("/report/{path:path}",methods=["GET","POST"])
def report(path:str,request:Request):
    download=path.endswith("/download")
    pid=path.removesuffix("/download")
    if not ID.fullmatch(pid):raise HTTPException(404)
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        paper=db.execute("SELECT data FROM research_papers WHERE id=?",(pid,)).fetchone()
        if not paper:raise HTTPException(404)
        row=db.execute("SELECT status,html FROM research_reports WHERE paper_id=?",(pid,)).fetchone()
        status=row["status"] if row else "missing"
        if download:
            if status!="ready":raise HTTPException(404)
            return HTMLResponse(row["html"],headers={"Content-Disposition":'attachment; filename="report.html"'})
        if request.method=="GET" or status in {"ready","generating"}:return {"status":status}
        if not os.getenv("OPENAI_API_KEY"):
            raise HTTPException(503,"리포트 생성을 위해 서버 .env에 LLM API 키를 설정하세요.")
        if not reports.capacity.acquire(blocking=False):return {"status":"busy"}
        title=json.loads(paper[0])["title"]
        db.execute("INSERT OR REPLACE INTO research_reports(paper_id,title,status) VALUES (?,?,'generating')",(pid,title))
    Thread(target=reports.generate,args=(pid,title),daemon=True).start()
    return {"status":"generating"}
