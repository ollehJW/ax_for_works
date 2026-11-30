"""Upgrade pre-page-model Studio installations while the backend is stopped."""
from pathlib import Path

from ..core.activity import VIEW_AREAS, WORK_AREAS
from ..core.db import database


def migrate(db):
    old_activity = db.execute("""SELECT to_regclass('confluence_studio.user_activity') IS NOT NULL
        AND NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema='confluence_studio'
        AND table_name='user_activity' AND column_name='event_kind') AS present""").fetchone()['present']
    if old_activity:
        db.execute('ALTER TABLE confluence_studio.user_activity RENAME TO user_activity_api_archive')
    schema = Path(__file__).resolve().parents[1].joinpath('schema.sql').read_text()
    db.execute(schema[schema.index('CREATE TABLE IF NOT EXISTS confluence_studio.write_pages'):])
    if old_activity:
        events = [(key,area,'작업') for key,area in WORK_AREAS.items()]
        events.extend(('view.' + key,area,'방문') for key,area in VIEW_AREAS.items())
        for old,area,kind in events:
            db.execute("""INSERT INTO confluence_studio.user_activity
                (request_id,user_id,action,event_kind,started_at,duration_ms,http_status,outcome)
                SELECT request_id,user_id,%s,%s,started_at,duration_ms,http_status,outcome
                FROM confluence_studio.user_activity_api_archive WHERE action=%s""",(area,kind,old))
            db.execute('UPDATE confluence_studio.llm_token_usage SET action=%s WHERE action=%s',(area,old))
    if db.execute("SELECT to_regclass('confluence_studio.work_history') AS old").fetchone()['old']:
        db.execute("""INSERT INTO confluence_studio.write_pages
            (page_id,user_id,confluence_user_key,version,snapshot,receipt,updated_at)
            SELECT work_id,user_id,confluence_user_key,version,snapshot-'chat',receipt,updated_at
            FROM confluence_studio.work_history""")
        db.execute("""INSERT INTO confluence_studio.modification_chats
            (page_id,turn_no,user_message,assistant_reply,created_at)
            SELECT work_id,turn_no,turn->>'message',turn->>'reply',NULL
            FROM confluence_studio.work_history CROSS JOIN LATERAL
              jsonb_array_elements(snapshot->'chat') WITH ORDINALITY AS chat(turn,turn_no)""")
        db.execute('ALTER TABLE confluence_studio.work_history RENAME TO work_history_archive')
    # timestamptz columns retain their instant; only older JSON receipts carry a literal UTC offset.
    db.execute("SET LOCAL TIME ZONE 'Asia/Seoul'")
    db.execute("""UPDATE confluence_studio.write_pages SET receipt=jsonb_set(receipt,'{published_at}',
        to_jsonb((receipt->>'published_at')::timestamptz))
        WHERE receipt ? 'published_at' AND right(receipt->>'published_at',6)<>'+09:00'""")


if __name__ == '__main__':
    with database() as conn:
        migrate(conn)
