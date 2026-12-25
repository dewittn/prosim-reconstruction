import { ask } from "./asking.js";
import { say } from "./saying.js";

const LONGEST_WAIT = 15000;
const LONG_ENOUGH_TO_READ = 6000;
const OUT_OF_REACH =
  "The site can't be reached, so the view wasn't changed. Press it again.";
export const NOT_SAVED =
  "Your last change isn't saved, so the view wasn't changed.";

async function choose(button, whyNotYet) {
  const { homePage, here, view } = button.dataset;
  const body = new URLSearchParams({ view });
  const options = { method: "POST", body };
  try {
    const { status, text } = await ask(
      `${homePage}/view`,
      LONGEST_WAIT,
      options,
    );
    if (status >= 500) throw new Error("No answer");
    const problem = status < 400 ? await whyNotYet() : JSON.parse(text).problem;
    if (problem) say(problem, LONG_ENOUGH_TO_READ);
    else location.assign(here);
  } catch {
    say(OUT_OF_REACH, LONG_ENOUGH_TO_READ);
  }
}

export function offerBothViews(whyNotYet = () => "") {
  document.addEventListener("click", async ({ target }) => {
    const button = target.closest("button[data-view]");
    if (!button || button.ariaPressed === "true") return;
    const problem = await whyNotYet();
    if (problem) say(problem, LONG_ENOUGH_TO_READ);
    else choose(button, whyNotYet);
  });
}
