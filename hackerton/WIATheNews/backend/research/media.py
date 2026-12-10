"""SQLite-backed thumbnail and video responses for known catalog assets."""
import json
import re
from datetime import datetime,timedelta
from urllib.parse import urljoin,urlsplit
from urllib.request import Request as URLRequest,urlopen
from zoneinfo import ZoneInfo

from fastapi import APIRouter,HTTPException,Request,Response
from backend.core.auth import database

router=APIRouter()
KST=ZoneInfo("Asia/Seoul")
MIME={"image/jpeg","image/png","image/webp","image/gif","image/avif","video/mp4","video/webm","video/quicktime"}


def clean():
    # Review each KST day at 05:00; a restart also catches up missed maintenance.
    cutoff=((datetime.now(KST)-timedelta(hours=5)).date()-timedelta(days=6)).isoformat()
    with database() as db:
        db.execute("DELETE FROM research_media WHERE edition IS NOT NULL AND edition<?",(cutoff,))


@router.get("/media/{kind}/{pid:path}")
def media(kind:str,pid:str,request:Request):
    if kind not in ("media","thumbnail","pwc_thumbnail"):raise HTTPException(404)
    with database() as db:
        row=db.execute("SELECT data FROM research_papers WHERE id=?",(pid,)).fetchone()
        if not row:raise HTTPException(404)
        paper=json.loads(row[0])
        path=paper.get(kind)
        if not path:raise HTTPException(404)
        url=urljoin("https://paperswithcode.co",path) if kind=="pwc_thumbnail" else path
        host=urlsplit(url)
        if host.scheme!="https" or not (host.hostname=="paperswithcode.co" or (host.hostname or "").endswith(".huggingface.co") or host.hostname=="huggingface.co"):
            raise HTTPException(404)
        hit=db.execute("SELECT mime,body FROM research_media WHERE url=?",(url,)).fetchone()
    if hit:
        mime,body=hit
    else:
        with urlopen(URLRequest(url,headers={"User-Agent":"WIATheNews/1.0"}),timeout=25) as remote:
            mime=remote.headers.get_content_type()
            if mime not in MIME:raise HTTPException(415)
            body=remote.read(32*1024*1024+1)
        if len(body)>32*1024*1024:raise HTTPException(413)
        with database() as db:
            db.execute("INSERT OR REPLACE INTO research_media VALUES (?,?,?,?)",
                (url,mime,body,None if kind=="pwc_thumbnail" else paper.get("edition",datetime.now(KST).date().isoformat())))
    headers={"Cache-Control":"private,max-age=3600","Accept-Ranges":"bytes"}
    part=request.headers.get("range")
    if part:
        match=re.fullmatch(r"bytes=(\d*)-(\d*)",part)
        if not match or not any(match.groups()):raise HTTPException(416)
        first,last=match.groups()
        start=int(first) if first else max(0,len(body)-int(last))
        end=min(int(last),len(body)-1) if first and last else len(body)-1
        if end<start:raise HTTPException(416)
        headers["Content-Range"]=f"bytes {start}-{end}/{len(body)}"
        return Response(body[start:end+1],206,media_type=mime,headers=headers)
    return Response(body,media_type=mime,headers=headers)
