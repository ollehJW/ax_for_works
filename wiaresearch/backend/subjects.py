"""Papers with Code task catalog and cached, ordered result pages."""
import json
import logging
import re
import threading
import time
from datetime import date
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from psycopg.types.json import Jsonb
from store import database

BASE = "https://paperswithcode.co"
GROUPS = [
    ("robotics-automation", "로보틱스·공장자동화", "로봇 제어와 조작, 작업 경로 및 공장 자동화", "robotics continuous-control path-planning humanoid-robotics 6d-pose-estimation camera-pose-estimation"),
    ("mobility", "자율주행·모빌리티", "차량과 이동 로봇의 인지, 위치 추정 및 주행 판단", "autonomous-driving 3d-object-detection object-tracking trajectory-prediction visual-slam 3d-occupancy-prediction"),
    ("digital-twin", "3D 비전·디지털 트윈", "현장 복원, 공간 인식, 가상 환경 및 설계 자동화", "3d-reconstruction world-models depth-estimation computer-aided-design point-cloud-registration 3d-understanding 3d-generation novel-view-synthesis 3d-semantic-segmentation stereo-matching"),
    ("inspection", "제조 비전·품질검사", "부품과 표면을 인식하고 품질 편차를 검출하는 기술", "image-classification image-segmentation object-detection domain-generalization image-anomaly-detection surface-normal-estimation"),
    ("diagnostics", "설비 진단·소음·진동", "센서 시계열과 운전음에서 설비 상태 변화를 찾는 기술", "anomaly-detection time-series-forecasting audio-understanding audio-source-separation audio-classification"),
    ("work-agents", "AI 에이전트·업무자동화", "문서 이해와 지식 검색에서 도구를 활용한 업무 수행까지", "agents retrieval-augmented-generation multi-agent-systems coding-agents document-understanding"),
]
TASKS = {slug for _, _, _, slugs in GROUPS for slug in slugs.split()}
request_lock = threading.Lock()
next_request = 0


def upstream(path, params):
    global next_request
    with request_lock:
        time.sleep(max(0, next_request - time.monotonic()))
        next_request = time.monotonic() + 1.05
        url = BASE + "/api/v1/" + path + "?" + urlencode(params)
        try:
            with urlopen(Request(url, headers={"User-Agent": "WiaResearch/1.0"}), timeout=12) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code == 429:
                next_request = time.monotonic() + int(exc.headers.get("Retry-After", 60))
            raise


def sync_catalog():
    tasks = {}
    page = 1
    while page:
        data = upstream("tasks/", {"page_size":100, "page":page})
        tasks.update((r["slug"],r) for r in data["results"])
        page = data["next_page"]
    with database() as db:
        for order,(group,name,desc,slugs) in enumerate(GROUPS):
            db.execute("""INSERT INTO wiaresearch.subjects(subject_id,name,description,sort_index)
                VALUES (%s,%s,%s,%s) ON CONFLICT(subject_id) DO UPDATE SET
                name=excluded.name,description=excluded.description,sort_index=excluded.sort_index""",
                (group,name,desc,order))
            for slug in slugs.split():
                t = tasks[slug]
                db.execute("""INSERT INTO wiaresearch.subjects(subject_id,parent_id,name,pwc_task_id,
                    description,image_url,image_credit,paper_count,benchmark_count)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(subject_id) DO UPDATE SET
                    parent_id=excluded.parent_id,name=excluded.name,description=excluded.description,
                    image_url=excluded.image_url,image_credit=excluded.image_credit,
                    paper_count=excluded.paper_count,benchmark_count=excluded.benchmark_count""",
                    (slug,group,t["name"],t["id"],t["description"],t["image_url"],t["image_credit"],
                     t["paper_count"],t["benchmark_count"]))


def list_subjects():
    with database() as db:
        return db.execute("SELECT * FROM wiaresearch.subjects ORDER BY sort_index,lower(name)").fetchall()


def paper_query(params):
    allowed = {"order_by","page","start_date","end_date","has_code","has_hf_artifacts"}
    if set(params) - allowed:
        raise ValueError("Unknown filter")
    sort = params.get("order_by","trending")
    page = int(params.get("page",1))
    if sort not in {"trending","date_published","citation_count"} or not 1 <= page <= 100:
        raise ValueError("Invalid page or order")
    query = {"order_by":sort,"page":page,"page_size":20,"source":"arxiv"}
    for key in ("has_code","has_hf_artifacts"):
        if key in params:
            if params[key] != "true":
                raise ValueError("Invalid filter")
            query[key] = "true"
    for key in ("start_date","end_date"):
        if params.get(key):
            query[key] = date.fromisoformat(params[key]).isoformat()
    if query.get("start_date","") > query.get("end_date","9999"):
        raise ValueError("Invalid date range")
    return query


def save_papers(db, slug, rows):
    ids = []
    for row in rows:
        pid = re.sub(r"v\d+$", "", row["arxiv_id"])
        ids.append(pid)
        organizations = ", ".join(org["name"] for org in row.get("organizations") or [])
        db.execute("""INSERT INTO wiaresearch.papers AS p(paper_id,title,abstract,authors,published_at,
            organization,pwc_id,citation_count,topic_names,pwc_thumbnail,pwc_excerpt)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(paper_id) DO UPDATE SET pwc_id=excluded.pwc_id,
            citation_count=excluded.citation_count,topic_names=excluded.topic_names,
            pwc_thumbnail=excluded.pwc_thumbnail,organization=coalesce(p.organization,excluded.organization)
            WHERE (p.pwc_id,p.citation_count,p.topic_names,p.pwc_thumbnail,coalesce(p.organization,''))
            IS DISTINCT FROM (excluded.pwc_id,excluded.citation_count,excluded.topic_names,
            excluded.pwc_thumbnail,coalesce(p.organization,excluded.organization,''))""",
            (pid,row["title"],row.get("abstract"),row.get("authors") or [],row.get("published"),
             organizations or None,row["id"],row.get("citation_count"),
             [t["name"] for t in row.get("tasks") or []],row.get("thumbnail_url"),row.get("tldr")))
        matches = {slug} | {t["slug"] for t in row.get("tasks") or [] if t["slug"] in TASKS}
        db.execute("""INSERT INTO wiaresearch.subject_papers(subject_id,paper_id)
            SELECT subject_id,%s FROM wiaresearch.subjects WHERE subject_id=ANY(%s)
            ON CONFLICT DO NOTHING""", (pid,sorted(matches)))
    return ids


def fetch_page(slug, kind, params):
    if slug not in TASKS:
        raise KeyError(slug)
    query = paper_query(params) if kind == "papers" else {}
    key = kind + ":" + urlencode(sorted(query.items()))
    with database() as db:
        db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",(slug+key,))
        cached = db.execute("""SELECT result,fetched_at > now()-interval '6 hours' AS fresh
            FROM wiaresearch.subject_cache WHERE subject_id=%s AND query_key=%s""",(slug,key)).fetchone()
        if cached and cached["fresh"]:
            data = cached["result"]
        else:
            try:
                if kind == "benchmarks":
                    data = upstream(f"tasks/{slug}/trending-benchmarks", {"limit":100,"min_recent_papers":0})
                else:
                    rows = upstream("papers/", dict(query,task=slug,fields="id,arxiv_id,title,tldr,authors,published,organizations,citation_count,tasks,thumbnail_url"))
                    data = {"ids":save_papers(db,slug,rows["results"]), "count":rows["count"],"next":rows["next_page"]}
            except OSError:
                if not cached:
                    raise
                data = cached["result"]
            else:
                db.execute("""INSERT INTO wiaresearch.subject_cache(subject_id,query_key,result)
                    VALUES (%s,%s,%s) ON CONFLICT(subject_id,query_key) DO UPDATE SET
                    fetched_at=now(),result=excluded.result""",(slug,key,Jsonb(data)))
        if kind == "benchmarks":
            return data
        papers = db.execute("""SELECT p.paper_id AS id,p.title,coalesce(p.abstract,p.pwc_excerpt) AS excerpt,p.authors,p.published_at::date::text AS published,
            p.organization,p.citation_count,p.topic_names,p.pwc_thumbnail, t.paper_id IS NOT NULL AS thumbnail_cached FROM
            unnest(%s::text[]) WITH ORDINALITY AS r(id,position)
            JOIN wiaresearch.papers p ON p.paper_id=r.id LEFT JOIN wiaresearch.paper_thumbnails t ON t.paper_id=p.paper_id
            ORDER BY r.position""",(data["ids"],)).fetchall()
        return {"papers":papers,"count":data["count"],"next":data["next"]}


def detail(slug, route):
    if slug not in TASKS or not re.fullmatch(r"[a-zA-Z0-9./-]{1,80}", route) or ".." in route:
        raise KeyError(route)
    with database() as db:
        db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("detail:"+route,))
        row = db.execute("""SELECT p.paper_id AS id,p.title,p.organization,p.abstract
            FROM wiaresearch.subject_papers sp JOIN wiaresearch.papers p USING(paper_id)
            WHERE sp.subject_id=%s AND p.paper_id=%s""",(slug,route)).fetchone()
        if row and row["abstract"]:
            return row
        if not row:
            cache = db.execute("""SELECT result FROM wiaresearch.subject_cache
                WHERE subject_id=%s AND query_key='benchmarks:'""",(slug,)).fetchone()
            if not cache or not any(str(b.get("best_paper_route"))==route for b in cache["result"]["results"]):
                raise KeyError(route)
            known = db.execute("""SELECT paper_id AS id,title,organization,abstract FROM wiaresearch.papers
                WHERE (paper_id=%s OR pwc_id=%s) AND abstract IS NOT NULL""",(route,route)).fetchone()
            if known:
                db.execute("INSERT INTO wiaresearch.subject_papers VALUES (%s,%s) ON CONFLICT DO NOTHING",(slug,known["id"]))
                return known
        full = upstream("papers/"+route,{})
        if not full.get("arxiv_id"):
            key = "pwc:" + route
            db.execute("""INSERT INTO wiaresearch.papers(paper_id,title,abstract,authors)
                VALUES (%s,%s,%s,%s) ON CONFLICT(paper_id) DO NOTHING""",
                (key,full["title"],full.get("abstract"),full.get("authors") or []))
            return {"id":None,"storage_id":key,"title":full["title"],"abstract":full.get("abstract"),
                    "catalogUrl":BASE+"/paper/"+route}
        pid = save_papers(db,slug,[full])[0]
        db.execute("UPDATE wiaresearch.papers SET abstract=coalesce(abstract,%s) WHERE paper_id=%s",
                   (full.get("abstract"),pid))
        return db.execute("SELECT paper_id AS id,title,organization,abstract FROM wiaresearch.papers WHERE paper_id=%s",
                          (pid,)).fetchone()


def refresh():
    while True:
        try:
            sync_catalog()
            for slug in sorted(TASKS):
                fetch_page(slug, "papers", {})
            delay = 6*3600
        except Exception:
            logging.exception("Task catalog refresh failed")
            delay = 300
        threading.Event().wait(delay)
