import { say } from "./language.js";
import { announce } from "./saying.js";

const LONG_WAIT = 8000;

function select(element) {
  element.hidden = false;
  if (element.matches("textarea")) {
    element.focus();
    element.select();
  } else {
    getSelection().selectAllChildren(element);
  }
}

export async function copy(text, element, done) {
  if (element.matches("textarea")) element.value = text;
  try {
    await navigator.clipboard.writeText(text);
    announce(done);
    return true;
  } catch {
    select(element);
    announce(
      say(
        "Your browser didn't allow copying. The text is selected, so copy it yourself.",
      ),
      LONG_WAIT,
    );
    return false;
  }
}
