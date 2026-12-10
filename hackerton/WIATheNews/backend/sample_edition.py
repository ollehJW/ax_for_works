"""Reproducible, editorially authored reading sample for a fresh judging workspace."""
from backend.core.auth import database, now
from backend.news.newsletter_rendering import render_newsletter
from backend.samples.runs import create_run

def install():
    sample="demo-research-reading"
    title="연구 브리핑 · 트랜스포머에서 비전 트랜스포머까지"
    items=[
        ("1706.03762","Attention Is All You Need","2017-06-12","문장 안에서 어떤 단어에 주목할지 학습하는 어텐션으로 시퀀스를 처리합니다. 병렬 학습과 장거리 관계 표현을 함께 살펴볼 출발점입니다."),
        ("2010.11929","An Image is Worth 16x16 Words","2020-10-22","이미지를 패치 시퀀스로 나누고 트랜스포머에 입력합니다. 언어 모델의 구조가 시각 인식으로 옮겨갈 때 학습 데이터 규모가 어떤 역할을 하는지 비교해 보세요."),
    ]
    summary="두 공개 논문을 하나의 주제로 엮은 제출용 편집 예시입니다."
    with database() as db:
        db.execute("CREATE TABLE IF NOT EXISTS workspace_setup(version TEXT PRIMARY KEY)")
        if not db.execute("INSERT OR IGNORE INTO workspace_setup VALUES ('sample-edition-v1')").rowcount:return
        stamp=now()
        issues=[dict(title=t,date=d,summary=s,url="https://arxiv.org/abs/"+pid) for pid,t,d,s in items]
        html=render_newsletter(title=title,dates={"start":items[0][2],"end":items[-1][2]},issues=issues,total_summary=summary)
        db.execute("INSERT INTO sample_newsletters(sample_id,html_content,total_summary,created_at,saved_at) VALUES (?,?,?,?,?)",(sample,html,summary,stamp,stamp))
        run=create_run(db,sample,"local",title,items[0][2],items[-1][2])
        db.execute("UPDATE sample_runs SET status='completed',current_step='completed',completed_at=? WHERE run_id=?",(stamp,run))
        db.execute("INSERT OR IGNORE INTO domains(domain_id,host,created_at) VALUES ('demo-arxiv','arxiv.org',?)",(stamp,))
        did=db.execute("SELECT domain_id FROM domains WHERE host='arxiv.org'").fetchone()[0]
        db.execute("INSERT INTO sample_domains(sample_id,domain_id,kind,created_at) VALUES (?,?,'manual',?)",(sample,did,stamp))
        for rank,issue in enumerate(issues,1):
            db.execute("INSERT OR IGNORE INTO articles(article_id,domain_id,url,title,published_at,collected_at,summary) VALUES (?,?,?,?,?,?,?)",
                ("demo-paper-"+str(rank),did,issue["url"],issue["title"],issue["date"],stamp,issue["summary"]))
            aid=db.execute("SELECT article_id FROM articles WHERE url=?",(issue["url"],)).fetchone()[0]
            db.execute("INSERT INTO sample_articles(sample_id,article_id) VALUES (?,?)",(sample,aid))
            db.execute("INSERT INTO sample_issues(issue_id,sample_id,article_id,rank,created_at) VALUES (?,?,?,?,?)",("demo-issue-"+str(rank),sample,aid,rank,stamp))
        # Historical registration makes the sample browsable, without scheduling delivery.
        db.execute("INSERT INTO subscriptions VALUES (?,?,?,'cancelled',?,?)",("demo-market-entry",sample,"local",stamp,stamp))
