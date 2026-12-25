import { afterEachDraw, facts, look, viewPage, write } from "./floor-page.js";
import {
  afterEachPress,
  bringLouIntoView,
  firstInSight,
  isBeingPressed,
  key,
  listenToKeys,
  ringAround,
  show,
  speak,
} from "./lou-window.js";
import { whatLouSays } from "./lou-words.js";
import { readSheet } from "./sheet.js";
import { html } from "./tags.js";
import { asItWas, markShown, viewStep } from "./week-1-steps.js";
import { placesOf } from "./week-1-places.js";

const week1 = facts.week_1;
const ROOMS_TO_OPEN = ["office", "truck"];
let step;

const find = (page) => firstInSight(placesOf(step, page, week1));

function showIt() {
  if (ROOMS_TO_OPEN.includes(step.name)) look({ room: step.name });
  show(document.querySelector(find(viewPage())));
}

const isTypingIn = ({ boxes }, field) =>
  boxes.includes(field) && document.activeElement.dataset.field === field;

function tellStep(values) {
  const { says, waits } = whatLouSays(step, facts, values);
  speak(
    html`<p data-key="says">${says}</p>
      ${waits && html`<p class="waits" data-key="waits">${waits}</p>`}`,
    html`${!step.isTask && key("next", "Next", "go")}
    ${step.name === "differs" && key("put it back", "Put it back", "go")}
    ${key("show me", "Show me")}`,
  );
}

function follow(page) {
  if (!isBeingPressed() && !page.hand) {
    const next = viewStep(page.values, week1);
    const isStillTyping =
      next.name === step?.name && isTypingIn(next, page.typing);
    step = next;
    if (!isStillTyping) tellStep(page.values);
  }
  if (step) ringAround(find(page));
}

listenToKeys({
  next: () => write({ shown: markShown(readSheet(), step.name) }, true),
  "put it back": () => write(asItWas(week1.plan, step.others), true),
  "show me": showIt,
});
afterEachPress(() => follow(viewPage()));
afterEachDraw(follow);
follow(viewPage());
bringLouIntoView();
