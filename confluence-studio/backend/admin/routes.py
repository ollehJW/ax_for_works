from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, model_validator

from ..core.db import database
from ..core.security import account


def administrator(request: Request, user=Depends(account)):
    if not request.state.is_admin:
        raise HTTPException(403, '플랫폼 관리자만 접근할 수 있습니다.')
    return user


router = APIRouter(prefix='/api/admin', dependencies=[Depends(administrator)])


class Period(BaseModel):
    start: date
    end: date

    @model_validator(mode='after')
    def valid(self):
        if self.end < self.start or self.end == date.max:
            raise ValueError('Invalid dates')
        return self

    def bounds(self):
        return {'start': self.start, 'stop': self.end + timedelta(days=1)}


class WorkQuery(Period):
    state: Literal['pending', 'completed'] = 'completed'
    kind: Literal['all', 'create', 'edit'] = 'all'
    search: str = Field(default='', max_length=200)
    offset: int = Field(default=0, ge=0)


def listing(db, query, params, order):
    rows = db.execute(query + f' ORDER BY {order} LIMIT 51 OFFSET %(offset)s', params).fetchall()
    return {'rows': rows[:50], 'more': len(rows) > 50}


@router.post('/overview')
def overview(period: Period):
    bounds = period.bounds()
    with database() as db:
        counts = db.execute("""SELECT count(DISTINCT user_id) AS users,
            count(*) FILTER (WHERE event_kind='작업' AND outcome='error') AS failures
            FROM confluence_studio.user_activity WHERE started_at >= %(start)s AND started_at < %(stop)s""",bounds).fetchone()
        daily = db.execute("""SELECT completed_at::date AS day,
            count(*) FILTER (WHERE kind='create') AS created, count(*) FILTER (WHERE kind='edit') AS edited
            FROM confluence_studio.page_completions WHERE completed_at >= %(start)s AND completed_at < %(stop)s
            GROUP BY 1 ORDER BY 1""",bounds).fetchall()
        issues = db.execute("""SELECT a.started_at, coalesce(u.full_name,a.user_id) AS person, a.action,
            a.outcome, a.http_status, a.duration_ms FROM confluence_studio.user_activity a
            LEFT JOIN platform.users u USING(user_id) WHERE a.started_at >= %(start)s AND a.started_at < %(stop)s
            AND a.event_kind='작업' AND a.outcome IN ('error','interrupted') ORDER BY started_at DESC LIMIT 30""",bounds).fetchall()
    return {**counts, 'daily':daily, 'issues':issues}


@router.post('/work')
def work(body: WorkQuery):
    parts = ["""SELECT 'completed' AS state,kind,user_id,title,completed_at AS at,chat_count,work_id
                FROM confluence_studio.page_completions WHERE completed_at >= %(start)s AND completed_at < %(stop)s"""]
    for kind,table,fk in [('create','write_pages','page_id'),('edit','edit_pages','edit_page_id')]:
        parts.append(f"""SELECT 'pending','{kind}',user_id,snapshot->>'title',updated_at,
                      (SELECT count(*) FROM confluence_studio.modification_chats t WHERE t.{fk}=h.page_id),page_id
                      FROM confluence_studio.{table} h WHERE receipt IS NULL""")
    source = ' UNION ALL '.join(parts)
    filtered = f"""WITH works AS ({source}), filtered AS (
              SELECT w.*,coalesce(u.full_name,w.user_id) AS person,coalesce(d.dept_name,u.legacy_team_name,'') AS team
              FROM works w LEFT JOIN platform.users u USING(user_id)
              LEFT JOIN wia_platform.departments_org d ON d.dept_id=u.team_id
              WHERE (%(kind)s='all' OR w.kind=%(kind)s)
              AND (strpos(lower(w.title),lower(%(search)s))>0 OR strpos(lower(coalesce(u.full_name,w.user_id)),lower(%(search)s))>0
                   OR strpos(lower(w.user_id),lower(%(search)s))>0)) """
    params = dict(body.bounds(), kind=body.kind, search=body.search.strip(), offset=body.offset, state=body.state)
    with database() as db:
        counts = db.execute(filtered + """SELECT count(*) FILTER (WHERE state='pending') AS pending,
            count(*) FILTER (WHERE state='completed') AS completed FROM filtered""",params).fetchone()
        page = listing(db,filtered + """SELECT kind,title,at,chat_count,person,team,work_id
            FROM filtered WHERE state=%(state)s""",params,'at DESC,kind,work_id')
    return {**page,'counts':counts}


class TokenQuery(Period):
    group: Literal['operation','model','user'] = 'operation'


@router.post('/tokens')
def tokens(body: TokenQuery):
    source = """ FROM confluence_studio.llm_token_usage l LEFT JOIN platform.users u USING(user_id)
                 WHERE called_at >= %(start)s AND called_at < %(stop)s """
    metrics = """count(*) AS calls, coalesce(sum(input_tokens),0) AS input, coalesce(sum(output_tokens),0) AS output,
                 coalesce(sum(total_tokens),0) AS total, round(avg(output_tokens),1) AS average"""
    grouping = {'operation':"coalesce(operation,action || ' (세부 미기록)')",'model':'model','user':'l.user_id'}[body.group]
    label = 'coalesce(max(u.full_name),l.user_id)' if body.group=='user' else grouping
    with database() as db:
        summary = db.execute('SELECT '+metrics+source,body.bounds()).fetchone()
        groups = db.execute(f'SELECT {label} AS label, {metrics} {source} GROUP BY {grouping} ORDER BY total DESC,label',body.bounds()).fetchall()
        daily = db.execute('SELECT called_at::date AS day, coalesce(sum(total_tokens),0) AS total'+source+' GROUP BY 1 ORDER BY 1',body.bounds()).fetchall()
    return {'summary':summary,'groups':groups,'daily':daily}


class TemplateQuery(Period):
    sort: Literal['popular','newest'] = 'popular'
    offset: int = Field(default=0, ge=0)


@router.post('/templates')
def templates(body: TemplateQuery):
    params = dict(body.bounds(), offset=body.offset)
    source = """FROM confluence_studio.marketplace_templates m LEFT JOIN confluence_studio.marketplace_imports i
                ON i.listing_id=m.id WHERE m.published_at >= %(start)s AND m.published_at < %(stop)s """
    with database() as db:
        summary = db.execute('SELECT count(DISTINCT m.id) AS shared,count(DISTINCT i.user_id) AS users '+source,params).fetchone()
        rows = listing(db,"""SELECT m.blueprint->>'name' AS name,m.publisher_name,m.publisher_team,m.published_at,
                       count(i.user_id) AS imports """+source+' GROUP BY m.id', params,
                       ('imports DESC,' if body.sort=='popular' else '')+'m.published_at DESC,m.id DESC')
    return {**summary, **rows}
