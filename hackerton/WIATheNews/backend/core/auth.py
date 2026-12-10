"""SQLite workspace identities and session lookup."""
import hashlib
import os
import time
from fastapi import HTTPException, Request
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from backend.core.paths import PROJECT_DIR

DB_PATH = PROJECT_DIR / "app.db"
def now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def database():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')
    try:
        with conn:
            yield conn
    finally:
        conn.close()



def init_db():
    fd = os.open(DB_PATH, os.O_CREAT | os.O_RDWR, 0o600)
    os.close(fd)
    with database() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript("""
        CREATE TABLE IF NOT EXISTS teams(team_id TEXT PRIMARY KEY,name TEXT);
        CREATE TABLE IF NOT EXISTS roles(role_id TEXT PRIMARY KEY,name TEXT);
        CREATE TABLE IF NOT EXISTS users(user_id TEXT PRIMARY KEY,employee_id TEXT,full_name TEXT,
            team_id TEXT,role_id TEXT,email TEXT,is_active INTEGER,is_admin INTEGER,created_at TEXT,updated_at TEXT);
        INSERT OR IGNORE INTO teams VALUES ('local','WIATheNews');
        INSERT OR IGNORE INTO roles VALUES ('local','편집자');
        INSERT OR IGNORE INTO users VALUES ('local','local','로컬 워크스페이스','local','local','',1,0,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP);
        """)

COOKIE = "wiathenews_session"

def resolve_user(request):
    token = request.cookies.get(COOKIE, "")
    if not token or len(token) > 128:
        return None
    with database() as db:
        row = db.execute("""SELECT u.user_id,u.employee_id,u.full_name,u.email,u.is_admin,
                    t.name team_name,r.name role_name,c.organization
            FROM account_sessions s JOIN users u USING(user_id)
            JOIN account_credentials c USING(user_id)
            LEFT JOIN teams t ON t.team_id=u.team_id LEFT JOIN roles r ON r.role_id=u.role_id
            WHERE s.digest=? AND s.expires>? AND u.is_active=1""",
            (hashlib.sha256(token.encode()).hexdigest(), int(time.time()))).fetchone()
    return dict(row) if row else None

def member_user(request: Request):
    user = getattr(request.state, "account", None)
    if not user:
        raise HTTPException(401, "로그인이 필요합니다.")
    return user

def admin_user(request: Request):
    user = member_user(request)
    if not user["is_admin"]:
        raise HTTPException(403)
    return user
