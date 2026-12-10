"""Install the offline marketplace catalog once per local workspace."""
import gzip
import json
from pathlib import Path

from backend.core.auth import database, now
from backend.news.newsletter_rendering import render_newsletter
from backend.samples.runs import create_run

PUBLISHER = "market-editor"
SNAPSHOT = Path(__file__).with_name("editions") / "published.json.gz"
# Topic, public reading source, collection query, editorial focus.
MOCKS = [
    ("등속조인트와 전동 액슬", "sae.org", "electric axle CV joint NVH", "고토크 구간에서 조인트 각도와 회전수가 진동에 어떤 영향을 주는지 살펴봅니다. 내구 시험에서는 부트 온도와 그리스 상태도 함께 비교합니다."),
    ("차량 통합 열관리", "energy.gov", "EV integrated thermal management heat pump", "겨울철에는 실내 난방과 배터리 예열이 동시에 필요합니다. 히트펌프와 냉각수 회로가 폐열을 나누는 방식, 소비전력과 예열 시간의 관계를 살펴봅니다."),
    ("물류 로봇과 자율 이송", "ifr.org", "autonomous mobile robot intralogistics", "혼류 생산라인에 부품을 공급하는 AMR의 배차 기준을 살펴봅니다. 이동 속도뿐 아니라 교차로 대기, 충전 시간, 빈 차 이동까지 함께 비교합니다."),
    ("공작기계와 정밀 가공", "nist.gov", "machine tool thermal error compensation", "장시간 절삭하면 주축과 이송축의 온도가 달라집니다. 가공 전후의 치수 편차를 기록하고 열 보정이 필요한 구간을 찾는 방법을 정리합니다."),
    ("비전 검사와 품질 판정", "automate.org", "industrial machine vision surface inspection", "금속 표면의 반사와 조명 각도는 흠집 판정에 영향을 줍니다. 라인별로 정상 샘플을 확보하고 오검출률과 미검출률을 따로 확인하는 방법을 살펴봅니다."),
    ("회전체 진동과 설비 예지보전", "asme.org", "bearing vibration predictive maintenance", "베어링 상태를 비교하려면 회전수와 부하 조건을 먼저 맞춰야 합니다. 진동 추세와 정비 이력을 함께 읽어 점검 우선순위를 정하는 방법을 다룹니다."),
    ("제조 현장 에너지 절감", "iea.org", "industrial energy efficiency compressed air", "공장이 쉬는 시간에도 압축공기와 냉각수 계통에서 전력이 소모됩니다. 기저부하와 생산량당 사용량을 나누어 개선 전후를 비교합니다."),
    ("자동차 부품 공급망", "oecd.org", "automotive component supply chain resilience", "대체 공급처를 검토할 때는 가격 외에도 금형 이전, 품질 승인, 운송 시간을 함께 봐야 합니다. 조달 리드타임을 공정별로 나누어 점검합니다."),
]


def add_title(db, sid, item, editions):
    stamp = now()
    latest = editions[-1]
    db.execute("INSERT INTO sample_newsletters(sample_id,html_content,created_at,saved_at) VALUES (?,?,?,?)",
               (sid, latest["html_content"], stamp, stamp))
    run = create_run(db, sid, PUBLISHER, item["topic"], latest["coverage_start_date"], latest["coverage_end_date"])
    db.execute("UPDATE sample_runs SET status='completed',current_step='completed',completed_at=? WHERE run_id=?", (stamp, run))
    for host in item["domains"]:
        db.execute("INSERT OR IGNORE INTO domains(domain_id,host,created_at) VALUES (?,?,?)", ("site-"+host, host, stamp))
        db.execute("INSERT INTO sample_domains(sample_id,domain_id,kind,created_at) SELECT ?,domain_id,'manual',? FROM domains WHERE host=?", (sid, stamp, host))
    for pos, query in enumerate(item["queries"], 1):
        db.execute("INSERT INTO sample_queries(query_id,sample_id,query,position,created_at) VALUES (?,?,?,?,?)",
                   (f"{sid}-q{pos}", sid, query, pos, stamp))
    weekdays = item["weekdays"]
    db.execute("INSERT INTO subscriptions VALUES (?,?,?,'paused',?,?)", (sid, sid, PUBLISHER, stamp, stamp))
    db.execute("INSERT INTO subscription_settings VALUES (?,?,?,?,?,?)",
               (sid, item["topic"], item["frequency"], weekdays if isinstance(weekdays,str) else json.dumps(weekdays), item["month_day"], item["start_date"]))
    for number, edition in enumerate(editions, 1):
        published = edition["published_at"]
        db.execute("""INSERT INTO subscripted_newsletters(newsletter_id,sample_id,coverage_start_date,coverage_end_date,html_content,created_at,published_at)
                      VALUES (?,?,?,?,?,?,?)""", (f"{sid}-{number}", sid, edition["coverage_start_date"], edition["coverage_end_date"], edition["html_content"], published, published))


def install():
    with database() as db:
        db.execute("INSERT OR IGNORE INTO users(user_id,full_name,is_active,is_admin) VALUES (?, 'WIATheNews 편집부',1,0)", (PUBLISHER,))
        if db.execute("INSERT OR IGNORE INTO workspace_setup VALUES ('market-mocks-v1')").rowcount:
            db.execute("DELETE FROM subscriptions WHERE subscription_id='demo-market-entry' AND status='cancelled' AND NOT EXISTS (SELECT 1 FROM subscription_settings WHERE subscription_id='demo-market-entry')")
            day = "2026-12-01"
            for pos, (topic, host, query, note) in enumerate(MOCKS, 1):
                item = dict(topic=topic, domains=[host], queries=[query], frequency="weekly", weekdays=[1+(pos-1)%5], month_day=1, start_date=day)
                html = render_newsletter(title=topic, dates={"start":day, "end":day}, total_summary="해커톤 시연용으로 구성한 뉴스레터입니다.",
                                         issues=[dict(title="이번 호의 관전 포인트", summary=note, date=day, url="https://"+host)])
                add_title(db, f"demo-wia-{pos:02}", item, [dict(coverage_start_date=day,coverage_end_date=day,published_at=day+"T00:00:00+00:00",html_content=html)])
        if SNAPSHOT.exists() and db.execute("INSERT OR IGNORE INTO workspace_setup VALUES ('market-published-v1')").rowcount:
            with gzip.open(SNAPSHOT, "rt", encoding="utf-8") as stream:
                for pos, item in enumerate(json.load(stream), 1):
                    add_title(db, f"published-wia-{pos:02}", item, item["editions"])
