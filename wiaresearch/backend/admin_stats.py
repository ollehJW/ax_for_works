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


def read(db, user_id, section, days):
    admin = db.execute("SELECT is_admin FROM platform.accounts WHERE user_id=%s AND is_active", (user_id,)).fetchone()
    if not admin or not admin["is_admin"]:
        raise PermissionError
    if section not in QUERIES or days not in ("7", "30", "90"):
        raise ValueError
    return db.execute(QUERIES[section], {"offset": int(days)-1}).fetchall()
