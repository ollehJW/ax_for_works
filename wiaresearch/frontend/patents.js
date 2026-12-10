// November demo publications. Each record owns a separately illustrated drawing.
const drive = "구동·등속조인트·액슬";
const thermal = "차량 공조·통합 열관리";
const domains = [
  drive, thermal, "전동화·모터·전력변환", "차량 동역학·주행제어",
  "로봇·자율주행·관제", "자동물류·창고·주차", "스마트팩토리·생산설비",
  "정밀가공·기어·소재공정", "품질검사·시험·소음진동", "머신비전·AI·디지털 트윈",
  "엔진·동력계",
];
const records = [
  [drive,"ball-joint","볼 케이지를 분리할 수 있는 고정형 등속조인트","F16D 3/20","볼식 등속조인트","외륜의 곡선 홈과 내륜 사이에 볼을 배치하고, 케이지를 축 방향으로 분리할 수 있게 구성합니다.","현대위아","한국(KR)",27],
  [drive,"tripod","축방향 변위를 흡수하는 트라이포드 조인트","F16D 3/20","트라이포드 조인트","세 갈래 스파이더의 롤러가 튤립 하우징의 트랙을 따라 움직이며 구동축 길이 변화를 흡수합니다.","현대위아","미국(US)",22],
  [drive,"differential","베벨기어 지지 구조를 갖는 차동 액슬","F16H 48/00","차동 기어","링기어와 피니언의 축을 교차 배치하고, 차동 케이스 안에서 좌우 반축으로 토크를 전달합니다.","누리시스템즈","한국(KR)",17],
  [drive,"disconnect","시프트 포크를 이용한 전동 액슬 분리 장치","F16D 11/00","도그 클러치","액추에이터가 시프트 포크를 움직여 슬리브와 구동축 사이의 동력 전달을 선택적으로 연결합니다.","현대위아","PCT 국제출원",11],
  [drive,"hub","복열 베어링 일체형 휠 허브 유닛","B60B 27/00","휠 허브","휠 체결 플랜지와 복열 베어링을 한 유닛에 배치해 반경 방향과 축 방향 하중을 함께 지지합니다.","솔빛엔지니어링","한국(KR)",5],
  [thermal,"hvac","분기 덕트와 혼합 도어를 갖는 차량 공조 모듈","B60H 1/00","공조 덕트","송풍기에서 유입된 공기를 열교환 코어와 혼합 도어를 거쳐 서로 다른 토출 덕트로 분배합니다.","현대위아","한국(KR)",28],
  [thermal,"cold-plate","사행 유로를 내장한 배터리 냉각 플레이트","H01M 10/6554","배터리 냉각판","배터리 모듈 하부의 평판 내부에 여러 번 방향을 바꾸는 냉각수 유로를 형성합니다.","누리시스템즈","미국(US)",23],
  [thermal,"valve","다중 냉각수 회로 전환용 로터리 밸브","F16K 11/00","다방향 밸브","회전 플러그의 개구와 하우징의 포트를 정렬해 여러 냉각수 회로의 연결 상태를 전환합니다.","현대위아","한국(KR)",19],
  [thermal,"compressor","스크롤 압축부를 내장한 차량용 전동 압축기","F04C 18/02","스크롤 압축기","전동기로 선회 스크롤을 구동해 고정 스크롤과의 사이에 형성된 압축실의 체적을 줄입니다.","해온테크","PCT 국제출원",12],
  [thermal,"radiator","편평 다공관을 갖는 마이크로채널 응축기","F28F 1/00","마이크로채널 열교환기","양측 헤더 사이의 편평관에 여러 미세 유로를 형성하고 관 사이에 루버 핀을 배치합니다.","현대위아","한국(KR)",6],
].map(([area, drawing, title, ipc, topic, abstract, company, office, day]) => ({
  id:"DEMO-"+drawing, area, drawing, title, ipc, topic, abstract, company, office,
  month:11, date:"2026-11-"+String(day).padStart(2,"0"),
}));

// Prior months are illustrative chart totals, not additional catalog records.
const historicalCounts = new Map([
  [drive, [3,4,3,5,2,4,6,3,4,5,4]],
  [thermal, [2,3,5,4,3,5,4,6,4,3,4]],
]);
function yearMonth(month) {
  return new Date(Date.UTC(2026, month - 1, 1)).toISOString().slice(0, 7);
}
function exampleDrawing(row) {
  const image = document.createElement("img");
  image.src = new URL("./patent-drawings/"+row.drawing+".webp", import.meta.url);
  image.alt = row.title+" 대표 도면";
  return image;
}
const $ = id => document.getElementById(id);
function el(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}
let initialized = false, page = 1, selected = [];
function rank(id, key, label) {
  const counts = new Map();
  for (const row of selected) counts.set(row[key], (counts.get(row[key]) || 0) + 1);
  const top = [...counts].sort((a,b) => b[1]-a[1] || a[0].localeCompare(b[0],"ko")).slice(0,3);
  $(id).replaceChildren(...top.map(([name,count])=>{
    const li = el("li",""), line = el("div","");
    line.append(el("span",label(name)),el("b",count+"건"));
    const bar = document.createElement("progress");
    bar.value=count; bar.max=top[0][1]; bar.setAttribute("aria-hidden","true");
    li.append(line,bar);
    return li;
  }));
}
function openDetail(row) {
  $("pat-title").textContent=row.title;
  let figure = $("pat-detail-drawing");
  if (!figure) {
    figure = el("figure", "");
    figure.id = "pat-detail-drawing";
    $("pat-title").after(figure);
  }
  figure.replaceChildren(exampleDrawing(row));
  const info=$("pat-info");
  info.replaceChildren();
  for (const [name,value] of [["목업 식별번호",row.id],["출원 관할",row.office],["출원인",row.company],["출원일",row.date],["기술 영역",row.area],["세부 IPC",row.ipc+" · "+row.topic]]) {
    info.append(el("dt",name),el("dd",value));
  }
  $("pat-abstract").textContent=row.abstract;
  $("pat-dialog").showModal();
}
const patentsPerPage = 5;
function renderPage() {
  const offset=(page-1)*patentsPerPage;
  const rows=selected.slice(offset,offset+patentsPerPage);
  $("pat-rows").replaceChildren(...rows.map(row=>{
    const card = el("li", "");
    card.className = "pat-card";
    const drawing = el("div", "");
    drawing.className = "pat-drawing";
    drawing.append(exampleDrawing(row));
    const description = el("div", "");
    const context = el("p", row.office + " · " + row.area);
    context.className = "pat-context";
    const details = el("dl", "");
    for (const [label, value] of [["출원인", row.company], ["세부 IPC", row.ipc], ["출원일", row.date]]) {
      const field = el("div", "");
      field.append(el("dt", label), el("dd", value));
      details.append(field);
    }
    description.append(context, el("h3", row.title), details);
    const abstract = el("p", row.abstract);
    abstract.className = "pat-card-abstract";
    const view=el("button","");
    view.className="pat-eye";
    view.setAttribute("aria-label",row.title+" 상세 보기");
    view.title="특허 상세 보기";
    view.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>';
    view.onclick=()=>openDetail(row);
    card.append(drawing, description, abstract, view);
    return card;
  }));
  $("pat-range").textContent= (rows.length ? offset+1 : 0)+"–"+(offset+rows.length)+" / "+selected.length+"건";
  $("pat-page").textContent=String(page);
  $("pat-prev").disabled=page===1;
  $("pat-next").disabled=offset+patentsPerPage>=selected.length;
}
function renderTrend(area, month, currentCount) {
  const series = [...historicalCounts.get(area), currentCount].map((count,i) => ({
    period:yearMonth(month-11+i), count,
  }));
  const max = Math.max(1, ...series.map(point => point.count));
  const step = max > 100 ? 50 : 10;
  const limit = Math.ceil(max / step) * step;
  const chart = $("pat-chart");
  chart.replaceChildren();
  function draw(tag, attributes, text = "") {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key,value] of Object.entries(attributes)) node.setAttribute(key, value);
    node.textContent = text;
    chart.append(node);
  }
  for (const value of [0, limit / 2, limit]) {
    const y = 139 - value / limit * 110;
    draw("line", {x1:42,x2:950,y1:y,y2:y,class:"pat-gridline"});
    draw("text", {x:33,y:y+4,"text-anchor":"end"}, String(value));
  }
  series.forEach(({period,count},i) => {
    const x = 79 + i*75, height = count / limit * 110;
    draw("rect", {x:x-17,y:139-height,width:34,height,rx:4,class:i===11?"current":""});
    draw("text", {x,y:131-height,class:"pat-value"}, String(count));
    draw("text", {x,y:162}, period.slice(2).replace("-", "."));
  });
  $("pat-period").textContent = series[0].period.replace("-", ".") + " – " + series[11].period.replace("-", ".") + " · 단위: 건";
  chart.setAttribute("aria-label", series.map(p=>p.period+" "+p.count+"건").join(", "));
}

function refresh() {
  const month=Number($("pat-month").value), area=$("pat-area").value;
  const scope=records.filter(r=>r.area===area);
  selected=scope.filter(r=>r.month===month).sort((a,b)=>b.date.localeCompare(a.date)||a.id.localeCompare(b.id));
  renderTrend(area,month,selected.length);
  const previous=historicalCounts.get(area).at(-1);
  const change=selected.length-previous;
  $("pat-total").textContent=selected.length.toLocaleString("ko-KR");
  $("pat-change").textContent= "전월 대비 "+Math.abs(change)+"건 "+(change>0?"증가":change<0?"감소":"변동");
  rank("pat-companies","company",name=>name);
  const topics=new Map(selected.map(r=>[r.ipc,r.topic]));
  rank("pat-tech","ipc",code=>topics.get(code)+" · "+code);
  page=1; renderPage();
}
export function showPatentTrends() {
  if (initialized) return;
  initialized=true;
  $("pat-month").add(new Option("2026년 11월",11));
  for (const area of domains) {
    const option = new Option(area,area);
    option.disabled = !records.some(record => record.area === area);
    $("pat-area").add(option);
  }
  $("pat-month").onchange=$("pat-area").onchange=refresh;
  $("pat-prev").onclick=()=>{page--;renderPage()};
  $("pat-next").onclick=()=>{page++;renderPage()};
  const dialog=$("pat-dialog");
  dialog.querySelector("button").onclick=()=>dialog.close();
  dialog.onclick=e=>{if(e.target===dialog) dialog.close()};
  refresh();
}
