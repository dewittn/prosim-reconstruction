import { ask } from "./asking.js";
import { toSay } from "./language.js";
import { openAgain } from "./reopening.js";
import { announce } from "./saying.js";

const LONGEST_WAIT = 15000;
const LONG_ENOUGH_TO_READ = 6000;
const OUT_OF_REACH = {
  view: toSay(
    "The site can't be reached, so the view wasn't changed. Press it again.",
  ),
  language: toSay(
    "The site can't be reached, so the language wasn't changed. Press it again.",
  ),
};
const NOT_SAVED = {
  view: toSay("Your last change isn't saved, so the view wasn't changed."),
  language: toSay(
    "Your last change isn't saved, so the language wasn't changed.",
  ),
};

export const notSaved = (what) => NOT_SAVED[what].said();

function readButton(button) {
  const { homePage, here, view, language } = button.dataset;
  return view
    ? { what: "view", address: `${homePage}/view`, choice: view, here }
    : { what: "language", address: language, choice: button.value, here };
}

async function choose({ what, address, choice, here }, whyNotYet) {
  const body = new URLSearchParams({ [what]: choice });
  const options = { method: "POST", body };
  try {
    const { status, text } = await ask(address, LONGEST_WAIT, options);
    if (status >= 500) throw new Error("No answer");
    const problem =
      status < 400 ? await whyNotYet(what) : JSON.parse(text).problem;
    if (problem) announce(problem, LONG_ENOUGH_TO_READ);
    else openAgain(here);
  } catch {
    announce(OUT_OF_REACH[what].said(), LONG_ENOUGH_TO_READ);
  }
}

export function offerBothViews(whyNotYet = () => "") {
  document.addEventListener("click", async (event) => {
    const button = event.target.closest(
      "button[data-view], button[data-language]",
    );
    if (!button) return;
    event.preventDefault();
    button.closest("[popover]")?.hidePopover();
    if (button.ariaPressed === "true" || button.ariaCurrent === "true") return;
    const asked = readButton(button);
    const problem = await whyNotYet(asked.what);
    if (problem) announce(problem, LONG_ENOUGH_TO_READ);
    else choose(asked, whyNotYet);
  });
}
