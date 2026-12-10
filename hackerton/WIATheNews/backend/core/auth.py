"""One local workspace identity for newsletter ownership; no sessions or passwords."""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from backend.core.paths import PROJECT_DIR

DB_PATH = PROJECT_DIR / "app.db"
LOCAL_USER = {"user_id":"local", "employee_id":"local", "full_name":"로컬 워크스페이스",
              "team_name":"WIATheNews", "role_name":"편집자", "email":"", "is_admin":False}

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

def member_user():
    return LOCAL_USER

def admin_user():
    return LOCAL_USER
