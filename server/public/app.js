// Ссылки на каналы и исходники. Пустая строка: кнопка неактивна с пометкой «скоро».
const LINKS = { releases: "", news: "https://t.me/spacegram_2026", source: "https://github.com/tymurius2-arch/Spacegram-iOS", maker: "https://spacegram-maker.tymurius2.workers.dev" };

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
