"""Read publication trends from collected patent applications."""
from datetime import date
from urllib.parse import urlsplit

from store import database

def drawing_url(records):
    for record in records.values():
        for field in ("bigDrawing", "drawing"):
            url = urlsplit(record.get(field, ""))
            if url.hostname == "plus.kipris.or.kr" and url.path == "/openapi/fileToss.jsp":
                return "https://plus.kipris.or.kr" + url.path + "?" + url.query
    return None


def dashboard(params):
    office = params.get("office", "KR")
    if office not in ("KR", "US"):
        raise ValueError("Unknown filter")
    page = max(1, int(params.get("page", 1)))
    with database() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        domains = {r["name"]: r["codes"] for r in db.execute("""
            SELECT a.name, ARRAY(SELECT c.code FROM wiaresearch.patent_area_classifications c
                WHERE c.area_id=a.area_id AND c.scheme='IPC' ORDER BY c.code) AS codes
            FROM wiaresearch.patent_technology_areas a ORDER BY a.display_order
        """)}
        area = params.get("area") or next(iter(domains), None)
        if area not in domains:
            raise ValueError("Unknown technology area")
        codes = domains[area]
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
    return dict(months=months, areas=list(domains), area=area, month=month, trend=trend,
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
