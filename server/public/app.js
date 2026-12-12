// Ссылки на каналы и исходники. Пустая строка: кнопка неактивна с пометкой «скоро».
const LINKS = { releases: "", news: "", source: "" };

for (const el of document.querySelectorAll("[data-link]")) {
  const url = LINKS[el.dataset.link];
  if (url) {
    el.href = url;
    el.rel = "noopener";
  } else {
    el.setAttribute("aria-disabled", "true");
    el.textContent += " (скоро)";
  }
}

const node = (tag, text) => {
  const el = document.createElement(tag);
  if (text) el.textContent = text;
  return el;
};

async function loadPlugins() {
  const status = document.getElementById("plugin-status");
  try {
    const response = await fetch("/plugins");
    if (!response.ok) throw new Error(response.status);
    const plugins = await response.json();
    for (const plugin of plugins) {
      const card = node("article");
      card.className = "plugin";
      if (plugin.avatar) {
        const img = node("img");
        img.src = `/plugins/${encodeURIComponent(plugin.id)}/avatar`;
        img.alt = "";
        card.append(img);
      }
      card.append(node("h3", plugin.name), node("p", `${plugin.version}, автор: ${plugin.author}`), node("p", plugin.description));
      const link = node("a", "Скачать .js");
      link.href = `/plugins/${encodeURIComponent(plugin.id)}.js`;
      link.download = `${plugin.id}.js`;
      card.append(link);
      document.getElementById("plugin-list").append(card);
    }
    status.textContent = plugins.length ? "" : "Плагинов пока нет. Станьте первым.";
  } catch {
    status.textContent = "Не удалось загрузить список плагинов. Обновите страницу.";
  }
}

const toBase64 = (file) =>
  new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(",")[1]);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });

document.getElementById("submit-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  const status = document.getElementById("form-status");
  const button = form.querySelector("button");
  const code = form.elements.code.files[0];
  const avatar = form.elements.avatar.files[0];
  if (code.size > 100_000) return void (status.textContent = "Файл плагина больше 100 КБ.");
  if (avatar && avatar.size > 300_000) return void (status.textContent = "Аватарка больше 300 КБ.");

  button.disabled = true;
  status.textContent = "Отправка…";
  try {
    const body = { code: await code.text() };
    for (const key of ["name", "author", "version", "description"]) body[key] = form.elements[key].value;
    if (avatar) body.avatar = await toBase64(avatar);
    const response = await fetch("/submit", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
    if (response.ok) {
      form.reset();
      status.textContent = "Заявка отправлена на проверку.";
    } else if (response.status === 429) {
      status.textContent = "Слишком много заявок. Попробуйте позже.";
    } else if (response.status === 400 || response.status === 413) {
      status.textContent = "Проверьте поля и размер файлов.";
    } else {
      status.textContent = "Приём заявок пока не работает. Попробуйте позже.";
    }
  } catch {
    status.textContent = "Нет связи с сервером.";
  }
  button.disabled = false;
});

async function loadDownload() {
  try {
    const response = await fetch("/download/info");
    if (!response.ok) return;
    const info = await response.json();
    const button = document.getElementById("download");
    button.href = "/download/Spacegram.ipa";
    button.removeAttribute("aria-disabled");
    button.textContent = "Скачать IPA";
    document.getElementById("download-info").textContent =
      `Версия ${info.version}, ${Math.round(info.size / 1048576)} МБ. SHA-256: ${info.sha256}`;
  } catch {
    // нет связи: кнопка остаётся выключенной
  }
}

loadPlugins();
loadDownload();

// Разделы плавно появляются при прокрутке. Без JavaScript они видны сразу.
if ("IntersectionObserver" in window) {
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (entry.isIntersecting) {
        entry.target.classList.add("shown");
        observer.unobserve(entry.target);
      }
    }
  }, { rootMargin: "0px 0px -60px 0px" });
  for (const section of document.querySelectorAll("main > section:not(.hero)")) {
    section.classList.add("reveal");
    observer.observe(section);
  }
}
