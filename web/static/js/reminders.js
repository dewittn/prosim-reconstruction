import { copy } from "./copying.js";
import { fullLink } from "./links.js";

const DONE = "Reminder copied";

const placeFor = (page) =>
  `reminded ${location.pathname} ${page.querySelector("main").dataset.week}`;

function remindedOn(page) {
  return JSON.parse(sessionStorage.getItem(placeFor(page)) ?? "[]");
}

export function markReminded(page) {
  for (const number of remindedOn(page)) {
    for (const line of page.querySelectorAll(`[data-line="${number}"]`)) {
      if (!line.textContent.startsWith(DONE)) {
        line.textContent = `${DONE}. ${line.textContent}`;
      }
    }
    const card = page.querySelector(`.out [data-card="${number}"]`);
    if (!card || card.matches(".told")) continue;
    card.classList.add("told");
    const words = page.createElement("span");
    words.className = "vh";
    words.textContent = DONE;
    card.append(words);
  }
}

export async function copyReminder(button) {
  const { text, path, done, remind } = button.dataset;
  const whole = path ? `${text} ${fullLink(location.origin, path)}` : text;
  const byHand = document.querySelector("[data-by-hand]");
  if (!(await copy(whole, byHand, done))) return;
  const numbers = new Set([...remindedOn(document), ...remind.split(" ")]);
  sessionStorage.setItem(placeFor(document), JSON.stringify([...numbers]));
  markReminded(document);
}
