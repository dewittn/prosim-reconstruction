import { ask } from "./asking.js";
import {
  firstInSight,
  goodbye,
  isFixed,
  isInView,
  key,
  listenToKeys,
  lou,
  ringAround,
  sayGoodbye,
  scrollTo,
  show,
  speak,
  waysOut,
  wayToScroll,
} from "./lou-window.js";
import { afterEachChange } from "./live.js";
import { whatLouReads } from "./lou-words.js";
import {
  forgetWhenLeaving,
  recallReading,
  rememberReading,
} from "./practice.js";
import { html } from "./tags.js";
import {
  giveAnswer,
  goOn,
  moveOn,
  readAnswer,
  tryAgain,
  viewReading,
} from "./week-1-reading.js";

const LONGEST_WAIT = 15000;
const MILLISECONDS_BEFORE_TRYING_AGAIN = 4000;
const WEEK_1_IS_OVER = 409;
const ROOM_ABOVE = 12;
const report = JSON.parse(document.querySelector("[data-reading]").textContent);
const { home, worker, is_practice: isPractice } = report;
const book = document.querySelector(".book");
const sum = lou.querySelector("[data-sum]");
const problem = lou.querySelector("[data-sum-problem]");
const theirFile = document.querySelector("[data-their-file]");
const THEIR_ROW = `[data-row="${worker.number}"]`;
const PLACES = {
  made: ["#production"],
  cost: ["#measures"],
  stock: ["#stock"],
  coming: ["#coming"],
  sum: [THEIR_ROW],
  wrong: [THEIR_ROW],
  file: ["[data-their-file][href]", THEIR_ROW],
  goodbye: [],
};
const STEPS_WITH_NEXT = ["made", "cost", "stock", "coming"];
let now = {
  place: report.place,
  answer: report.answer,
};
let saving = null;
const leaving = new AbortController();

const pause = (milliseconds) =>
  new Promise((resolve) => {
    setTimeout(resolve, milliseconds);
  });

async function send({ place, answer }) {
  const { signal } = leaving;
  const body = new URLSearchParams({ place, answer });
  const options = { method: "POST", body, keepalive: true, signal };
  try {
    const { status } = await ask(`${home}/reading`, LONGEST_WAIT, options);
    if (status === WEEK_1_IS_OVER && !signal.aborted) location.reload();
    return status < 400;
  } catch (trouble) {
    console.debug("The place in the report isn't saved yet.", trouble);
    return false;
  }
}

async function sendNewest() {
  let sent;
  while (sent !== now && !leaving.signal.aborted) {
    const newest = now;
    if (await send(newest)) sent = newest;
    else await pause(MILLISECONDS_BEFORE_TRYING_AGAIN);
  }
  saving = null;
}

function keep() {
  if (isPractice) rememberReading(now);
  else saving ??= sendNewest();
}

async function openTheirFile() {
  await saving;
  if (viewReading(now) !== "file") return;
  theirFile.href = theirFile.dataset.theirFile;
  theirFile.classList.add("link");
  ringAround(firstInSight(PLACES.file));
}

function tellStep(name) {
  const { says, lines, after } = whatLouReads(name, {
    ...report,
    answer: now.answer,
  });
  const hasPlace = PLACES[name].length > 0;
  speak(
    html`<p data-key="says">${says}</p>
      ${
        lines.length > 0 &&
        html`<ol data-key="lines">
          ${lines.map((each) => html`<li>${each}</li>`)}
        </ol>`
      }
      ${after && html`<p data-key="after">${after}</p>`}`,
    html`${STEPS_WITH_NEXT.includes(name) && key("next", "Next", "go")}
    ${name === "wrong" && key("try again", "Try again", "go")}
    ${hasPlace && key("show me", "Show me")}
    ${["sum", "wrong"].includes(name) && key("move on", "Move on")}`,
  );
}

function tell() {
  const name = viewReading(now);
  book.dataset.reading = name;
  tellStep(name);
  sum.hidden = name !== "sum";
  sayGoodbye(name === "goodbye");
  ringAround(firstInSight(PLACES[name]));
  if (name === "file") openTheirFile();
}

function bringIntoView() {
  const place = firstInSight(PLACES[viewReading(now)]);
  const target = place && document.querySelector(place);
  if (isFixed()) {
    if (target) scrollTo(target);
    return;
  }
  const tops = [lou, target].filter(Boolean);
  const top = Math.min(...tops.map((each) => each.getBoundingClientRect().top));
  scrollBy({ top: top - ROOM_ABOVE, behavior: wayToScroll() });
}

function goTo(next) {
  now = next;
  keep();
  tell();
  bringIntoView();
}

waysOut.addEventListener("submit", () => leaving.abort());
addEventListener("pageshow", ({ persisted }) => {
  if (persisted && leaving.signal.aborted) location.reload();
});
sum.addEventListener("submit", (event) => {
  event.preventDefault();
  const box = sum.elements.pace;
  const answer = readAnswer(box.value);
  problem.textContent = answer === null ? "Type your answer as a number." : "";
  if (answer === null) {
    box.focus();
    return;
  }
  goTo(giveAnswer(now, worker, answer));
  lou.focus({ preventScroll: true });
});
listenToKeys({
  next: () => goTo(goOn(now)),
  "show me": () =>
    show(document.querySelector(firstInSight(PLACES[viewReading(now)]))),
  "move on": () => goTo(moveOn(now)),
  "try again"() {
    goTo(tryAgain(now));
    sum.elements.pace.value = "";
    sum.elements.pace.focus({ preventScroll: true });
  },
});
if (isPractice) {
  now = { ...now, ...recallReading() };
  rememberReading(now);
  forgetWhenLeaving(goodbye);
}
afterEachChange(tell);
tell();
if (now.place !== "made" || isFixed() || !isInView()) bringIntoView();
