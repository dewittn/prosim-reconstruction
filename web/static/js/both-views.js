import { ask } from "./asking.js";
import { say } from "./saying.js";

const LONGEST_WAIT = 15000;
const LONG_ENOUGH_TO_READ = 6000;
const OUT_OF_REACH =
  "The site can't be reached, so the view wasn't changed. Press it again.";
const NOT_SAVED = "Your last change isn't saved, so the view wasn't changed.";

async function choose(button) {
  const { homePage, view } = button.dataset;
  const body = new URLSearchParams({ view });
  const options = { method: "POST", body };
  try {
    const { status, text } = await ask(
      `${homePage}/view`,
      LONGEST_WAIT,
      options,
    );
    if (status >= 500) throw new Error("No answer");
    if (status < 400) location.assign(homePage);
    else say(JSON.parse(text).problem, LONG_ENOUGH_TO_READ);
  } catch {
    say(OUT_OF_REACH, LONG_ENOUGH_TO_READ);
  }
}

export function offerBothViews(isReadyToLeave = () => true) {
  document.addEventListener("click", async ({ target }) => {
    const button = target.closest("button[data-view]");
    if (!button || button.ariaPressed === "true") return;
    if (await isReadyToLeave()) choose(button);
    else say(NOT_SAVED, LONG_ENOUGH_TO_READ);
  });
}
