// node preview.mjs — сайт на http://localhost:8787 без Cloudflare и Telegram (данные в памяти).
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import worker from "./worker.js";

const store = new Map([["owner", "1"], ["index", JSON.stringify([
  { id: "000000000001", name: "Пример плагина", author: "Spacegram", version: "1.0", description: "Показывает, как выглядит карточка.", avatar: false, sha256: "" },
])]]);
const env = {
  BOT_TOKEN: "preview", BOT_PASSWORD: "preview", WEBHOOK_SECRET: "preview",
  PLUGINS: {
    get: async (k, type) => (store.has(k) ? (type === "json" ? JSON.parse(store.get(k)) : store.get(k)) : null),
    put: async (k, v) => void store.set(k, v),
    delete: async (k) => void store.delete(k),
    list: async ({ prefix }) => ({ keys: [...store.keys()].filter((k) => k.startsWith(prefix)).map((name) => ({ name })) }),
  },
};
globalThis.fetch = async () => new Response('{"ok":true}');

const files = { "/": "index.html", "/index.html": "index.html", "/style.css": "style.css", "/app.js": "app.js", "/logo.png": "logo.png", "/mascot.png": "mascot.png" };
const types = { html: "text/html; charset=utf-8", css: "text/css", js: "text/javascript", png: "image/png" };

const serve = (folder, port) => createServer(async (req, res) => {
  const path = new URL(req.url, "http://localhost").pathname;
  if (req.method === "GET" && Object.hasOwn(files, path)) {
    res.writeHead(200, { "content-type": types[files[path].split(".").pop()] });
    return res.end(await readFile(new URL(folder + files[path], import.meta.url)));
  }
  const chunks = [];
  for await (const chunk of req) chunks.push(chunk);
  const response = await worker.fetch(new Request("http://localhost" + req.url, {
    method: req.method, headers: req.headers, body: chunks.length ? Buffer.concat(chunks) : undefined,
  }), env);
  res.writeHead(response.status, Object.fromEntries(response.headers));
  res.end(Buffer.from(await response.arrayBuffer()));
}).listen(port, "127.0.0.1", () => console.log("http://localhost:" + port));

serve("./public/", 8787);
serve("./maker/public/", 8788);
