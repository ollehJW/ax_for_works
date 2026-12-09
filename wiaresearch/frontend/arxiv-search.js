import { paperRow } from "./subjects.js";

const form = document.getElementById("paper-search-form");
const domain = document.getElementById("search-domain");
const archive = document.getElementById("search-archive");
const category = document.getElementById("search-category");
const results = document.getElementById("arxiv-results");
const status = document.getElementById("arxiv-status");
const pager = document.getElementById("arxiv-pager");
let groups, taxonomyRequest, active, showPaper, login;

function setCategories() {
  const group = groups?.find(g => g.id === domain.value);
  const branch = group?.archives.find(a => a.id === archive.value) ||
    (group?.archives.length === 1 ? group.archives[0] : null);
  category.replaceChildren(new Option("전체 세부 분야", ""));
  for (const [code, name] of branch?.categories || [])
    category.add(new Option(name, code));
  category.disabled = !branch;
}
function setArchives() {
  const group = groups?.find(g => g.id === domain.value);
  archive.replaceChildren(new Option("전체 아카이브", ""));
  for (const a of group?.archives || []) archive.add(new Option(a.name, a.id));
  archive.hidden = !group || group.archives.length === 1;
  setCategories();
}
domain.onchange = setArchives;
archive.onchange = setCategories;
form.onreset = () => {
  active?.abort();
  queueMicrotask(setArchives);
  results.replaceChildren();
  pager.replaceChildren();
  status.textContent = "";
};

function pageButton(text, disabled, click) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = text;
  button.disabled = disabled;
  button.onclick = click;
  return button;
}
async function search(filters, page) {
  active?.abort();
  const request = active = new AbortController();
  const params = new URLSearchParams(filters);
  params.set("page", page);
  results.replaceChildren();
  pager.replaceChildren();
  status.textContent = "arXiv에서 논문을 검색하고 있습니다…";
  try {
    const response = await fetch("./api/arxiv-search?" + params, {signal:request.signal});
    if (response.status === 401) return login();
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "검색하지 못했습니다.");
    status.textContent = data.count ? "검색 결과 " + data.count.toLocaleString("ko-KR") + "편" : "조건에 맞는 논문이 없습니다.";
    if (data.count) status.textContent += data.order === "citations" ? " · 인용 많은 순" : " · 최초 제출일 최신순";
    for (const p of data.papers) {
      const row = paperRow(p, () => showPaper(p, filters.get("search_id")), {showCitation: false});
      const icon = document.createElement("span");
      icon.className = "paper-document-icon";
      icon.setAttribute("aria-hidden", "true");
      const count = document.createElement("span");
      count.className = "search-citations";
      count.textContent = p.citation_count == null ? "인용 수 미확인" : "인용 " + p.citation_count.toLocaleString("ko-KR") + "회";
      row.prepend(icon);
      row.querySelector(".topic-tags").prepend(count);
      results.append(row);
    }
    if (data.next || page > 1) {
      const current = document.createElement("span");
      current.className = "pager-current";
      current.setAttribute("aria-current", "page");
      current.textContent = page;
      pager.append(pageButton("이전", page === 1, () => search(filters, page - 1)),
        current, pageButton("다음", !data.next, () => search(filters, page + 1)));
    }
  } catch (error) {
    if (!request.signal.aborted) status.textContent = error instanceof SyntaxError || error instanceof TypeError
      ? "검색 서버에 연결하지 못했습니다. 잠시 후 다시 시도하세요." : error.message;
  }
}
form.onsubmit = event => {
  event.preventDefault();
  const params = new URLSearchParams();
  for (const [key,value] of new FormData(form)) if (value.trim()) params.set(key,value.trim());
  if (category.value) params.set("category","category/" + category.value);
  else if (!archive.hidden && archive.value) params.set("category","archive/" + archive.value);
  else if (domain.value) params.set("category","group/" + domain.value);
  if (!params.size || (params.has("end") && params.has("start") && params.get("end") < params.get("start"))) {
    active?.abort();
    results.replaceChildren();
    pager.replaceChildren();
    status.textContent = params.size ? "제출 종료일은 시작일 이후로 선택하세요." : "검색 조건을 하나 이상 입력하세요.";
    return;
  }
  params.set("search_id", crypto.randomUUID());
  search(params, 1);
};

export async function initPaperSearch(open, goLogin) {
  showPaper = open;
  login = goLogin;
  if (groups) return;
  try {
    taxonomyRequest ||= fetch("./arxiv-categories.json").then(r => {
      if (!r.ok) throw Error();
      return r.json();
    });
    const loaded = await taxonomyRequest;
    if (groups) return;
    groups = loaded;
    for (const g of groups) domain.add(new Option(g.label + " · " + g.name, g.id));
  } catch {
    taxonomyRequest = null;
    status.textContent = "연구 분야를 불러오지 못했습니다. ";
    status.append(pageButton("다시 시도", false, () => { status.textContent = ""; initPaperSearch(open, goLogin); }));
  }
}
