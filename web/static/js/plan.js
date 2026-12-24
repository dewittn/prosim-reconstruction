import { ask, pageFrom } from "./asking.js";
import { sentIn, typedIn } from "./form-values.js";

const PAUSE_WHILE_TYPING = 1000;
const MILLISECONDS_BETWEEN_LOOKS = 4000;
const LONGEST_WAIT = 15000;
const OUT_OF_REACH =
  "Not saved yet. The site can't be reached, so keep this page open. It tries again by itself.";
const NO_ANSWER =
  "The site didn't answer, so this plan may not be sent yet. Press Send again.";
const form = document.querySelector("[data-plan]");
const state = document.querySelector("[data-save-state]");

const typed = () => typedIn(form, "based_on");

let saved = sentIn(form, "based_on");
let isKept = "saved" in form.dataset;
let unanswered = null;
let refused = null;
let closed = "";
let waitsForPress = "waits" in form.dataset;
let saving = null;
let pause;
let isSending = false;
let presses = Promise.resolve();
let nextPage = null;

function tell(text) {
  if (state.textContent !== text) state.textContent = text;
}

const problemOn = (page) =>
  page.querySelector("[role=alert]")?.textContent.replace(/\s+/g, " ").trim();

const isUnsaved = () => unanswered !== null || typed() !== saved;
const canSave = () => !closed && !waitsForPress && typed() !== refused;

function post(work, what) {
  const body = new URLSearchParams(work);
  body.set("based_on", form.elements.based_on.value);
  body.set("do", what);
  return ask(form.action, LONGEST_WAIT, {
    method: "POST",
    body,
    keepalive: what === "save",
  });
}

function readAnswer(page, work) {
  const next = page.querySelector("[data-plan]");
  const problem = problemOn(page);
  if (!next && !problem) throw new Error("Another page");
  unanswered = null;
  if (page.querySelector("[data-too-much]")) {
    refused = work;
    saved = null;
    tell(problem);
    return;
  }
  if (!next) {
    closed = problem;
    return;
  }
  form.elements.based_on.value = next.elements.based_on.value;
  waitsForPress = "waits" in next.dataset;
  if ("saved" in next.dataset) {
    saved = work;
    isKept = true;
    document.getElementById("plan-problem")?.remove();
  } else {
    refused = work;
    saved = null;
  }
  if (problem) tell(problem);
}

async function saveAll() {
  while (isUnsaved() && canSave()) {
    const work = unanswered ?? typed();
    unanswered = work;
    try {
      readAnswer(pageFrom((await post(work, "save")).text), work);
    } catch {
      tell(OUT_OF_REACH);
      return false;
    }
  }
  if (closed) tell(closed);
  else if (isKept && !isUnsaved()) tell("Saved.");
  return !isUnsaved();
}

function save() {
  clearTimeout(pause);
  saving ??= saveAll().finally(() => {
    saving = null;
  });
  return saving;
}

async function look() {
  if (document.visibilityState !== "visible" || isSending) return;
  try {
    const { text } = await ask(form.dataset.news, LONGEST_WAIT);
    const { plan } = JSON.parse(text);
    if (closed && !plan) tell("");
    closed = plan;
    if (closed) tell(closed);
  } catch (problem) {
    console.debug("The week couldn't be checked.", problem);
  }
  if (isUnsaved()) save();
}

form.addEventListener("input", () => {
  if (!canSave()) return;
  tell("");
  clearTimeout(pause);
  pause = setTimeout(save, PAUSE_WHILE_TYPING);
});
form.addEventListener("change", save);
addEventListener("pagehide", save);
addEventListener("pageshow", (event) => {
  if (event.persisted) location.reload();
});

const isRefused = () => waitsForPress || typed() === refused;

async function saveNow(isPressedAgain) {
  const isSaved = await saving;
  if (!isPressedAgain && (isSaved === false || isRefused())) return false;
  waitsForPress = false;
  refused = null;
  unanswered ??= typed();
  return save();
}

function sendTheOldWay() {
  const choice = document.createElement("input");
  choice.type = "hidden";
  choice.name = "do";
  choice.value = "send";
  form.append(choice);
  form.submit();
  choice.remove();
}

async function send(isPressedAgain) {
  if (!nextPage) {
    if (!(await saveNow(isPressedAgain))) return;
    try {
      const { address } = await post(typed(), "send");
      if (address === form.action) {
        sendTheOldWay();
        return;
      }
      nextPage = address;
    } catch {
      tell(NO_ANSWER);
      return;
    }
  }
  location.assign(nextPage);
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const isPressedAgain = isRefused();
  if (event.submitter?.value !== "send") {
    presses = presses.then(() => saveNow(isPressedAgain));
  } else if (!isSending) {
    isSending = true;
    presses = presses
      .then(() => send(isPressedAgain))
      .finally(() => {
        isSending = false;
      });
  }
});

if (typed() !== saved) {
  tell("");
  save();
}
setInterval(look, MILLISECONDS_BETWEEN_LOOKS);
document.documentElement.classList.add("listening");
