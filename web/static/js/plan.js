import { ask, pageFrom } from "./asking.js";

const PAUSE_WHILE_TYPING = 1000;
const MILLISECONDS_BETWEEN_LOOKS = 4000;
const LONGEST_WAIT = 15000;
const OUT_OF_REACH =
  "Not saved yet. The site can't be reached, so keep this page open. It tries again by itself.";
const form = document.querySelector("[data-plan]");
const state = document.querySelector("[data-save-state]");

function typed() {
  const fields = new URLSearchParams(new FormData(form));
  fields.delete("based_on");
  return fields.toString();
}

let saved = typed();
let isKept = "saved" in form.dataset;
let unanswered = null;
let refused = null;
let closed = "";
let waitsForPress = "waits" in form.dataset;
let saving = null;
let pause;
let isLeaving = false;

function tell(text) {
  if (state.textContent !== text) state.textContent = text;
}

const problemOn = (page) =>
  page.querySelector("[role=alert]")?.textContent.replace(/\s+/g, " ").trim();

const isUnsaved = () => unanswered !== null || typed() !== saved;
const canSave = () => !closed && !waitsForPress && typed() !== refused;

async function post(work) {
  const body = new URLSearchParams(work);
  body.set("based_on", form.elements.based_on.value);
  body.set("do", "save");
  const { text } = await ask(form.action, LONGEST_WAIT, {
    method: "POST",
    body,
    keepalive: true,
  });
  return pageFrom(text);
}

function readAnswer(page, work) {
  const next = page.querySelector("[data-plan]");
  const problem = problemOn(page);
  if (!next && !problem) throw new Error("Another page");
  unanswered = null;
  if (!next) {
    closed = problem;
    return;
  }
  form.elements.based_on.value = next.elements.based_on.value;
  waitsForPress = "waits" in next.dataset;
  if ("saved" in next.dataset) {
    saved = work;
    isKept = true;
  } else {
    refused = work;
  }
  if (problem) tell(problem);
}

async function saveAll() {
  while (isUnsaved() && canSave()) {
    const work = unanswered ?? typed();
    unanswered = work;
    try {
      readAnswer(await post(work), work);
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
  if (document.visibilityState !== "visible" || isLeaving) return;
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

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (isLeaving) return;
  isLeaving = true;
  const { submitter } = event;
  const wasWaiting = waitsForPress;
  const mayGo = wasWaiting || typed() === refused || (await save());
  if (!mayGo) {
    isLeaving = false;
    return;
  }
  const choice = document.createElement("input");
  choice.type = "hidden";
  choice.name = submitter.name;
  choice.value = submitter.value;
  form.append(choice);
  form.submit();
});

setInterval(look, MILLISECONDS_BETWEEN_LOOKS);
