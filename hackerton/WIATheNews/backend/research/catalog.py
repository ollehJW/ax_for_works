from datetime import date
GROUPS = [
    ("robotics-automation", "로보틱스·공장자동화", "로봇 제어와 조작, 작업 경로 및 공장 자동화", "robotics continuous-control path-planning humanoid-robotics 6d-pose-estimation camera-pose-estimation"),
    ("mobility", "자율주행·모빌리티", "차량과 이동 로봇의 인지, 위치 추정 및 주행 판단", "autonomous-driving 3d-object-detection object-tracking trajectory-prediction visual-slam 3d-occupancy-prediction"),
    ("digital-twin", "3D 비전·디지털 트윈", "현장 복원, 공간 인식, 가상 환경 및 설계 자동화", "3d-reconstruction world-models depth-estimation computer-aided-design point-cloud-registration 3d-understanding 3d-generation novel-view-synthesis 3d-semantic-segmentation stereo-matching"),
    ("inspection", "제조 비전·품질검사", "부품과 표면을 인식하고 품질 편차를 검출하는 기술", "image-classification image-segmentation object-detection domain-generalization image-anomaly-detection surface-normal-estimation"),
    ("diagnostics", "설비 진단·소음·진동", "센서 시계열과 운전음에서 설비 상태 변화를 찾는 기술", "anomaly-detection time-series-forecasting audio-understanding audio-source-separation audio-classification"),
    ("work-agents", "AI 에이전트·업무자동화", "문서 이해와 지식 검색에서 도구를 활용한 업무 수행까지", "agents retrieval-augmented-generation multi-agent-systems coding-agents document-understanding"),
]
TASKS = {slug for _, _, _, slugs in GROUPS for slug in slugs.split()}
def paper_query(params):
    allowed = {"order_by","page","start_date","end_date","has_code","has_hf_artifacts"}
    if set(params) - allowed:
        raise ValueError("Unknown filter")
    sort = params.get("order_by","trending")
    page = int(params.get("page",1))
    if sort not in {"trending","date_published","citation_count"} or not 1 <= page <= 100:
        raise ValueError("Invalid page or order")
    query = {"order_by":sort,"page":page,"page_size":20,"source":"arxiv"}
    for key in ("has_code","has_hf_artifacts"):
        if key in params:
            if params[key] != "true":
                raise ValueError("Invalid filter")
            query[key] = "true"
    for key in ("start_date","end_date"):
        if params.get(key):
            query[key] = date.fromisoformat(params[key]).isoformat()
    if query.get("start_date","") > query.get("end_date","9999"):
        raise ValueError("Invalid date range")
    return query
