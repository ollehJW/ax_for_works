from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from ..authoring.publish import ImageAsset, Publication, publish
from ..authoring.schemas import RevisionTurn
from ..core.db import database
from ..core.security import account

router = APIRouter(prefix='/api/draft/history')


class Reference(BaseModel):
    work_id: UUID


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


class Save(Version):
    snapshot: Snapshot


SCOPE = """FROM confluence_studio.work_history h JOIN confluence_studio.connections c
           USING(user_id,confluence_user_key) WHERE h.user_id=%s"""


@router.post('/list')
def listing(user=Depends(account)):
    with database() as db:
        return db.execute("""SELECT work_id, updated_at, receipt IS NOT NULL AS published,
            snapshot->>'title' AS title, snapshot->>'space_name' AS space_name """
            + SCOPE + ' ORDER BY updated_at DESC,work_id', (user,)).fetchall()


@router.post('/get')
def get(body: Reference, user=Depends(account)):
    with database() as db:
        row = db.execute('SELECT work_id,version,snapshot,receipt ' + SCOPE + ' AND work_id=%s',
                         (user,body.work_id)).fetchone()
    if not row:
        raise HTTPException(404, '작업 기록을 찾을 수 없습니다.')
    return row


@router.post('/save')
def save(body: Save, user=Depends(account)):
    snapshot = Jsonb(body.snapshot.model_dump())
    with database() as db:
        if body.version == 0:
            row = db.execute("""INSERT INTO confluence_studio.work_history
                (user_id,confluence_user_key,work_id,snapshot)
                SELECT user_id,confluence_user_key,%s,%s FROM confluence_studio.connections WHERE user_id=%s
                ON CONFLICT DO NOTHING RETURNING version""",(body.work_id,snapshot,user)).fetchone()
        else:
            row = db.execute("""UPDATE confluence_studio.work_history h SET snapshot=%s,version=version+1,
                updated_at=now() FROM confluence_studio.connections c WHERE h.user_id=c.user_id AND
                h.confluence_user_key=c.confluence_user_key AND h.user_id=%s AND work_id=%s
                AND version=%s AND receipt IS NULL RETURNING version""",(snapshot,user,body.work_id,body.version)).fetchone()
        if not row:
            row = db.execute('SELECT version ' + SCOPE + ' AND work_id=%s AND version=%s AND snapshot=%s AND receipt IS NULL',
                             (user,body.work_id,body.version+1,snapshot)).fetchone()
    if not row:
        raise HTTPException(409, '작업 기록이 변경되었습니다. 작업 기록에서 다시 열어 주세요.')
    return row


@router.post('/publish')
def publish_record(body: Version, user=Depends(account)):
    with database() as db:
        row = db.execute('SELECT version,snapshot,receipt,h.confluence_user_key ' + SCOPE + ' AND work_id=%s FOR UPDATE OF h FOR SHARE OF c',
                         (user,body.work_id)).fetchone()
        if not row:
            raise HTTPException(404, '작업 기록을 찾을 수 없습니다.')
        if row['receipt']:
            return row['receipt']
        if row['version'] != body.version:
            raise HTTPException(409, '최신 초안을 다시 열어 주세요.')
        snapshot = row['snapshot']
        result = publish(Publication.model_validate(snapshot), user)
        receipt = {**result, 'published_at':datetime.now(timezone.utc).isoformat(),
                   'image_count':len(snapshot['images']),
                   **{key:snapshot[key] for key in ('title','space_name','parent_title')}}
        db.execute("""UPDATE confluence_studio.work_history h SET receipt=%s,updated_at=now()
            WHERE h.user_id=%s AND h.confluence_user_key=%s AND work_id=%s""",
            (Jsonb(receipt),user,row['confluence_user_key'],body.work_id))
        return receipt
