import re
from typing import Literal
from urllib.parse import parse_qs, unquote, urlencode, urlsplit

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..core.confluence import cloud_spaces, confluence_get, lookup_space, next_cursor, site
from ..core.db import database
from ..core.security import account, decrypt_token

router = APIRouter()


class SpaceInput(BaseModel):
    space_key: str = Field(min_length=1, max_length=2048)


class SpaceList(BaseModel):
    cursor: str | None = Field(default=None, max_length=4096)


def space_key(value, token):
    value = value.strip()
    if "/" in value:
        try:
            url = urlsplit(value)
            cloud = urlsplit(site())
            if url.scheme != "https" or url.netloc.lower() != cloud.netloc:
                raise ValueError
            match = re.fullmatch(r"/wiki/spaces/([^/]+)(?:/.*)?", url.path)
            if match:
                value = match[1]
            else:
                direct = re.fullmatch(r"/wiki/pages/([0-9]{1,20})(?:/.*)?", url.path)
                page_id = direct[1] if direct else parse_qs(url.query).get("pageId", [""])[0]
                if not re.fullmatch("[0-9]{1,20}", page_id) or not url.path.startswith("/wiki/pages/"):
                    raise ValueError
                page = confluence_get(token, "/api/v2/pages/" + page_id)
                if page.status_code != 200:
                    raise HTTPException(422, "페이지 주소와 접근 권한을 확인해 주세요.")
                spaces = cloud_spaces(token, {"ids": page.json()["spaceId"]})["spaces"]
                if len(spaces) != 1:
                    raise HTTPException(422, "페이지의 스페이스를 확인해 주세요.")
                return spaces[0]["key"]
        except ValueError:
            raise HTTPException(422, "연결한 Cloud 사이트의 /wiki/spaces/ 주소를 입력해 주세요.") from None
    key = unquote(value)
    if len(key) > 255 or not re.fullmatch(r"~?[\w.@+-]+", key) or key in {".", ".."}:
        raise HTTPException(422, "스페이스 키 또는 Cloud 스페이스 주소를 확인해 주세요.")
    return key


@router.post("/api/spaces/list")
def available_spaces(body: SpaceList, user_id: str = Depends(account)):
    with database() as db:
        row = db.execute("SELECT token FROM confluence_studio.connections WHERE user_id=%s", (user_id,)).fetchone()
    if not row:
        raise HTTPException(409, "Confluence Cloud 계정을 먼저 연결해 주세요.")
    params = {"status": "current", "limit": 50}
    if body.cursor:
        params["cursor"] = body.cursor
    return cloud_spaces(decrypt_token(row["token"]), params)


@router.post("/api/spaces")
def register_space(body: SpaceInput, user_id: str = Depends(account)):
    with database() as db:
        connection = db.execute("""SELECT token, confluence_user_key FROM confluence_studio.connections
                WHERE user_id=%s""", (user_id,)).fetchone()
    if not connection:
        raise HTTPException(409, "Confluence 계정을 먼저 연결해 주세요.")
    token = decrypt_token(connection["token"])
    space = lookup_space(token, space_key(body.space_key, token))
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
            if item.get("type", "page") != "page" or item.get("status", "current") != "current":
                continue
            if str(item.get("spaceId", space_id)) != space_id:
                raise HTTPException(404, "선택한 스페이스의 페이지가 아닙니다.")
            pages.append({"id": str(item["id"]), "title": item.get("title") or "제목 없음", "has_children": None})
        cursor = next_cursor(data, response)
    except (ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(502, "Confluence 페이지 목록을 읽을 수 없습니다.") from None
    return {"pages": pages, "next_start": cursor}
