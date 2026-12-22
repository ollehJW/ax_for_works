import re
from typing import Literal
from urllib.parse import parse_qs, unquote, urlencode, urlsplit

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..core.confluence import confluence_get, lookup_space
from ..core.db import database
from ..core.security import account, decrypt_token

router = APIRouter()


class SpaceInput(BaseModel):
    space_key: str


@router.post("/api/spaces")
def register_space(body: SpaceInput, user_id: str = Depends(account)):
    key = unquote(body.space_key.strip())
    if not key or len(key) > 255 or not re.fullmatch(r"~?[\w.@+-]+", key) or key in {".", ".."}:
        raise HTTPException(422, "Confluence 스페이스 키를 입력해 주세요.")
    with database() as db:
        connection = db.execute("""SELECT token, confluence_user_key FROM confluence_studio.connections
                WHERE user_id=%s""", (user_id,)).fetchone()
    if not connection:
        raise HTTPException(409, "Confluence 계정을 먼저 연결해 주세요.")
    space = lookup_space(decrypt_token(connection["token"]), key)
    with database() as db:
        current = db.execute("""SELECT user_id FROM confluence_studio.connections
                WHERE user_id=%s AND token=%s AND confluence_user_key=%s FOR UPDATE""",
                (user_id, connection["token"], connection["confluence_user_key"])).fetchone()
        if not current:
            raise HTTPException(409, "연결 정보가 변경되었습니다. 다시 확인해 주세요.")
        return db.execute("""INSERT INTO confluence_studio.registered_spaces
                (user_id,confluence_user_key,space_key,name) VALUES (%s,%s,%s,%s)
                ON CONFLICT (user_id,confluence_user_key,space_key) DO UPDATE SET name=excluded.name
                RETURNING space_key,name""", (user_id, connection["confluence_user_key"],
                                              space["key"], space["name"])).fetchone()


class PageBranch(BaseModel):
    space_key: str = Field(min_length=1, max_length=255)
    parent_id: str | None = Field(default=None, pattern=r"^[0-9]{1,20}$")
    start: str | Literal[0] = 0


@router.post("/api/pages")
def page_branch(body: PageBranch, user_id: str = Depends(account)):
    with database() as db:
        row = db.execute("""SELECT c.token FROM confluence_studio.connections c
            JOIN confluence_studio.registered_spaces s USING (user_id, confluence_user_key)
            WHERE c.user_id=%s AND s.space_key=%s""", (user_id, body.space_key)).fetchone()
    if not row:
        raise HTTPException(404, "등록한 스페이스를 확인해 주세요.")
    token = decrypt_token(row["token"])
    space_id = str(lookup_space(token, body.space_key)["id"])
    params = {"limit": 50}
    if body.start:
        params["cursor"] = body.start
    if body.parent_id:
        parent = confluence_get(token, f"/api/v2/pages/{body.parent_id}")
        if parent.status_code != 200 or str(parent.json().get("spaceId")) != space_id:
            raise HTTPException(404, "선택한 스페이스의 상위 페이지를 확인해 주세요.")
        path = f"/api/v2/pages/{body.parent_id}/direct-children"
    else:
        path = f"/api/v2/spaces/{space_id}/pages"
        params["depth"] = "root"
    response = confluence_get(token, path + "?" + urlencode(params))
    if response.status_code == 401:
        raise HTTPException(409, "Confluence 토큰을 다시 확인해 주세요.")
    if response.status_code in (403, 404):
        raise HTTPException(404, "페이지를 조회할 수 없습니다. 스페이스와 권한을 확인해 주세요.")
    if response.status_code != 200:
        raise HTTPException(503, "Confluence에서 페이지를 불러오지 못했습니다.")
    try:
        data = response.json()
        results = data["results"]
        if not isinstance(results, list):
            raise ValueError
        pages = []
        for item in results:
            if item.get("type", "page") != "page":
                continue
            if str(item.get("spaceId", space_id)) != space_id:
                raise HTTPException(404, "선택한 스페이스의 페이지가 아닙니다.")
            pages.append({"id": str(item["id"]), "title": item["title"], "has_children": None})
        link = data.get("_links", {}).get("next") or response.links.get("next", {}).get("url", "")
        cursor = parse_qs(urlsplit(link).query).get("cursor", [None])[0]
    except (ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(502, "Confluence 페이지 목록을 읽을 수 없습니다.") from None
    return {"pages": pages, "next_start": cursor}
