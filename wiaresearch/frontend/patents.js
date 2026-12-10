// Demonstration records are generated locally. They never enter the patent database.
const domains = [
  ["구동·등속조인트·액슬", ["F16D 3/20","등속 조인트","구동축의 작동각에 따른 접촉 하중을 분산"], ["F16H 1/28","유성기어","기어의 맞물림 위치에 따른 하중 편차를 보정"]],
  ["차량 공조·통합 열관리", ["B60H 1/32","차량 냉방","외기 온도와 실내 열부하에 따라 냉매 유량을 조절"], ["F28F 9/02","열교환기 헤더","유로별 압력차를 이용해 냉각수 분배량을 조절"]],
  ["전동화·모터·전력변환", ["H02K 1/20","모터 냉각","회전자 내부의 냉각 유로를 통해 권선 주변의 열을 배출"], ["H02M 7/48","인버터","부하 변동에 맞춰 전력 변환기의 스위칭 주기를 조절"]],
  ["차량 동역학·주행제어", ["B60W 30/02","주행 안정성","차체 거동에 맞춰 좌우 바퀴의 구동력을 배분"], ["B60G 17/00","가변 현가장치","노면 입력에 따라 현가장치의 감쇠 특성을 조절"]],
  ["로봇·자율주행·관제", ["B25J 9/16","로봇 동작 제어","작업 공간의 점유 상태에 따라 로봇팔의 경로를 갱신"], ["G01S 17/89","라이다 영상","거리 측정값을 결합해 이동 경로 주변의 입체 지도를 생성"]],
  ["자동물류·창고·주차", ["B65G 1/04","자동창고","입출고 순서에 따라 보관 랙 사이의 반송 경로를 결정"], ["E04H 6/18","기계식 주차","차량의 크기와 빈 주차면 위치를 이용해 반송 순서를 결정"]],
  ["스마트팩토리·생산설비", ["G05B 19/05","생산라인 제어","공정 상태에 따라 제어기의 작업 순서를 전환"], ["B23Q 3/06","공작물 고정","가공 중 하중 변화에 맞춰 지그의 고정력을 분배"]],
  ["정밀가공·기어·소재공정", ["B24B 5/00","원통 연삭","공작물의 표면 편차에 따라 연삭 이송량을 조절"], ["B23F 5/00","기어 치형 가공","기어의 목표 치형에 맞춰 공구의 상대 운동을 제어"]],
  ["품질검사·시험·소음진동", ["G01M 13/02","동력전달계 시험","부하 조건별 진동 신호를 비교해 동력전달계의 상태를 판별"], ["G01N 21/88","광학 결함 검사","표면 반사 영상에서 반복 무늬와 국부 결함을 구분"]],
  ["머신비전·AI·디지털 트윈", ["G06T 17/00","3D 모델링","설비의 형상 측정값으로 가상 모델을 갱신"], ["G06V 10/82","영상 인식","검사 영상의 특징을 학습해 부품의 상태를 분류"]],
  ["엔진·동력계", ["F01P 7/00","엔진 냉각 제어","엔진 부하와 냉각수 온도에 따라 냉각 능력을 조절"], ["F02D 41/00","연료 공급 제어","운전 조건의 변화에 맞춰 연료 공급량을 보정"]],
];
const companies = ["새봄모빌리티", "누리시스템즈", "솔빛엔지니어링", "해온테크", "다온연구소"];
const offices = ["한국(KR)", "미국(US)", "PCT 국제출원"];
const variants = ["장치", "제어 방법", "상태 추정 시스템", "성능 검증 방법", "운전 조건 보정 장치"];
const records = [];
// Month 1 is January 2026. Earlier months supply the rolling year for every selection.
function yearMonth(month) {
  return new Date(Date.UTC(2026, month - 1, 1)).toISOString().slice(0, 7);
}
for (let month = -10; month <= 11; month++) {
  const period = yearMonth(month);
  const seed = month > 0 ? month : month + 17;
  domains.forEach(([area, ...topics], d) => {
    const count = 12 + ((seed * (d + 3) + d * 7) % 17);
    for (let i = 0; i < count; i++) {
      const [ipc, topic, method] = topics[(i + seed + d) % 5 < 3 ? 0 : 1];
      const company = i % 3 === 0 ? "현대위아" : companies[(i + d + seed) % companies.length];
      const day = String(1 + (i * 7 + d) % 28).padStart(2, "0");
      const date = period + '-' + day;
      records.push({area, month, date, ipc, topic, company, office: offices[(i+d)%3],
        title: topic + " " + variants[i % variants.length],
        abstract: method + "하는 기술입니다. " + topic + "의 적용 조건과 작동 방식을 설명하는 예시 출원입니다.",
        id: "DEMO-" + String(records.length+1).padStart(4,"0")});
    }
  });
}
const $ = id => document.getElementById(id);
function el(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}
let initialized = false, page = 1, selected = [];
// Schematic examples for the mock publications, keyed by the technology depicted.
const drawingPaths = {
  "F16D 3/20": "M6 34h23l12-12h24l9 9 23-12 4 8-27 15-10 10H42L29 40H6z M32 34l14-8 17 4 6 10-12 8-17-8z M46 26l-4 14m21-10-6 18",
  "F16H 1/28": "M54 8a26 26 0 1 0 .1 0z M54 12a22 22 0 1 0 .1 0z M54 26a8 8 0 1 0 .1 0z M54 15a5 5 0 1 0 .1 0z M42 36a5 5 0 1 0 .1 0z M66 36a5 5 0 1 0 .1 0z",
  "B60H 1/32": "M21 24h18v20H21z M39 29h29v-9h17v27H68v-9H39 M24 24v-8h52v4 M26 44v8h51v-5 M72 24v18m4-18v18m4-18v18",
  "F28F 9/02": "M18 16h12v36H18z M77 16h12v36H77z M30 20h47m-47 5h47m-47 5h47m-47 5h47m-47 5h47m-47 5h47 M9 20h9m71 28h12",
  "H02K 1/20": "M54 8a26 26 0 1 0 .1 0z M54 17a17 17 0 1 0 .1 0z M54 27a7 7 0 1 0 .1 0z M52 9v7m5 0V9m21 22h-7m0 5h7m-26 16v7m5 0v-7m-20-16h-8m0-5h8",
  "H02M 7/48": "M13 15h82M13 52h82 M30 15v8m-5 0h10v8H25z M30 31v8m-5 0h10v8H25z M30 47v5 M54 15v8m-5 0h10v8H49z M54 31v8m-5 0h10v8H49z M54 47v5 M78 15v8m-5 0h10v8H73z M78 31v8m-5 0h10v8H73z M78 47v5",
  "B60W 30/02": "M36 12h36v44H36z M29 16h6v10h-6z M73 16h6v10h-6z M29 42h6v10h-6z M73 42h6v10h-6z M36 22h36m-36 24h36m-18-24v24",
  "B60G 17/00": "M27 12h54M54 12v7l-13 4 26 5-26 5 26 5-26 5 13 4v8 M30 55h48 M50 18v29m8-29v29",
  "B25J 9/16": "M18 56h45v-5H18z M31 51l9-25 5-2 20 8 14-17 5 4-16 21-22-8-7 19z M80 16l5-6 8 2m-9 7 7 3 5-6",
  "G01S 17/89": "M11 47h23v9H11z M16 47v-8h13v8 M25 37l49-24m-49 24 63-12m-63 12 70 2m-70-2 54 14 M72 10v6m14 6v6m7 8v6m-16 6v6",
  "B65G 1/04": "M14 12h48v42H14z M14 26h48m-48 14h48m-32-28v42m16-42v42 M69 54V17h5v37m0-14h17v5H74 M65 54h28",
  "E04H 6/18": "M13 16h82v38H13z M13 35h82m-53-19v38m25-38v38 M18 30l3-6h11l4 6zm53 20 4-7h11l4 7z M54 49V21m-4 6 4-6 4 6",
  "G05B 19/05": "M39 9h30v12H39z M54 21v9m-31 0h62m-62 0v10m31-10v10m31-10v10 M12 40h22v14H12z M43 40h22v14H43z M74 40h22v14H74z",
  "B23Q 3/06": "M12 51h84v6H12z M20 51V26h9v10h10v8H25m63 7V26h-9v10H69v8h15 M40 29h28v22H40z M13 39h10m61 0h14",
  "B24B 5/00": "M30 13a18 18 0 1 0 .1 0z M30 25a6 6 0 1 0 .1 0z M47 32h35v10H47z M82 35h13v4H82 M17 54h76",
  "B23F 5/00": "M25 15h57v8H25z M29 23l6 8 6-8 6 8 6-8 6 8 6-8 6 8 6-8 M37 37l5-5 6 3 6-5 6 5 6-3 5 6-3 5 1 6-8 4-3 5h-8l-4-5-7-3 1-7z M54 39a5 5 0 1 0 .1 0z",
  "G01M 13/02": "M12 32h23v18H12z M35 38h17v-6h14v18H52v-7H35 M66 39h21 M10 54h82 M56 28v-8h10l3-5 4 10 4-14 4 10h12",
  "G01N 21/88": "M15 17l9-6 9 13-9 6z M28 30l21 18 23-18m-40-2 17 14 20-15 M68 22l12-12 10 9-12 12z M17 48h74v6H17z",
  "G06T 17/00": "M54 8l31 14v26L54 60 23 46V22z M23 22l31 14 31-14m-31 14v24m0-52v26l31 14m-62-2 31-12 M38 15l32 14v25m-32-4V29l32-14",
  "G06V 10/82": "M10 20h27v27H10z M14 41l7-12 4 6 4-4 5 10z M37 33h11m0-14v29m0-29h11m-11 14h11m-11 15h11 M59 15h8v8h-8z M59 29h8v8h-8z M59 44h8v8h-8z M67 19l19 14-19 15m0-15h19 M86 28h10v10H86z",
  "F01P 7/00": "M14 25h24v24H14z M38 31h17v-9h18m0 23H55v-4H38 M73 15h14v38H73z M77 18v32m5-32v32 M22 25V13h58v2m0 38v5H22v-9",
  "F02D 41/00": "M14 15h80v7H14z M23 22v9l5 6 5-6v-9m16 0v9l5 6 5-6v-9m16 0v9l5 6 5-6v-9 M28 40l-7 11m7-11v14m0-14 7 11m19-11-7 11m7-11v14m0-14 7 11m19-11-7 11m7-11v14m0-14 7 11",
};
function exampleDrawing(row) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 108 68");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", row.topic + " 대표 도면");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("d", drawingPaths[row.ipc]);
  svg.append(path);
  if (["F16H 1/28", "H02K 1/20"].includes(row.ipc)) {
    const axes = document.createElementNS(svg.namespaceURI, "path");
    axes.setAttribute("d", "M19 34h70 M54 2v64");
    axes.setAttribute("stroke-width", ".45");
    axes.setAttribute("stroke-dasharray", "6 1.5 1 1.5");
    svg.append(axes);
  }
  return svg;
}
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
    const view=el("button","");
    view.className="pat-eye";
    view.setAttribute("aria-label",row.title+" 상세 보기");
    view.title="특허 상세 보기";
    view.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>';
    view.onclick=()=>openDetail(row);
    card.append(drawing, description, view);
    return card;
  }));
  $("pat-range").textContent= (rows.length ? offset+1 : 0)+"–"+(offset+rows.length)+" / "+selected.length+"건";
  $("pat-page").textContent=String(page);
  $("pat-prev").disabled=page===1;
  $("pat-next").disabled=offset+patentsPerPage>=selected.length;
}
function renderTrend(scope, month) {
  const counts = new Map();
  for (const row of scope) counts.set(row.month, (counts.get(row.month) || 0) + 1);
  const series = Array.from({length:12}, (_,i) => {
    const m = month - 11 + i;
    return {period:yearMonth(m), count:counts.get(m) || 0};
  });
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
  renderTrend(scope,month);
  const previous=scope.filter(r=>r.month===month-1).length;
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
  for (let m=11;m>=1;m--) $("pat-month").add(new Option("2026년 "+m+"월",m));
  for (const [area] of domains) $("pat-area").add(new Option(area,area));
  $("pat-month").onchange=$("pat-area").onchange=refresh;
  $("pat-prev").onclick=()=>{page--;renderPage()};
  $("pat-next").onclick=()=>{page++;renderPage()};
  const dialog=$("pat-dialog");
  dialog.querySelector("button").onclick=()=>dialog.close();
  dialog.onclick=e=>{if(e.target===dialog) dialog.close()};
  refresh();
}
