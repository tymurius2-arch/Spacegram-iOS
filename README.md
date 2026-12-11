# Spacegram для iOS

Неофициальный клиент Telegram на базе [Swiftgram](https://github.com/Swiftgram/Telegram-iOS) (GPL-2.0).
Код распространяется по той же лицензии.

## Что внутри
- `patches/0002-branding-spacegram.patch`: название Spacegram
- `patches/0003-ghost-deleted-copy.patch`: раздел «Spacegram» в настройках:
  - режим призрака: без «прочитано», без «печатает», всегда «не в сети», без просмотров историй
  - сохранение удалённых сообщений (пометка 🗑 и время удаления)
  - обход запрета копирования

## Сборка IPA
1. Получи `api_id` и `api_hash` на https://my.telegram.org/apps
2. Settings → Secrets and variables → Actions: добавь секреты `TG_API_ID` и `TG_API_HASH`
3. Actions → Build Spacegram IPA → Run workflow
4. Когда сборка закончится, скачай `Spacegram.ipa` в разделе Artifacts

## Установка
IPA подписана тестовым сертификатом. Переподпиши её при установке через Sideloadly или AltStore (Apple ID),
либо ставь через TrollStore.

## Известные ограничения
- Удалённые сообщения сохраняются, только если приложение получило событие удаления. Если сообщение удалили,
  пока чат не был загружен, оно может пропасть при следующей подгрузке истории.
- При отправке сообщения сервер может показать тебя «в сети», даже с режимом призрака.
- Обход запрета копирования пока работает только там, где приложение проверяет `isCopyProtected()`.

## Плагины (JS)

Файл `.js` ставится в «Настройки → Плагины → Установить из файла». Шапка: `// @name`, `// @version`, `// @author`, `// @description`.

API (`spacegram`):

| Вызов | Что делает |
|---|---|
| `spacegram.log(text)` | запись в журнал плагина |
| `spacegram.on("app_start", fn)` | запуск приложения |
| `spacegram.on("message_in", fn(json))` | новое входящее сообщение: `{peerId, messageId, isPrivate, outgoing, text}` |
| `spacegram.on("message_out", fn(json))` | исходящий текст после обработки: `{text}` |
| `spacegram.on("before_send", fn(text))` | меняет исходящий текст (верните новую строку) |
| `spacegram.sendMessage(peerId, text)` | отправка сообщения от текущего аккаунта |
| `spacegram.http(url, fn(status, body))` | GET-запрос |
| `spacegram.storage.get(key)` / `.set(key, value)` | хранилище плагина |
| `spacegram.settings.get(name)` / `.set(name, bool)` | настройки Spacegram: ghostNoRead, ghostNoTyping, ghostOffline, ghostNoStoryView, saveDeleted, noListened, forwardNoAuthor, silentSend, delayedSend, keepEdits, hideAds, noLinkPreview |

Примеры: `plugins/autoresponder.js`, `plugins/text-tools.js`.
