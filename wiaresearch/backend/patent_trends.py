"""Read publication trends from collected patent applications."""
from datetime import date
from urllib.parse import urlsplit

from store import database

DOMAINS = {
    "구동·등속조인트·액슬": "B60B F16C F16D F16H F16J F16N",
    "차량 공조·통합 열관리": "B60H F04C F04D F16K F25B F28D F28F F28G",
    "전동화·모터·전력변환": "B60L H01M H02K H02M H02P",
    "차량 동역학·주행제어": "B60G B60K B60T B60W B62D F16F",
    "로봇·자율주행·관제": "B25J G01C G01S G05D G08G",
    "자동물류·창고·주차": "B62B B65D B65G B66C B66F E04H",
    "스마트팩토리·생산설비": "B23P B23Q B25B G05B",
    "정밀가공·기어·소재공정": "B21D B21F B21K B22D B23B B23C B23F B23K B24B C21D C23C",
    "품질검사·시험·소음진동": "G01B G01F G01H G01K G01L G01M G01N G01P G01R G10K",
    "머신비전·AI·디지털 트윈": "G06F G06K G06N G06Q G06T G06V H04N H05K",
    "엔진·동력계": "F01M F01N F01P F02B F02D F02F F02M F04B",
}


def drawing_url(records):
    for record in records.values():
        for field in ("bigDrawing", "drawing"):
            url = urlsplit(record.get(field, ""))
            if url.hostname == "plus.kipris.or.kr" and url.path == "/openapi/fileToss.jsp":
                return "https://plus.kipris.or.kr" + url.path + "?" + url.query
    return None


def dashboard(params):
    area = params.get("area", next(iter(DOMAINS)))
    office = params.get("office", "KR")
    if office not in ("KR", "US") or area not in DOMAINS:
        raise ValueError("Unknown filter")
    codes = DOMAINS[area].split()
    page = max(1, int(params.get("page", 1)))
    with database() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        months = [row["month"] for row in db.execute("""
            SELECT to_char(disclosed_on,'YYYY-MM') AS month FROM wiaresearch.patents WHERE authority=%s AND disclosed_on IS NOT NULL
            UNION SELECT to_char(publication_month,'YYYY-MM') FROM wiaresearch.patent_publication_runs WHERE authority=%s ORDER BY month DESC""",(office,office))]
        month = params.get("month") or next(iter(months), date.today().strftime("%Y-%m"))
        start = date.fromisoformat(month + "-01")
        if months and month not in months:
            raise ValueError("Unknown month")
        trend = db.execute("""
            WITH periods AS (
              SELECT generate_series(%s::date - interval '11 months', %s::date, interval '1 month') AS m
            ), counts AS (
              SELECT date_trunc('month', disclosed_on) m, count(*) FILTER (WHERE ipc_subclasses && %s) n FROM wiaresearch.patents
              WHERE publication_duplicate_of IS NULL AND authority=%s AND disclosed_on >= %s::date - interval '11 months'
                AND disclosed_on < %s::date + interval '1 month' GROUP BY 1
            )
            SELECT to_char(periods.m,'YYYY-MM') period,
              CASE WHEN counts.m IS NOT NULL OR runs.checked_at IS NOT NULL THEN coalesce(counts.n,0) END count
            FROM periods LEFT JOIN counts USING(m) LEFT JOIN wiaresearch.patent_publication_runs runs
              ON runs.publication_month=periods.m AND runs.authority=%s ORDER BY periods.m
        """, (start,start,codes,office,start,start,office)).fetchall()
        where = """ FROM wiaresearch.patents WHERE publication_duplicate_of IS NULL AND authority=%s AND ipc_subclasses && %s
                    AND disclosed_on >= %s AND disclosed_on < %s::date + interval '1 month' """
        scope = (office, codes, start, start)
        total = trend[-1]["count"]
        page = min(page, max(1, ((total or 0)+4)//5))
        companies = db.execute("SELECT unnest(applicants) name, count(*) n" + where +
                               "GROUP BY name ORDER BY n DESC,name LIMIT 3", scope).fetchall()
        tech = db.execute("SELECT name,count(*) n FROM (SELECT unnest(ipc_codes) name" + where +
                          ") t WHERE left(name,4)=ANY(%s) GROUP BY name ORDER BY n DESC,name LIMIT 3",
                          (*scope,codes)).fetchall()
        rows = db.execute("""SELECT patent_id AS id, application_number_raw AS number, title,abstract,applicants,
            inventors,ipc_codes, filed_on::text AS date, disclosed_on::text AS published,
            registered_on::text AS registered, source_records,
            (SELECT min(f.ordinal) FROM wiaresearch.patent_figures f
             WHERE f.patent_id=patents.patent_id) AS first_figure""" + where +
            "ORDER BY disclosed_on DESC,application_number LIMIT 5 OFFSET %s", (*scope,(page-1)*5)).fetchall()
    for row in rows:
        first_figure = row.pop("first_figure")
        row["drawing"] = drawing_url(row.pop("source_records"))
        if not row["drawing"] and first_figure is not None:
            row["drawing"] = f"./api/patent-figures/{row['id']}/{first_figure}"
    return dict(months=months, areas=list(DOMAINS), area=area, month=month, trend=trend,
                companies=companies, tech=tech, total=total, page=page, rows=rows)


def specification(patent_id):
    with database() as db:
        row = db.execute("""SELECT application_number AS number,claims_text,description_text,specification_url,us_document
            FROM wiaresearch.patents WHERE patent_id=%s""",(patent_id,)).fetchone()
        if row is None:
            raise KeyError(patent_id)
        row["figures"] = db.execute("""SELECT ordinal,label,page_number FROM wiaresearch.patent_figures
            WHERE patent_id=%s ORDER BY ordinal""",(patent_id,)).fetchall()
    return row
