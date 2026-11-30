import os
import re
import secrets
from pathlib import Path
from urllib.parse import quote, unquote, urlencode, urljoin, urlsplit

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from lxml import html
from openai import OpenAIError
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from ..authoring.routes import complete_json, connected_token, stream_completion
from ..authoring.schemas import RevisionTurn
from ..authoring.storage import fragment, safe_view
from ..templates.routes import PageInput, fetch_page, page_path, strict_schema
from .document import Document

router = APIRouter(prefix='/api/edit')
PROMPT = Path(__file__).with_name('revision.txt').read_text()
EXPAND = 'body.storage,version'


class Edit(BaseModel):
    page_id: str = Field(pattern=r'^[0-9]{1,20}$')
    version: int = Field(gt=0)
    title: str = Field(min_length=1, max_length=255)
    storage: str = Field(max_length=500000)


class Revision(Edit):
    message: str = Field(min_length=1, max_length=4000)
    history: list[RevisionTurn] = Field(default_factory=list, max_length=10)


class Replacement(BaseModel):
    before: str
    after: str


class Answer(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    changes: list[Replacement]
    reply: str


def apply_changes(storage, changes):
    for change in changes:
        if not change.before or storage.count(change.before) != 1:
            raise ValueError('Ambiguous edit')
        storage = storage.replace(change.before, change.after, 1)
        if len(storage) > 500000:
            raise ValueError('Page too large')
    return storage


def base():
    return os.environ['CONFLUENCE_BASE_URL'].rstrip('/')


def request(token, method, path, payload):
    try:
        result = httpx.request(method, base() + path, json=payload, timeout=30,
                               headers={'Authorization': 'Bearer ' + token, 'Accept': 'application/json'})
    except httpx.HTTPError:
        raise HTTPException(502, 'Confluence 응답을 확인할 수 없습니다. 페이지 상태를 확인해 주세요.') from None
    if result.status_code in (401, 403):
        raise HTTPException(403, 'Confluence 토큰과 페이지 편집 권한을 확인해 주세요.')
    if result.status_code == 409:
        raise HTTPException(409, '다른 변경사항이 있습니다. 최신 페이지를 다시 불러와 주세요.')
    if result.status_code == 400:
        raise HTTPException(422, 'Confluence가 변경을 적용하지 못했습니다. 제목 중복과 페이지 형식을 확인해 주세요.')
    if not result.is_success:
        raise HTTPException(502, 'Confluence가 편집 요청을 처리하지 못했습니다.')
    try:
        return result.json()
    except ValueError:
        raise HTTPException(502, 'Confluence 응답을 읽지 못했습니다. 페이지 상태를 확인해 주세요.') from None


def checked_document(token, body):
    page = fetch_page(token, f'/rest/api/content/{body.page_id}?expand={EXPAND}')
    if page['version']['number'] != body.version:
        raise HTTPException(409, '다른 변경사항이 있습니다. 최신 페이지를 다시 불러와 주세요.')
    return Document(page['body']['storage']['value'])


def render(token, page_id, doc, storage):
    marked, markers = doc.restore(storage, mark=True)
    result = request(token, 'POST', '/rest/api/contentbody/convert/view',
                     {'representation': 'storage', 'value': marked, 'content': {'id': page_id}})
    # Keep same-instance page attachments in the sanitized preview, including inline images.
    tree = html.fragment_fromstring(result['value'] or '<p></p>', create_parent='div')
    base_url = urlsplit(base())
    images = {}
    for img in tree.iter('img'):
        target = urlsplit(urljoin(base() + '/', img.get('src', '')))
        match = re.fullmatch(re.escape(base_url.path) + r'/download/(?:attachments|thumbnails)/(\d{1,20})/([^/]+)', target.path)
        if match and (target.scheme, target.netloc) == (base_url.scheme, base_url.netloc):
            marker = 'studio-img-' + secrets.token_hex(12)
            images[marker] = './api/edit/image?' + urlencode({'page_id': match[1], 'name': unquote(match[2])})
            img.tag = 'strong'
            img.attrib.clear()
            img.text = marker
    cleaned = safe_view(html.tostring(tree, encoding='unicode'), images, markers)
    tree = html.fromstring(cleaned)
    for slot in tree.xpath('.//*[@data-studio-image]'):
        slot.tag = 'img'
        slot.set('src', slot.attrib.pop('data-studio-image'))
        slot.set('alt', '페이지 첨부 이미지')
        slot.set('loading', 'lazy')
    return html.tostring(tree, encoding='unicode')


@router.get('/image')
def image(page_id: str = Query(pattern=r'^\d{1,20}$'), name: str = Query(min_length=1, max_length=255),
          token=Depends(connected_token)):
    if name in ('.', '..') or any(c in name for c in '/\\\x00'):
        raise HTTPException(422, '첨부 이름을 확인해 주세요.')
    try:
        with httpx.stream('GET', base() + '/download/attachments/' + page_id + '/' + quote(name, safe=''),
                          headers={'Authorization': 'Bearer ' + token}, timeout=15) as result:
            kind = result.headers.get('content-type', '').split(';')[0]
            if result.status_code != 200 or kind not in {'image/png','image/jpeg','image/gif','image/webp'}:
                raise HTTPException(404, '첨부 이미지를 표시할 수 없습니다.')
            data = bytearray()
            for part in result.iter_bytes():
                if len(data) + len(part) > 24000000:
                    raise HTTPException(413, '이미지가 너무 큽니다.')
                data.extend(part)
            return Response(bytes(data), media_type=kind)
    except httpx.HTTPError:
        raise HTTPException(502, '첨부 이미지를 불러오지 못했습니다.') from None


@router.post('/load')
def load(body: PageInput, token=Depends(connected_token)):
    page = fetch_page(token, page_path(body.url, EXPAND))
    doc = Document(page['body']['storage']['value'])
    storage = fragment(doc.root)
    if len(storage) > 500000:
        raise HTTPException(422, '편집할 페이지가 너무 큽니다.')
    return {'page_id': page['id'], 'title': page['title'], 'version': page['version']['number'],
            'storage': storage, 'view': render(token, page['id'], doc, storage)}


@router.post('/resume')
def resume(body: Edit, token=Depends(connected_token)):
    latest = fetch_page(token, f'/rest/api/content/{body.page_id}?expand={EXPAND}')
    if latest['version']['number'] != body.version:
        raise HTTPException(409, '원본 페이지 버전이 변경되었습니다. 최신 페이지를 새로 불러와 주세요.')
    doc = Document(latest['body']['storage']['value'])
    return {'view': render(token, body.page_id, doc, body.storage),
            'original_title': latest['title'], 'original_storage': fragment(doc.root),
            'url': base() + '/pages/viewpage.action?pageId=' + body.page_id}


@router.post('/revise')
async def revise(body: Revision, token=Depends(connected_token)):
    async def revision():
        try:
            doc = await run_in_threadpool(checked_document, token, body)
            doc.restore(body.storage)
            answer = Answer.model_validate(await complete_json(
                PROMPT, body.model_dump_json(exclude={'version', 'page_id'}), strict_schema(Answer), model='gpt-6-luna'))
            storage = apply_changes(body.storage, answer.changes)
            view = await run_in_threadpool(render, token, body.page_id, doc, storage)
            return {'title': answer.title, 'reply': answer.reply, 'storage': storage, 'view': view}
        except HTTPException as exc:
            return {'detail': exc.detail}
        except (ValueError, KeyError, OpenAIError):
            return {'detail': '수정 요청을 처리하지 못했습니다. 범위를 좁혀 다시 시도해 주세요.'}
    return stream_completion(revision)


def save(body: Edit, token=Depends(connected_token)):
    if not body.title.strip():
        raise HTTPException(422, '페이지 제목을 입력해 주세요.')
    doc = checked_document(token, body)
    storage, _ = doc.restore(body.storage)
    result = request(token, 'PUT', '/rest/api/content/' + body.page_id,
                     {'id': body.page_id, 'type': 'page', 'title': body.title.strip(),
                      'version': {'number': body.version + 1},
                      'body': {'storage': {'value': storage, 'representation': 'storage'}}})
    return {'version': result['version']['number'], 'url': base() + '/pages/viewpage.action?pageId=' + body.page_id}
