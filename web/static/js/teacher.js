import { describeVisit, fullLink, linkList } from "./links.js";

const SHORT_WAIT = 2600;
const LONG_WAIT = 8000;
const message = document.querySelector("[data-message]");
const everyLink = document.querySelector("[data-every-link]");
let hiding;

function say(text, wait) {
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

async function copy(text, element, done) {
  try {
    await navigator.clipboard.writeText(text);
    say(done, SHORT_WAIT);
  } catch {
    select(element);
    say(
      "Your browser didn't allow copying. The text is selected, so copy it yourself.",
      LONG_WAIT,
    );
  }
}

function studentLinks() {
  return [...document.querySelectorAll("[data-student]")].map((link) => ({
    name: link.dataset.student,
    link: link.textContent,
  }));
}

function copyEveryLink() {
  everyLink.value = linkList(studentLinks());
  copy(everyLink.value, everyLink, "Every name and link is copied.");
}

for (const link of document.querySelectorAll("[data-link]")) {
  link.textContent = fullLink(location.origin, link.dataset.link);
}
for (const time of document.querySelectorAll("time")) {
  time.textContent = describeVisit(new Date(time.dateTime), new Date());
}
for (const button of document.querySelectorAll("[data-copy]")) {
  const link = document.getElementById(button.dataset.copy);
  button.hidden = false;
  button.addEventListener("click", () =>
    copy(link.textContent, link, button.dataset.done),
  );
}
for (const button of document.querySelectorAll("[data-copy-every-link]")) {
  button.hidden = false;
  button.addEventListener("click", copyEveryLink);
}
if (!("commandForElement" in HTMLButtonElement.prototype)) {
  for (const button of document.querySelectorAll("[commandfor]")) {
    const dialog = document.getElementById(button.getAttribute("commandfor"));
    button.addEventListener("click", () => dialog.showModal());
  }
}
