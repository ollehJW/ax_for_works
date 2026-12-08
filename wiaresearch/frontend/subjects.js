const root = document.getElementById("subjects-page");
const source = "https://paperswithcode.co";
const numbers = new Intl.NumberFormat("en");
// Line icons share a 24 × 24 coordinate system.
const domainPaths = {
  "robotics-automation": "M3 21h14 M6 21v-4l5-5 M9 8l5-4 4 3-6 6 M17 5l3-2 2 3-3 2 M12 10a2 2 0 1 0 0 4 2 2 0 0 0 0-4Z",
  mobility: "M3 14l2-5 3-4h8l3 4 2 5v4h-3v-2H6v2H3z M5 10h14 M6 13h2m8 0h2",
  "digital-twin": "M12 2l9 5v10l-9 5-9-5V7z M3 7l9 5 9-5 M12 12v10 M7.5 4.5l9 5",
  inspection: "M3 8V4h4m10 0h4v4m0 8v4h-4M7 20H3v-4 M4 12q8-11 16 0-8 11-16 0Z M12 10a2 2 0 1 0 .01 0Z",
  diagnostics: "M2 13h4l3-8 4 15 3-11 2 4h4",
  "work-agents": "M5 4h5v5H5z M15 15h5v5h-5z M10 6.5h5a3 3 0 0 1 3 3v2 M15 17.5h-5a3 3 0 0 1-3-3v-2",
};
function domainMark(id) {
  const mark = el("span", "domain-mark");
  mark.setAttribute("aria-hidden", "true");
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("d", domainPaths[id] || "M3 4h18v16H3z M8 4v16");
  svg.append(path);
  mark.append(svg);
  return mark;
}
let catalog;
let navigation = 0;

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text != null) node.textContent = text;
  return node;
}
function button(text, click) {
  const b = el("button", "", text);
  b.type = "button";
  b.onclick = click;
  return b;
}
function link(text, href, external = false) {
  const a = el("a", "", text);
  a.href = href;
  if (external) {
    a.target = "_blank";
    a.rel = "noreferrer";
  }
  return a;
}
function asset(path) {
  if (!path) return "";
  const url = new URL(path, source);
  return url.protocol === "https:" ? url.href : "";
}
async function request(path) {
  const response = await fetch("./api/subjects" + path);
  if (response.status === 401)
    location.replace(
      "/login?next=" + encodeURIComponent(location.pathname + location.hash),
    );
  if (!response.ok) throw Error(response.status);
  return response.json();
}
function errorState(node, retry) {
  node.replaceChildren(
    el("p", "", "자료를 불러오지 못했습니다."),
    button("다시 시도", retry),
  );
}
function directory(rows) {
  const domains = rows.filter((r) => !r.parent_id);
  const heading = el("div", "heading catalog-heading");
  const title = el("h1");
  title.append("분야별 ", el("em", "", "연구 동향"));
  const badge = el("span", "edition-badge", "연구 분야");
  badge.append(el("strong", "", domains.length + "개"));
  heading.append(title, badge);
  root.replaceChildren(heading);
  for (const group of domains) {
    const tasks = rows.filter((r) => r.parent_id === group.subject_id);
    const section = el("section", "domain-group");
    section.dataset.domain = group.subject_id;
    const head = el("header", "domain-head");
    const title = el("h2", "", group.name);
    title.id = "domain-" + group.subject_id;
    section.setAttribute("aria-labelledby", title.id);
    const summary = el("div", "domain-summary");
    summary.append(title, el("p", "domain-desc", group.description));
    head.append(domainMark(group.subject_id), summary);
    const count = el("span", "domain-count", "세부 주제 " + tasks.length + "개");
    head.append(count);
    const grid = el("div", "task-grid");
    for (const task of tasks) {
      const a = link("", "#subjects/" + task.subject_id);
      const arrow = el("span", "task-arrow", "›");
      arrow.setAttribute("aria-hidden", "true");
      a.append(
        el("span", "task-name", task.name),
        el("span", "task-count", "논문 " + numbers.format(task.paper_count) + "편"),
        arrow,
      );
      grid.append(a);
    }
    section.append(head, grid);
    root.append(section);
  }
}
function panel(title, subtitle) {
  const section = el("section", "catalog-panel");
  section.append(el("small", "kicker", subtitle), el("h2", "", title));
  return section;
}
function spark(history) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 100 30");
  svg.setAttribute("aria-hidden", "true");
  const line = document.createElementNS(svg.namespaceURI, "polyline");
  const counts = history.map((h) => h.paper_count);
  const max = Math.max(1, ...counts);
  line.setAttribute(
    "points",
    counts
      .map(
        (v, i) =>
          2 +
          (i * 96) / Math.max(1, counts.length - 1) +
          "," +
          (28 - (v / max) * 25),
      )
      .join(" "),
  );
  svg.append(line);
  return svg;
}
async function benchmarks(node, task, open) {
  try {
    const data = await request("/" + task.subject_id + "/benchmarks");
    node.replaceChildren();
    if (!data.results.length)
      return node.append(el("p", "", "등록된 벤치마크가 없습니다."));
    const table = el("table", "bench-list");
    const header = table.createTHead().insertRow();
    for (const name of [
      "Trend",
      "Benchmark",
      "Best model",
      "Paper title",
      "Code",
      "Compare",
    ])
      header.append(el("th", "", name));
    const body = table.createTBody();
    let visible = 0;
    const more = button("벤치마크 더 보기", append);
    function append() {
      for (const r of data.results.slice(visible, visible + 5)) {
        const tr = body.insertRow();
        const trend = tr.insertCell();
        trend.append(
          spark(r.history || []),
          el(
            "small",
            "",
            r.recent_paper_count + " papers / " + data.recent_days + "d",
          ),
        );
        if (r.rate_change != null) {
          const ratio = el(
            "small",
            "trend-rate",
            Number(r.rate_change).toFixed(1) + "×",
          );
          ratio.title = "기준 기간 대비 논문 보고 빈도";
          trend.append(ratio);
        }
        const bench =
          "https://paperswithcode.co/benchmark/" + encodeURIComponent(r.slug);
        tr.insertCell().append(
          link(r.name, bench, true),
          el("small", "", r.all_time_paper_count + " reporting papers"),
        );
        tr.insertCell().textContent = r.best_model_name || "—";
        const title = tr.insertCell();
        if (r.best_paper_route)
          title.append(
            button(r.best_paper_title || r.best_paper_route, () =>
              open(r.best_paper_route),
            ),
          );
        else title.textContent = "—";
        const code = tr.insertCell();
        if (/^https:\/\//.test(r.best_code_url || ""))
          code.append(link("Code ↗", r.best_code_url, true));
        else code.textContent = "—";
        tr.insertCell().append(link("See all →", bench, true));
      }
      visible += 5;
      more.hidden = visible >= data.results.length;
    }
    append();
    node.closest("section").querySelector("h2").textContent =
      "Benchmarks [" + numbers.format(data.results.length) + "]";
    node.append(table, more);
  } catch {
    errorState(node, () => benchmarks(node, task, open));
  }
}
function isoDay(daysAgo) {
  const date = new Date(Date.now() + 9 * 3600000);
  date.setUTCDate(date.getUTCDate() - daysAgo);
  return date.toISOString().slice(0, 10);
}
function paperSection(task, open) {
  const section = panel("Papers", "Research papers");
  const controls = el("div", "paper-controls");
  const range = el("form", "custom-range");
  const results = el("div", "catalog-results");
  const pager = el("div", "catalog-pager");
  const params = new URLSearchParams({ order_by: "trending" });
  let period = "All Time",
    page = 1,
    sequence = 0;
  const sorts = [
    ["trending", "trending"],
    ["newest", "date_published"],
    ["most cited", "citation_count"],
  ];
  const start = el("input"),
    end = el("input");
  for (const [input, label] of [
    [start, "시작일"],
    [end, "종료일"],
  ]) {
    input.type = "date";
    input.required = true;
    input.setAttribute("aria-label", label);
  }
  const apply = el("button", "", "적용");
  range.append(start, " – ", end, apply);
  range.onsubmit = (event) => {
    event.preventDefault();
    if (start.value > end.value) {
      end.setCustomValidity("종료일은 시작일 이후여야 합니다.");
      end.reportValidity();
      return;
    }
    params.set("start_date", start.value);
    params.set("end_date", end.value);
    page = 1;
    load();
  };
  range.oninput = () => end.setCustomValidity("");
  function filterBar() {
    controls.replaceChildren();
    function chip(text, active, change) {
      const b = button(text, () => {
        change();
        page = 1;
        filterBar();
        if (period !== "Select a range" || params.has("start_date")) load();
      });
      b.setAttribute("aria-pressed", String(active));
      controls.append(b);
    }
    for (const [name, value] of sorts)
      chip(name, params.get("order_by") === value, () =>
        params.set("order_by", value),
      );
    controls.append(el("span", "filter-spacer"));
    for (const name of [
      "Last Week",
      "Last Month",
      "All Time",
      "Select a range",
    ])
      chip(name, period === name, () => {
        period = name;
        params.delete("start_date");
        params.delete("end_date");
        if (name === "Last Week" || name === "Last Month") {
          params.set("start_date", isoDay(name === "Last Week" ? 6 : 29));
          params.set("end_date", isoDay(0));
        } else if (name === "Select a range") {
          start.value = isoDay(6);
          end.value = isoDay(0);
        }
      });
    range.hidden = period !== "Select a range";
  }
  async function load() {
    const seq = ++sequence;
    results.replaceChildren(el("p", "", "논문을 불러오는 중입니다…"));
    pager.replaceChildren();
    try {
      const q = new URLSearchParams(params);
      q.set("page", page);
      const data = await request("/" + task.subject_id + "/papers?" + q);
      if (seq !== sequence) return;
      results.replaceChildren();
      section.querySelector("h2").textContent =
        "Papers [" + numbers.format(data.count) + "]";
      for (const p of data.papers) {
        const row = button("", () => open(p.id));
        row.className = "catalog-paper";
        const thumb = asset(p.pwc_thumbnail);
        if (thumb) {
          const img = el("img", "paper-thumb");
          img.alt = "";
          img.loading = "lazy";
          img.src = thumb;
          img.onerror = () => img.remove();
          row.append(img);
        }
        const copy = el("span", "catalog-copy");
        const meta = [
          p.authors?.slice(0, 3).join(", "),
          p.published,
          p.citation_count != null ? p.citation_count + " citations" : "",
        ].filter(Boolean);
        copy.append(
          el("strong", "", p.title),
          el("small", "", meta.join(" · ")),
          el("span", "excerpt", p.excerpt),
        );
        const tags = el("span", "topic-tags");
        for (const name of p.topic_names || [])
          tags.append(el("span", "", name));
        copy.append(tags);
        row.append(copy);
        results.append(row);
      }
      if (!data.papers.length)
        results.append(el("p", "", "조건에 맞는 논문이 없습니다."));
      const prev = button("← 이전", () => {
        page--;
        load();
      });
      const next = button("다음 →", () => {
        page++;
        load();
      });
      prev.disabled = page === 1;
      next.disabled = !data.next || page >= 100;
      pager.append(prev, el("span", "", String(page)), next);
    } catch {
      if (seq === sequence) errorState(results, load);
    }
  }
  filterBar();
  section.append(controls, range, results, pager);
  load();
  return section;
}

export async function displaySubjects(slug, showPaper) {
  const version = ++navigation;
  root.replaceChildren(el("p", "", "분야를 불러오는 중입니다…"));
  try {
    catalog ||= await request("");
    if (!catalog.length) {
      catalog = null;
      throw new Error("Catalog not ready");
    }
    if (version !== navigation) return;
    const task = catalog.find((r) => r.subject_id === slug && r.parent_id);
    if (!task) return directory(catalog);
    const group = catalog.find((r) => r.subject_id === task.parent_id);
    const crumb = el("nav", "catalog-crumb");
    crumb.append(
      link("분야 선택", "#subjects"),
      " / " + group.name + " / " + task.name,
    );
    const hero = el("section", "task-hero"),
      intro = el("div", "task-intro");
    intro.append(
      el("small", "kicker", "Task"),
      el("h1", "", task.name),
      el("p", "", task.description?.replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")),
      el(
        "small",
        "",
        numbers.format(task.paper_count) +
          " papers　 ·　 " +
          numbers.format(task.benchmark_count) +
          " benchmarks",
      ),
    );
    hero.append(intro);
    if (task.image_url) {
      const figure = el("figure"),
        img = el("img");
      img.alt = task.name;
      img.onerror = () => figure.remove();
      img.src = asset(task.image_url);
      figure.append(img, el("figcaption", "", task.image_credit || task.name));
      hero.append(figure);
    }
    const bench = panel("Benchmarks", "90-day reporting activity");
    const body = el("div", "bench-scroll", "벤치마크를 불러오는 중입니다…");
    bench.append(body);
    const notice = el("p", "detail-notice");
    notice.setAttribute("role", "status");
    let loading = false;
    async function open(id) {
      if (loading) return;
      loading = true;
      notice.textContent = "논문을 불러오는 중입니다…";
      try {
        const paper = await request(
          "/" + slug + "/detail?id=" + encodeURIComponent(id),
        );
        if (!root.hidden && version === navigation) showPaper(paper);
        notice.textContent = "";
      } catch {
        notice.textContent = "논문을 열지 못했습니다. 다시 선택해 주세요.";
      } finally {
        loading = false;
      }
    }
    root.replaceChildren(crumb, hero, bench, paperSection(task, open), notice);
    await benchmarks(body, task, open);
  } catch {
    errorState(root, () => displaySubjects(slug, showPaper));
  }
}
