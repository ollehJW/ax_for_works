const sections = {
  activity: {title:"운영 현황", note:"조회·검색·다운로드 활동이 기록된 날짜별 집계입니다.", columns:{day:"활동일",users:"이용자 수",searches:"논문 검색",views:"논문 조회",downloads:"PDF 다운로드"}},
  events: {title:"사용자 활동 이력", note:"한국시간 기준 최신 활동부터 표시합니다. PDF 다운로드 시각은 다운로드 버튼을 누른 시점입니다.", columns:{time:"일시",full_name:"이름",employee_id:"사번",kind:"활동",title:"논문 · 검색 조건"}},
  collection: {title:"수집 현황", note:"논문은 발행일, 특허는 공개일 기준입니다. 특허는 중복을 제외한 저장 건수입니다.", columns:{day:"날짜",papers:"화제 논문",kr:"한국 공개 특허",us:"미국 공개 특허"}},
  tokens: {title:"LLM 사용량", note:"사용자·모델별 리포트 생성 호출과 토큰 사용량입니다. 토큰 수가 기록되지 않은 호출은 미집계로 표시합니다.", columns:{user_id:"사용자 ID",model:"모델",calls:"호출",input:"입력 토큰",output:"출력 토큰",total:"합계 토큰",missing:"미집계 호출"}},
};
const byId = id => document.getElementById(id);
let revision = 0;
const number = new Intl.NumberFormat("ko-KR");
export function adminTitle(section) { return Object.hasOwn(sections, section) ? sections[section].title : null; }
export async function showAdmin(section, page=1) {
  const version = ++revision;
  const {title,note,columns} = sections[section];
  byId("ops-title").textContent = title;
  byId("ops-note").textContent = note;
  const result = byId("ops-result"), status = byId("ops-status");
  const detailed = section === "events";
  byId("ops-filter").hidden = !detailed;
  byId("ops-pager").hidden = true;
  byId("ops-kind").onchange = () => showAdmin(section);
  result.replaceChildren();
  status.textContent = "집계 중...";
  const refresh = () => showAdmin(section);
  byId("ops-days").onchange = refresh;
  byId("ops-refresh").onclick = refresh;
  try {
    const response = await fetch("./api/admin/"+section+"?days="+byId("ops-days").value+"&page="+page+"&kind="+byId("ops-kind").value, {cache:"no-store"});
    if (!response.ok) throw new Error(response.status === 403 ? "관리자 권한이 필요합니다." : "운영 데이터를 불러오지 못했습니다.");
    const data = await response.json();
    const rows = detailed ? data.rows : data;
    if (version !== revision) return;
    if (detailed) {
      byId("ops-pager").hidden = page === 1 && !data.more;
      byId("ops-page-number").textContent = page+" 페이지";
      byId("ops-prev").disabled = page === 1;
      byId("ops-next").disabled = !data.more;
      byId("ops-prev").onclick = () => showAdmin(section, page-1);
      byId("ops-next").onclick = () => showAdmin(section, page+1);
    }
    status.textContent = rows.length ? "" : "선택한 기간에 기록이 없습니다.";
    if (!rows.length) return;
    const table = document.createElement("table"), head = table.createTHead().insertRow();
    for (const label of Object.values(columns)) {
      const th = document.createElement("th");
      th.scope = "col"; th.textContent = label; head.append(th);
    }
    const body = table.createTBody();
    for (const row of rows) {
      const tr = body.insertRow();
      for (const key of Object.keys(columns)) {
        let value = row[key];
        if (detailed && key === "kind") value = byId("ops-kind").querySelector('option[value="'+row.kind+'"]').textContent;
        if (detailed && key === "title" && row.conditions) {
          const labels = {title:"제목",abstract:"초록",author:"저자",journal:"학술지",category:"분야",start:"시작일",end:"종료일"};
          value = Object.entries(row.conditions).map(([k,v]) => (labels[k] || k)+" · "+v).join(" / ") || "전체 검색";
        }
        tr.insertCell().textContent = typeof value === "number" ? number.format(value) : value ?? "—";
      }
    }
    result.append(table);
  } catch (error) {
    if (version === revision) status.textContent = error.message;
  }
}
