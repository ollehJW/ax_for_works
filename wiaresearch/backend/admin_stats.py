"""Read-only operations dashboard. All date boundaries use the connection's Seoul timezone."""
QUERIES = {
    "activity": """
        WITH events AS (
          SELECT event_time,user_id,'view' kind FROM wiaresearch.paper_views WHERE event_time>=current_date-%(offset)s
          UNION ALL SELECT event_time,user_id,'search' FROM wiaresearch.search_paper WHERE event_time>=current_date-%(offset)s
          UNION ALL SELECT event_time,user_id,'download' FROM wiaresearch.paper_downloads WHERE event_time>=current_date-%(offset)s
        )
        SELECT event_time::date AS day,count(distinct user_id) users,count(*) FILTER(WHERE kind='search') searches,
            count(*) FILTER(WHERE kind='view') views,count(*) FILTER(WHERE kind='download') downloads
        FROM events GROUP BY 1 ORDER BY 1 DESC
    """,
    "collection": """
        WITH editions AS (
          SELECT edition_date AS day,count(*) papers FROM wiaresearch.trending
          WHERE edition_date>=current_date-%(offset)s GROUP BY 1
        ), patents AS (
          SELECT disclosed_on AS day,count(*) FILTER(WHERE authority='KR') kr,count(*) FILTER(WHERE authority='US') us
          FROM wiaresearch.patents WHERE disclosed_on>=current_date-%(offset)s AND publication_duplicate_of IS NULL
          AND authority IN ('KR','US') GROUP BY 1
        )
        SELECT day,coalesce(papers,0) papers,coalesce(kr,0) kr,coalesce(us,0) us
        FROM editions FULL JOIN patents USING(day) ORDER BY day DESC
    """,
    "tokens": """
        SELECT user_id,model,count(*) calls,sum(input_tokens) input,sum(output_tokens) output,
          sum(total_tokens) total,count(*) FILTER(WHERE total_tokens IS NULL) missing
        FROM wiaresearch.llm_usage WHERE started_at>=current_date-%(offset)s
        GROUP BY user_id,model ORDER BY total DESC NULLS LAST,user_id,model
    """,
}


# All event timestamps below are Seoul wall times, including older timestamp columns.
EVENTS = {
    "view": "SELECT event_time,user_id,paper_id,event_id::text id,NULL::jsonb conditions FROM wiaresearch.paper_views",
    "download": "SELECT event_time,user_id,paper_id,event_id::text id,NULL::jsonb conditions FROM wiaresearch.paper_downloads",
    "search": "SELECT event_time,user_id,NULL::text paper_id,search_id::text id,conditions FROM wiaresearch.search_paper",
    "report": """SELECT created_at AT TIME ZONE 'Asia/Seoul' event_time,generated_by user_id,paper_id,
                 paper_id id,NULL::jsonb conditions FROM wiaresearch.paper_report WHERE status='ready'""",
    "reuse": "SELECT event_time,user_id,paper_id,event_id::text id,NULL::jsonb conditions FROM wiaresearch.report_reuse",
}


def read_events(db, days, kind, page):
    if kind != "all" and kind not in EVENTS:
        raise ValueError
    sources = [f"SELECT e.*, '{key}' kind FROM ({query}) e WHERE event_time >= current_date-%(offset)s"
               for key, query in EVENTS.items() if kind in ("all", key)]
    rows = db.execute("WITH events AS (" + " UNION ALL ".join(sources) + """)
        SELECT to_char(e.event_time,'YYYY-MM-DD HH24:MI:SS') time,
               u.full_name,coalesce(u.employee_id,e.user_id) employee_id,e.kind,p.title,e.conditions
        FROM events e LEFT JOIN platform.users u ON u.user_id=e.user_id
        LEFT JOIN wiaresearch.papers p ON p.paper_id=e.paper_id
        ORDER BY e.event_time DESC,e.kind,e.id LIMIT 26 OFFSET %(skip)s""",
        {"offset": int(days)-1, "skip": (page-1)*25}).fetchall()
    return {"rows": rows[:25], "more": len(rows)>25}


def read(db, user_id, section, days, kind="all", page="1"):
    admin = db.execute("SELECT is_admin FROM platform.accounts WHERE user_id=%s AND is_active", (user_id,)).fetchone()
    if not admin or not admin["is_admin"]:
        raise PermissionError
    if days not in ("7", "30", "90"):
        raise ValueError
    if section == "events" and 1 <= int(page) <= 100000:
        return read_events(db, days, kind, int(page))
    if section not in QUERIES:
        raise ValueError
    return db.execute(QUERIES[section], {"offset": int(days)-1}).fetchall()
