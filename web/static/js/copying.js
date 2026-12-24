const SHORT_WAIT = 2600;
const LONG_WAIT = 8000;
const message = document.querySelector("[data-message]");
let hiding;

export function say(text, wait = SHORT_WAIT) {
  clearTimeout(hiding);
  message.textContent = text;
  message.classList.add("on");
  hiding = setTimeout(() => {
    message.classList.remove("on");
    message.textContent = "";
  }, wait);
}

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
    say(done);
    return true;
  } catch {
    select(element);
    say(
      "Your browser didn't allow copying. The text is selected, so copy it yourself.",
      LONG_WAIT,
    );
    return false;
  }
}
