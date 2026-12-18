const $ = (id) => document.getElementById(id);
const grid = $("papers");
const status = $("status");
const edition = $("edition");
const picker = $("edition-picker");
const options = $("edition-options");

const seoulDate = new Intl.DateTimeFormat("sv-SE", {timeZone: "Asia/Seoul"});
let datesLoadedOn;

async function setPicker(open) {
  if (open && datesLoadedOn && datesLoadedOn !== seoulDate.format(new Date())) {
    await load();
    if (edition.disabled) return;
  }
  options.hidden = !open;
  edition.setAttribute("aria-expanded", String(open));
  if (open) options.querySelector('[aria-current="date"]')?.focus();
}

function updateDates(days, selected) {
  datesLoadedOn = seoulDate.format(new Date());
  edition.value = selected;
  const label = day => day.slice(2);
  $("edition-label").textContent = label(selected);
  edition.setAttribute("aria-label", "조회 날짜 변경, " + label(selected));
  options.replaceChildren(...days.map(day => {
    const option = element("button", "edition-option", label(day));
    option.type = "button";
    if (day === selected) option.setAttribute("aria-current", "date");
    option.onclick = async () => {
      setPicker(false);
      if (datesLoadedOn !== seoulDate.format(new Date())) await load();
      else if (day !== selected || !$("retry").hidden) await load(day);
      edition.focus();
    };
    return option;
  }));
}

edition.onclick = () => setPicker(options.hidden);
picker.onkeydown = event => {
  if (event.key === "Escape" && !options.hidden) {
    setPicker(false);
    edition.focus();
  } else if (["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) {
    event.preventDefault();
    if (options.hidden) return setPicker(true);
    const items = [...options.children];
    const index = items.indexOf(document.activeElement);
    const target = {Home: 0, End: items.length - 1, ArrowDown: index + 1, ArrowUp: index - 1};
    items[Math.min(items.length - 1, Math.max(0, target[event.key]))]?.focus();
  }
};
picker.onfocusout = event => {
  if (!picker.contains(event.relatedTarget)) setPicker(false);
};
document.addEventListener("pointerdown", event => {
  if (!picker.contains(event.target)) setPicker(false);
});
let papers = [];
const dialog = $("paper-dialog");
let downloadRequest;

function login() {
  location.replace("/login?next=" + encodeURIComponent(location.pathname + location.search + location.hash));
}

async function eventCount(kind, paperId, searchId) {
  const url = "./api/events/" + kind + "/" + encodeURIComponent(paperId);
  const options = {method: "POST", headers: {"X-Event-Id": crypto.randomUUID()}, keepalive: true};
  if (kind === "view") {
    const section = location.hash.slice(1).split("/")[0];
    options.headers["X-View-Source"] = searchId ? "search" : (["storage","subjects"].includes(section) ? section : "daily");
  }
  if (searchId) options.headers["X-Search-Id"] = searchId;
  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const response = await fetch(url, options);
      if (response.status === 401) return login();
      if (response.ok) return kind === "view" && response.status === 200 ? await response.json() : true;
    } catch { /* Retry once with the same event ID. */ }
  }
  $("account-status").textContent = "활동 기록을 저장하지 못했습니다.";
}

let saveVersion = 0;
async function setupSave(paper, viewed) {
  const version = ++saveVersion;
  const button = $("paper-save");
  const label = button.querySelector("span");
  const query = "?" + new URLSearchParams({paper_id: paper.storage_id || paper.id});
  let saved = false;
  function render(value) {
    saved = value;
    button.classList.toggle("is-saved", saved);
    button.setAttribute("aria-pressed", String(saved));
    button.title = saved ? "보관함에서 해제" : "보관함에 저장";
    label.textContent = saved ? "보관함에 저장됨" : "보관함 저장";
    button.disabled = false;
  }
  render(false);
  button.disabled = true;
  button.onclick = async () => {
    button.disabled = true;
    label.textContent = saved ? "해제 중…" : "저장 중…";
    try {
      if (!saved) await viewed;
      const path = saved ? "./api/storage/remove" : "./api/storage";
      const response = await fetch(path + query, {method:"POST", headers:{"X-AX-Request":"1"}});
      if (response.status === 401) return login();
      if (!response.ok) throw Error();
      const data = await response.json();
      if (version === saveVersion) render(data.saved);
      if (location.hash === "#storage") void loadStorage();
    } catch {
      if (version === saveVersion) {
        render(saved);
        $("download-status").textContent = "보관 상태를 변경하지 못했습니다. 다시 시도하세요.";
      }
    }
  };
  try {
    const response = await fetch("./api/storage" + query);
    if (response.status === 401) return login();
    if (!response.ok) throw Error();
    const data = await response.json();
    if (version === saveVersion) render(data.saved);
  } catch {
    if (version === saveVersion) {
      label.textContent = "상태 확인 재시도";
      button.disabled = false;
      button.onclick = () => setupSave(paper, viewed);
    }
  }
}

function updatePager(prefix, page, count, goTo) {
  $(prefix + "-pagination").hidden = count <= 1;
  $(prefix + "-current").textContent = String(page);
  $(prefix + "-prev").disabled = page <= 1;
  $(prefix + "-next").disabled = page >= count;
  $(prefix + "-prev").onclick = () => goTo(page - 1);
  $(prefix + "-next").onclick = () => goTo(page + 1);
}

const reportPageSize = 5;
let reportPage = 1;

function renderReportHistory(reports, page = reportPage) {
  const pageCount = Math.ceil(reports.length / reportPageSize);
  reportPage = Math.max(1, Math.min(page, pageCount));
  const start = (reportPage - 1) * reportPageSize;
  updatePager("report", reportPage, pageCount, next => renderReportHistory(reports, next));
  const list = $("report-list");
  list.replaceChildren();
  for (const report of reports.slice(start, start + reportPageSize)) {
    const row = element("li", "report-row");
    const info = element("div", "report-info");
    info.append(element("strong", "", report.title), element("small", "", report.requested_at));
    const download = element("a", "report-file", "HTML 다운로드");
    download.href = "./api/report/" + encodeURIComponent(report.paper_id) + "/download";
    download.download = "";
    download.setAttribute("aria-label", report.title + " 요약 리포트 다운로드");
    row.append(info, download);
    list.append(row);
  }
  $("report-count").textContent = reports.length.toLocaleString("ko-KR") + "건";
  $("report-empty").hidden = reports.length > 0;
  $("report-history").hidden = false;
}

const storagePageSize = 3;
let storagePage = 1;

function renderStoragePage(papers, page) {
  const pageCount = Math.ceil(papers.length / storagePageSize);
  storagePage = Math.max(1, Math.min(page, pageCount));
  const start = (storagePage - 1) * storagePageSize;
  const visible = papers.slice(start, start + storagePageSize);
  $("storage-results").replaceChildren(...visible.map(paper => libraryPaperRow(paper, () => showPaper(paper))));
  updatePager("storage", storagePage, pageCount, next => renderStoragePage(papers, next));
}

let storageVersion = 0;
async function loadStorage() {
  const version = ++storageVersion;
  const list = $("storage-results"), state = $("storage-status");
  list.replaceChildren();
  $("storage-pagination").hidden = true;
  $("storage-heading").hidden = true;
  $("report-history").hidden = true;
  state.textContent = "보관한 논문을 불러오는 중입니다…";
  try {
    const response = await fetch("./api/storage");
    if (response.status === 401) return login();
    if (!response.ok) throw Error();
    const {papers, reports = []} = await response.json();
    if (version !== storageVersion) return;
    $("storage-count").textContent = papers.length.toLocaleString("ko-KR") + "편";
    $("storage-heading").hidden = false;
    renderReportHistory(reports);
    state.textContent = papers.length ? "" : "아직 보관한 논문이 없습니다.";
    renderStoragePage(papers, storagePage);
  } catch {
    if (version === storageVersion) {
      state.textContent = "보관함을 불러오지 못했습니다. ";
      const retry = element("button", "", "다시 시도");
      retry.onclick = loadStorage;
      state.append(retry);
    }
  }
}

const progress = $("report-dialog");
let reportRequest;
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
$("report-close").onclick = () => progress.close();
progress.onclose = () => reportRequest?.abort();

async function openReport(id, viewed) {
  const request = new AbortController();
  const signal = request.signal;
  reportRequest = request;
  const started = performance.now();
  const url = "./api/report/" + encodeURIComponent(id);
  progress.classList.remove("report-error");
  $("report-message").textContent = "저장된 리포트를 확인하고 있습니다.";
  progress.showModal();
  try {
    await viewed;
    let first = true;
    while (!signal.aborted) {
      const response = await fetch(url, {method: first ? "POST" : "GET", headers: {"X-AX-Request":"1"}, signal});
      first = false;
      if (response.status === 401) return login();
      if (!response.ok) throw new Error();
      const {status} = await response.json();
      if (status === "ready") break;
      if (status === "busy") throw new Error("생성 요청이 많습니다. 잠시 후 다시 시도해 주세요.");
      if (status !== "generating") throw new Error();
      $("report-message").textContent = "원문 PDF를 바탕으로 한국어 리포트를 작성하고 있습니다. 이 창을 닫아도 생성은 계속됩니다.";
      await pause(1500);
    }
    const response = await fetch(url + "/download", {signal});
    if (!response.ok) throw new Error();
    const blob = await response.blob();
    await pause(Math.max(0, 1000 - (performance.now() - started)));
    if (signal.aborted || !progress.open) return;
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "WiaResearch-" + id.replaceAll("/", "-") + ".html";
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
    progress.close();
    if (location.hash === "#storage") void loadStorage();
  } catch (error) {
    if (signal.aborted) return;
    progress.classList.add("report-error");
    $("report-message").textContent = error.message.startsWith("생성 요청") ? error.message : "리포트를 준비하지 못했습니다. 잠시 후 다시 시도해 주세요.";
  }
}

let viewVersion = 0;
export function showPaper(paper, searchId) {
  const version = ++viewVersion;
  $("paper-title").textContent = paper.title;
  $("paper-ref").textContent = [paper.id ? "arXiv " + paper.id : "Papers with Code", paper.organization].filter(Boolean).join(" · ");
  $("paper-abstract").textContent = paper.abstract?.trim() || "이 논문의 원문 초록이 제공되지 않았습니다.";
  $("paper-original").href = paper.id ? "https://arxiv.org/abs/" + paper.id : paper.catalogUrl;
  $("paper-original").lastChild.textContent = paper.id ? " arXiv에서 보기" : " Papers with Code에서 보기";
  $("paper-download").hidden = !paper.id;
  $("download-status").textContent = "";
  $("paper-download").disabled = false;
  const viewers = $("paper-viewers");
  viewers.hidden = true;
  const viewed = eventCount("view", paper.id || paper.storage_id, searchId);
  viewed.then(result => {
    if (version === viewVersion && Number.isInteger(result?.viewers)) {
      const count = result.viewers.toLocaleString("ko-KR");
      $("paper-viewer-count").textContent = count;
      viewers.title = "이 논문을 본 사람 " + count + "명";
      viewers.setAttribute("aria-label", viewers.title);
      viewers.hidden = false;
    }
  });
  $("paper-report").hidden = !paper.id;
  $("paper-report").onclick = () => openReport(paper.id, searchId ? viewed : null);
  void setupSave(paper, viewed);
  $("paper-download").onclick = async () => {
    if (searchId && !await viewed) {
      $("download-status").textContent = "열람 기록을 저장하지 못했습니다. 논문을 다시 열어 주세요.";
      return;
    }
    if (dialog.open && $("paper-original").href.endsWith("/" + paper.id)) await downloadPaper(paper.id, searchId);
  };
  dialog.showModal();
  dialog.querySelector(".paper-reading").scrollTop = 0;
}

async function downloadPaper(id, searchId) {
  const request = new AbortController();
  downloadRequest = request;
  $("paper-download").disabled = true;
  $("download-status").textContent = "arXiv에서 PDF를 가져오는 중입니다…";
  try {
    const options = {signal: request.signal};
    const metadata = await fetch("./api/pdf/" + encodeURIComponent(id), options);
    if (!metadata.ok) throw new Error();
    const {url} = await metadata.json();
    const response = await fetch(url, {...options, credentials: "omit"});
    if (!response.ok || !response.headers.get("Content-Type")?.includes("application/pdf")) throw new Error();
    const blob = await response.blob();
    if (request.signal.aborted) return;
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = id + ".pdf";
    link.click();
    void eventCount("download", id, searchId);
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
    $("download-status").textContent = "PDF 다운로드를 시작했습니다.";
  } catch {
    if (!request.signal.aborted) $("download-status").textContent = "PDF를 가져오지 못했습니다. 다시 시도하거나 arXiv에서 원문을 열어 주세요.";
  } finally {
    if (request === downloadRequest) $("paper-download").disabled = false;
  }
}

$("paper-close").onclick = () => dialog.close();
dialog.onclick = event => { if (event.target === dialog) dialog.close(); };
dialog.onclose = () => downloadRequest?.abort();

function element(tag, className, text) {
  const node = document.createElement(tag);
  node.className = className;
  if (text != null) node.textContent = text;
  return node;
}

const visibility = new IntersectionObserver((entries) => {
  for (const { target, isIntersecting } of entries) {
    if (isIntersecting) target.play().catch(() => {});
    else target.pause();
  }
});

function makeCard(paper) {
  const link = element("button", "card");
  link.type = "button";
  link.setAttribute("aria-haspopup", "dialog");
  link.setAttribute("aria-label", paper.title);
  link.onclick = () => showPaper(paper);
  const visual = element("div", "visual", "arXiv · " + paper.id);
  const assetPath = "./api/daily-media/" + encodeURIComponent(paper.id) + "/";
  const thumbnail = paper.thumbnail && assetPath + "thumbnail";
  const media = paper.media && assetPath + "media";
  function addImage(url, fallback) {
    const image = element("img", "");
    image.loading = "lazy";
    image.alt = "";
    image.onerror = () => {
      image.remove();
      if (fallback) addImage(fallback);
    };
    image.src = url;
    visual.prepend(image);
  }
  if (paper.media && /\.(mp4|webm|mov|qt)(?:$|\?)/i.test(paper.media)) {
    const video = element("video", "");
    video.muted = video.loop = video.playsInline = true;
    video.preload = "none";
    if (thumbnail) video.poster = thumbnail;
    video.onerror = () => {
      visibility.unobserve(video);
      video.remove();
      if (thumbnail) addImage(thumbnail);
    };
    video.src = media;
    visual.prepend(video);
    visibility.observe(video);
  } else if (media || thumbnail) {
    addImage(media || thumbnail, media && thumbnail);
  }
  const body = element("div", "body");
  const details = element("div", "details");
  const meta = element("div", "meta");
  if (paper.organization)
    meta.append(element("span", "org", paper.organization));
  details.append(element("h3", "", paper.title), meta);
  body.append(details);
  link.append(visual, body);
  return link;
}

function render() {
  const query = $("search").value.trim().toLowerCase();
  const matches = papers.filter((p) =>
    [p.title, p.organization].join(" ").toLowerCase().includes(query),
  );
  visibility.disconnect();
  grid.replaceChildren(...matches.map(makeCard));
  $("count").textContent = matches.length + "편";
  status.hidden = matches.length > 0;
  status.textContent = "검색 결과가 없습니다.";
}

async function load(day = "") {
  $("retry").hidden = true;
  edition.disabled = $("search").disabled = true;
  status.hidden = false;
  status.textContent = "논문을 불러오는 중입니다…";
  try {
    const response = await fetch("./api/papers" + (day ? "/" + day : ""));
    if (response.status === 401) return login();
    if (!response.ok) throw new Error();
    const data = await response.json();
    papers = data.papers;
    updateDates(data.dates, data.date);
    edition.disabled = false;
    $("search").disabled = false;
    render();
  } catch {
    visibility.disconnect();
    grid.replaceChildren();
    $("count").textContent = "";
    status.textContent = "논문 목록을 불러오지 못했습니다.";
    $("retry").hidden = false;
    $("retry").onclick = () => load(day);
    edition.disabled = !options.childElementCount;
  }
}

$("retry").onclick = () => load(edition.value);
$("search").oninput = render;
async function loadAccount() {
  try {
    const response = await fetch("/api/auth/me", {cache: "no-store"});
    if (response.status === 401) return login();
    if (!response.ok) throw new Error();
    const user = await response.json();
    if (user.must_change_password) return login();
    $("account-name").textContent = user.full_name;
    $("account-team").textContent = user.team_name || "소속 팀 미지정";
    isAdmin = user.is_admin === true;
    $("ops-menu").hidden = !isAdmin;
    await navigate();
  } catch {
    status.textContent = "플랫폼 계정을 확인하지 못했습니다.";
    $("retry").hidden = false;
    $("retry").onclick = () => location.reload();
  }
}

$("logout").onclick = async () => {
  try {
    const response = await fetch("/api/auth/logout", {method: "POST",
      headers: {"X-AX-Request": "1", "Content-Type": "application/json"}, body: "{}"});
    if (response.ok || response.status === 401) return login();
    throw new Error();
  } catch {
    $("account-status").textContent = "로그아웃하지 못했습니다. 다시 시도해 주세요.";
  }
};
import { initPaperSearch } from "./arxiv-search.js";
import { displaySubjects, libraryPaperRow } from "./subjects.js";
import { showPatentTrends } from "./patents.js";
import { adminTitle, showAdmin } from "./admin.js";
let isAdmin = false;
let dailyLoaded = false;
async function navigate() {
  const section = location.hash.startsWith("#admin/") ? location.hash.slice(7) : (!location.hash && isAdmin ? "activity" : "");
  const opsTitle = isAdmin && adminTitle(section);
  $("workspace-switch").hidden = !isAdmin;
  [...$("workspace-switch").children].forEach((link, index) => link.setAttribute("aria-current", String(index === Number(Boolean(opsTitle)))));
  $("ops-menu").hidden = !opsTitle;
  document.querySelector('nav[aria-label="주요 메뉴"]').hidden = Boolean(opsTitle);
  document.querySelector('.sidebar > .workspace-label').hidden = Boolean(opsTitle);
  $("ops-page").hidden = !opsTitle;
  const match = /^#subjects(?:\/([a-z0-9-]+))?$/.exec(location.hash);
  const searching = location.hash === "#search";
  const patents = location.hash === "#patents";
  $("patents-page").hidden = !patents;
  const storage = location.hash === "#storage";
  $("storage-page").hidden = !storage;
  $("paper-search-page").hidden = !searching;
  $("daily-page").hidden = Boolean(opsTitle) || Boolean(match) || searching || storage || patents;
  $("subjects-page").hidden = !match;
  const title = opsTitle || (patents ? "특허 동향 센싱" : storage ? "보관함" : searching ? "논문 검색" : match ? "분야별 연구 동향" : "오늘의 화제 논문");
  $("menu-crumb").textContent = title;
  document.title = title + " · WiaResearch";
  for (const item of document.querySelectorAll(".research-menu a")) {
    if (item.textContent === title) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  }
  if (opsTitle) await showAdmin(section);
  else if (storage) {
    storagePage = 1;
    reportPage = 1;
    await loadStorage();
  }
  else if (patents) showPatentTrends();
  else if (searching) await initPaperSearch(showPaper, login);
  else if (match) await displaySubjects(match[1], showPaper);
  else if (!dailyLoaded) {
    dailyLoaded = true;
    await load();
  }
}
window.addEventListener("hashchange", navigate);
loadAccount();
