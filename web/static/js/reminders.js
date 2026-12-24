import { copy } from "./copying.js";
import { fullLink } from "./links.js";

const { week } = document.querySelector("main").dataset;
const PLACE = `reminded ${location.pathname} ${week}`;
const DONE = "Reminder copied";

function reminded() {
  return JSON.parse(sessionStorage.getItem(PLACE) ?? "[]");
}

export function markReminded(page) {
  if (page.querySelector("main").dataset.week !== week) return;
  for (const number of reminded()) {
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
  const numbers = new Set([...reminded(), ...remind.split(" ")]);
  sessionStorage.setItem(PLACE, JSON.stringify([...numbers]));
  markReminded(document);
}
