import {
  canDropAt,
  carryTo,
  comesFrom,
  drop,
  heldBy,
  hover,
  lift,
  putBack,
  release,
  undoHire,
} from "./carrying.js";
import { say } from "./language.js";
import { announce } from "./saying.js";
import { nextPlace } from "./plan-view.js";
import { GATE } from "./trades.js";

const FAR_ENOUGH = 5;
const LONG_ENOUGH_TO_READ = 6000;
const NEAR_THE_EDGE = 36;
const SCROLL_A_FRAME = 6;
const [BESIDE_THE_FIGURE, AT_THE_CHEST] = [0.28, 0.45];
const PLACES = '.station, .cell[data-room="gate"]';
const MOUSE = "mouse";
const plant = document.querySelector("[data-plant]");
const scroller = document.querySelector("[data-scroller]");
let press = null;
let pointer = null;
let isAfterDrag = false;

const cellOf = (place) =>
  document.querySelector(
    place === GATE
      ? '.cell[data-room="gate"]'
      : `.station[data-machine="${place}"]`,
  );

function placeOn(element) {
  const cell = element?.closest(PLACES);
  if (!cell) return null;
  const place = cell.dataset.room ?? Number(cell.dataset.machine);
  return canDropAt(place) ? place : null;
}

const placeUnder = ({ x, y }) => placeOn(document.elementFromPoint(x, y));

const isOutside = ({ x, y }) =>
  x < 0 || y < 0 || x >= innerWidth || y >= innerHeight;

function standBy(cell) {
  const { left, top, width, height } = cell.getBoundingClientRect();
  const x = left + width * BESIDE_THE_FIGURE;
  return { x, y: top + height * AT_THE_CHEST };
}

function focusOn(selector) {
  document.querySelector(selector)?.focus({ preventScroll: true });
}

function wayToScroll(at, start, end) {
  if (at > end - NEAR_THE_EDGE) return SCROLL_A_FRAME;
  return at < start + NEAR_THE_EDGE ? -SCROLL_A_FRAME : 0;
}

function scrollAtTheEdge() {
  if (heldBy() !== "drag") return;
  const { left, right, top, bottom } = scroller.getBoundingClientRect();
  const across = wayToScroll(pointer.x, left, right);
  const down = wayToScroll(pointer.y, 0, innerHeight);
  if (across) scroller.scrollLeft += across;
  if ((down > 0 && bottom > innerHeight) || (down < 0 && top < 0)) {
    scrollBy(0, down);
  }
  requestAnimationFrame(scrollAtTheEdge);
}

function follow() {
  const mode = heldBy();
  if (!mode) return;
  if (pointer) hover(placeUnder(pointer));
  else {
    const cell = document.activeElement.closest(PLACES);
    if (cell) carryTo(standBy(cell), { hasFist: true, kick: 0 });
  }
}

function whoIsGrabbed({ target, pointerType }) {
  const isGrab = pointerType === MOUSE || target.closest(".grab");
  return isGrab && Number(target.closest("[data-lift]")?.dataset.lift);
}

function beginPress(event) {
  isAfterDrag = false;
  if (!event.isPrimary) {
    press = null;
    if (heldBy()) putBack();
    return;
  }
  if (heldBy() || event.button) return;
  const worker = whoIsGrabbed(event);
  press = worker && { worker, x: event.clientX, y: event.clientY };
}

function move({ clientX: x, clientY: y, pointerType, buttons, isPrimary }) {
  if (!isPrimary) return;
  if (press && Math.hypot(x - press.x, y - press.y) > FAR_ENOUGH) {
    const { worker } = press;
    press = null;
    pointer = { x, y };
    const hasFist = pointerType !== MOUSE;
    lift({ worker, mode: "drag", hasFist, x, y });
    requestAnimationFrame(scrollAtTheEdge);
  }
  const mode = heldBy();
  if (!mode || (mode === "button" && pointerType !== MOUSE)) return;
  if (isOutside({ x, y }) || (mode === "drag" && !buttons)) {
    putBack();
    return;
  }
  const kick = Math.sign(x - (pointer?.x ?? x));
  pointer = { x, y };
  carryTo(pointer, { hasFist: pointerType !== MOUSE, kick });
  hover(placeUnder(pointer));
}

function endPress({ isPrimary }) {
  if (!isPrimary) return;
  press = null;
  if (heldBy() !== "drag") return;
  isAfterDrag = true;
  drop();
}

function giveUp() {
  press = null;
  if (heldBy() === "drag") putBack();
}

function pickUp(button, event) {
  const worker = Number(button.dataset.number);
  const isByKey = event.detail === 0;
  const isUnderneath =
    button.getBoundingClientRect().top > plant.getBoundingClientRect().bottom;
  if (isUnderneath) plant.scrollIntoView({ block: "start" });
  const isNear = isByKey || isUnderneath;
  pointer = isNear ? null : { x: event.clientX, y: event.clientY };
  const hasFist = isByKey || event.pointerType !== MOUSE;
  lift({ worker, mode: "button", hasFist, ...(pointer ?? { x: 0, y: 0 }) });
  if (!isNear) return;
  const cell = cellOf(comesFrom() || (isByKey ? 1 : GATE));
  cell.scrollIntoView({ block: "nearest", inline: "center" });
  carryTo(standBy(cell), { hasFist, kick: 0 });
  if (isByKey) cell.focus();
}

function putDownAt(place) {
  hover(place);
  drop();
  cellOf(place).focus({ preventScroll: true });
}

function click(event) {
  if (isAfterDrag && event.detail) {
    isAfterDrag = false;
    event.stopPropagation();
    event.preventDefault();
    return;
  }
  if (event.target.closest("[data-lou]")) return;
  const button = event.target.closest("[data-act]");
  const act = button?.dataset.act;
  if (heldBy()) {
    const place = placeOn(event.target);
    if (place) putDownAt(place);
    else if (act === "lift") {
      putBack();
      focusOn('[data-act="lift"]');
    } else putBack({ isStaying: true });
    if (place || act === "lift") event.stopPropagation();
  } else if (act === "lift") {
    event.stopPropagation();
    pickUp(button, event);
  } else if (act === "undo hire") {
    event.stopPropagation();
    undoHire(Number(button.dataset.machine));
    focusOn(".file");
  }
}

function pressKey(event) {
  const mode = heldBy();
  if (!mode) return;
  if (event.key === "Escape") {
    putBack();
    if (mode === "button") focusOn('[data-act="lift"]');
    return;
  }
  const cell = event.target.closest?.(PLACES);
  if (mode !== "button" || !cell) return;
  const here = cell.dataset.room ?? Number(cell.dataset.machine);
  const next = nextPlace(here, event.key);
  if (!next) return;
  event.preventDefault();
  if (canDropAt(next)) cellOf(next).focus();
}

function moveWithFocus({ target }) {
  if (heldBy() !== "button" || !target.matches(":focus-visible")) return;
  const place = placeOn(target);
  if (!place) return;
  pointer = null;
  carryTo(standBy(cellOf(place)), { hasFist: true, kick: 0 });
  hover(place);
}

function holdStill(event) {
  if (heldBy() !== "drag") return;
  event.stopImmediatePropagation();
  event.preventDefault();
}

export function useHands(main, sheet) {
  addEventListener("click", holdStill, true);
  main.addEventListener("pointerdown", beginPress);
  main.addEventListener("click", click, true);
  main.addEventListener("focusin", moveWithFocus);
  main.addEventListener("dragstart", (event) => event.preventDefault());
  for (const typing of ["input", "change"]) {
    main.addEventListener(typing, () => heldBy() && release(), true);
  }
  addEventListener("pointermove", move);
  addEventListener("pointerup", endPress);
  addEventListener("pointercancel", giveUp);
  addEventListener("blur", giveUp);
  addEventListener("contextmenu", (event) => {
    if (press || heldBy() === "drag") event.preventDefault();
  });
  addEventListener("scroll", follow, true);
  addEventListener("keydown", pressKey);
  document.documentElement.addEventListener("pointerleave", (event) => {
    if (heldBy() && event.pointerType === MOUSE) putBack();
  });
  document.addEventListener("click", ({ target }) => {
    if (heldBy() && !main.contains(target)) putBack();
  });
  document.addEventListener("visibilitychange", () => heldBy() && putBack());
  sheet.addEventListener("overtaken", () => {
    if (!heldBy()) return;
    putBack();
    announce(
      say("The plan changed under your hand, so nobody was moved."),
      LONG_ENOUGH_TO_READ,
    );
  });
}
