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
// Geometric primitives use drawing-sheet coordinates. Inputs are local mock data.
function ring(x,y,r) {
  return '<circle cx="'+x+'" cy="'+y+'" r="'+r+'"/>';
}
function plate(x,y,w,h,r=0) {
  return '<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'"/>';
}
function linework(d) { return '<path d="'+d+'"/>'; }
function repeat(n,draw) { return Array.from({length:n},(_,i)=>draw(i)).join(""); }
function around(x,y,count,part) {
  return repeat(count,i=>'<g transform="rotate('+360*i/count+' '+x+' '+y+')">'+part+'</g>');
}
function gear(x,y,r,teeth) {
  const points = [];
  for (let i=0;i<teeth;i++) {
    for (const [phase,scale] of [[0,.86],[.18,1],[.57,1],[.8,.86]]) {
      const a=(i+phase)*2*Math.PI/teeth;
      points.push([(x+r*scale*Math.cos(a)).toFixed(2),(y+r*scale*Math.sin(a)).toFixed(2)].join(","));
    }
  }
  return '<polygon points="'+points.join(" ")+'"/>'+ring(x,y,r*.62)+ring(x,y,r*.22);
}
function flanged(x,y,r,n) {
  return ring(x,y,r)+ring(x,y,r-3)+around(x,y,n,ring(x,y-r+5,1.4));
}
function rails(x,y,w,n,spacing) {
  return repeat(n,i=>linework('M'+x+' '+(y+i*spacing)+'h'+w));
}
function rollers(x,y,n,pitch,r) {
  return repeat(n,i=>ring(x+i*pitch,y,r)+ring(x+i*pitch,y,r*.4));
}
// The main view and the component detail share the same part dimensions.
function drawAssembly(ipc,a,b,c) {
  const n=3+a%3, r=17+c%10, x=66+a%31, y=40+b%26;
  let main, detail;
  switch(ipc) {
    case "F16D 3/20": {
      const end=134+b%20;
      main=plate(13,48,65,12)+plate(18,45,23,18)+rails(18,48,23,4,3)
        +linework('M64 44l15-16h34l18 15h'+(end-130)+'v22h-'+(end-130)+'l-18 16H79L64 65z')
        +flanged(98,54,23,n+2)+around(98,54,n+1,ring(98,39,4))+plate(end,48,178-end,12);
      detail=flanged(30,30,23,n+2)+around(30,30,n+1,ring(30,15,4))+ring(30,30,7);
      break;
    }
    case "F16H 1/28":
    case "H02K 1/20": {
      const motor=ipc==="H02K 1/20", outer=34+a%9;
      main=flanged(x,54,outer,n+4)+ring(x,54,outer-8)+gear(x,54,motor?16:11,10+b%7)
        +around(x,54,motor?12+c%10:n,motor?plate(x-2,59-outer,4,9,1):gear(x,54-22,10,9))
        +linework('M'+(x+outer+8)+' 35h28v38h-28z')+rails(x+outer+9,39,26,7,4);
      detail=gear(30,30,24,12+b%11)+around(30,30,n,ring(30,19,2)); break;
    }
    case "F28F 9/02":
    case "B60H 1/32":
    case "F01P 7/00": {
      const core=64+b%23, w=150-core;
      main=plate(core,20,w,65,3)+plate(core+7,24,w-14,57)+rails(core+8,28,w-16,9,6)
        +repeat(6+a%6,i=>linework('M'+(core+9+i*(w-20)/(5+a%6))+' 25v55'))
        +plate(18,y-12,29,24,4)+flanged(32,y,10,n)+linework('M32 '+(y-12)+'V14h'+(core-27)+'v7 M32 '+(y+12)+'v'+(88-y-12)+'h'+(core-27)+'v-4')
        +plate(153,42,18,21,3)+linework('M150 48h3m0 10h-3');
      if(ipc==="F01P 7/00") main+=around(162,52,4,linework('M162 52q-8-9 0-9q4 4 0 9z'));
      if(ipc==="B60H 1/32") main+=linework('M48 51h8l5-5v10l-5-5h-8');
      detail=plate(5,9,50,42,5)+repeat(n+2,i=>plate(11,14+i*32/(n+2),37,3,1));break;
    }
    case "B60G 17/00":
    case "B60W 30/02": {
      const axle=38+a%12, right=177-axle;
      main=plate(axle,20,right-axle,66,9)+plate(x-9,32,22,38,4)
        +[28,74].map(h=>plate(axle-12,h-10,11,21,3)+plate(right+1,h-10,11,21,3)
          +linework('M'+axle+' '+h+'l20 7h'+(right-axle-40)+'l20-7 M'+axle+' '+(h+4)+'h'+(right-axle))).join("")
        +linework('M'+x+' 36V20m0 66V70');
      detail=plate(25,5,10,48,2)+plate(16,8,28,4)+plate(16,48,28,4)
        +repeat(n+2,i=>linework('M17 '+(14+i*32/(n+2))+'l26 -4'));break;
    }
    case "H02M 7/48":
    case "G05B 19/05": {
      const channels=n+1, step=128/channels;
      main=plate(10,16,160,72,3)+rails(17,24,145,2,55)
        +repeat(channels,i=>{
          const u=25+i*step;
          return linework('M'+u+' 24v10m0 13v11m0 13v8')+plate(u-5,34,10,13)+plate(u-5,58,10,13)
            +linework('M'+(u+5)+' 41h8v23h-8 M'+(u+1)+' 54h'+(step-5))+ring(u,53,1.8);
        });
      detail=plate(12,11,36,38,3)+repeat(n+2,i=>linework('M7 '+(14+i*4)+'h5m36 0h6'))
        +plate(20,20,20,18)+ring(16,15,1);break;
    }
    case "B25J 9/16": {
      const joints=[[32,77],[48+a%18,28+b%17],[103+c%24,43+b%22],[149+a%14,22+c%18]];
      main=plate(12,85,46,6)+plate(20,78,31,7);
      for(let i=1;i<joints.length;i++){
        const [u,v]=joints[i-1],[s,t]=joints[i], angle=Math.atan2(t-v,s-u)*180/Math.PI;
        main+='<g transform="translate('+u+' '+v+') rotate('+angle+')">'+plate(0,-5,Math.hypot(t-v,s-u),10,4)+'</g>';
      }
      main+=joints.map(([u,v],i)=>flanged(u,v,10-i,4)).join("");
      const [u,v]=joints[3]; main+=linework('M'+u+' '+v+'l8-8h12v4h-9l-5 6 5 5h9v4h-12z');
      detail=flanged(30,30,24,n+2)+gear(30,30,14,12+a%7);break;
    }
    case "B65G 1/04":
    case "E04H 6/18": {
      const bays=n+1, width=132/bays, decks=3+b%2, height=70/decks;
      main=plate(12,14,132,70)+repeat(bays,i=>repeat(decks,j=>{
        const u=12+i*width,v=14+j*height;
        let load="";
        if((i+j+c)%3!==0) load=ipc==="E04H 6/18"?linework('M'+(u+3)+' '+(v+height-4)+'v-4l4-1 3-4h7l4 4 3 2v3z'):plate(u+4,v+5,width-8,height-9);
        return plate(u,v,width,height)+load;
      }))+plate(151,12,5,75)+plate(144,y,24,5)+rollers(147,88,3,8,3);
      detail=plate(5,31,49,6)+rollers(13,41,3,16,5)+plate(23,12,16,18,2);break;
    }
    case "B23F 5/00":
    case "B24B 5/00":
    case "B23Q 3/06":
    case "G01M 13/02": {
      main=plate(10,79,164,8)+plate(16,73,146,6)+plate(21,40,29,32,3)+rails(24,44,23,6,4)
        +plate(49,50,82,8)+plate(125,39,24,33,3)+plate(148,49,23,11)
        +flanged(x,53,r+3,n+1);
      main+=ipc==="B23F 5/00"?gear(x,53,r,16+a%8):ipc==="B23Q 3/06"?plate(x-11,40,22,26):ring(x,53,r-4)+ring(x,53,5);
      main+=plate(x+12,15,31,9)+linework('M'+(x+26)+' 24v9l-5 7m9-16v9l-5 8');
      detail=ipc==="B23F 5/00"?gear(30,30,24,16+a%8):flanged(30,30,24,n+1)+ring(30,30,13)+ring(30,30,6);break;
    }
    case "F02D 41/00": {
      main=plate(12,17,153,11,4)+repeat(n,i=>{
        const u=25+i*126/(n-1),len=20+b%14;
        return plate(u-5,28,10,len,2)+rails(u-6,33,12,4,3)+linework('M'+(u-4)+' '+(28+len)+'l4 10 4-10m-4 12-6 11m6-11v13m0-13 6 11')+plate(u-12,75,24,11,3);
      });
      detail=plate(23,5,14,34,3)+rails(20,13,20,6,3)+linework('M24 39l6 14 6-14m-6-31v40');break;
    }
    case "G01S 17/89":
    case "G01N 21/88":
    case "G06T 17/00":
    case "G06V 10/82": {
      const sensor=24+a%22, target=104+b%23;
      main=plate(10,80,162,6)+plate(sensor-12,70,24,10)+plate(sensor-4,37,8,33)
        +plate(sensor-13,23,24,16,3)+plate(sensor+11,26,7,10)
        +linework('M'+(sensor+18)+' 28L'+target+' 40m-'+(target-sensor-18)+'-5L'+target+' 72')
        +plate(target,38,32,35)+linework('M'+target+' 38l13-10h32l-13 10m13-10v34l-13 11')
        +repeat(n+1,i=>linework('M'+(target+i*32/n)+' 39v32'))+rails(target,43,32,4,7);
      detail=ipc==="G06V 10/82"||ipc==="G06T 17/00"?plate(5,8,50,44)+repeat(n,i=>linework('M5 '+(12+i*7)+'l50 '+(12-i*3)+'m-50 0 50 -12')):flanged(30,30,22,n+1)+ring(30,30,13)+ring(30,30,8);break;
    }
    default: throw new Error("Missing mock drawing for "+ipc);
  }
  // Show the measurement or actuation equipment specific to the disclosed process.
  if (ipc==="G01M 13/02") {
    main+=plate(126,8,43,22,2)+linework('M129 20h5l3-5 4 10 4-14 5 12 4-7 4 4h8 M134 30v5h-13v14');
  } else if (ipc==="G06V 10/82") {
    main+=plate(71,9,36,15,2)+repeat(4,i=>ring(76+i*8,16,2))
      +linework('M71 16H54v9m53-9h29v12');
  } else if (ipc==="G01S 17/89") {
    main+=repeat(n+2,i=>linework('M'+(24+a%22+18)+' 32L'+(105+b%23)+' '+(36+7*i)));
  } else if (ipc==="G06T 17/00") {
    main+=repeat(n,i=>linework('M'+(104+b%23+i*32/n)+' 38l'+32/n+' 34'));
  } else if (ipc==="B60G 17/00") {
    main+=repeat(4,i=>{
      const u=i%2?114:50,v=i<2?26:66;
      return linework('M'+u+' '+v+'l5 2-7 2 7 2-7 2 7 2-5 2');
    });
  } else if (ipc==="G05B 19/05") {
    main+=plate(40,5,88,9,2)+repeat(10,i=>ring(46+i*8,9,1.5))+linework('M48 14v6m65-6v6');
  }
  return {main, detail};
}
function exampleDrawing(row) {
  const serial=Number(row.id.slice(5));
  // A reversible permutation gives neighboring publications visibly different dimensions.
  const key=(serial*4051)%8192;
  const a=key%97,b=Math.floor(key/97)+key%37,c=(key*17)%101;
  const {main,detail}=drawAssembly(row.ipc,a,b,c);
  const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
  svg.setAttribute("viewBox","0 0 256 116");
  svg.setAttribute("role","img");
  svg.setAttribute("aria-label",row.title+" 대표 도면");
  // Vary the component proportions continuously within the scope of each assembly.
  const width=(.89+.15*key/8192).toFixed(6);
  svg.innerHTML='<g transform="translate(5 2) scale('+width+' 1)">'+main+'</g>'
    +'<g transform="translate(184 22)">'+detail+'</g>'
    +'<g class="pat-figure-label"><text x="90" y="108">FIG. 1</text><text x="214" y="97">FIG. 1A</text></g>';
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
