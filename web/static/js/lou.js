import { afterEachDraw, facts, look, viewPage, write } from "./floor-page.js";
import { say } from "./language.js";
import {
  afterEachPress,
  backKey,
  bringLouIntoView,
  firstInSight,
  isBeingPressed,
  key,
  listenToKeys,
  nextKey,
  ringAround,
  show,
  showMeKey,
  speak,
} from "./lou-window.js";
import { lookFrom } from "./looking-back.js";
import { whatLouSays } from "./lou-words.js";
import { readSheet } from "./sheet.js";
import { html } from "./tags.js";
import {
  asItWas,
  markShown,
  pathTo,
  viewAgain,
  viewStep,
} from "./week-1-steps.js";
import { placesOf } from "./week-1-places.js";

const week1 = facts.week_1;
const ROOMS_TO_OPEN = ["office", "truck"];
let live;
let seenAgain = null;
let step;
let told;

const find = (page) => firstInSight(placesOf(step, page, week1));

const around = () => lookFrom(pathTo(live, week1.machine), step.name);

function showIt() {
  if (ROOMS_TO_OPEN.includes(step.name)) look({ room: step.name });
  show(document.querySelector(find(viewPage())));
}

const isTypingIn = ({ boxes }, field) =>
  boxes.includes(field) && document.activeElement.dataset.field === field;

function tell({ says, waits }) {
  speak(
    html`<p data-key="says">${says}</p>
      ${waits && html`<p class="waits" data-key="waits">${waits}</p>`}`,
    html`${backKey(around().before)} ${!step.isTask && nextKey()}
    ${step.name === "differs" && key("put it back", say("Put it back"), "go")}
    ${showMeKey()}`,
  );
}

function follow(page) {
  if (!isBeingPressed() && !page.hand) {
    const asked = viewStep(page.values, week1);
    if (asked.name !== live?.name) seenAgain = null;
    live = asked;
    const next = seenAgain ? viewAgain(seenAgain, week1.machine) : live;
    const isStillTyping =
      next.name === step?.name && isTypingIn(next, page.typing);
    step = next;
    if (!isStillTyping) told = whatLouSays(step, facts, page.values);
    else if (told.isAboutTheBox) told = { ...told, waits: "" };
    tell(told);
  }
  if (step) ringAround(find(page));
}

function lookAt(name) {
  seenAgain = name === live.name ? null : name;
  follow(viewPage());
}

function goOn() {
  if (seenAgain) lookAt(around().after);
  else write({ shown: markShown(readSheet(), step.name) }, true);
}

listenToKeys({
  back: () => lookAt(around().before),
  next: goOn,
  "put it back": () => write(asItWas(week1.plan, step.others), true),
  "show me": showIt,
});
afterEachPress(() => follow(viewPage()));
afterEachDraw(follow);
follow(viewPage());
bringLouIntoView();
