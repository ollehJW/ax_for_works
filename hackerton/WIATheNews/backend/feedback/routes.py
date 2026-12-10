"""Subscription source feedback and durable administrator-result notifications."""
import json
import re
from uuid import UUID
from pathlib import Path
from typing import Literal
from jinja2 import Environment,FileSystemLoader,select_autoescape
from fastapi import APIRouter,Depends,HTTPException,Query
from pydantic import BaseModel,ConfigDict,Field,field_validator,model_validator
from backend.core.auth import database,now,admin_user,member_user
from backend.subscriptions.members import ACCESS
from backend.subscriptions.subscriptions import sample_info
from backend.mail import delivery
from backend.admin.subscriptions import SourceConditions,PublicationUpdate,detail as subscription_detail,update_publication_in_db

router=APIRouter(prefix='/api')
templates=Environment(loader=FileSystemLoader(Path(__file__).resolve().parents[1]/'template'),autoescape=select_autoescape(['html']))


def init_feedback_db():
    with database() as db:
        db.execute('''CREATE TABLE IF NOT EXISTS subscription_feedback (
            feedback_id TEXT PRIMARY KEY,
            subscription_id TEXT REFERENCES subscriptions(subscription_id) ON DELETE SET NULL,
            sample_id TEXT REFERENCES sample_newsletters(sample_id) ON DELETE SET NULL,
            user_id TEXT REFERENCES users(user_id) ON DELETE SET NULL,
            requester_name TEXT NOT NULL,requester_email TEXT NOT NULL,
            subscription_name TEXT NOT NULL,topic TEXT NOT NULL,
            conditions_json TEXT NOT NULL CHECK(json_valid(conditions_json) AND json_type(conditions_json)='object'),content TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','completed','held')),
            revision INTEGER NOT NULL DEFAULT 0,
            response TEXT,handled_by TEXT REFERENCES users(user_id) ON DELETE SET NULL,
            created_at TEXT NOT NULL,handled_at TEXT,
            notifications_json TEXT NOT NULL DEFAULT '[]' CHECK(json_valid(notifications_json) AND json_type(notifications_json)='array'))''')
        db.execute('CREATE INDEX IF NOT EXISTS feedback_status_created ON subscription_feedback(status,created_at)')
        # A process may have stopped after SMTP accepted the message. Do not resend.
        for row in db.execute("SELECT feedback_id,notifications_json FROM subscription_feedback"):
            events=json.loads(row['notifications_json']);changed=False
            for event in events:
                if event['mail_status']=='processing':event['mail_status']='unknown';changed=True
            if changed:db.execute('UPDATE subscription_feedback SET notifications_json=? WHERE feedback_id=?',(json.dumps(events,ensure_ascii=False),row['feedback_id']))


def unpack(row):
    value=dict(row)
    value['conditions']=json.loads(value.pop('conditions_json'))
    value['notifications']=json.loads(value.pop('notifications_json'))
    return value


class FeedbackBody(BaseModel):
    model_config=ConfigDict(extra='forbid')
    request_id: UUID
    content: str=Field(min_length=10,max_length=4000)

    @field_validator('content')
    @classmethod
    def clean(cls,value):
        value=value.strip()
        if len(value)<10:raise ValueError('변경할 쿼리·도메인과 이유를 10자 이상 작성해 주세요.')
        return value


@router.post('/subscriptions/{sid}/feedback')
def create_feedback(sid: str,body: FeedbackBody,user=Depends(member_user)):
    fid=str(body.request_id)
    with database() as db:
        db.execute('BEGIN IMMEDIATE')
        sub=db.execute(f"SELECT s.* FROM subscriptions s WHERE s.subscription_id=? AND s.status!='cancelled' AND {ACCESS}",(sid,user['user_id'],user['user_id'])).fetchone()
        if not sub:raise HTTPException(404,'피드백을 요청할 수 있는 구독을 찾을 수 없습니다.')
        existing=db.execute('SELECT * FROM subscription_feedback WHERE feedback_id=?',(fid,)).fetchone()
        if existing:
            if existing['user_id']!=user['user_id'] or existing['subscription_id']!=sid or existing['content']!=body.content:raise HTTPException(409,'다른 요청에 사용된 요청 ID입니다.')
            return {'feedback_id':fid,'status':existing['status']}
        person=db.execute('SELECT full_name,email FROM users WHERE user_id=?',(user['user_id'],)).fetchone()
        email=person['email'].strip().lower()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):raise HTTPException(422,'처리 결과를 받을 이메일이 없습니다. 관리자에게 계정 이메일 등록을 요청해 주세요.')
        sample=sample_info(db,sub['sample_id'])
        setting=db.execute('SELECT name FROM subscription_settings WHERE subscription_id=?',(sid,)).fetchone()
        conditions={k:sample[k] for k in ('queries','domains','search_all_domains')}
        db.execute('''INSERT INTO subscription_feedback(feedback_id,subscription_id,sample_id,user_id,requester_name,requester_email,
            subscription_name,topic,conditions_json,content,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)''',
            (fid,sid,sub['sample_id'],user['user_id'],person['full_name'],email,setting['name'] if setting else sample['topic'],sample['topic'],json.dumps(conditions,ensure_ascii=False),body.content,now()))
    return {'feedback_id':fid,'status':'pending'}
