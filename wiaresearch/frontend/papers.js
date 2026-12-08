const $ = (id) => document.getElementById(id);
const grid = $("papers");
const status = $("status");
const edition = $("edition");
let papers = [];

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
  const link = element("a", "card");
  link.href = "https://huggingface.co/papers/" + encodeURIComponent(paper.id);
  link.target = "_blank";
  link.rel = "noreferrer";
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
