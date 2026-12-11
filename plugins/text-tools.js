// @name Текстовые инструменты
// @version 1.0
// @author Spacegram
// @description Меняет исходящий текст: если сообщение начинается с «!» — делает ВСЕ БУКВЫ ЗАГЛАВНЫМИ, с «~» — пишет наоборот.

spacegram.on("before_send", function (text) {
    if (text.charAt(0) === "!") { return text.slice(1).toUpperCase(); }
    if (text.charAt(0) === "~") { return text.slice(1).split("").reverse().join(""); }
    return text;
});
