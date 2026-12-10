"""Local accounts for the standalone submission."""
import hashlib
import hmac
import os
import re
import secrets
import time
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from backend.core.auth import COOKIE, database, member_user, now

router = APIRouter(prefix="/api/auth")
TTL = 8 * 3600


def initialize():
    with database() as db:
        db.executescript("""
            CREATE UNIQUE INDEX IF NOT EXISTS user_employee_login ON users(employee_id COLLATE NOCASE);
            CREATE TABLE IF NOT EXISTS account_credentials(
                user_id TEXT PRIMARY KEY REFERENCES users(user_id), organization TEXT NOT NULL,
                salt BLOB NOT NULL, verifier BLOB NOT NULL, recovery_digest BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS account_sessions(
                digest TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(user_id), expires INTEGER NOT NULL);
        """)


class Login(BaseModel):
    employee_id: str = Field(min_length=1, max_length=40, pattern=r'^[a-zA-Z0-9._-]+$')
    password: str = Field(min_length=1, max_length=128)


class Registration(Login):
    full_name: str = Field(min_length=1, max_length=80)
    team_name: str = Field(min_length=1, max_length=80)
    role_name: str = Field(min_length=1, max_length=80)
    organization: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=254, pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')


class Reset(Login):
    recovery_code: str = Field(min_length=1, max_length=128)


def digest(value):
    return hashlib.sha256(value.encode()).digest()


def verifier(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000)


def new_credentials(password):
    if len(password)<8 or not all(re.search(pattern,password) for pattern in (r'[A-Za-z]',r'\d',r'[^\w\s]')):
        raise HTTPException(422,"영문, 숫자, 특수문자를 포함해 8자 이상 입력하세요.")
    salt = os.urandom(16)
    code = secrets.token_urlsafe(24)
    return salt, verifier(password,salt), code


@router.get("/registration-options")
def options():
    with database() as db:
        return {key:[r[0] for r in db.execute(query)] for key,query in (
            ("teams","SELECT DISTINCT name FROM teams ORDER BY name"),
            ("roles","SELECT DISTINCT name FROM roles ORDER BY name"),
            ("organizations","SELECT DISTINCT organization FROM account_credentials ORDER BY organization"))}


@router.post("/register")
def register(body: Registration):
    salt, hashed, code = new_credentials(body.password)
    uid = str(uuid4())
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM users WHERE employee_id=? COLLATE NOCASE",(body.employee_id,)).fetchone():
            raise HTTPException(409,"이미 등록된 사번입니다.")
        refs=[]
        for table, field, name in (("teams","team_id",body.team_name),("roles","role_id",body.role_name)):
            name=name.strip()
            if not name: raise HTTPException(422,"팀과 직급을 입력하세요.")
            row=db.execute(f"SELECT {field} FROM {table} WHERE name=?",(name,)).fetchone()
            ref=row[0] if row else str(uuid4())
            if not row: db.execute(f"INSERT INTO {table} VALUES (?,?)",(ref,name))
            refs.append(ref)
        db.execute("INSERT INTO users VALUES (?,?,?,?,?,?,1,0,?,?)",(uid,body.employee_id,body.full_name.strip(),*refs,body.email,now(),now()))
        db.execute("INSERT INTO account_credentials VALUES (?,?,?,?,?)",(uid,body.organization.strip(),salt,hashed,digest(code)))
    return {"message":"계정을 생성했습니다. 비밀번호 복구 코드를 보관해 주세요. "+code}


@router.post("/login")
def login(body: Login,request:Request,response:Response):
    with database() as db:
        row=db.execute("""SELECT u.user_id,c.salt,c.verifier FROM users u JOIN account_credentials c USING(user_id)
                          WHERE employee_id=? COLLATE NOCASE AND is_active=1""",(body.employee_id,)).fetchone()
        actual=verifier(body.password,row["salt"] if row else bytes(16))
        if not row or not hmac.compare_digest(actual,row["verifier"]):
            raise HTTPException(401,"사번 또는 비밀번호를 확인해 주세요.")
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM account_credentials WHERE user_id=? AND verifier=?", (row["user_id"],actual)).fetchone():
            raise HTTPException(401,"비밀번호가 변경되었습니다. 다시 로그인해 주세요.")
        token=secrets.token_urlsafe(32)
        db.execute("DELETE FROM account_sessions WHERE expires<=? OR digest=?", (int(time.time()),digest(request.cookies.get(COOKIE,"")).hex()))
        db.execute("INSERT INTO account_sessions VALUES (?,?,?)",(digest(token).hex(),row["user_id"],int(time.time())+TTL))
    response.set_cookie(COOKIE,token,max_age=TTL,httponly=True,samesite="lax",secure=request.url.scheme=="https")
    return {"user_id":row["user_id"]}


@router.get("/me")
def me(user=Depends(member_user)):
    return user


@router.post("/logout")
def logout(request: Request,response: Response):
    with database() as db:
        db.execute("DELETE FROM account_sessions WHERE digest=?",(digest(request.cookies.get(COOKIE,"")).hex(),))
    response.delete_cookie(COOKIE)
    return {"ok":True}


@router.post("/reset-password")
def reset(body: Reset):
    salt, hashed, code=new_credentials(body.password)
    with database() as db:
        row=db.execute("""SELECT c.user_id FROM account_credentials c JOIN users u USING(user_id)
            WHERE u.employee_id=? COLLATE NOCASE AND c.recovery_digest=? AND u.is_active=1""",(body.employee_id,digest(body.recovery_code))).fetchone()
        if not row: raise HTTPException(400,"사번과 복구 코드를 확인해 주세요.")
        changed=db.execute("UPDATE account_credentials SET salt=?,verifier=?,recovery_digest=? WHERE user_id=? AND recovery_digest=?",
                   (salt,hashed,digest(code),row[0],digest(body.recovery_code)))
        if not changed.rowcount: raise HTTPException(400,"사용한 복구 코드입니다.")
        db.execute("DELETE FROM account_sessions WHERE user_id=?",(row[0],))
    return {"message":"비밀번호가 변경되었습니다. 새 복구 코드를 보관해 주세요. "+code}


if __name__ == "__main__":
    # Enable the historical demo workspace without distributing a shared password.
    from getpass import getpass
    from backend.core.auth import init_db
    init_db()
    initialize()
    salt, hashed, code = new_credentials(getpass("로컬 시연 계정(local)의 새 비밀번호: "))
    with database() as db:
        db.execute("INSERT OR REPLACE INTO account_credentials VALUES ('local','WIATheNews',?,?,?)",
                   (salt,hashed,digest(code)))
        db.execute("DELETE FROM account_sessions WHERE user_id='local'")
    print("시연 계정의 복구 코드:", code)
