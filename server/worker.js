// Сервер библиотеки плагинов Spacegram (Cloudflare Workers + KV).
// Секреты: BOT_TOKEN, BOT_PASSWORD, WEBHOOK_SECRET. KV-биндинг: PLUGINS.
import { scanPlugin, formatReport } from "./scan.js";

const LIMITS = { name: 48, author: 48, version: 16, description: 500, code: 100_000, avatar: 300_000 };
const SUBMITS_PER_DAY = 5;
const PENDING_MAX = 50;
const PENDING_TTL = 30 * 86400;
const SESSION_TTL = 86400;
const LOGIN_TRIES_PER_HOUR = 5;

const json = (data, status = 200) =>
  new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json; charset=utf-8" } });

async function sha256(text) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

// Сравнение секретов по хэшам, чтобы время ответа не выдавало совпавшие символы.
async function sameSecret(a, b) {
  a = a?.trim();
  b = b?.trim();
  if (!a || !b) return false;
  return (await sha256(a)) === (await sha256(b));
}

async function tg(env, method, payload) {
  const isForm = payload instanceof FormData;
  const res = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN.trim()}/${method}`, {
    method: "POST",
    headers: isForm ? undefined : { "content-type": "application/json" },
    body: isForm ? payload : JSON.stringify(payload),
  });
  return res.json();
}

function decodeBase64(value) {
  try {
    return Uint8Array.from(atob(value), (c) => c.charCodeAt(0));
  } catch {
    return null;
  }
}

function imageType(bytes) {
  if (bytes[0] === 0x89 && bytes[1] === 0x50 && bytes[2] === 0x4e && bytes[3] === 0x47) return "image/png";
  if (bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff) return "image/jpeg";
  return null;
}

function cleanLine(value, max) {
  if (typeof value !== "string") return null;
  const text = value.replace(/[\u0000-\u001f\u007f‪-‮⁦-⁩]/g, " ").trim();
  return text.length > 0 && text.length <= max ? text : null;
}

export function validateSubmission(body) {
  const meta = {};
  for (const key of ["name", "author", "version"]) {
    meta[key] = cleanLine(body?.[key], LIMITS[key]);
    if (!meta[key]) return { error: `bad_${key}` };
  }
  meta.description = cleanLine(body?.description, LIMITS.description);
  if (!meta.description) return { error: "bad_description" };

  const code = body?.code;
  if (typeof code !== "string" || !code.trim() || new TextEncoder().encode(code).length > LIMITS.code) {
    return { error: "bad_code" };
  }
  let avatar = null;
  if (body.avatar) {
    const bytes = typeof body.avatar === "string" ? decodeBase64(body.avatar) : null;
    if (!bytes || bytes.length > LIMITS.avatar || !imageType(bytes)) return { error: "bad_avatar" };
    avatar = body.avatar;
  }
  return { meta, code, avatar };
}

const readIndex = async (env) => (await env.PLUGINS.get("index", "json")) || [];
const ownerId = (env) => env.PLUGINS.get("owner");

const HELP = [
  "Чтобы добавить плагин в библиотеку Spacegram, пришлите сюда файл .js.",
  "В начале файла должны быть строки:",
  "// @name Название",
  "// @version 1.0",
  "// @author Автор",
  "// @description Что делает плагин",
  "",
  "Аватарка по желанию: сначала отправьте картинку (как фото), затем файл.",
].join("\n");

function pluginHeader(code) {
  const field = (name) => code.match(new RegExp(`^\\s*//\\s*@${name}[ \\t]+(.+)$`, "m"))?.[1].trim();
  return { name: field("name"), version: field("version"), author: field("author"), description: field("description") };
}

async function downloadFile(env, fileId, maxSize) {
  const info = await tg(env, "getFile", { file_id: fileId });
  if (!info.ok || !info.result?.file_path) return null;
  const res = await fetch(`https://api.telegram.org/file/bot${env.BOT_TOKEN.trim()}/${info.result.file_path}`);
  if (!res.ok) return null;
  const bytes = new Uint8Array(await res.arrayBuffer());
  return bytes.length <= maxSize ? bytes : null;
}

// Заявки принимаются от любого пользователя; одобряет их только владелец.
async function onSubmission(env, message, owner) {
  const chat = String(message.chat.id);
  const reply = (text) => tg(env, "sendMessage", { chat_id: chat, text });

  if (message.photo) {
    // берём самый крупный вариант не шире 320 px
    const photo = [...message.photo].reverse().find((p) => p.width <= 320) || message.photo[0];
    await env.PLUGINS.put("photo:" + chat, photo.file_id, { expirationTtl: 3600 });
    return reply("Аватарка принята. Теперь пришлите файл .js.");
  }

  const file = message.document;
  if (!/\.js$/i.test(file.file_name || "")) return reply("Нужен файл с расширением .js");
  if (file.file_size > LIMITS.code) return reply("Файл больше 100 КБ.");
  if (!owner) return reply("Приём заявок ещё не открыт.");

  const rateKey = "rate:" + chat;
  const used = Number(await env.PLUGINS.get(rateKey)) || 0;
  if (used >= SUBMITS_PER_DAY) return reply("Слишком много заявок. Попробуйте завтра.");
  if ((await env.PLUGINS.list({ prefix: "pend:" })).keys.length >= PENDING_MAX) {
    return reply("Очередь на проверку заполнена. Попробуйте позже.");
  }
  await env.PLUGINS.put(rateKey, String(used + 1), { expirationTtl: 86400 });

  const bytes = await downloadFile(env, file.file_id, LIMITS.code);
  if (!bytes) return reply("Не удалось скачать файл. Попробуйте ещё раз.");
  const code = new TextDecoder().decode(bytes);

  let avatar;
  const photoId = await env.PLUGINS.get("photo:" + chat);
  if (photoId) {
    const image = await downloadFile(env, photoId, LIMITS.avatar);
    if (image) avatar = btoa(image.reduce((text, byte) => text + String.fromCharCode(byte), ""));
  }

  const checked = validateSubmission({ ...pluginHeader(code), code, avatar });
  if (checked.error) {
    return reply(`Не хватает или слишком длинное поле: ${checked.error.replace("bad_", "@")}\n\n${HELP}`);
  }
  const id = [...crypto.getRandomValues(new Uint8Array(6))].map((b) => b.toString(16).padStart(2, "0")).join("");
  await env.PLUGINS.put("pend:" + id, JSON.stringify(checked), { expirationTtl: PENDING_TTL });
  await env.PLUGINS.delete("photo:" + chat);
  await notifyModerator(env, owner, id, checked);
  return reply("Отправлено на проверку. После одобрения плагин появится в библиотеке.");
}

async function notifyModerator(env, owner, id, { meta, code, avatar }) {
  const duplicate = (await readIndex(env)).some((p) => p.name.toLowerCase() === meta.name.toLowerCase());
  const card = [
    `Новая заявка ${id}`,
    `Название: ${meta.name}`,
    `Автор: ${meta.author}`,
    `Версия: ${meta.version}`,
    "",
    meta.description,
    duplicate ? "\n⚠️ Плагин с таким названием уже опубликован." : "",
  ].join("\n").slice(0, 1024);

  if (avatar) {
    const bytes = decodeBase64(avatar);
    const form = new FormData();
    form.set("chat_id", owner);
    form.set("caption", card);
    form.set("photo", new Blob([bytes], { type: imageType(bytes) }), "avatar");
    await tg(env, "sendPhoto", form);
  } else {
    await tg(env, "sendMessage", { chat_id: owner, text: card });
  }

  const form = new FormData();
  form.set("chat_id", owner);
  form.set("caption", formatReport(scanPlugin(code)).slice(0, 1024));
  form.set("document", new Blob([code], { type: "text/javascript" }), `${id}.js.txt`);
  form.set(
    "reply_markup",
    JSON.stringify({
      inline_keyboard: [[
        { text: "✅ Принять", callback_data: "ok:" + id },
        { text: "❌ Отклонить", callback_data: "no:" + id },
      ]],
    })
  );
  await tg(env, "sendDocument", form);
}

async function publish(env, id) {
  const item = await env.PLUGINS.get("pend:" + id, "json");
  if (!item) return null;
  const index = (await readIndex(env)).filter((p) => p.id !== id);
  await env.PLUGINS.put("code:" + id, item.code);
  if (item.avatar) await env.PLUGINS.put("avatar:" + id, item.avatar);
  index.unshift({ id, ...item.meta, avatar: Boolean(item.avatar), sha256: await sha256(item.code) });
  await env.PLUGINS.put("index", JSON.stringify(index));
  await env.PLUGINS.delete("pend:" + id);
  return item.meta.name;
}

async function unpublish(env, id) {
  const index = await readIndex(env);
  const rest = index.filter((p) => p.id !== id);
  if (rest.length === index.length) return false;
  await env.PLUGINS.put("index", JSON.stringify(rest));
  await env.PLUGINS.delete("code:" + id);
  await env.PLUGINS.delete("avatar:" + id);
  return true;
}

async function login(env, message, password) {
  const chat = String(message.chat.id);
  const owner = await ownerId(env);
  // После первого входа бот молчит для всех, кроме владельца.
  if (owner && owner !== chat) return;

  const triesKey = "tries:" + chat;
  const tries = Number(await env.PLUGINS.get(triesKey)) || 0;
  // Сообщение с паролем не должно оставаться в чате.
  await tg(env, "deleteMessage", { chat_id: chat, message_id: message.message_id });
  if (tries >= LOGIN_TRIES_PER_HOUR) {
    await tg(env, "sendMessage", { chat_id: chat, text: "Слишком много попыток. Подождите час." });
    return;
  }
  if (!(await sameSecret(password, env.BOT_PASSWORD))) {
    await env.PLUGINS.put(triesKey, String(tries + 1), { expirationTtl: 3600 });
    await tg(env, "sendMessage", { chat_id: chat, text: "Неверный пароль." });
    return;
  }
  await env.PLUGINS.put("owner", chat);
  await env.PLUGINS.put("session", chat, { expirationTtl: SESSION_TTL });
  await tg(env, "sendMessage", {
    chat_id: chat,
    text: "Вход выполнен на 24 часа.\n/pending — заявки\n/list — опубликованные\n/remove ID — убрать из библиотеки\n/logout — выйти",
  });
}

async function onMessage(env, message) {
  if (message.chat?.type !== "private") return;
  if (message.document || message.photo) return onSubmission(env, message, await ownerId(env));
  if (typeof message.text !== "string") return;
  const chat = String(message.chat.id);
  const [command, ...rest] = message.text.trim().split(/\s+/);
  const argument = rest.join(" ");

  if (command === "/login") return login(env, message, argument);
  if (command === "/start" || command === "/help") {
    await tg(env, "sendMessage", { chat_id: chat, text: HELP });
    return;
  }

  const owner = await ownerId(env);
  if (owner && owner !== chat) return;
  const reply = (text) => tg(env, "sendMessage", { chat_id: chat, text: text.slice(0, 4000) });
  if ((await env.PLUGINS.get("session")) !== chat) return reply("Нужен вход: /login пароль");

  if (command === "/logout") {
    await env.PLUGINS.delete("session");
    return reply("Вы вышли.");
  }
  if (command === "/list") {
    const index = await readIndex(env);
    return reply(index.map((p) => `${p.id} — ${p.name} ${p.version} (${p.author})`).join("\n") || "Библиотека пуста.");
  }
  if (command === "/remove") {
    return reply((await unpublish(env, argument)) ? "Убрано из библиотеки." : "Такого ID нет.");
  }
  if (command === "/pending") {
    const { keys } = await env.PLUGINS.list({ prefix: "pend:" });
    if (!keys.length) return reply("Новых заявок нет.");
    for (const { name } of keys.slice(0, 10)) {
      const item = await env.PLUGINS.get(name, "json");
      if (item) await notifyModerator(env, chat, name.slice(5), item);
    }
    return;
  }
  return reply("/pending, /list, /remove ID, /logout");
}

async function onCallback(env, query) {
  const chat = String(query.message?.chat?.id ?? "");
  const answer = (text) => tg(env, "answerCallbackQuery", { callback_query_id: query.id, text });
  if (chat !== (await ownerId(env)) || String(query.from?.id) !== chat) return answer("Нет доступа.");
  if ((await env.PLUGINS.get("session")) !== chat) return answer("Сессия истекла: /login пароль");

  const [action, id] = String(query.data || "").split(":");
  let result;
  if (action === "ok") {
    const name = await publish(env, id);
    result = name ? `✅ «${name}» опубликован (${id})` : "Заявка уже обработана.";
  } else if (action === "no") {
    await env.PLUGINS.delete("pend:" + id);
    result = `❌ Заявка ${id} отклонена`;
  } else {
    return answer("Неизвестная команда.");
  }
  await answer(result.slice(0, 200));
  await tg(env, "editMessageReplyMarkup", { chat_id: chat, message_id: query.message.message_id });
  await tg(env, "sendMessage", { chat_id: chat, text: result });
}

// IPA больше лимита одного значения KV, поэтому лежит частями и отдаётся одним потоком.
async function serveIpa(env) {
  const manifest = await env.PLUGINS.get("ipa", "json");
  if (!manifest) return json({ error: "not_found" }, 404);
  // FixedLengthStream есть только в Cloudflare: с ним браузер видит размер и прогресс.
  const stream = typeof FixedLengthStream === "function" ? new FixedLengthStream(manifest.size) : new TransformStream();
  const copy = async () => {
    for (let i = 0; i < manifest.parts; i++) {
      const part = await env.PLUGINS.get(`ipapart:${manifest.id}:${i}`, "stream");
      if (!part) throw new Error("missing part " + i);
      await part.pipeTo(stream.writable, { preventClose: true });
    }
    await stream.writable.close();
  };
  copy().catch((error) => stream.writable.abort(error).catch(() => {}));
  return new Response(stream.readable, {
    headers: {
      "content-type": "application/octet-stream",
      "content-disposition": 'attachment; filename="Spacegram.ipa"',
    },
  });
}

async function serveLibrary(env, path) {
  if (path === "/download/Spacegram.ipa") return serveIpa(env);
  if (path === "/download/info") {
    const manifest = await env.PLUGINS.get("ipa", "json");
    return manifest ? json({ version: manifest.version, size: manifest.size, sha256: manifest.sha256 }) : json({ error: "not_found" }, 404);
  }
  if (path === "/plugins") return json(await readIndex(env));
  const match = path.match(/^\/plugins\/([0-9a-f]{12})(\.js|\/avatar)$/);
  if (!match) return json({ error: "not_found" }, 404);
  const [, id, kind] = match;
  if (kind === ".js") {
    const code = await env.PLUGINS.get("code:" + id);
    return code === null
      ? json({ error: "not_found" }, 404)
      : new Response(code, { headers: { "content-type": "text/plain; charset=utf-8" } });
  }
  const avatar = await env.PLUGINS.get("avatar:" + id);
  if (avatar === null) return json({ error: "not_found" }, 404);
  const bytes = decodeBase64(avatar);
  return new Response(bytes, { headers: { "content-type": imageType(bytes) } });
}

export default {
  async fetch(request, env) {
    const { pathname } = new URL(request.url);

    if (request.method === "GET") return serveLibrary(env, pathname);
    if (request.method !== "POST") return json({ error: "method_not_allowed" }, 405);

    if (pathname === "/setup") {
      if (!(await sameSecret(request.headers.get("x-setup-secret"), env.WEBHOOK_SECRET))) {
        return json({ error: "forbidden" }, 403);
      }
      const result = await tg(env, "setWebhook", {
        url: new URL("/tg", request.url).toString(),
        secret_token: env.WEBHOOK_SECRET.trim(),
        allowed_updates: ["message", "callback_query"],
        drop_pending_updates: true,
      });
      return json({ ok: result.ok, description: result.description });
    }

    if (pathname === "/tg") {
      if (!(await sameSecret(request.headers.get("x-telegram-bot-api-secret-token"), env.WEBHOOK_SECRET))) {
        return json({ error: "forbidden" }, 403);
      }
      const update = await request.json();
      if (update.message) await onMessage(env, update.message);
      else if (update.callback_query) await onCallback(env, update.callback_query);
      return json({ ok: true });
    }

    return json({ error: "not_found" }, 404);
  },
};
