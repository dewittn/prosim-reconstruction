import "./charts.js";
import { copy } from "./copying.js";
import { sentIn, typedIn } from "./form-values.js";
import { say, toSay } from "./language.js";
import { fullLink, linkList } from "./links.js";
import { beforeEachChange, keepCurrent, visit } from "./live.js";
import { copyReminder, markReminded } from "./reminders.js";
import { carryTyping } from "./reopening.js";
import { keepSaying } from "./saying.js";
import { fillTimeZone } from "./time-zone.js";

const PAUSE_WHILE_TYPING = 900;
const COULD_NOT_REACH = toSay(
  "The page couldn't be reached. Check your connection and try again.",
);
const NOT_SAVED = toSay(
  "That choice wasn't saved, because the page couldn't be reached. Check your connection and pick it again.",
);
const NO_WHOLE_TIME = toSay("Not saved yet. Fill in the whole time.");
const { tab } = document.querySelector("main").dataset;

function writeFullLinks(page) {
  for (const link of page.querySelectorAll("[data-link]")) {
    link.textContent = fullLink(location.origin, link.dataset.link);
  }
}

function copyEveryLink() {
  const students = [...document.querySelectorAll("[data-student]")];
  const list = linkList(
    students.map((link) => ({
      name: link.dataset.student,
      link: link.textContent,
    })),
  );
  const box = document.querySelector("[data-every-link]");
  copy(list, box, say("Every name and link is copied."));
}

async function show(address, options) {
  try {
    await visit(address, options);
    return true;
  } catch {
    keepSaying(COULD_NOT_REACH.said());
    return false;
  }
}

async function follow(link) {
  await show(link.href);
  const { hash } = new URL(link.href);
  const target = hash && document.getElementById(hash.slice(1));
  if (target) target.scrollIntoView({ block: "nearest" });
}

const typing = new Map();

const sayBeside = (form, text) => {
  form.querySelector(".saved").textContent = text;
};

async function save(form) {
  clearTimeout(typing.get(form));
  typing.delete(form);
  if (!form.checkValidity()) {
    sayBeside(form, NO_WHOLE_TIME.said());
    return;
  }
  const body = new URLSearchParams(new FormData(form));
  if (await show(form.action, { method: "POST", body })) return;
  form.reset();
  fillTimeZone();
  keepSaying(NOT_SAVED.said());
}

function saveSoon(form) {
  clearTimeout(typing.get(form));
  typing.set(
    form,
    setTimeout(() => save(form), PAUSE_WHILE_TYPING),
  );
}

function openAsModal(dialog) {
  if (dialog.matches(":modal")) return;
  dialog.close();
  dialog.showModal();
}

document.addEventListener("click", (event) => {
  const button = event.target.closest(
    "[data-copy], [data-copy-every-link], [data-remind], [data-swap]",
  );
  if (!button) return;
  const { copy: source, done, remind } = button.dataset;
  if (source) {
    const link = document.getElementById(source);
    copy(link.textContent, link, done);
  } else if (remind) {
    copyReminder(button);
  } else if ("copyEveryLink" in button.dataset) {
    copyEveryLink();
  } else if (!event.metaKey && !event.ctrlKey && !event.shiftKey) {
    event.preventDefault();
    follow(button);
  }
});

document.addEventListener("submit", (event) => {
  const form = event.target;
  const question = document.getElementById("missing-plans");
  if ("runs" in form.dataset && question) {
    event.preventDefault();
    openAsModal(question);
  } else if ("saves" in form.dataset) {
    event.preventDefault();
    save(form);
  }
});

document.addEventListener("change", (event) => {
  const { form, name, type } = event.target;
  if (!form || !("saves" in form.dataset)) return;
  if (name === "weekday" || name === "time") {
    form.elements.due.value = "weekly";
  }
  sayBeside(form, "");
  if (type === "time") saveSoon(form);
  else save(form);
});

document.addEventListener("focusout", (event) => {
  const { form } = event.target;
  if (typing.has(form)) save(form);
});

if (!("commandForElement" in HTMLButtonElement.prototype)) {
  document.addEventListener("click", (event) => {
    const button = event.target.closest("[commandfor]");
    if (button)
      openAsModal(document.getElementById(button.getAttribute("commandfor")));
  });
}

carryTyping(() => document.getElementById("students"));

const address = new URL(location);
if (address.searchParams.has("just")) {
  address.searchParams.delete("just");
  history.replaceState(null, "", address);
}
const asked = document.querySelector("#missing-plans[open]");
if (asked) openAsModal(asked);

writeFullLinks(document);
markReminded(document);
beforeEachChange(writeFullLinks);
beforeEachChange(markReminded);
if (tab !== "rules") keepCurrent();
for (const form of document.querySelectorAll("[data-saves]")) {
  if (typedIn(form, "time_zone") !== sentIn(form, "time_zone")) save(form);
}
document.documentElement.classList.add("listening");
