import { ask, pageFrom } from "./asking.js";
import { sentIn, typedIn } from "./form-values.js";
import { isOtherLanguage, say, toSay } from "./language.js";
import { merge } from "./merge.js";
import { reopen } from "./reopening.js";

const PAUSE_WHILE_TYPING = 1000;
const MILLISECONDS_BETWEEN_LOOKS = 4000;
const LONGEST_WAIT = 15000;
const OUT_OF_REACH = toSay(
  "Not saved yet. The site can't be reached, so keep this page open. It tries again by itself.",
);
const NO_ANSWER = toSay(
  "The site didn't answer, so this plan may not be sent yet. Press the button again.",
);
const CLOSED = toSay("This week can't be changed from here any more.");
const SEE_IT_NOW = toSay("See this page as it is now");
const AROUND_THE_SHEET = [".s-head", ".hud", "[data-status]"];
const form = document.querySelector("[data-plan]");
const state = document.querySelector("[data-save-state]");

const savedWords = form.dataset.savedWords ?? say("Saved.");

const typed = () => typedIn(form, "based_on");

let saved = "chosen" in form.dataset ? null : sentIn(form, "based_on");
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
let savesSeen = 0;
let otherWork = { isUnsaved: () => false, isReadyToSend: () => true };

function tell(text, link = "") {
  if (state.textContent === [text, link].filter(Boolean).join(" ")) return;
  state.replaceChildren(text);
  if (!link) return;
  const toThePlan = document.createElement("a");
  toThePlan.href = form.dataset.homePage;
  toThePlan.textContent = link;
  state.append(" ", toThePlan);
}

const tellClosed = () => tell(closed, SEE_IT_NOW.said());
const overtake = () => form.dispatchEvent(new Event("overtaken"));

function noteSaves(count) {
  if (saving || unanswered !== null || count <= savesSeen) return;
  if (count > Number(form.elements.based_on.value)) overtake();
  savesSeen = count;
}

function problemOn(page) {
  const alert = page.querySelector("[role=alert]");
  if (!alert) return null;
  const link = alert.querySelector("a");
  link?.remove();
  const text = alert.textContent.replace(/\s+/g, " ").trim();
  return { text, link: link?.textContent };
}

const isUnsaved = () => unanswered !== null || typed() !== saved;
const hasOwnWork = () => isUnsaved() || waitsForPress;

export function alsoKeep(work) {
  otherWork = work;
}
const canSave = () => !closed && !waitsForPress && typed() !== refused;

function post(work, what) {
  const body = new URLSearchParams(work);
  body.set("based_on", form.elements.based_on.value);
  body.set("do", what);
  body.set("view", form.dataset.view);
  return ask(form.action, LONGEST_WAIT, {
    method: "POST",
    body,
    keepalive: what === "save",
  });
}

function readAnswer(page, work) {
  const next = page.querySelector("[data-plan]");
  const problem = problemOn(page);
  if (page.querySelector("[data-closed]")) {
    unanswered = null;
    closed = problem.text;
    return;
  }
  const isOpen = next?.elements.week.value === form.elements.week.value;
  if (page.querySelector("[data-locked]") || (next && !isOpen)) {
    unanswered = null;
    saved = work;
    closed = CLOSED.said();
    return;
  }
  if (!next && !problem) throw new Error("Another page");
  unanswered = null;
  if (page.querySelector("[data-too-much]")) {
    refused = work;
    saved = null;
    tell(problem.text, problem.link);
    return;
  }
  form.elements.based_on.value = next.elements.based_on.value;
  waitsForPress = "waits" in next.dataset;
  if (waitsForPress) overtake();
  if ("saved" in next.dataset) {
    saved = work;
    isKept = true;
    document.getElementById("plan-problem")?.remove();
  } else {
    refused = work;
    saved = null;
  }
  if (problem) tell(problem.text, problem.link);
}

async function saveAll() {
  while (isUnsaved() && canSave()) {
    const work = unanswered ?? typed();
    unanswered = work;
    try {
      readAnswer(pageFrom((await post(work, "save")).text), work);
    } catch {
      tell(OUT_OF_REACH.said());
      return false;
    }
  }
  if (closed) tellClosed();
  else if (isKept && !isUnsaved()) tell(savedWords);
  return !isUnsaved();
}

function save() {
  clearTimeout(pause);
  saving ??= saveAll().finally(() => {
    saving = null;
  });
  return saving;
}

async function catchUp() {
  const { homePage, view } = form.dataset;
  const { text } = await ask(`${homePage}?view=${view}`, LONGEST_WAIT);
  const page = pageFrom(text);
  const next = page.querySelector("[data-plan]");
  if (!next) return;
  for (const part of AROUND_THE_SHEET) {
    const old = document.querySelector(part);
    const found = page.querySelector(part);
    if (old && found) merge(old, found);
  }
  form.dataset.mark = next.dataset.mark;
}

async function look() {
  if (document.visibilityState !== "visible" || isSending) return;
  try {
    const { text } = await ask(form.dataset.news, LONGEST_WAIT);
    const { plan, plant, saves, language } = JSON.parse(text);
    const { homePage } = form.dataset;
    if (isOtherLanguage(language) && (await reopen(homePage))) return;
    noteSaves(Number(saves));
    if (closed && !plan) tell("");
    closed = plan;
    if (closed) overtake();
    if (closed && !hasOwnWork() && !otherWork.isUnsaved()) {
      location.replace(homePage);
      return;
    }
    if (closed) tellClosed();
    else if (plant !== form.dataset.mark) await catchUp();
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

export function saveBeforeLeaving() {
  if (!hasOwnWork()) return true;
  presses = presses.then(() => saveNow(false));
  return presses;
}

async function send(isPressedAgain) {
  if (!(await otherWork.isReadyToSend())) return;
  if (!nextPage) {
    if (!(await saveNow(isPressedAgain))) return;
    try {
      const work = typed();
      const { address, text } = await post(work, "send");
      if (address === form.action) {
        readAnswer(pageFrom(text), work);
        if (closed) tellClosed();
        return;
      }
      if (new URL(address).searchParams.has("check")) {
        location.assign(address);
        return;
      }
      nextPage = address;
    } catch {
      tell(NO_ANSWER.said());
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
