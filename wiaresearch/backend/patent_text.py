"""Enrich Korean filings using the published specification for the selected stage."""
import os
import re
import subprocess
import time
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen
from xml.etree import ElementTree

from store import database


def sections(text):
    text = text.replace("\f", "\n")
    text = re.sub(r"(?m)^[ \t]*(?:공개특허|등록특허)\s+10-[\d-]+[ \t]*$|^[ \t]*-\s*\d+\s*-[ \t]*$", "", text)
    lines = [line.strip() for line in text.splitlines()]
    markers = ["".join(line.split()) for line in lines]
    start = next((i for i,m in enumerate(markers) if m in {"청구범위","특허청구의범위"}), None)
    if start is None:
        start = next((i for i,m in enumerate(markers) if re.fullmatch("청구항1[.。]?",m)), None)
    desc = next((i for i,m in enumerate(markers) if m in {"발명의설명","고안의설명","발명의상세한설명","기술분야"} and (start is None or i>start)), None)
    end = next((i for i,m in enumerate(markers) if desc is not None and i>desc and re.fullmatch(r"도면(?:1[a-zA-Z가-힣]?)?",m)),len(lines))
    claims = "\n".join(lines[start:desc]).strip() if start is not None and desc is not None else ""
    description = "\n".join(lines[desc:end]).strip() if desc is not None else ""
    return claims, description


def fetch(number, grant):
    op = "getAnnFullTextInfoSearch" if grant else "getPubFullTextInfoSearch"
    query = urlencode(dict(applicationNumber=number, ServiceKey=os.environ["KIPRIS_SERVICE_KEY"]))
    with urlopen("https://plus.kipris.or.kr/kipo-api/kipi/patUtiModInfoSearchSevice/"+op+"?"+query,timeout=30) as response:
        root = ElementTree.parse(response)
    if root.findtext(".//resultCode") != "00":
        raise RuntimeError("KIPRIS "+str(root.findtext(".//resultCode")))
    path = root.findtext(".//path")
    if not path:
        return "", "", None
    url = urlsplit(path)
    if url.hostname != "plus.kipris.or.kr" or url.path not in ("/openapi/fileToss.jsp","/kiprisplusws/fileToss.jsp"):
        raise ValueError("Unexpected document URL")
    href = "https://plus.kipris.or.kr"+url.path+"?"+url.query
    with urlopen(href,timeout=60) as response:
        pdf = response.read(80*1024*1024+1)
    if len(pdf)>80*1024*1024 or not pdf.startswith(b"%PDF"):
        raise ValueError("Invalid PDF")
    proc = subprocess.run(["pdftotext","-layout","-","-"],input=pdf,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=60,check=True)
    claims, description = sections(proc.stdout.decode())
    return claims, description, href


def backfill():
    with database() as db:
        rows = db.execute("""SELECT patent_id,application_number,
              NOT EXISTS(SELECT 1 FROM jsonb_each(source_records) r WHERE coalesce(r.value->>'openNumber','')<>'') AS grant
            FROM wiaresearch.patents WHERE authority='KR' AND
              (detail_fetched_at IS NULL OR ((claims_text IS NULL OR description_text IS NULL)
                AND detail_fetched_at < now()-interval '7 days'))
            ORDER BY patent_id""").fetchall()
    for row in rows:
        try:
            claims, description, link = fetch(row["application_number"],row["grant"])
            with database() as db:
                db.execute("""UPDATE wiaresearch.patents SET
                    claims_text=coalesce(nullif(%s,''),claims_text),
                    description_text=coalesce(nullif(%s,''),description_text),
                    specification_url=coalesce(%s,specification_url),detail_fetched_at=now()
                    WHERE patent_id=%s""",(claims,description,link,row["patent_id"]))
        except Exception as exc:
            print("Patent detail",row["application_number"],type(exc).__name__,flush=True)
            if isinstance(exc,RuntimeError):
                raise
        time.sleep(.15)


if __name__ == "__main__":
    backfill()
