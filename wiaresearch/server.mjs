import { createServer } from "node:http";
import { readFile } from "node:fs/promises";

const assets = new Map([
  ["/", ["index.html", "text/html"]],
  ["/papers.css", ["papers.css", "text/css"]],
  ["/papers.js", ["papers.js", "text/javascript"]],
]);

createServer(async (req, res) => {
  const path = req.url.split("?")[0];
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Referrer-Policy", "no-referrer");
  res.setHeader("Cache-Control", "no-cache");
  res.setHeader(
    "Content-Security-Policy",
    "default-src 'self'; connect-src 'self' https://arxiv.org; img-src 'self' https://*.huggingface.co https://huggingface.co; media-src https://*.huggingface.co https://huggingface.co; object-src 'none'; base-uri 'none'",
  );
  try {
    const event = /^\/api\/events\/(view|download)\/[\w./-]{1,80}$/.test(path);
    if (event && (req.method !== "POST" || !req.headers["x-event-id"] ||
        req.headers["sec-fetch-site"] === "cross-site")) return res.writeHead(403).end();
    if (!event && req.method !== "GET" && req.method !== "HEAD")
      return res.writeHead(405).end();
    if (event || /^\/api\/papers(?:\/\d{4}-\d{2}-\d{2})?$/.test(path) ||
        /^\/api\/pdf\/\d{4}-\d{2}-\d{2}\/\d{4}\.\d{4,5}(?:v\d+)?$/.test(path)) {
      const response = await fetch(
        "http://127.0.0.1:" + (process.env.BACKEND_PORT || 1019) + path,
        { method: event ? "POST" : "GET", headers: {
          cookie: req.headers.cookie || "",
          ...(event ? {"X-Event-Id": req.headers["x-event-id"]} : {}),
        }, signal: AbortSignal.timeout(25000) },
      );
      res.writeHead(response.status, {
        "Content-Type": response.headers.get("content-type") || "text/plain",
      });
      return res.end(Buffer.from(await response.arrayBuffer()));
    }
    if (!assets.has(path)) return res.writeHead(404).end();
    const [file, type] = assets.get(path);
    const data = await readFile(new URL("./frontend/" + file, import.meta.url));
    res.writeHead(200, { "Content-Type": type + "; charset=utf-8" }).end(data);
  } catch {
    res.writeHead(503).end();
  }
}).listen(Number(process.env.FRONTEND_PORT || 1009), "127.0.0.1");
