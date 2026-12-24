import { merge } from "./merge.js";
import { drawPictures } from "./pictures.js";

const MILLISECONDS_BETWEEN_LOOKS = 4000;
const PARTS = [".hud", "main"];
const readers = [];
const followers = [];
let work = Promise.resolve();
let isBusy = false;

export const beforeEachChange = (prepare) => readers.push(prepare);
export const afterEachChange = (follow) => followers.push(follow);

function inTurn(task) {
  const mine = work.then(async () => {
    isBusy = true;
    try {
      return await task();
    } finally {
      isBusy = false;
    }
  });
  work = mine.catch(() => {});
  return mine;
}

async function fetchPage(address, options) {
  const answer = await fetch(address, { cache: "no-store", ...options });
  const text = await answer.text();
  const page = new DOMParser().parseFromString(text, "text/html");
  if (!page.querySelector("main[data-tab]")) throw new Error("Another page");
  return { page, address: answer.url };
}

function keepFocus(change) {
  const focused = document.activeElement;
  change();
  if (document.activeElement === focused) return;
  const again = focused.isConnected
    ? focused
    : document.getElementById(focused.id);
  const target = again ?? document.querySelector("[data-home]");
  target.focus({ preventScroll: true });
}

function show(page) {
  for (const prepare of readers) prepare(page);
  keepFocus(() => {
    for (const part of PARTS) {
      merge(document.querySelector(part), page.querySelector(part));
    }
  });
  drawPictures();
  for (const follow of followers) follow();
}

const tabOf = (page) => page.querySelector("main").dataset.tab;

export function visit(address, options) {
  return inTurn(async () => {
    const found = await fetchPage(address, options);
    if (tabOf(found.page) !== tabOf(document)) {
      location.assign(found.address);
      return;
    }
    show(found.page);
    history.replaceState(null, "", found.address);
  });
}

async function look() {
  if (document.visibilityState !== "visible" || isBusy) return;
  const address = location.href.split("#")[0];
  try {
    await inTurn(async () => {
      const found = await fetchPage(address);
      if (address !== location.href.split("#")[0]) return;
      if (tabOf(found.page) === tabOf(document)) show(found.page);
      else location.assign(found.address);
    });
  } catch (problem) {
    console.debug("The page couldn't be brought up to date.", problem);
  }
}

export function keepCurrent() {
  setInterval(look, MILLISECONDS_BETWEEN_LOOKS);
  document.addEventListener("visibilitychange", look);
  document.addEventListener("close", look, true);
}
