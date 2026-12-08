import { createServer } from "node:http";
import { readFile } from "node:fs/promises";

const assets = new Map([
  ["/", ["index.html", "text/html"]],
  ["/papers.css", ["papers.css", "text/css"]],
  ["/subjects.js", ["subjects.js", "text/javascript"]],
  ["/subjects.css", ["subjects.css", "text/css"]],
  ["/papers.js", ["papers.js", "text/javascript"]],
]);

createServer(async (req, res) => {
  const path = req.url.split("?")[0];
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Referrer-Policy", "no-referrer");
  res.setHeader("Cache-Control", "no-cache");
  res.setHeader(
    "Content-Security-Policy",
    "default-src 'self'; connect-src 'self' https://arxiv.org; img-src 'self' https://github.com https://raw.githubusercontent.com https://images.ctfassets.net https://research.aimultiple.com https://mindy-support.com https://cdn.prod.website-files.com https://www.mlwires.com https://miro.medium.com https://wellsr.com https://aihub.org https://paperswithcode.co https://*.huggingface.co https://huggingface.co; media-src https://*.huggingface.co https://huggingface.co; object-src 'none'; base-uri 'none'",
  );
  try {
    const event = /^\/api\/events\/(view|download)\/[\w.%/-]{1,80}$/.test(path);
    if (event && (req.method !== "POST" || !req.headers["x-event-id"] ||
        req.headers["sec-fetch-site"] === "cross-site")) return res.writeHead(403).end();
    if (!event && req.method !== "GET" && req.method !== "HEAD")
      return res.writeHead(405).end();
    const thumbnail = /^\/api\/thumbnails\/[\w.%/-]{1,90}$/.test(path);
    if (event || thumbnail || /^\/api\/subjects(?:\/[a-z0-9-]+\/(papers|benchmarks|detail))?$/.test(path) || /^\/api\/papers(?:\/\d{4}-\d{2}-\d{2})?$/.test(path) ||
        /^\/api\/pdf\/(?:\d{4}-\d{2}-\d{2}\/)?(?:\d{4}\.\d{4,5}(?:v\d+)?|[A-Za-z.-]+(?:%2F|\/)\d{7})$/.test(path)) {
      const response = await fetch(
        "http://127.0.0.1:" + (process.env.BACKEND_PORT || 1019) + req.url,
        { method: event ? "POST" : "GET", headers: {
          cookie: req.headers.cookie || "",
          ...(event ? {"X-Event-Id": req.headers["x-event-id"]} : {}),
        }, signal: AbortSignal.timeout(25000) },
      );
      res.writeHead(response.status, {
        ...(thumbnail && response.ok ? {"Cache-Control": "private, max-age=3600"} : {}),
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
    res.writeHead(200, { "Content-Type": type + "; charset=utf-8" }).end(data);
  } catch {
    res.writeHead(503).end();
  }
}).listen(Number(process.env.FRONTEND_PORT || 1009), "127.0.0.1");
