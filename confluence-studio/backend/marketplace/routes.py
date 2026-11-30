from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..core.db import database
from ..core.security import account
from ..templates.routes import TemplateReference

router = APIRouter(prefix='/api/marketplace')


class Listing(BaseModel):
    id: int = Field(gt=0, le=9223372036854775807)


@router.post('/share')
def share(body: TemplateReference, user=Depends(account)):
    with database() as db:
        row = db.execute("""INSERT INTO confluence_studio.marketplace_templates
            (user_id, confluence_user_key, source_id, blueprint, publisher_name, publisher_position, publisher_team)
            SELECT t.user_id,t.confluence_user_key,t.page_id,t.blueprint,
                   coalesce(nullif(i.name,''),u.full_name),coalesce(nullif(i.ex_pos_name,''),u.fallback_position,''),
                   coalesce(nullif(btrim(i.ex_eng_dept_name),''),nullif(btrim(d.dept_name),''),
                            nullif(btrim(i.dept_name),''),u.legacy_team_name,'')
              FROM confluence_studio.templates t
              JOIN confluence_studio.connections c USING(user_id,confluence_user_key)
              JOIN platform.users u USING(user_id)
              JOIN platform.accounts a USING(user_id)
              LEFT JOIN wia_platform.departments_org d ON d.dept_id=u.team_id
              LEFT JOIN LATERAL (SELECT name,ex_pos_name,ex_eng_dept_name,dept_name FROM wia_platform.users_info
                   WHERE emp_no=a.hr_emp_no OR loginid=a.employee_id
                   ORDER BY (emp_no=a.hr_emp_no) DESC NULLS LAST LIMIT 1) i ON true
             WHERE t.user_id=%s AND t.page_id=%s
            ON CONFLICT (user_id,confluence_user_key,source_id) DO NOTHING RETURNING id""",
            (user,body.page_id)).fetchone()
        if not row:
            existing = db.execute("""SELECT id FROM confluence_studio.marketplace_templates
                JOIN confluence_studio.connections USING(user_id,confluence_user_key)
                WHERE user_id=%s AND source_id=%s""",(user,body.page_id)).fetchone()
            if existing:
                raise HTTPException(409, '이미 등록한 템플릿입니다. 마켓플레이스에서 확인해 주세요.')
            raise HTTPException(404, '공유할 템플릿을 찾을 수 없습니다.')
        return row


@router.post('/list')
def listings(user=Depends(account)):
    with database() as db:
        return db.execute("""SELECT m.id, m.blueprint->>'name' AS name, m.blueprint->>'purpose' AS purpose,
            jsonb_path_query_array(m.blueprint, '$.layout[0 to 3]') AS layout,
            jsonb_path_query_array(m.blueprint, '$.sections[0 to 1]') AS sections,
            (SELECT count(*) FROM confluence_studio.marketplace_imports i WHERE i.listing_id=m.id) AS share_count,
            m.publisher_name,m.publisher_position,m.publisher_team,m.published_at,m.user_id=%s AS mine
            FROM confluence_studio.marketplace_templates m ORDER BY m.published_at DESC,m.id DESC""",
            (user,)).fetchall()


@router.post('/preview')
def preview(body: Listing, user=Depends(account)):
    with database() as db:
        row = db.execute("""SELECT blueprint, publisher_name, publisher_position, publisher_team, published_at,
            user_id=%s AS mine FROM confluence_studio.marketplace_templates WHERE id=%s""",
            (user,body.id)).fetchone()
    if not row:
        raise HTTPException(404, '공유가 해지된 템플릿입니다.')
    return row


@router.post('/withdraw')
def withdraw(body: Listing, user=Depends(account)):
    with database() as db:
        row = db.execute('DELETE FROM confluence_studio.marketplace_templates WHERE id=%s AND user_id=%s RETURNING id',
                         (body.id,user)).fetchone()
    if not row:
        raise HTTPException(404, '내가 등록한 템플릿을 찾을 수 없습니다.')
    return row


class TemplateCopy(Listing):
    name: str | None = Field(default=None, min_length=1, max_length=120)


@router.post('/copy')
def copy_template(body: TemplateCopy, user=Depends(account)):
    name = body.name.strip() if body.name is not None else None
    if name == '':
        raise HTTPException(422, '템플릿 이름을 입력해 주세요.')
    with database() as db:
        row = db.execute("""INSERT INTO confluence_studio.templates(user_id,confluence_user_key,page_id,version,blueprint)
            SELECT c.user_id,c.confluence_user_key,'m' || m.id::text,1,
                jsonb_set(m.blueprint,'{name}',to_jsonb(coalesce(%s::text,m.blueprint->>'name')))
            FROM confluence_studio.connections c CROSS JOIN confluence_studio.marketplace_templates m
            WHERE c.user_id=%s AND m.id=%s AND m.user_id<>c.user_id
            ON CONFLICT DO NOTHING RETURNING page_id,blueprint""",(name,user,body.id)).fetchone()
        if row:
            db.execute("""INSERT INTO confluence_studio.marketplace_imports (listing_id,user_id)
                VALUES (%s,%s) ON CONFLICT DO NOTHING""",(body.id,user))
    if not row:
        raise HTTPException(409, '이미 추가했거나 현재 추가할 수 없는 템플릿입니다.')
    return row
