import { copy } from "./copying.js";
import { say } from "./language.js";
import { fullLink } from "./links.js";
import { recall, remember } from "./remembering.js";
import { asSentence } from "./wording.js";

const placeFor = (page) =>
  `reminded ${location.pathname} ${page.querySelector("main").dataset.week}`;

function remindedOn(page) {
  return recall(placeFor(page), (numbers) => numbers.map(Number));
}

export function markReminded(page) {
  for (const number of remindedOn(page)) {
    for (const line of page.querySelectorAll(`[data-line="${number}"]`)) {
      if ("isReminded" in line.dataset) continue;
      line.dataset.isReminded = "";
      line.textContent = `${asSentence(say("Reminder copied"))} ${line.textContent}`;
    }
    const card = page.querySelector(`.out [data-card="${number}"]`);
    if (!card || card.matches(".told")) continue;
    card.classList.add("told");
    const words = page.createElement("span");
    words.className = "vh";
    words.textContent = say("Reminder copied");
    card.append(words);
  }
}

export async function copyReminder(button) {
  const { text, path, done, remind } = button.dataset;
  const whole = path ? `${text} ${fullLink(location.origin, path)}` : text;
  const byHand = document.querySelector("[data-by-hand]");
  if (!(await copy(whole, byHand, done))) return;
  const now = remind.split(" ").map(Number);
  const numbers = new Set([...remindedOn(document), ...now]);
  remember(placeFor(document), [...numbers]);
  markReminded(document);
}
