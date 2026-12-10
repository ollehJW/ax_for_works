import { specimens } from "./patent-specimens.js";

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
  [drive,"ball-joint","볼 케이지를 분리할 수 있는 고정형 등속조인트","F16D 3/20","볼식 등속조인트","고정형 등속조인트에서 볼 궤도면을 검사하거나 손상된 케이지를 교체할 때에는 외륜 안쪽에 남은 볼을 하나씩 꺼내야 한다. 본 발명은 구동축에 결합되는 내륜, 내륜을 둘러싸는 케이지 및 입구 측에 분할형 고정 링을 갖는 외륜을 포함한다. 케이지의 외주에는 조립 기준면을 형성하고, 외륜의 입구에는 이 기준면과 대응하는 인출 홈을 둔다. 정비 시 고정 링을 제거한 뒤 케이지를 지정된 각도로 돌리면 볼을 수용한 상태로 내륜과 케이지를 함께 인출할 수 있다. 운전 시에는 고정 링이 축 방향 이동을 제한하고 각 볼은 내외륜의 대향 궤도를 따라 구르면서 굴절된 두 축 사이에 토크를 전달한다.","현대위아","한국(KR)",27],
  [drive,"tripod","축방향 변위를 흡수하는 트라이포드 조인트","F16D 3/20","트라이포드 조인트","차륜이 노면의 단차를 통과하면 변속기와 휠 허브 사이의 거리와 구동축 각도가 동시에 변한다. 본 발명에 따른 트라이포드 조인트는 튤립형 하우징 내부에 길이 방향으로 형성된 세 개의 트랙과, 구동축 단부에서 방사상으로 연장되는 세 개의 저널을 포함한다. 각 저널에는 니들 베어링으로 지지되는 롤러를 설치하고 롤러 외주와 트랙 측면에 서로 대응하는 곡면을 형성한다. 축이 기울어진 상태에서도 롤러가 트랙의 길이 방향으로 이동하면서 접촉 위치를 바꿀 수 있다. 이를 통해 축 길이 변화를 수용하고 롤러 가장자리에 하중이 집중되어 발생하는 마찰과 축 방향 진동을 줄이도록 한다.","현대위아","미국(US)",22],
  [drive,"differential","베벨기어 지지 구조를 갖는 차동 액슬","F16H 48/00","차동 기어","차동 액슬에 큰 구동 토크가 가해지면 링기어를 지지하는 케이스가 변형되어 구동 피니언과의 접촉이 치면의 한쪽으로 치우칠 수 있다. 본 발명은 링기어 체결 플랜지와 양측 베어링 지지부를 연결하는 보강 리브를 갖는 차동 케이스에 관한 것이다. 리브는 피니언 축에서 전달되는 하중을 두 지지부로 나누어 전달하며, 베어링 외륜 뒤쪽의 조정 부재는 링기어의 축 방향 위치를 정한다. 주행 시 입력 토크는 링기어와 케이스를 거쳐 내부의 베벨기어로 전달되고, 좌우 반축은 선회 반경에 따라 서로 다른 속도로 회전할 수 있다. 이러한 구조는 조립 후 기어 맞물림 간극을 조정하고 부하 변동에 따른 치면 접촉 편차를 줄이는 데 이용된다.","누리시스템즈","한국(KR)",17],
  [drive,"disconnect","시프트 포크를 이용한 전동 액슬 분리 장치","F16D 11/00","도그 클러치","전동 액슬의 보조 구동축은 동력을 공급하지 않는 구간에도 차륜을 따라 회전하면서 감속기와 전동기를 끌어 돌릴 수 있다. 본 발명은 입력축과 출력축의 연결을 선택적으로 해제하는 도그 클러치와, 슬리브의 외주 홈에 끼워지는 시프트 포크를 포함한다. 제어기는 양축의 회전속도 차이가 결합 허용 범위에 들어오면 액추에이터를 구동하여 슬리브를 출력축 쪽으로 이동시킨다. 치형 끝단이 서로 마주친 경우에는 포크의 탄성 지지부가 이동력을 일시적으로 받아 두 치형이 정렬된 뒤에 맞물리게 한다. 분리 명령 시 슬리브를 반대 방향으로 복귀시켜 차륜에서 전동기로 이어지는 동력 전달 경로를 끊는다.","현대위아","PCT 국제출원",11],
  [drive,"hub","복열 베어링 일체형 휠 허브 유닛","B60B 27/00","휠 허브","본 발명은 차륜을 체결하는 플랜지와 복열 구름 베어링을 하나의 하우징에 조립한 휠 허브 유닛에 관한 것이다. 플랜지와 일체인 허브 축의 외주에 제1 내륜 궤도를 형성하고, 축의 안쪽 단부에는 제2 내륜을 끼워 서로 반대 방향의 접촉각을 갖는 두 열의 볼을 지지한다. 선회 중 차륜에 작용하는 횡하중과 굽힘 모멘트는 두 궤도 사이의 간격을 통해 분산된다. 외측 밀봉부에는 플랜지 뒤쪽으로 유입된 물이 볼 궤도에 도달하기 전에 빠져나갈 수 있도록 환형 배수 공간을 마련한다. 이 배치는 차륜 체결부와 베어링 사이의 조립 기준을 일치시키면서 윤활 공간을 외부 오염물로부터 보호한다.","솔빛엔지니어링","한국(KR)",5],
  [thermal,"hvac","분기 덕트와 혼합 도어를 갖는 차량 공조 모듈","B60H 1/00","공조 덕트","차량의 상부 송풍구와 발밑 송풍구에서 서로 다른 온도의 공기가 요구될 때에는 제한된 공조 케이스 안에서 냉기와 온기의 혼합 비율을 따로 조절할 필요가 있다. 본 발명은 송풍기 하류에 증발기와 난방용 열교환 코어를 배치하고, 증발기를 지난 공기를 난방 유로와 우회 유로로 나누는 공조 모듈에 관한 것이다. 두 유로가 만나는 지점에는 회전축이 서로 다른 혼합 도어를 설치하여 상부 및 하부 분기 덕트로 유입되는 공기의 비율을 조절한다. 도어 끝단의 안내면은 일부 개방 구간에서도 기류가 덕트 벽면을 따라 유입되도록 한다. 이를 통해 토출구별 온도를 조절하면서 분기부에서 발생하는 재순환을 줄일 수 있다.","현대위아","한국(KR)",28],
  [thermal,"cold-plate","사행 유로를 내장한 배터리 냉각 플레이트","H01M 10/6554","배터리 냉각판","배터리 모듈의 한쪽 끝에서 공급된 냉각수가 같은 방향으로만 흐르면 유로 하류의 셀 온도가 상류보다 높아질 수 있다. 본 발명은 모듈 바닥과 접촉하는 덮개판과, 그 아래에 사행 유로를 형성한 기저판을 접합한 냉각 플레이트에 관한 것이다. 기저판의 격벽은 인접한 유로 구간의 흐름 방향이 서로 반대가 되게 하며, 굴곡부에는 유동이 급격히 꺾이는 것을 완화하는 곡선 안내면을 둔다. 입구와 출구를 플레이트의 같은 가장자리에 배치하여 배관 접속부를 한쪽에서 조립할 수 있다. 냉각수가 셀 배열을 여러 차례 가로지르도록 함으로써 모듈 바닥의 열을 넓은 면적으로 전달하고 위치에 따른 온도 편차를 완화한다.","누리시스템즈","미국(US)",23],
  [thermal,"valve","다중 냉각수 회로 전환용 로터리 밸브","F16K 11/00","다방향 밸브","배터리, 구동 모터 및 실내 난방용 열교환기가 냉각수를 공유하는 차량에서는 운전 모드에 따라 회로를 분리하거나 서로 연결해야 한다. 본 발명은 복수의 호스 접속 포트가 둘레를 따라 배치된 밸브 하우징과, 그 내부에서 회전하는 원통형 플러그를 포함한다. 플러그에는 높이가 다른 두 유로 창을 형성하여 한 쌍의 포트가 연결된 상태에서도 별도의 회로를 차단하거나 우회시킬 수 있게 한다. 액추에이터가 플러그를 지정 각도로 회전시키면 포트와 유로 창의 겹침 면적이 바뀌며, 포트 주위의 밀봉 부재는 인접 회로 사이의 누설을 억제한다. 여러 개폐 밸브를 개별 배관으로 잇는 작업을 줄이면서 열원과 열수요처의 조합을 전환할 수 있다.","현대위아","한국(KR)",19],
  [thermal,"compressor","스크롤 압축부를 내장한 차량용 전동 압축기","F04C 18/02","스크롤 압축기","본 발명은 차량 공조 회로의 냉매를 압축하기 위해 전동기와 스크롤 압축부를 공통 하우징에 수용한 전동 압축기에 관한 것이다. 흡입 포트로 들어온 냉매는 전동기 외주에 형성된 통로를 지나 스크롤 외곽의 흡입실로 유입된다. 회전축 단부의 편심 기구가 선회 스크롤을 구동하면 고정 스크롤과의 사이에 형성된 압축실이 중심으로 이동하고 체적이 점차 감소한다. 중앙 토출구에 배치된 역류 방지 밸브는 압축실의 압력이 토출실 압력에 도달할 때 열린다. 이와 같이 흡입 유로와 전동기 냉각 경로를 연속적으로 배치하여 별도 냉각 배관을 줄이고, 압축기 정지 시 토출측 냉매의 역류를 억제한다.","해온테크","PCT 국제출원",12],
  [thermal,"radiator","편평 다공관을 갖는 마이크로채널 응축기","F28F 1/00","마이크로채널 열교환기","차량 전면에 설치되는 냉매 응축기는 얇은 코어 안에서 열교환 면적을 확보하면서 다수의 관으로 냉매를 고르게 분배해야 한다. 본 발명은 좌우 헤더 사이에 평행하게 연결되는 편평 다공관과, 인접한 관의 넓은 면 사이에 접합되는 루버 핀을 포함한다. 각 관의 내부를 복수의 미세 통로로 나누고 헤더 내부에는 격판을 배치하여 냉매가 여러 관 묶음을 순차적으로 통과하게 한다. 유입측과 배출측의 관 묶음에 서로 다른 수의 관을 배정함으로써 응축 진행에 따른 냉매 체적 변화를 수용한다. 주행풍은 핀의 루버를 따라 관 사이를 지나며 냉매의 열을 전달받고, 응축된 냉매는 출구 헤더로 모여 배출된다.","현대위아","한국(KR)",6],
].map(([area, drawing, title, ipc, topic, abstract, company, office, day]) => ({
  id:"DEMO-"+drawing, area, drawing, title, ipc, topic, abstract, company, office,
  month:11, date:"2026-11-"+String(day).padStart(2,"0"),
}));

// Mock monthly filing totals and November rankings cover the entire domain.
const filingStats = new Map([
  [drive, {
    monthly:[128,137,119,146,154,143,161,157,172,165,178,186],
    companies:[["현대위아",36],["누리시스템즈",24],["솔빛엔지니어링",19]],
    technologies:[["등속조인트 · F16D 3/20",52],["차동 기어 · F16H 48/00",38],["휠 허브 · B60B 27/00",31]],
  }],
  [thermal, {
    monthly:[159,171,164,183,177,194,202,191,217,209,226,238],
    companies:[["현대위아",44],["누리시스템즈",32],["해온테크",26]],
    technologies:[["배터리 냉각판 · H01M 10/6554",61],["공조 덕트 · B60H 1/00",49],["다방향 밸브 · F16K 11/00",35]],
  }],
]);
function yearMonth(month) {
  return new Date(Date.UTC(2026, month - 1, 1)).toISOString().slice(0, 7);
}
function exampleDrawing(row, number=1) {
  const image = document.createElement("img");
  image.src = new URL("./patent-drawings/"+row.drawing+(number===1?"":"-"+number)+".webp", import.meta.url);
  image.alt = row.title+" 도 "+number;
  return image;
}
const $ = id => document.getElementById(id);
function el(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}
let initialized = false, page = 1, selected = [];
function rank(id, top) {
  $(id).replaceChildren(...top.map(([name,count])=>{
    const li = el("li",""), line = el("div","");
    line.append(el("span",name),el("b",count+"건"));
    const bar = document.createElement("progress");
    bar.value=count; bar.max=top[0][1]; bar.setAttribute("aria-hidden","true");
    li.append(line,bar);
    return li;
  }));
}
function selectDetailTab(name) {
  const active = $("pat-tab-"+name);
  for (const tab of $("pat-dialog").querySelectorAll('[role="tab"]')) {
    const selected = tab === active;
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
    $(tab.getAttribute("aria-controls")).hidden = !selected;
  }
  $("pat-dialog").querySelector(".pat-reader-body").scrollTop = 0;
  active.focus();
}
function openDetail(row, initialTab="basic") {
  const specimen = specimens[row.drawing];
  $("pat-title").textContent=row.title;
  const captions=[specimen.figure,...specimen.views];
  const drawingChoices=$("pat-figure-choices");
  function displayDrawing(number) {
    $("pat-detail-drawing").replaceChildren(exampleDrawing(row,number),el("figcaption","도 "+number+". "+captions[number-1]));
    Array.from(drawingChoices.children).forEach((button,i)=>button.setAttribute("aria-pressed",String(i+1===number)));
  }
  function figureLink(number) {
    const button=el("button","도 "+number+" 보기");
    button.onclick=()=>{
      selectDetailTab("drawing");
      displayDrawing(number);
      drawingChoices.children[number-1].focus();
    };
    return button;
  }
  drawingChoices.replaceChildren(...captions.map((caption,i)=>{
    const button=el("button","도 "+(i+1));
    button.setAttribute("aria-label","도 "+(i+1)+". "+caption);
    button.onclick=()=>displayDrawing(i+1);
    return button;
  }));
  displayDrawing(1);
  $("pat-claims").replaceChildren(...specimen.claims.map((claim,i)=>{
    const parent=claim.match(/^제(\d+)항에 있어서/);
    const section=el("section","");
    section.id="pat-claim-"+(i+1);
    section.tabIndex=-1;
    section.append(el("h4","청구항 "+(i+1)+" · "+(parent?"종속항":"독립항")),el("p",claim));
    if(parent) {
      const reference=el("button","인용한 청구항 "+parent[1]+" 보기");
      reference.onclick=()=>$("pat-claim-"+parent[1]).focus();
      section.append(reference);
    }
    return section;
  }));
  const groups=[
    ["기술분야",["본 발명은 "+row.topic+" 분야의 "+row.title+"에 관한 것이다."]],
    ["배경기술 및 해결하려는 과제",[specimen.problem,specimen.detail.designConstraint]],
    ["과제의 해결수단",[specimen.structure]],
    ["발명의 효과",[specimen.effect]],
    ["도면의 간단한 설명",captions.map((caption,i)=>"도 "+(i+1)+". "+caption)],
    ["발명을 실시하기 위한 구체적인 내용",[specimen.operation,specimen.detail.sectionView,specimen.detail.operationView]],
    ["변형 실시형태",[specimen.detail.variant,specimen.detail.alternative]],
    ["조립 및 작동 확인",[specimen.detail.assembly,specimen.detail.inspection,specimen.detail.verification]],
  ];
  let paragraphNumber=0;
  $("pat-specification").replaceChildren(...groups.map(([heading,paragraphs])=>{
    const section=el("section","");
    section.append(el("h4",heading));
    for(const body of paragraphs){
      const marker="["+String(++paragraphNumber).padStart(4,"0")+"] ";
      section.append(el("p",marker+body));
      const figure=body.match(/^도 (\d+)/);
      if(figure) section.append(figureLink(Number(figure[1])));
    }
    return section;
  }));
  const info=$("pat-info");
  info.replaceChildren();
  for (const [name,value] of [["목업 식별번호",row.id],["출원 관할",row.office],["출원인",row.company],["출원일",row.date],["기술 영역",row.area],["세부 IPC",row.ipc+" · "+row.topic]]) {
    info.append(el("dt",name),el("dd",value));
  }
  $("pat-abstract").textContent=row.abstract;
  $("pat-dialog").showModal();
  selectDetailTab(initialTab);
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
    const title=el("h3","");
    const trigger=el("button",row.title);
    trigger.className="pat-card-trigger";
    trigger.setAttribute("aria-haspopup","dialog");
    trigger.onclick=()=>openDetail(row);
    title.append(trigger);
    description.append(context, title, details);
    const abstract = el("p", row.abstract);
    abstract.className = "pat-card-abstract";
    card.append(drawing, description, abstract);
    return card;
  }));
  $("pat-range").textContent= "대표 특허 "+rows.length+"건";
  $("pat-page").textContent=String(page);
  $("pat-prev").disabled=page===1;
  $("pat-next").disabled=offset+patentsPerPage>=selected.length;
}
function renderTrend(month, counts) {
  const series = counts.map((count,i) => ({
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
  const stats=filingStats.get(area);
  const total=stats.monthly.at(-1);
  renderTrend(month,stats.monthly);
  const change=total-stats.monthly.at(-2);
  $("pat-total").textContent=total.toLocaleString("ko-KR");
  $("pat-change").textContent= "전월 대비 "+Math.abs(change)+"건 "+(change>0?"증가":change<0?"감소":"변동");
  rank("pat-companies",stats.companies);
  rank("pat-tech",stats.technologies);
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
  $("pat-close").onclick=()=>dialog.close();
  const tabs=Array.from(dialog.querySelectorAll('[role="tab"]'));
  tabs.forEach((tab,index)=>{
    const activate=target=>selectDetailTab(target.id.slice("pat-tab-".length));
    tab.onclick=()=>activate(tab);
    tab.onkeydown=event=>{
      const positions={ArrowDown:(index+1)%tabs.length,ArrowUp:(index+tabs.length-1)%tabs.length,Home:0,End:tabs.length-1};
      if(Object.hasOwn(positions,event.key)){
        event.preventDefault();
        activate(tabs[positions[event.key]]);
      }
    };
  });
  dialog.onclick=e=>{if(e.target===dialog) dialog.close()};
  refresh();
}
