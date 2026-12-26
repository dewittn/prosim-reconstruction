const SHORT_WAIT = 2600;
const message = document.querySelector("[data-message]");
let lasting = "";
let hiding;

function show(text) {
  clearTimeout(hiding);
  message.classList.toggle("on", text !== "");
  message.textContent = text;
}

export function announce(text, wait = SHORT_WAIT) {
  show(text);
  hiding = setTimeout(() => show(lasting), wait);
}

export function keepSaying(text) {
  lasting = text;
  show(text);
}

export function stopSaying() {
  if (message.textContent === lasting) show("");
  lasting = "";
}
