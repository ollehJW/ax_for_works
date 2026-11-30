from datetime import datetime
from uuid import UUID, uuid4
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from psycopg.types.json import Jsonb
from pydantic import AliasChoices, BaseModel, Field

from ..authoring.publish import ImageAsset, Publication, publish
from ..authoring.schemas import RevisionTurn
from ..core.activity import active
from ..core.db import STUDIO_TIMEZONE, database
from ..core.security import account, decrypt_token
from ..editing.routes import Edit, save as save_existing_page

router = APIRouter(prefix='/api/draft/history')
edit_router = APIRouter(prefix='/api/edit')


class Reference(BaseModel):
    kind: Literal['create', 'edit'] = 'create'
    page_id: UUID = Field(validation_alias=AliasChoices('page_id', 'work_id'))


class Version(Reference):
    version: int = Field(ge=0)


class DraftImage(ImageAsset):
    latex: str | None = None
    locations: list[str] = Field(default_factory=list)


class Snapshot(BaseModel):
    title: str = Field(max_length=255)
    storage: str = Field(min_length=1, max_length=100000)
    space_key: str = Field(min_length=1, max_length=255)
    space_name: str
    parent_id: str = Field(pattern=r'^[0-9]{1,20}$')
    parent_title: str
    images: list[DraftImage] = Field(default_factory=list, max_length=80)
    chat: list[RevisionTurn] = Field(default_factory=list)


class EditSnapshot(BaseModel):
    kind: Literal['edit']
    title: str = Field(max_length=255)
    storage: str = Field(max_length=500000)
    target_id: str = Field(pattern=r'^[0-9]{1,20}$')
    target_version: int = Field(gt=0)
    chat: list[RevisionTurn] = Field(default_factory=list)


class Save(Version):
    snapshot: EditSnapshot | Snapshot


def work_table(kind):
    return 'confluence_studio.edit_pages' if kind == 'edit' else 'confluence_studio.write_pages'


def chat_key(kind):
    return 'edit_page_id' if kind == 'edit' else 'page_id'


def scope(kind):
    return f'FROM {work_table(kind)} h JOIN confluence_studio.connections c USING(user_id,confluence_user_key) WHERE h.user_id=%s'


@router.post('/list')
def listing(user=Depends(account)):
    queries = [f"""SELECT page_id, page_id AS work_id, updated_at, receipt IS NOT NULL AS published,
               '{kind}' AS kind, receipt->>'url' AS url, snapshot->>'title' AS title, snapshot->>'space_name' AS space_name
               {scope(kind)}""" for kind in ('create', 'edit')]
    with database() as db:
        return db.execute(' UNION ALL '.join(queries) + ' ORDER BY updated_at DESC,page_id', (user,user)).fetchall()


@router.post('/get')
def get(body: Reference, user=Depends(account)):
    with database() as db:
        row = db.execute(f"""SELECT h.page_id,h.page_id AS work_id,version,receipt,
                snapshot || jsonb_build_object('chat',coalesce((
                    SELECT jsonb_agg(jsonb_build_object('message',user_message,'reply',assistant_reply) ORDER BY turn_no)
                    FROM confluence_studio.modification_chats t WHERE t.{chat_key(body.kind)}=h.page_id
                ),'[]'::jsonb)) AS snapshot """ + scope(body.kind) + ' AND h.page_id=%s',
                         (user,body.page_id)).fetchone()
    if not row:
        raise HTTPException(404, '작업 기록을 찾을 수 없습니다.')
    return row


@router.post('/save')
def save(body: Save, user=Depends(account)):
    if (body.kind == 'edit') != isinstance(body.snapshot, EditSnapshot):
        raise HTTPException(422, '작업 종류를 확인해 주세요.')
    snapshot = Jsonb(body.snapshot.model_dump(exclude={'chat'}))
    with database() as db:
        if body.version == 0:
            row = db.execute(f"""INSERT INTO {work_table(body.kind)}
                (user_id,confluence_user_key,page_id,snapshot)
                SELECT user_id,confluence_user_key,%s,%s FROM confluence_studio.connections WHERE user_id=%s
                ON CONFLICT DO NOTHING RETURNING version""",(body.page_id,snapshot,user)).fetchone()
        else:
            row = db.execute(f"""UPDATE {work_table(body.kind)} h SET snapshot=%s,version=version+1,
                updated_at=now() FROM confluence_studio.connections c WHERE h.user_id=c.user_id AND
                h.confluence_user_key=c.confluence_user_key AND h.user_id=%s AND page_id=%s
                AND version=%s AND receipt IS NULL RETURNING version""",(snapshot,user,body.page_id,body.version)).fetchone()
        retry = not row
        if retry:
            row = db.execute('SELECT version ' + scope(body.kind) + ' AND page_id=%s AND version=%s AND snapshot=%s AND receipt IS NULL FOR UPDATE OF h',
                             (user,body.page_id,body.version+1,snapshot)).fetchone()
        if not row:
            raise HTTPException(409, '작업 기록이 변경되었습니다. 작업 기록에서 다시 열어 주세요.')
        saved = db.execute(f"""SELECT user_message AS message,assistant_reply AS reply
            FROM confluence_studio.modification_chats WHERE {chat_key(body.kind)}=%s ORDER BY turn_no""",(body.page_id,)).fetchall()
        turns = [turn.model_dump() for turn in body.snapshot.chat]
        if turns[:len(saved)] != saved or (retry and len(turns) != len(saved)):
            raise HTTPException(409, '수정 대화가 변경되었습니다. 작업 기록에서 다시 열어 주세요.')
        for number,turn in enumerate(turns[len(saved):], start=len(saved)+1):
            db.execute(f"""INSERT INTO confluence_studio.modification_chats ({chat_key(body.kind)},turn_no,user_message,assistant_reply)
                VALUES (%s,%s,%s,%s)""",(body.page_id,number,turn['message'],turn['reply']))
    return row


@router.post('/publish')
def publish_record(body: Version, user=Depends(account)):
    with database() as db:
        row = db.execute('SELECT version,snapshot,receipt,h.confluence_user_key,c.token ' + scope(body.kind) + ' AND page_id=%s FOR UPDATE OF h FOR SHARE OF c',
                         (user,body.page_id)).fetchone()
        if not row:
            raise HTTPException(404, '작업 기록을 찾을 수 없습니다.')
        if row['receipt']:
            return row['receipt']
        if row['version'] != body.version:
            raise HTTPException(409, '최신 초안을 다시 열어 주세요.')
        snapshot = row['snapshot']
        if body.kind == 'edit':
            if event := active.get():
                event['action'] = '페이지 편집'
            edit = Edit(page_id=snapshot['target_id'], version=snapshot['target_version'],
                        title=snapshot['title'], storage=snapshot['storage'])
            result = save_existing_page(edit, decrypt_token(row['token']))
            receipt = {**result, 'kind': 'edit', 'title': edit.title}
        else:
            result = publish(Publication.model_validate(snapshot), user)
            receipt = {**result, 'image_count': len(snapshot['images']),
                       **{key:snapshot[key] for key in ('title','space_name','parent_title')}}
        receipt['published_at'] = datetime.now(STUDIO_TIMEZONE).isoformat()
        db.execute(f"""UPDATE {work_table(body.kind)} h SET receipt=%s,updated_at=now()
            WHERE h.user_id=%s AND h.confluence_user_key=%s AND page_id=%s""",
            (Jsonb(receipt),user,row['confluence_user_key'],body.page_id))
        return receipt

@router.post('/remove')
def remove(body: Reference, user=Depends(account)):
    with database() as db:
        row = db.execute(f"""DELETE FROM {work_table(body.kind)} h USING confluence_studio.connections c
            WHERE h.user_id=c.user_id AND h.confluence_user_key=c.confluence_user_key
              AND h.user_id=%s AND h.page_id=%s RETURNING h.page_id""",(user,body.page_id)).fetchone()
    if not row:
        raise HTTPException(404, '작업 기록을 찾을 수 없습니다.')
    return row


@edit_router.post('/save')
def complete_direct_edit(body: Edit, user=Depends(account)):
    # Older clients submit a complete edit without a Studio work ID.
    work_id = uuid4()
    snapshot = EditSnapshot(kind='edit', title=body.title, storage=body.storage,
                            target_id=body.page_id, target_version=body.version)
    record = save(Save(kind='edit', page_id=work_id, version=0, snapshot=snapshot), user)
    return publish_record(Version(kind='edit', page_id=work_id, version=record['version']), user)
