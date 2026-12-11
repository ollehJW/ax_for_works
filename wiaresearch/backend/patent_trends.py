"""Read publication trends from collected patent applications."""
from datetime import date
import re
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
        domains = {r["name"]: r for r in db.execute("""
            SELECT a.name, ARRAY(SELECT c.code FROM wiaresearch.patent_area_classifications c
                WHERE c.area_id=a.area_id AND c.scheme='IPC' ORDER BY c.code) AS ipc,
                ARRAY(SELECT c.code FROM wiaresearch.patent_area_classifications c
                WHERE c.area_id=a.area_id AND c.scheme='CPC' ORDER BY c.code) AS cpc
            FROM wiaresearch.patent_technology_areas a ORDER BY a.display_order
        """)}
        area = params.get("area") or next(iter(domains), None)
        if area not in domains:
            raise ValueError("Unknown technology area")
        ipc = domains[area]["ipc"]
        cpc = domains[area]["cpc"]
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
              SELECT date_trunc('month', disclosed_on) m, count(*) FILTER (WHERE (cpc_codes IS NULL AND ipc_subclasses && %s) OR cpc_codes && %s) n FROM wiaresearch.patent_trend_entries
              WHERE publication_duplicate_of IS NULL AND authority=%s AND disclosed_on >= %s::date - interval '11 months'
                AND disclosed_on < %s::date + interval '1 month' GROUP BY 1
            )
            SELECT to_char(periods.m,'YYYY-MM') period,
              CASE WHEN counts.m IS NOT NULL OR runs.checked_at IS NOT NULL THEN coalesce(counts.n,0) END count
            FROM periods LEFT JOIN counts USING(m) LEFT JOIN wiaresearch.patent_publication_runs runs
              ON runs.publication_month=periods.m AND runs.authority=%s ORDER BY periods.m
        """, (start,start,ipc,cpc,office,start,start,office)).fetchall()
        where = """ FROM wiaresearch.patent_trend_entries p WHERE publication_duplicate_of IS NULL AND authority=%s
                    AND ((cpc_codes IS NULL AND ipc_subclasses && %s) OR cpc_codes && %s)
                    AND disclosed_on >= %s AND disclosed_on < %s::date + interval '1 month' """
        scope = (office, ipc, cpc, start, start)
        total = trend[-1]["count"]
        page = min(page, max(1, ((total or 0)+4)//5))
        companies = db.execute("SELECT unnest(applicants) name, count(*) n" + where +
                               "GROUP BY name ORDER BY n DESC,name LIMIT 3", scope).fetchall()
        tech = db.execute("""SELECT name,count(*) n FROM (
            SELECT unnest(coalesce(cpc_codes,ipc_codes)) name, cpc_codes IS NOT NULL AS uses_cpc""" + where +
            """) t WHERE (uses_cpc AND name=ANY(%s)) OR (NOT uses_cpc AND left(name,4)=ANY(%s))
            GROUP BY name ORDER BY n DESC,name LIMIT 3""", (*scope,cpc,ipc)).fetchall()
        rows = db.execute("""SELECT patent_id AS id, application_number_raw AS number, title,abstract,applicants,
            inventors,ipc_codes, filed_on::text AS date, disclosed_on::text AS published,
            registered_on::text AS registered, source_records, html_publication,
            ARRAY(SELECT code FROM unnest(cpc_codes) code WHERE code=ANY(%s)) AS matched_cpc,
            (SELECT coalesce(nullif(search_result->>'thumbnail',''), search_result->'figures'->0->>'thumbnail',
                             search_result->'figures'->0->>'full') FROM wiaresearch.google_patent_candidates
             WHERE publication_number=p.html_publication) AS thumbnail,
            (SELECT min(f.ordinal) FROM wiaresearch.patent_figures f
             WHERE f.patent_id=p.patent_id) AS first_figure""" + where +
            "ORDER BY disclosed_on DESC,application_number LIMIT 5 OFFSET %s", (cpc,*scope,(page-1)*5)).fetchall()
    for row in rows:
        first_figure = row.pop("first_figure")
        thumbnail = google_image(row.pop("thumbnail"))
        row["drawing"] = drawing_url(row.pop("source_records")) or thumbnail
        pub = row.pop("html_publication")
        row["drawing_fallback"] = f"./api/patent-figures/{row['id']}/1" if pub and thumbnail else None
        if unavailable_google_image(thumbnail, pub) or (first_figure is not None and (pub or not row["drawing"])):
            first_figure = first_figure or 1
            row["drawing"] = f"./api/patent-figures/{row['id']}/{first_figure}"

    return dict(months=months, areas=list(domains), area=area, month=month, trend=trend,
                companies=companies, tech=tech, total=total, page=page, rows=rows)


def google_image(url):
    if url and url.startswith("https://patentimages.storage.googleapis.com/"):
        return url
    return None


def unavailable_google_image(url, publication):
    # Newly indexed images use a publication-number directory before public hashed URLs exist.
    return url and publication and f"/{publication}/" in urlsplit(url).path


def specification(patent_id):
    with database() as db:
        row = db.execute("""SELECT p.application_number AS number,p.authority,p.claims_text,p.description_text,p.specification_url,
            coalesce(h.document,p.us_document) AS us_document,h.patent_link,
            c.search_result->'figures' AS google_figures, p.source_records, p.html_publication
            FROM wiaresearch.patent_trend_entries p LEFT JOIN wiaresearch.us_patent_html h
                ON h.publication_number=p.html_publication
            LEFT JOIN wiaresearch.google_patent_candidates c ON c.publication_number=p.html_publication
            WHERE p.patent_id=%s""",(patent_id,)).fetchone()
        if row is None:
            raise KeyError(patent_id)
        row["figures"] = db.execute("""SELECT ordinal,label,page_number FROM wiaresearch.patent_figures
            WHERE patent_id=%s ORDER BY ordinal""",(patent_id,)).fetchall()
    records = row.pop("source_records")
    if row["authority"] == "US" and not row["patent_link"]:
        # Older records identify the displayed gazette through its USPTO download URL.
        gazette = re.fullmatch(r"https://image-ppubs\.uspto\.gov/dirsearch-public/print/downloadPdf/(\d{11})",
                               row["specification_url"] or "")
        if gazette:
            digits = gazette[1]
            for key, record in records.items():
                link = record.get("record_url") or ""
                if re.fullmatch(r"https://patents\.google\.com/patent/US"+digits+r"A\d/en", link):
                    row["patent_link"] = link
                    break
                if re.fullmatch("US"+digits+r"A\d", key):
                    row["patent_link"] = f"https://patents.google.com/patent/{key}/en"
                    break
    google_figures = row.pop("google_figures") or []
    pub = row.pop("html_publication")
    row["drawing_manifest"] = f"./api/patent-figures/{patent_id}" if pub and google_figures and not row["figures"] else None
    if not row["figures"]:
        for item in google_figures:
            url = google_image(item.get("full")) or google_image(item.get("thumbnail"))
            if unavailable_google_image(url, pub):
                row["figures"].clear()
                break
            if url:
                row["figures"].append(dict(label=f"도면 {len(row['figures'])+1}",url=url))
    return row
