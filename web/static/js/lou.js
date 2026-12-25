import {
  afterEachDraw,
  facts,
  look,
  stillness,
  viewPage,
  write,
} from "./floor-page.js";
import { whatLouSays } from "./lou-words.js";
import { mergeInto } from "./merge.js";
import { readSheet } from "./sheet.js";
import { html } from "./tags.js";
import { asItWas, markShown, viewStep } from "./week-1-steps.js";
import { placesOf } from "./week-1-places.js";

const lou = document.querySelector("[data-lou]");
const says = lou.querySelector("[data-says]");
const keys = lou.querySelector("[data-keys]");
const ring = new CSSStyleSheet();
const week1 = facts.week_1;
const ROOMS_TO_OPEN = ["office", "truck"];
let step;
let isPointing = false;

const ACTS = {
  next: () => write({ shown: markShown(readSheet(), step.name) }, true),
  "put it back": () => write(asItWas(week1.plan, step.others), true),
  "show me": showIt,
};

const isInSight = (element) => element?.checkVisibility();
const find = (page) =>
  placesOf(step, page, week1).find((place) =>
    isInSight(document.querySelector(place)),
  );

function isUnderLou(element) {
  const { left, right, top, bottom } = element.getBoundingClientRect();
  const own = lou.getBoundingClientRect();
  const isBeside = left >= own.right || right <= own.left;
  return !isBeside && bottom > own.top && top < own.bottom;
}

function showIt() {
  if (ROOMS_TO_OPEN.includes(step.name)) look({ room: step.name });
  const target = document.querySelector(find(viewPage()));
  if (!target.matches("button, input, a")) target.tabIndex = -1;
  const behavior = stillness.matches ? "auto" : "smooth";
  target.focus({ preventScroll: true });
  const isTall = target.offsetHeight > innerHeight / 2;
  const block = isTall ? "start" : "center";
  target.scrollIntoView({ block, inline: "center", behavior });
}

const key = (act, words, look = "") =>
  html`<button
    class="key ${look}"
    type="button"
    data-key="${act}"
    data-lou-act="${act}"
  >
    ${words}
  </button>`;

function speak() {
  const { says: main, waits } = whatLouSays(step, facts);
  mergeInto(
    says,
    html`<p data-key="says">${main}</p>
      ${waits && html`<p class="waits" data-key="waits">${waits}</p>`}`,
  );
  mergeInto(
    keys,
    html`${!step.isTask && key("next", "Next", "go")}
    ${step.name === "differs" && key("put it back", "Put it back", "go")}
    ${key("show me", "Show me")}`,
  );
}

function point(page) {
  const place = find(page);
  ring.replaceSync(
    place
      ? `${place}:not(:focus-visible) { animation: var(--beckon); outline: var(--ring); outline-offset: var(--ring-gap); }`
      : "",
  );
}

function follow(page) {
  if (isPointing || page.hand) {
    if (step) point(page);
    return;
  }
  step = viewStep(page.values, week1);
  speak();
  point(page);
}

lou.addEventListener("click", ({ target }) => {
  const button = target.closest("[data-lou-act]");
  if (!button) return;
  ACTS[button.dataset.louAct]();
  if (!button.isConnected) lou.focus({ preventScroll: true });
});
for (const type of ["pointerdown", "pointerup", "pointercancel"]) {
  addEventListener(type, () => {
    isPointing = type === "pointerdown";
    if (!isPointing) follow(viewPage());
  });
}
document.addEventListener("focusin", ({ target }) => {
  if (isPointing || lou.contains(target) || !isUnderLou(target)) return;
  target.scrollIntoView({ block: "center", inline: "nearest" });
});
new ResizeObserver(() => {
  const { style } = document.documentElement;
  style.setProperty("--lou", `${lou.offsetHeight}px`);
}).observe(lou);
document.adoptedStyleSheets.push(ring);
afterEachDraw(follow);
follow(viewPage());
