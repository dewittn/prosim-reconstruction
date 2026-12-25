import { recall, remember } from "./remembering.js";

const PLAN = "week 1 practice";
const READING = "week 1 practice reading";
const ABOUT_THE_PAGE = ["week", "based_on"];

const pairsOf = (kept) => kept.filter(([name]) => name);
const readingOf = ([place, answer]) => (place ? { place, answer } : null);

export function keepInTab(sheet) {
  const kept = recall(PLAN, pairsOf);
  for (const [name, value] of kept) {
    const box = sheet.elements[name];
    if (box) box.value = value;
  }
  sheet.addEventListener("input", () => {
    const boxes = [...new FormData(sheet)];
    remember(
      PLAN,
      boxes.filter(([name]) => !ABOUT_THE_PAGE.includes(name)),
    );
  });
}

export const recallReading = () => recall(READING, readingOf);
export const rememberReading = ({ place, answer }) =>
  remember(READING, [place, answer]);
export const recallFiles = () =>
  Object.fromEntries(recall(PLAN, pairsOf)).files ?? "{}";
export function rememberFiles(text) {
  const others = recall(PLAN, pairsOf).filter(([name]) => name !== "files");
  remember(PLAN, [...others, ["files", text]]);
}

export function forgetPractice() {
  for (const place of [PLAN, READING]) remember(place, []);
}

export function forgetWhenLeaving(goodbye) {
  goodbye.addEventListener("click", ({ target }) => {
    if (target.closest("a")) forgetPractice();
  });
}
