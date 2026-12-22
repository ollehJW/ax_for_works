import hashlib
import os
import time
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, Request

from .db import database


def cipher():
    return Fernet(Path(os.environ["STUDIO_KEY_FILE"]).read_bytes().strip())


def account(request: Request):
    cookie = request.cookies.get("ax_platform_session", "")
    if not cookie or len(cookie) > 256:
        raise HTTPException(401, "AX for Works에 로그인해 주세요.")
    with database() as db:
        row = db.execute("""SELECT a.user_id,a.must_change_password,a.is_admin
            FROM platform.sessions s JOIN platform.accounts a USING(user_id)
            WHERE s.token_hash=%s AND s.expires_at>%s AND a.is_active""",
            (hashlib.sha256(cookie.encode()).hexdigest(), time.time())).fetchone()
    if not row:
        raise HTTPException(401, "AX for Works에 다시 로그인해 주세요.")
    if activity := getattr(request.state, "activity", None):
        activity["user"] = row["user_id"]
    if row["must_change_password"]:
        raise HTTPException(403, "AX for Works에서 비밀번호를 먼저 변경해 주세요.")
    request.state.is_admin = row["is_admin"]
    return row["user_id"]


def decrypt_token(encrypted):
    try:
        token = cipher().decrypt(bytes(encrypted)).decode("ascii")
        if not token.startswith("Basic "):
            raise HTTPException(409, "Confluence Cloud 계정을 연결해 주세요.")
        return token
    except InvalidToken:
        raise HTTPException(503, "저장된 토큰을 읽을 수 없습니다. 서비스 관리자에게 문의해 주세요.") from None
