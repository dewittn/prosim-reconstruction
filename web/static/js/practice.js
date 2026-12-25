import { recall, remember } from "./remembering.js";

const PLACE = "week 1 practice";
const ABOUT_THE_PAGE = ["week", "based_on"];

const pairsOf = (kept) => kept.filter(([name]) => name);

export function keepInTab(sheet) {
  const kept = recall(PLACE, pairsOf);
  for (const [name, value] of kept) {
    const box = sheet.elements[name];
    if (box) box.value = value;
  }
  sheet.addEventListener("input", () => {
    const boxes = [...new FormData(sheet)];
    remember(
      PLACE,
      boxes.filter(([name]) => !ABOUT_THE_PAGE.includes(name)),
    );
  });
}

export function forgetPractice() {
  remember(PLACE, []);
}
