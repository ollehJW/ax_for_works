const $ = (id) => document.getElementById(id);
const grid = $("papers");
const status = $("status");
const edition = $("edition");
let papers = [];
const dialog = $("paper-dialog");
let downloadRequest;

function showPaper(paper) {
  $("paper-title").textContent = paper.title;
  $("paper-ref").textContent = ["arXiv " + paper.id, paper.organization].filter(Boolean).join(" · ");
  const abstract = paper.abstract?.trim() || "";
  const sentences = Array.from(new Intl.Segmenter("en", {granularity: "sentence"}).segment(abstract), item => item.segment.trim());
  const excerpt = [sentences[0], sentences.length > 1 && sentences.at(-1)].filter(Boolean).join(" ");
  $("paper-summary").textContent = paper.shortSummary || excerpt || "이 논문의 핵심 요약을 준비 중입니다.";
  $("paper-abstract").textContent = abstract;
  $("abstract-section").hidden = !abstract;
  $("abstract-section").open = false;
  $("paper-original").href = "https://arxiv.org/abs/" + encodeURIComponent(paper.id);
  $("download-status").textContent = "";
  $("paper-download").disabled = false;
  $("paper-download").onclick = () => downloadPaper(paper.id, edition.value);
  dialog.showModal();
}

async function downloadPaper(id, day) {
  const request = new AbortController();
  downloadRequest = request;
  $("paper-download").disabled = true;
  $("download-status").textContent = "arXiv에서 PDF를 가져오는 중입니다…";
  try {
    const options = {signal: request.signal};
    const metadata = await fetch("./api/pdf/" + day + "/" + encodeURIComponent(id), options);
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
    if (paper.thumbnail) video.poster = paper.thumbnail;
    video.onerror = () => {
      visibility.unobserve(video);
      video.remove();
      if (paper.thumbnail) addImage(paper.thumbnail);
    };
    video.src = paper.media;
    visual.prepend(video);
    visibility.observe(video);
  } else if (paper.media || paper.thumbnail) {
    addImage(paper.media || paper.thumbnail, paper.media && paper.thumbnail);
  }
  if (paper.submitter) {
    const by = element("span", "by", "Submitted by " + paper.submitter);
    if (paper.avatar) {
      const avatar = element("img", "");
      avatar.alt = "";
      avatar.loading = "lazy";
      avatar.src = paper.avatar;
      avatar.onerror = () => avatar.remove();
      by.prepend(avatar);
    }
    visual.append(by);
  }
  const body = element("div", "body");
  const votes = element("span", "votes");
  votes.title = "Hugging Face 추천 수";
  votes.append(element("b", "", "▲"), String(paper.votes));
  const details = element("div", "details");
  const meta = element("div", "meta");
  if (paper.organization)
    meta.append(element("span", "org", paper.organization));
  const metrics = element(
    "span",
    "metrics",
    (paper.stars != null ? "☆ " + paper.stars.toLocaleString() + "　" : "") +
      "댓글 " +
      paper.comments,
  );
  meta.append(metrics);
  details.append(element("h3", "", paper.title), meta);
  body.append(votes, details);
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
    if (!response.ok) throw new Error();
    const data = await response.json();
    papers = data.papers;
    edition.replaceChildren(
      ...data.dates.map((d) => new Option(d, d, false, d === data.date)),
    );
    edition.disabled = false;
    $("search").disabled = false;
    render();
  } catch {
    visibility.disconnect();
    grid.replaceChildren();
    $("count").textContent = "";
    status.textContent = "논문 목록을 불러오지 못했습니다.";
    $("retry").hidden = false;
  }
}

$("retry").onclick = () => load(edition.value);
edition.onchange = () => load(edition.value);
$("search").oninput = render;
load();
