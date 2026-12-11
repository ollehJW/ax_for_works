import hashlib
import json
import os
from pathlib import Path
import time

import psycopg
from dotenv import load_dotenv
from psycopg import sql
from psycopg.rows import dict_row

load_dotenv(os.getenv("WIARESEARCH_ENV", "/data/wiaresearch/backend.env"))


def database():
    return psycopg.connect(
        host=os.environ["AX_DB_HOST"], port=os.getenv("AX_DB_PORT", "5432"),
        dbname=os.environ["AX_DB_NAME"], user=os.environ["AX_DB_USER"],
        password=os.environ["AX_DB_PASSWORD"], connect_timeout=5,
        options="-c timezone=Asia/Seoul -c statement_timeout=15000",
        application_name="wiaresearch", row_factory=dict_row,
    )


def save_edition(db, snapshot):
    day = snapshot["date"]
    cards = snapshot["papers"]
    if not cards:
        raise ValueError("Empty edition")
    db.execute("DELETE FROM wiaresearch.trending WHERE edition_date=%s", (day,))
    with db.cursor() as cur:
        cur.executemany("""
            INSERT INTO wiaresearch.papers AS p
                (paper_id,title,abstract,authors,published_at,organization,media,thumbnail,submitter,avatar)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (paper_id) DO UPDATE SET title=excluded.title,
            abstract=COALESCE(excluded.abstract,p.abstract),
            authors=CASE WHEN cardinality(excluded.authors)>0 THEN excluded.authors ELSE p.authors END,
            published_at=COALESCE(excluded.published_at,p.published_at),
            organization=excluded.organization,media=excluded.media,thumbnail=excluded.thumbnail,
            submitter=excluded.submitter,avatar=excluded.avatar
        """, [(p["id"],p["title"],p.get("abstract"),p.get("authors",[]),p.get("publishedAt"),
               p.get("organization"),p.get("media"),p.get("thumbnail"),p.get("submitter"),p.get("avatar"))
              for p in cards])
        cur.executemany("""
            INSERT INTO wiaresearch.trending (edition_date,position,paper_id,collected_at)
            VALUES (%s,%s,%s,%s)
        """, [(day,i,p["id"],snapshot["collectedAt"]) for i,p in enumerate(cards,1)])


def migrate(directory):
    with database() as db:
        db.execute(Path(__file__).with_name("schema.sql").read_text())
        db.execute(Path(__file__).with_name("patent_areas.sql").read_text())
        db.execute(Path(__file__).with_name("us_patent_html.sql").read_text())
        for path in sorted(directory.glob("????-??-??.json")):
            if not has_day(db, path.stem):
                save_edition(db, json.loads(path.read_text()))


def has_day(db, day):
    return db.execute("SELECT 1 FROM wiaresearch.trending WHERE edition_date=%s LIMIT 1", (day,)).fetchone()


def edition(day):
    with database() as db:
        days = [row["day"] for row in db.execute(
            "SELECT DISTINCT edition_date::text AS day FROM wiaresearch.recent_trending ORDER BY day DESC")]
        if not days or (day and day not in days):
            return None
        day = day or days[0]
        rows = db.execute("""
            SELECT p.paper_id AS id,p.title,p.abstract,p.organization,p.media,p.thumbnail,
                   p.submitter,p.avatar,t.collected_at
            FROM wiaresearch.recent_trending t JOIN wiaresearch.papers p USING (paper_id)
            WHERE t.edition_date=%s ORDER BY t.position
        """, (day,)).fetchall()
        collected = rows[0]["collected_at"].isoformat()
        for row in rows:
            del row["collected_at"]
        return {"date": day, "dates": days, "collectedAt": collected, "papers": rows}


def session_user(db, token):
    return db.execute("""
        SELECT a.user_id FROM platform.sessions s JOIN platform.accounts a USING (user_id)
        JOIN platform.users u USING (user_id)
        WHERE s.token_hash=%s AND s.expires_at>%s AND a.is_active AND u.is_active AND NOT a.must_change_password
    """, (hashlib.sha256(token.encode()).hexdigest(), time.time())).fetchone()


def record_event(db, kind, user_id, paper_id, event_id):
    table = {"view": "paper_views", "download": "paper_downloads"}[kind]
    result = db.execute(sql.SQL("""
        INSERT INTO wiaresearch.{} (event_id,user_id,paper_id)
        SELECT %s,%s,paper_id FROM wiaresearch.papers WHERE paper_id=%s
        ON CONFLICT (event_id) DO NOTHING
    """).format(sql.Identifier(table)), (event_id,user_id,paper_id))
    if not result.rowcount and not db.execute(
        "SELECT 1 FROM wiaresearch.papers WHERE paper_id=%s", (paper_id,)
    ).fetchone():
        return 404
    return 204
