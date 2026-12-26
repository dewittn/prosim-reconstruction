import { say } from "./language.js";
import { mergeInto } from "./merge.js";
import { html } from "./tags.js";

export const lou = document.querySelector("[data-lou]");
export const waysOut = lou.querySelector("[data-ways]");
const says = lou.querySelector("[data-says]");
const keys = lou.querySelector("[data-keys]");
const wayOut = lou.querySelector("[data-way-out]");
export const goodbye = lou.querySelector("[data-goodbye]");
const stillness = matchMedia("(prefers-reduced-motion: reduce)");
const ring = new CSSStyleSheet();
let isPressing = false;

export const isBeingPressed = () => isPressing;

export const key = (act, words, look = "", isOff = false) =>
  html`<button
    class="key ${look}"
    type="button"
    data-key="${act}"
    data-lou-act="${act}"
    ${isOff && html`disabled`}
  >
    ${words}
  </button>`;

export const nextKey = () => key("next", say("Next"), "go");
export const showMeKey = () => key("show me", say("Show me"));
export const backKey = (before) => key("back", say("Back"), "", !before);

export function speak(words, buttons) {
  mergeInto(says, words);
  mergeInto(keys, buttons);
}

export function sayGoodbye(isLeaving) {
  wayOut.hidden = isLeaving;
  goodbye.hidden = !isLeaving;
}

export function firstInSight(places) {
  return places.find((place) =>
    document.querySelector(place)?.checkVisibility(),
  );
}

export function ringAround(place) {
  ring.replaceSync(
    place
      ? `${place}:not(:focus-visible) { animation: var(--beckon); outline: var(--ring); outline-offset: var(--ring-gap); }`
      : "",
  );
}

export const wayToScroll = () => (stillness.matches ? "auto" : "smooth");

export function scrollTo(target) {
  const isTall = target.offsetHeight > innerHeight / 2;
  const block = isTall ? "start" : "center";
  target.scrollIntoView({ block, inline: "center", behavior: wayToScroll() });
}

export function show(target) {
  if (!target.matches("button, input, a[href]")) target.tabIndex = -1;
  target.focus({ preventScroll: true });
  if (target.matches('input[type="text"]')) target.select();
  scrollTo(target);
}

export const isFixed = () => getComputedStyle(lou).position === "fixed";

export function isInView() {
  const { top, bottom } = lou.getBoundingClientRect();
  return top >= 0 && bottom <= innerHeight;
}

export function bringLouIntoView() {
  if (isFixed() || isInView()) return;
  lou.scrollIntoView({ block: "start", behavior: wayToScroll() });
}

function isUnderLou(element) {
  const { left, right, top, bottom } = element.getBoundingClientRect();
  const own = lou.getBoundingClientRect();
  const isBeside = left >= own.right || right <= own.left;
  return !isBeside && bottom > own.top && top < own.bottom;
}

export function listenToKeys(acts) {
  lou.addEventListener("click", ({ target }) => {
    const button = target.closest("[data-lou-act]");
    if (!button) return;
    acts[button.dataset.louAct]();
    const { activeElement } = document;
    const isGone = button.disabled || !button.isConnected;
    if (isGone && (activeElement === button || !lou.contains(activeElement))) {
      lou.focus({ preventScroll: true });
    }
  });
}

export function afterEachPress(follow) {
  for (const type of ["pointerdown", "pointerup", "pointercancel"]) {
    addEventListener(type, () => {
      isPressing = type === "pointerdown";
      if (!isPressing) follow();
    });
  }
}

document.addEventListener("focusin", ({ target }) => {
  const isByPress = isPressing || !target.matches(":focus-visible");
  if (isByPress || lou.contains(target) || !isUnderLou(target)) return;
  target.scrollIntoView({ block: "center", inline: "nearest" });
});
new ResizeObserver(() => {
  const { style } = document.documentElement;
  style.setProperty("--lou", `${lou.offsetHeight}px`);
}).observe(lou);
document.adoptedStyleSheets.push(ring);
