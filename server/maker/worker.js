// Сайт создания плагинов: статика плюс пересылка заявки основному серверу (биндинг API).
export default {
  async fetch(request, env) {
    const { pathname } = new URL(request.url);
    if (request.method === "POST" && pathname === "/submit") return env.API.fetch(request);
    return new Response("Not found", { status: 404 });
  },
};
