const $ = id => document.getElementById(id);
function el(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}
let initialized = false, page = 1, request = 0;
function rank(id, top) {
  $(id).replaceChildren(...top.map(({name,n:count})=>{
    const li = el("li",""), line = el("div","");
    line.append(el("span",name),el("b",count+"건"));
    const bar = document.createElement("progress");
    bar.value=count; bar.max=top[0].n; bar.setAttribute("aria-hidden","true");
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
  if (name==="drawing" && showDrawings) showDrawings();
}
function drawing(row) {
  if (!row.drawing) return el("span",row.drawing_pending ? "도면 준비 중" : "대표도 없음");
  const img = el("img","");
  img.alt = row.title + " 대표도";
  img.loading = "lazy";
  img.referrerPolicy = "no-referrer";
  img.onerror = () => img.replaceWith(el("span","도면을 불러올 수 없습니다."));
  img.src = row.drawing;
  return img;
}
const headings = new Map([
  "기술분야","배경기술","선행기술문헌","특허문헌","비특허문헌","발명의 내용",
  "해결하려는 과제","과제의 해결 수단","발명의 효과","도면의 간단한 설명",
  "발명을 실시하기 위한 구체적인 내용","산업상 이용가능성","부호의 설명"
].map(label=>[label.replaceAll(" ",""),label]));

function renderSections(panel, text, claims) {
  panel.replaceChildren();
  if (!text) {
    panel.textContent="현재 텍스트로 제공할 수 없는 항목입니다.";
    return;
  }
  let section, paragraph;
  for (const raw of text.split("\n")) {
    const line=raw.trim(), compact=line.replace(/\s+/g,"");
    if (!line) { paragraph=null; continue; }
    if (claims ? /^(청구범위|특허청구의범위)$/.test(compact) : compact==="발명의설명") continue;
    const claim=claims && /^청\s*구\s*항\s*(\d+)[.。]?$/.exec(line);
    const label=claims ? (claim && "청구항 "+claim[1]) : headings.get(compact);
    if (label || !section) {
      section=el("section","");
      section.className="pat-text-section";
      if (label) section.append(el("h4",label));
      panel.append(section);
      paragraph=null;
      if (label) continue;
    }
    const marker=!claims && /^\[(\d{4,})\]\s*(.*)$/.exec(line);
    if (marker || !paragraph) {
      paragraph=el("p","");
      section.append(paragraph);
    }
    if (marker) paragraph.append(el("small","["+marker[1]+"]")," ",marker[2]);
    else paragraph.append(paragraph.hasChildNodes() ? "\n"+line : line);
  }
}

function renderUsDocument(claimPanel, descriptionPanel, document) {
  claimPanel.replaceChildren(...document.claims.map(claim => {
    const section = el("section", "");
    section.className = "pat-text-section pat-us-claim";
    section.append(el("h4", "청구항 " + claim.number));
    for (const line of claim.lines) section.append(el("p", line));
    return section;
  }));
  descriptionPanel.replaceChildren(...document.sections.map(group => {
    const section = el("section", "");
    section.className = "pat-text-section pat-us-description";
    if (group.title) section.append(el("h4", group.title));
    for (const item of group.paragraphs) {
      const paragraph = el("p", "");
      if (item.number) paragraph.append(el("small", "[" + item.number + "]"));
      paragraph.append(el("span", item.text));
      section.append(paragraph);
    }
    return section;
  }));
}

function expandableDrawing(img) {
  const trigger=el("button","");
  trigger.type="button";
  trigger.className="pat-zoom-trigger";
  trigger.title="도면 확대";
  trigger.setAttribute("aria-label",img.alt+" 확대");
  trigger.setAttribute("aria-haspopup","dialog");
  trigger.append(img);
  trigger.onclick=()=>{
    const viewer=el("dialog","");
    viewer.className="pat-zoom-dialog";
    viewer.setAttribute("aria-label",img.alt+" 확대");
    const header=el("div","");
    header.className="pat-dialog-top";
    const close=el("button","×");
    close.type="button";
    close.setAttribute("aria-label","확대 보기 닫기");
    close.onclick=()=>viewer.close();
    header.append(el("strong",img.alt),close);
    const viewport=el("div","");
    viewport.className="pat-zoom-viewport";
    const canvas=document.createElement("canvas");
    canvas.width=img.naturalWidth;
    canvas.height=img.naturalHeight;
    canvas.setAttribute("role","img");
    canvas.setAttribute("aria-label",img.alt);
    canvas.getContext("2d").drawImage(img,0,0);
    viewport.append(canvas);
    viewer.append(header,viewport);
    viewer.onclick=event=>{ if (event.target===viewer) viewer.close(); };
    viewer.onclose=()=>viewer.remove();
    document.body.append(viewer);
    viewer.showModal();
  };
  return trigger;
}

function renderFigures(row, figures) {
  const choices=$("pat-figure-choices"), frame=$("pat-detail-drawing");
  choices.replaceChildren();
  if (!figures.length) {
    const preview=drawing(row);
    if (preview instanceof HTMLImageElement) {
      preview.onload=()=>{
        if (preview.parentNode===frame) frame.insertBefore(expandableDrawing(preview),frame.firstChild);
      };
    }
    frame.replaceChildren(preview);
    if (row.drawing) frame.append(el("figcaption","대표도"));
    return;
  }
  function select(index) {
    const figure=figures[index], img=el("img","");
    img.alt=row.title+" · "+figure.label;
    const status=el("div","");
    status.className="pat-drawing-status";
    status.setAttribute("role","status");
    const gear=el("span","⚙︎");
    gear.setAttribute("aria-hidden","true");
    gear.className="pat-drawing-gear";
    status.append(gear,el("span","도면 불러오는 중..."));
    frame.replaceChildren(status,el("figcaption",figure.page_number ? figure.label+" · 공보 "+figure.page_number+"쪽" : figure.label));
    img.onload=()=>status.replaceWith(expandableDrawing(img));
    img.onerror=()=>status.replaceChildren(el("span","도면을 불러올 수 없습니다."));
    img.src="./api/patent-figures/"+row.id+"/"+figure.ordinal;
    Array.from(choices.children).forEach((button,i)=>button.setAttribute("aria-pressed",String(i===index)));
  }
  figures.forEach((figure,i)=>{
    const button=el("button",figure.label);
    button.type="button";
    button.onclick=()=>select(i);
    choices.append(button);
  });
  select(0);
}

let activeDetail = 0, showDrawings = null;
async function openDetail(row) {
  const version=++activeDetail;
  showDrawings=null;
  const isUS=row.authority==="US";
  const originalTitle=isUS ? "특허 원문" : "공보 원문";
  $("pat-tab-original").textContent=originalTitle;
  $("pat-panel-original").querySelector("h3").textContent=originalTitle;
  $("pat-title").textContent=row.title;
  renderFigures(row,[]);
  const panels=[$("pat-claims"),$("pat-specification"),$("pat-original")];
  panels.forEach(panel=>panel.textContent="원문을 불러오는 중입니다.");
  const info=$("pat-info");
  info.replaceChildren();
  for (const [label,value] of [["출원번호",row.number],["특허청",row.office],["출원인",row.company],
      ["발명자",row.inventors.join(", ")],["출원일",row.date],["공개일",row.published],
      ["등록일",row.registered],["기술 영역",row.area],[row.codeLabel,row.ipc]]) {
    if (value) info.append(el("dt",label),el("dd",value));
  }
  $("pat-abstract").textContent=row.abstract || "수집된 초록이 없습니다.";
  $("pat-dialog").showModal();
  selectDetailTab("basic");
  try {
    const response=await fetch("./api/patent-trends?id="+encodeURIComponent(row.id));
    if(!response.ok) throw new Error();
    const data=await response.json();
    if(version!==activeDetail) return;
    showDrawings=()=>{
      renderFigures(row,data.figures || []);
      showDrawings=null;
    };
    if (!$("pat-panel-drawing").hidden) showDrawings();
    if (data.us_document) {
      renderUsDocument(panels[0], panels[1], data.us_document);
      if (!data.us_document.sections.length) renderSections(panels[1], data.description_text, false);
      if (data.us_document.claims_source === "PDF") {
        panels[0].prepend(el("p", "공보 PDF에서 추출한 청구항입니다. 수식과 기호는 공보 원문에서 확인할 수 있습니다."));
      }
    } else {
      renderSections(panels[0],data.claims_text,true);
      renderSections(panels[1],data.description_text,false);
    }
    const original=panels[2];
    original.replaceChildren();
    if (isUS ? data.patent_link : data.specification_url) {
      const label=el("strong",row.title);
      const link=el("a",isUS ? "Google Patents에서 원문 보기 ↗" : "공보 원문 PDF 다운로드");
      link.className="pat-download";
      if (isUS) {
        link.href=data.patent_link;
        link.target="_blank";
        link.rel="noopener noreferrer";
      } else {
        link.href="./api/patent-pdf/"+row.id;
        link.download=row.number+".pdf";
      }
      original.append(label,el("p",row.office+" · "+row.number),link);
    } else original.textContent="제공된 공보 원문이 없습니다.";
  } catch {
    if(version===activeDetail) panels.forEach(panel=>panel.textContent="공보 내용을 불러올 수 없습니다. 다시 열어 주세요.");
  }
}
function renderPage(data) {
  const offset=(data.page-1)*5;
  $("pat-rows").replaceChildren(...data.rows.map(row=>{
    row.office=$("pat-office").selectedOptions[0].text;
    row.area=data.area;
    row.company=row.applicants.join(", ");
    row.authority=$("pat-office").value;
    row.codeLabel=row.matched_cpc?.length ? "관심 CPC" : "세부 IPC";
    row.ipc=(row.matched_cpc?.length ? row.matched_cpc : row.ipc_codes).join(", ");
    const card = el("li", "");
    card.className = "pat-card";
    const figure = el("div", "");
    figure.className = "pat-drawing";
    figure.append(drawing(row));
    const description = el("div", "");
    const context = el("p", row.office + " · " + row.area);
    context.className = "pat-context";
    const details = el("dl", "");
    for (const [label, value] of [["출원인", row.company], [row.codeLabel, row.ipc], ["공개일", row.published]]) {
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
    card.append(figure, description, abstract);
    return card;
  }));
  if (!data.rows.length) $("pat-rows").append(el("li",data.total === null ? "아직 수집하지 않은 기간입니다." : "선택한 조건에 해당하는 공개 특허가 없습니다."));
  $("pat-range").textContent=data.total ? (offset+1)+"–"+(offset+data.rows.length)+" / "+data.total+"건" : "";
  $("pat-page").textContent=String(data.page);
  $("pat-prev").disabled=data.page===1;
  $("pat-next").disabled=offset+5 >= (data.total || 0);
}
function renderTrend(series) {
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
    draw("text", {x,y:131-height,class:"pat-value"}, count === null ? "—" : String(count));
    draw("text", {x,y:162}, period.slice(2).replace("-", "."));
  });
  $("pat-period").textContent = series[0].period.replace("-", ".") + " – " + series[11].period.replace("-", ".") + " · 저장된 공개공보 기준 · 단위: 건";
  chart.setAttribute("aria-label", series.map(p=>p.period+" "+(p.count === null ? "미수집" : p.count+"건")).join(", "));
}

function options(id, values, value, label) {
  $(id).replaceChildren(...values.map(v=>new Option(label(v),v)));
  $(id).value=value;
}
async function refresh(nextPage=1) {
  const serial=++request;
  const params=new URLSearchParams({office:$("pat-office").value,page:nextPage});
  if ($("pat-month").value) params.set("month",$("pat-month").value);
  if ($("pat-area").value) params.set("area",$("pat-area").value);
  const sections=document.querySelectorAll("#patents-page .pat-trend,#patents-page .pat-summary,#patents-page .pat-list");
  sections.forEach(node=>node.hidden=true);
  $("pat-status").textContent="공개 현황을 불러오는 중입니다.";
  try {
    const response=await fetch("./api/patent-trends?"+params);
    if (!response.ok) throw new Error();
    const data=await response.json();
    if (serial!==request) return;
    options("pat-area",data.areas,data.area,v=>v);
    options("pat-month",data.months,data.month,v=>v.slice(0,4)+"년 "+Number(v.slice(5))+"월");
    page=data.page;
    renderTrend(data.trend);
    const previous=data.trend.at(-2).count;
    $("pat-total").textContent=data.total ?? "—";
    const diff=data.total-previous;
    $("pat-change").textContent=previous===null || data.total===null ? "저장된 공개공보 기준" :
      diff===0 ? "전월과 동일" : "전월 대비 "+Math.abs(diff)+"건 "+(diff>0?"증가":"감소");
    rank("pat-companies",data.companies);
    $("pat-tech-label").textContent=$("pat-office").value==="US" ? "CPC · IPC" : "세부 IPC";
    rank("pat-tech",data.tech);
    renderPage(data);
    $("pat-status").textContent="";
    sections.forEach(node=>node.hidden=false);
  } catch {
    if (serial!==request) return;
    const retry=el("button","다시 시도");
    retry.onclick=()=>refresh(nextPage);
    $("pat-status").replaceChildren("공개 현황을 불러올 수 없습니다. ",retry);
  }
}
export function showPatentTrends() {
  if (initialized) return;
  initialized=true;
  for (const id of ["pat-month","pat-area"]) $(id).onchange=()=>refresh();
  $("pat-office").onchange=()=>{ $("pat-month").value=""; refresh(); };
  $("pat-prev").onclick=()=>refresh(page-1);
  $("pat-next").onclick=()=>refresh(page+1);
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
