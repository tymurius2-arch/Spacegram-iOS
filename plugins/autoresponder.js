// @name Автоответчик
// @version 1.0
// @author Spacegram
// @description Отвечает на личные сообщения по ключевым словам (не чаще раза в час на человека). Правила — в начале файла.

var RULES = [
    { words: ["привет", "здравствуй", "hello", "hi"], reply: "Привет! Сейчас занят, отвечу позже." },
    { words: ["цена", "сколько стоит", "price"], reply: "Цены уточню и напишу вам." }
];
var COOLDOWN_SECONDS = 3600;

spacegram.on("message_in", function (payload) {
    var m = JSON.parse(payload);
    if (!m.isPrivate || m.outgoing) { return; }
    var text = (m.text || "").toLowerCase();
    var now = Math.floor(Date.now() / 1000);
    var last = spacegram.storage.get("last_" + m.peerId) || 0;
    if (now - last < COOLDOWN_SECONDS) { return; }
    for (var i = 0; i < RULES.length; i++) {
        for (var j = 0; j < RULES[i].words.length; j++) {
            if (text.indexOf(RULES[i].words[j]) !== -1) {
                spacegram.storage.set("last_" + m.peerId, now);
                spacegram.sendMessage(m.peerId, RULES[i].reply);
                spacegram.log("ответил " + m.peerId);
                return;
            }
        }
    }
});
