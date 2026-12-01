import asyncio
import logging
from contextvars import ContextVar
from datetime import datetime
from time import monotonic
from uuid import uuid4

from psycopg import Error
from starlette.concurrency import run_in_threadpool

from .db import STUDIO_TIMEZONE, database

active = ContextVar('studio_activity', default=None)
logger = logging.getLogger(__name__)


LLM_OPERATIONS = {'/api/draft': '초안 생성', '/api/draft/revise': '초안 수정',
                  '/api/edit/revise': '기존 페이지 수정', '/api/templates/extract': '템플릿 추출'}

VIEW_AREAS = {'edit': '페이지 편집', 'compose': '페이지 작성', 'templates': '템플릿 관리',
              'marketplace': '마켓플레이스', 'history': '작업 기록'}
# Count explicit user operations. Preview rendering, automatic saves, and list refreshes are support requests.
WORK_AREAS = {
    'POST /api/edit/revise': '페이지 편집', 'POST /api/edit/save': '페이지 편집',
    'POST /api/draft': '페이지 작성', 'POST /api/draft/revise': '페이지 작성',
    'POST /api/draft/publish': '페이지 작성', 'POST /api/draft/history/publish': '페이지 작성',
    'POST /api/templates/extract': '템플릿 관리', 'POST /api/templates/save': '템플릿 관리',
    'POST /api/templates/rename': '템플릿 관리', 'POST /api/templates/delete': '템플릿 관리',
    'POST /api/marketplace/share': '마켓플레이스', 'POST /api/marketplace/withdraw': '마켓플레이스',
    'POST /api/marketplace/copy': '마켓플레이스',
    'POST /api/draft/history/remove': '작업 기록',
    'POST /api/connection': '연결 관리', 'POST /api/spaces': '스페이스 관리',
}


def write(sql, params):
    try:
        with database() as db:
            db.execute(sql, params)
    except Error:
        logger.exception('Unable to persist Studio usage metadata')


class ActivityMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or scope['path'] == '/api/health':
            return await self.app(scope, receive, send)
        started = datetime.now(STUDIO_TIMEZONE)
        clock = monotonic()
        event = {'id':uuid4(), 'action':WORK_AREAS.get(scope['method'] + ' ' + scope['path']), 'kind':'작업', 'operation':LLM_OPERATIONS.get(scope['path']), 'failed':False}
        scope.setdefault('state', {})['activity'] = event
        token = active.set(event)
        status = 500
        finished = False

        async def measured_send(message):
            nonlocal status, finished
            if message['type'] == 'http.response.start':
                status = message['status']
            await send(message)
            if message['type'] == 'http.response.body' and not message.get('more_body'):
                finished = True
        try:
            await self.app(scope, receive, measured_send)
        finally:
            active.reset(token)
            if event.get('user') and event.get('action'):
                outcome = 'error' if status >= 400 or event['failed'] else 'success' if finished else 'interrupted'
                await run_in_threadpool(write, """INSERT INTO confluence_studio.user_activity
                    (request_id,user_id,action,event_kind,started_at,duration_ms,http_status,outcome)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (event['id'],event['user'],event['action'],event['kind'],started,round((monotonic()-clock)*1000),status,outcome))


async def measured_completion(client, **kwargs):
    event = active.get()
    if not event or not event.get('user'):
        return await client.chat.completions.create(**kwargs)
    started = datetime.now(STUDIO_TIMEZONE)
    response = None
    outcome = 'error'
    try:
        response = await client.chat.completions.create(**kwargs)
        outcome = 'success'
        return response
    except asyncio.CancelledError:
        outcome = 'interrupted'
        raise
    finally:
        usage = getattr(response, 'usage', None)
        await run_in_threadpool(write, """INSERT INTO confluence_studio.llm_token_usage
            (request_id,user_id,action,model,called_at,outcome,input_tokens,output_tokens,total_tokens,
            cached_input_tokens,reasoning_tokens,operation) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (event['id'],event['user'],event['action'],getattr(response,'model',None) or kwargs['model'],
             started,outcome,getattr(usage,'prompt_tokens',None),getattr(usage,'completion_tokens',None),
             getattr(usage,'total_tokens',None),getattr(getattr(usage,'prompt_tokens_details',None),'cached_tokens',None),
             getattr(getattr(usage,'completion_tokens_details',None),'reasoning_tokens',None),event.get('operation')))
