// Адрес основного сайта подставляет setup.ps1.
const LINKS = { main: "https://spacegram-plugins.tymurius2.workers.dev" };

for (const el of document.querySelectorAll("[data-link]")) {
  if (LINKS[el.dataset.link]) el.href = LINKS[el.dataset.link];
  else el.hidden = true;
}

const TEMPLATE = `// @name Мой плагин
// @version 1.0
// @author Автор
// @description Добавляет подпись к исходящим сообщениям

spacegram.on("before_send", function (text) {
  return text + " 🪐";
});
`;

const form = document.getElementById("submit-form");
const status = document.getElementById("form-status");
const editor = form.elements.code;

// Черновик переживает перезагрузку страницы.
editor.value = localStorage.getItem("draft") || TEMPLATE;
editor.addEventListener("input", () => localStorage.setItem("draft", editor.value));

form.elements.file.addEventListener("change", async () => {
  const file = form.elements.file.files[0];
  if (!file) return;
  if (file.size > 100_000) return void (status.textContent = "Файл плагина больше 100 КБ.");
  if (editor.value !== TEMPLATE && !confirm("Заменить код в редакторе содержимым файла?")) return;
  editor.value = await file.text();
  localStorage.setItem("draft", editor.value);
});

document.getElementById("save").addEventListener("click", () => {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([editor.value], { type: "text/javascript" }));
  link.download = "plugin.js";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
});

const toBase64 = (file) =>
  new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(",")[1]);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = form.querySelector('[type="submit"]');
  const avatar = form.elements.avatar.files[0];
  if (new Blob([editor.value]).size > 100_000) return void (status.textContent = "Код больше 100 КБ.");
  if (avatar && avatar.size > 300_000) return void (status.textContent = "Аватарка больше 300 КБ.");

  button.disabled = true;
  status.textContent = "Отправка…";
  try {
    const body = { code: editor.value };
    for (const key of ["name", "author", "version", "description"]) body[key] = form.elements[key].value;
    if (avatar) body.avatar = await toBase64(avatar);
    const response = await fetch("/submit", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
    if (response.ok) {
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
