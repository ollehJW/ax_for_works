"""Platform administrator directory and grants to active accounts."""
import logging
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from backend.auth import ready_user
from backend.database import database


def require_admin(user=Depends(ready_user)):
    if not user["is_admin"]:
        raise HTTPException(403, "관리자만 이용할 수 있습니다.")
    return user


router = APIRouter(prefix="/api/admin/permissions", dependencies=[Depends(require_admin)])
ACCOUNTS = """
    SELECT a.user_id,a.employee_id,u.full_name,
           coalesce(nullif(btrim(h.ex_eng_dept_name),''),d.dept_name,'') AS team,
           a.is_admin, (a.is_active AND u.is_active) AS active
    FROM platform.accounts a JOIN platform.users u USING(user_id)
    LEFT JOIN wia_platform.users_info h ON h.emp_no=a.hr_emp_no
    LEFT JOIN wia_platform.departments_org d ON d.dept_id=u.team_id
"""


@router.get("")
def administrators():
    with database() as db:
        return db.execute(ACCOUNTS + " WHERE a.is_admin ORDER BY u.full_name,a.employee_id").fetchall()


@router.get("/employees")
def employees(q: str = Query(min_length=1, max_length=100),
              field: Literal["all", "team", "employee_id", "full_name"] = "all",
              page: int = Query(1, ge=1, le=10000)):
    term = q.strip()
    if not term:
        raise HTTPException(400, "검색어를 입력하세요.")
    columns = ["team", "employee_id", "full_name"] if field == "all" else [field]
    condition = " OR ".join(f"strpos(lower({col}),lower(%s))>0" for col in columns)
    with database() as db:
        rows = db.execute("WITH directory AS (" + ACCOUNTS + """
            UNION ALL SELECT NULL,btrim(h.loginid),h.name,coalesce(h.ex_eng_dept_name,''),false,false
            FROM wia_platform.users_info h WHERE nullif(btrim(h.loginid),'') IS NOT NULL
            AND NOT EXISTS (SELECT 1 FROM platform.accounts a WHERE a.hr_emp_no=h.emp_no
                            OR lower(a.employee_id)=lower(btrim(h.loginid)))
        ) SELECT * FROM directory WHERE """ + condition +
            " ORDER BY full_name,employee_id,user_id LIMIT 21 OFFSET %s",
            (*([term]*len(columns)), (page-1)*20)).fetchall()
    return {"rows": rows[:20], "more": len(rows)>20}


@router.put("/{user_id}")
def grant(user_id: str, actor=Depends(require_admin)):
    with database() as db:
        row = db.execute("""UPDATE platform.users u SET is_admin=true,updated_at=now()
            FROM platform.accounts a WHERE u.user_id=%s AND a.user_id=u.user_id
            AND a.is_active AND u.is_active AND NOT a.is_admin RETURNING u.employee_id""",(user_id,)).fetchone()
        if row is None and not db.execute("""SELECT 1 FROM platform.accounts a JOIN platform.users u USING(user_id)
                WHERE a.user_id=%s AND a.is_active AND u.is_active AND a.is_admin""",(user_id,)).fetchone():
            raise HTTPException(409, "활성화된 플랫폼 계정만 관리자에 추가할 수 있습니다.")
    if row:
        logging.getLogger("uvicorn.error").info("Platform admin grant actor=%s target=%s",actor["user_id"],user_id)
    return {"is_admin": True}
