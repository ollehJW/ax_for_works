import base64
import os
from urllib.parse import urlencode, urlsplit
from uuid import UUID

import httpx
from fastapi import HTTPException


def site():
    url = os.environ["CONFLUENCE_BASE_URL"].rstrip("/")
    target = urlsplit(url)
    if target.scheme != "https" or not (target.hostname or "").endswith(".atlassian.net") or target.path != "/wiki":
        raise HTTPException(503, "Confluence Cloud 사이트 설정을 확인해 주세요.")
    return url


def api_base():
    cloud_id = UUID(os.environ["CONFLUENCE_CLOUD_ID"])
    return f"https://api.atlassian.com/ex/confluence/{cloud_id}/wiki"


def credentials(email, token):
    return "Basic " + base64.b64encode(f"{email}:{token}".encode()).decode()


def confluence_get(token, path):
    try:
        return httpx.get(api_base() + path, headers={"Authorization": token, "Accept": "application/json"},
                         timeout=15, follow_redirects=False)
    except httpx.RequestError:
        raise HTTPException(503, "Confluence Cloud에 접속할 수 없습니다. 잠시 후 다시 확인해 주세요.") from None


def current_profile(token):
    response = confluence_get(token, "/rest/api/user/current")
    if response.status_code in (401, 403):
        return None
    if response.status_code != 200:
        raise HTTPException(503, "Confluence Cloud가 사용자 확인 요청을 처리하지 못했습니다.")
    try:
        person = response.json()
    except ValueError:
        person = None
    if isinstance(person, dict) and person.get("type") == "anonymous":
        return None
    if not isinstance(person, dict) or person.get("type") != "known" or not person.get("accountId"):
        raise HTTPException(503, "Confluence Cloud 사용자 정보를 확인할 수 없습니다.")
    return person["accountId"], person.get("displayName") or person["accountId"]


def lookup_space(token, key):
    response = confluence_get(token, "/api/v2/spaces?" + urlencode({"keys": key}))
    if response.status_code == 401:
        raise HTTPException(409, "Confluence Cloud 계정을 다시 연결해 주세요.")
    if response.status_code in (403, 404):
        raise HTTPException(403, "스페이스 조회 권한을 확인해 주세요.")
    try:
        response.raise_for_status()
        for item in response.json()["results"]:
            if item["key"].casefold() == key.casefold() and item["name"] and str(item["id"]).isdigit():
                return item
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(502, "Cloud 스페이스 정보를 확인하지 못했습니다.") from None
    raise HTTPException(422, "스페이스 키와 조회 권한을 확인해 주세요.")
