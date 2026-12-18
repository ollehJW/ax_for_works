import { createServer } from "node:http";
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";
import { join } from "node:path";
import { open, readFile } from "node:fs/promises";

const assets = new Map([
  ["/", ["introduction.html", "text/html"]],
  ["/agent", ["index.html", "text/html"]],
  ["/introduction.css", ["introduction.css", "text/css"]],
  ["/introduction.js", ["introduction.js", "text/javascript"]],
  ["/wiaresearch-guide.pdf", ["wiaresearch-guide.pdf", "application/pdf"]],
  ["/favicon.svg", ["favicon.svg", "image/svg+xml"]],
  ["/wiaresearch-logo.png", ["wiaresearch-logo.png", "image/png"]],
  ["/patents.css", ["patents.css", "text/css"]],
  ["/patent-specimens.js", ["patent-specimens.js", "text/javascript"]],
  ["/patents.js", ["patents.js", "text/javascript"]],
  ["/papers.css", ["papers.css", "text/css"]],
  ["/arxiv-search.js", ["arxiv-search.js", "text/javascript"]],
  ["/arxiv-search.css", ["arxiv-search.css", "text/css"]],
  ["/arxiv-categories.json", ["arxiv-categories.json", "application/json"]],
  ["/subjects.js", ["subjects.js", "text/javascript"]],
  ["/subjects.css", ["subjects.css", "text/css"]],
  ["/admin.js", ["admin.js", "text/javascript"]],
  ["/papers.js", ["papers.js", "text/javascript"]],
]);

for (const drawing of ["ball-joint","tripod","differential","disconnect","hub","hvac","cold-plate","valve","compressor","radiator"]) {
  for (const suffix of ["","-2","-3"]) {
    const file = "patent-drawings/"+drawing+suffix+".webp";
    assets.set("/"+file, [file,"image/webp"]);
  }
}

async function serveCachedMedia(req, res, asset) {
  if (!/^[a-f0-9]{64}\.(png|jpg|gif|webp|avif|mp4|webm|mov)$/.test(asset.file)) return false;
  const directory = process.env.WIARESEARCH_MEDIA_DIR || "/data/wiaresearch/media";
  return serveMediaFile(req, res, join(directory, asset.file), asset.type, asset.size);
}

async function serveMediaFile(req, res, path, type, expectedSize) {
  let file;
  try {
    file = await open(path, "r");
  } catch (error) {
    if (error.code === "ENOENT") return false;
    throw error;
  }
  try {
    const {size} = await file.stat();
    if (!size || (expectedSize !== undefined && size !== expectedSize)) return false;
    let start = 0, end = size - 1;
    const range = req.headers.range;
    // Multi-range requests can receive the full representation.
    const match = range && /^bytes=(\d*)-(\d*)$/.exec(range);
    if (match && (match[1] || match[2])) {
      start = match[1] ? Number(match[1]) : Math.max(0, size - Number(match[2]));
      if (match[1] && match[2]) end = Math.min(end, Number(match[2]));
      if (start > end) {
        res.writeHead(416, {"Content-Range": "bytes */" + size}).end();
        return true;
      }
      res.setHeader("Content-Range", `bytes ${start}-${end}/${size}`);
    }
    res.writeHead(res.hasHeader("Content-Range") ? 206 : 200, {
      "Content-Type": type, "Content-Length": end - start + 1,
      "Accept-Ranges": "bytes", "Cache-Control": "private, max-age=3600",
    });
    if (req.method === "HEAD") res.end();
    else await pipeline(file.createReadStream({start, end}), res);
    return true;
  } finally {
    await file.close();
  }
}

async function serveDailyMedia(req, res, path) {
  const lookup = await fetch("http://127.0.0.1:" + (process.env.BACKEND_PORT || 1019) + path, {
    headers: {cookie: req.headers.cookie || ""}, signal: AbortSignal.timeout(5000),
  });
  if (!lookup.ok) { await lookup.body?.cancel(); return res.writeHead(lookup.status).end(); }
  const asset = await lookup.json();
  if (asset.file && await serveCachedMedia(req, res, asset)) return;
  const url = new URL(asset.url);
  if (url.protocol !== "https:" || url.username || url.password || url.port ||
      !(url.hostname === "huggingface.co" || url.hostname.endsWith(".huggingface.co"))) {
    return res.writeHead(502).end();
  }
  const controller = new AbortController();
  res.once("close", () => controller.abort());
  const upstream = await fetch(url, {
    method: req.method, redirect: "error",
    headers: {"accept-encoding": "identity", ...(req.headers.range ? {range: req.headers.range} : {})},
    signal: AbortSignal.any([controller.signal, AbortSignal.timeout(120000)]),
  });
  const type = upstream.headers.get("content-type")?.split(";")[0];
  if (!upstream.ok || !/^(image\/(png|jpeg|gif|webp|avif)|video\/(mp4|webm|quicktime))$/.test(type)) {
    await upstream.body?.cancel();
    if (upstream.status === 416 && upstream.headers.has("content-range"))
      res.setHeader("Content-Range", upstream.headers.get("content-range"));
    return res.writeHead(upstream.status === 416 ? 416 : 502).end();
  }
  for (const key of ["content-length", "content-range", "accept-ranges"]) {
    if (upstream.headers.has(key)) res.setHeader(key, upstream.headers.get(key));
  }
  res.writeHead(upstream.status, {"Content-Type": type, "Cache-Control": "private, max-age=3600"});
  if (upstream.body) await pipeline(Readable.fromWeb(upstream.body), res);
  else res.end();
}

async function downloadPatent(req, res, id) {
  const lookup = await fetch("http://127.0.0.1:" + (process.env.BACKEND_PORT || 1019) + "/api/patent-trends?id=" + id, {
    headers: {cookie:req.headers.cookie || ""}, signal:AbortSignal.timeout(5000),
  });
  if (!lookup.ok) { await lookup.body?.cancel(); return res.writeHead(lookup.status).end(); }
  const {specification_url, number} = await lookup.json();
  if (!specification_url) return res.writeHead(404).end();
  const url = new URL(specification_url);
  const koreanGazette = url.origin === "https://plus.kipris.or.kr" &&
    ["/openapi/fileToss.jsp","/kiprisplusws/fileToss.jsp"].includes(url.pathname);
  const usGazette = url.origin === "https://image-ppubs.uspto.gov" &&
    /^\/dirsearch-public\/print\/downloadPdf\/[0-9]{11}$/.test(url.pathname) && !url.search;
  const googleGazette = url.origin === "https://patentimages.storage.googleapis.com" &&
    /^\/[a-zA-Z0-9/_.-]+\/US[0-9]{11}A[0-9]\.pdf$/.test(url.pathname) && !url.search;
  if (url.username || url.password || !(koreanGazette || usGazette || googleGazette)) return res.writeHead(502).end();
  const upstream = await fetch(url, {redirect:"error", signal:AbortSignal.timeout(120000)});
  const type = upstream.headers.get("content-type")?.split(";")[0];
  if (!upstream.ok || !["application/pdf","application/octet-stream"].includes(type)) {
    await upstream.body?.cancel();
    return res.writeHead(502).end();
  }
  const filename = typeof number === "string" && /^[A-Za-z0-9-]+$/.test(number) ? number : id;
  res.writeHead(200, {"Content-Type":"application/pdf", "Content-Disposition":'attachment; filename="'+filename+'.pdf"',
    "Cache-Control":"private, no-store"});
  if (req.method === "HEAD") { await upstream.body.cancel(); return res.end(); }
  await pipeline(Readable.fromWeb(upstream.body),res);
}

createServer(async (req, res) => {
  const path = req.url.split("?")[0];
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Referrer-Policy", "no-referrer");
  res.setHeader("Cache-Control", "no-cache");
  res.setHeader(
    "Content-Security-Policy",
    "default-src 'self'; connect-src 'self' https://arxiv.org; img-src 'self' https://patentimages.storage.googleapis.com https://plus.kipris.or.kr https://github.com https://raw.githubusercontent.com https://images.ctfassets.net https://research.aimultiple.com https://mindy-support.com https://cdn.prod.website-files.com https://www.mlwires.com https://miro.medium.com https://wellsr.com https://aihub.org https://paperswithcode.co https://*.huggingface.co https://huggingface.co; media-src 'self' https://*.huggingface.co https://huggingface.co; object-src 'none'; base-uri 'none'",
  );
  try {
    if (path === "/agent/") return res.writeHead(308, {Location: "../agent" + req.url.slice(path.length)}).end();
    const event = /^\/api\/events\/(view|download)\/(?:pwc%3A)?[\w.%/-]{1,90}$/.test(path);
    if (event && (req.method !== "POST" || !req.headers["x-event-id"] ||
        req.headers["sec-fetch-site"] === "cross-site")) return res.writeHead(403).end();
    const storage = path === "/api/storage" || path === "/api/storage/remove";
    const report = /^\/api\/report\/(?:\d{4}\.\d{4,5}(?:v\d+)?|[A-Za-z.-]+(?:%2F|\/)\d{7})(?:\/download)?$/.test(path);
    const startReport = report && !path.endsWith("/download") && req.method === "POST";
    const save = storage && req.method === "POST";
    if ((save || startReport) && (req.headers["x-ax-request"] !== "1" || req.headers["sec-fetch-site"] === "cross-site"))
      return res.writeHead(403).end();
    if (!event && !save && !startReport && req.method !== "GET" && req.method !== "HEAD")
      return res.writeHead(405).end();
    if (path === "/media/WiaResearch_intro.mp4") {
      const source = new URL("../guides/WiaResearch_intro.mp4", import.meta.url);
      if (!await serveMediaFile(req, res, source, "video/mp4")) res.writeHead(404).end();
      return;
    }
    const patentDownload = /^\/api\/patent-pdf\/(\d{1,18})$/.exec(path);
    if (patentDownload) return await downloadPatent(req,res,patentDownload[1]);
    if (/^\/api\/daily-media\/[\w.%/-]{1,90}\/(media|thumbnail)$/.test(path))
      return await serveDailyMedia(req, res, path);
    const thumbnail = /^\/api\/thumbnails\/[\w.%/-]{1,90}$/.test(path);
    const adminStats = /^\/api\/admin\/(activity|events|collection|tokens)$/.test(path);
    const patentDrawing = /^\/api\/patent-figures\/\d{1,18}(?:\/(?:thumbnail|\d{1,6}))?$/.test(path);
    const detailDrawing = patentDrawing && /\/\d+\/\d+$/.test(path);
    if (adminStats || patentDrawing || event || storage || report || thumbnail || path === "/api/patent-trends" || path === "/api/arxiv-search" || /^\/api\/subjects(?:\/[a-z0-9-]+\/(papers|benchmarks|detail))?$/.test(path) || /^\/api\/papers(?:\/\d{4}-\d{2}-\d{2})?$/.test(path) ||
        /^\/api\/pdf\/(?:\d{4}-\d{2}-\d{2}\/)?(?:\d{4}\.\d{4,5}(?:v\d+)?|[A-Za-z.-]+(?:%2F|\/)\d{7})$/.test(path)) {
      const response = await fetch(
        "http://127.0.0.1:" + (process.env.BACKEND_PORT || 1019) + req.url,
        { method: event || save || startReport ? "POST" : "GET", headers: {
          cookie: req.headers.cookie || "",
          ...(event ? {"X-Event-Id": req.headers["x-event-id"]} : {}),
          ...(event && req.headers["x-view-source"] ? {"X-View-Source": req.headers["x-view-source"]} : {}),
          ...(event && req.headers["x-search-id"] ? {"X-Search-Id": req.headers["x-search-id"]} : {}),
        }, signal: AbortSignal.timeout(detailDrawing ? 200000 : 25000) },
      );
      res.writeHead(response.status, {
        ...(report && response.headers.has("content-disposition") ? {"Content-Disposition":response.headers.get("content-disposition")} : {}),
        ...(storage || report || adminStats ? {"Cache-Control":"private, no-store"} : {}),
        ...((thumbnail || patentDrawing) && response.ok ? {"Cache-Control": detailDrawing ? "private, no-store" : "private, max-age=3600"} : {}),
        "Content-Type": response.headers.get("content-type") || "text/plain",
      });
      return res.end(Buffer.from(await response.arrayBuffer()));
    }
    if (/^\/fonts\/MaruBuri-(Regular|SemiBold|Bold)\.ttf$/.test(path)) {
      const font = await readFile(new URL("." + path, import.meta.url));
      return res.writeHead(200, {"Content-Type": "font/ttf", "Cache-Control": "private, max-age=86400"}).end(font);
    }
    if (path === "/fonts/harmony-m.ttf") {
      const font = await readFile(process.env.WIARESEARCH_FONT_PATH || new URL("../현대하모니 M.TTF", import.meta.url));
      return res.writeHead(200, {"Content-Type": "font/ttf", "Cache-Control": "private, max-age=86400"}).end(font);
    }
    if (!assets.has(path)) return res.writeHead(404).end();
    const [file, type] = assets.get(path);
    const data = await readFile(new URL("./frontend/" + file, import.meta.url));
    res.writeHead(200, { "Content-Type": type.startsWith("text/") ? type + "; charset=utf-8" : type }).end(data);
  } catch {
    if (!res.headersSent && !res.destroyed) res.writeHead(503).end();
    else res.destroy();
  }
}).listen(Number(process.env.FRONTEND_PORT || 1009), "127.0.0.1");
