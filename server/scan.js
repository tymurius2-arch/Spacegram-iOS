// Статическая проверка кода плагина. Это эвристика: она подсказывает модератору,
// куда смотреть, но не гарантирует, что плагин безопасен.

const HIGH = [
  [/\beval\s*\(/, "eval(): выполнение произвольного кода"],
  [/\bFunction\s*\(/, "Function(): сборка кода из строк"],
  [/\.\s*constructor\b|\[\s*["'`]constructor["'`]\s*\]/, "доступ к constructor: обход для запуска кода из строк"],
  [/\batob\s*\(/, "atob(): расшифровка base64"],
  [/fromCharCode|fromCodePoint/, "сборка строк из кодов символов"],
  [/(\\x[0-9a-fA-F]{2}|\\u[0-9a-fA-F]{4}){6,}/, "длинные escape-последовательности (обфускация)"],
  [/[A-Za-z0-9+/]{200,}={0,2}/, "длинная base64-строка"],
  [/\bspacegram\s*\[/, "обращение к API по вычисляемому имени"],
  [/(?:=|\(|,)\s*spacegram\s*(?:[;,)\n]|$)/m, "объект spacegram передаётся под другим именем"],
];

const uses = (code, re) => re.test(code);

export function scanPlugin(code) {
  const findings = [];
  const add = (level, text) => findings.push({ level, text });

  for (const [re, text] of HIGH) {
    if (re.test(code)) add("high", text);
  }
  if (code.split("\n").some((line) => line.length > 1000)) {
    add("high", "очень длинные строки (минифицированный или запутанный код)");
  }

  const sends = uses(code, /spacegram\s*\.\s*sendMessage/);
  const http = uses(code, /spacegram\s*\.\s*http\b/);
  const reads = uses(code, /["'`](message_in|message_out|before_send)["'`]/);
  const settings = uses(code, /spacegram\s*\.\s*settings\s*\.\s*set/);

  if (reads && http) add("high", "читает сообщения И ходит в интернет: возможна утечка переписки");
  if (sends) add("medium", "отправляет сообщения от имени пользователя");
  if (settings) add("medium", "меняет настройки Spacegram (может выключить режим призрака)");
  if (uses(code, /["'`]before_send["'`]/)) add("medium", "изменяет исходящие сообщения");
  if (reads) add("medium", "читает сообщения");
  if (http) {
    const hosts = [...new Set([...code.matchAll(/https?:\/\/([^\/"'`\s?#]+)/g)].map((m) => m[1]))];
    add("medium", "запросы в интернет: " + (hosts.length ? hosts.slice(0, 8).join(", ") : "адрес собирается в коде"));
  }

  const level = findings.some((f) => f.level === "high")
    ? "high"
    : findings.some((f) => f.level === "medium")
      ? "medium"
      : "low";
  return { level, findings };
}

export function formatReport({ level, findings }) {
  const head = {
    high: "🔴 ОПАСНО: читайте код перед одобрением",
    medium: "🟡 ВНИМАНИЕ: есть чувствительные действия",
    low: "🟢 Подозрительного не найдено",
  }[level];
  const lines = findings.map((f) => (f.level === "high" ? "‼️ " : "• ") + f.text);
  return [head, ...lines, "", "Проверка автоматическая и не гарантирует безопасность."].join("\n");
}
