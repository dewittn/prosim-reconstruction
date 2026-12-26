import { ask, pageFrom } from "./asking.js";
import { isOtherLanguage, toSay } from "./language.js";
import { merge } from "./merge.js";
import { drawPictures } from "./pictures.js";
import { reopen } from "./reopening.js";
import { keepSaying, stopSaying } from "./saying.js";

const MILLISECONDS_BETWEEN_LOOKS = 4000;
const LONGEST_LOOK = 8000;
const LONGEST_PRESS = 30000;
const LOOKS_BEFORE_SAYING = 3;
const OUT_OF_REACH = toSay(
  "The site can't be reached, so this page may be out of date. It will catch up by itself.",
);
const PARTS = [".hud", ".s-head", "main"].filter((part) =>
  document.querySelector(part),
);
const readers = [];
const followers = [];
let work = Promise.resolve();
let isBusy = false;
let looking = null;
let looksLost = 0;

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

async function fetchPage(address, limit, options) {
  const found = await ask(address, limit, options);
  const page = pageFrom(found.text);
  if (!page.querySelector("main[data-tab]")) throw new Error("Another page");
  return { page, address: found.address };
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

const tabOf = (page) => page.querySelector("main").dataset.tab;
const weekOf = (page) => page.querySelector("main").dataset.week;

const languageOf = (page) => page.documentElement.dataset.language;

const reopensInItsLanguage = async ({ page, address }) =>
  isOtherLanguage(languageOf(page)) && (await reopen(address));

function show(page) {
  for (const prepare of readers) prepare(page);
  if (weekOf(page) !== weekOf(document)) {
    for (const old of document.querySelectorAll('[data-keep="week"]')) {
      old.remove();
    }
  }
  keepFocus(() => {
    for (const part of PARTS) {
      merge(document.querySelector(part), page.querySelector(part));
    }
  });
  drawPictures();
  for (const follow of followers) follow();
}

function noteReached() {
  stopSaying();
  looksLost = 0;
}

function noteLost() {
  looksLost += 1;
  if (looksLost === LOOKS_BEFORE_SAYING) keepSaying(OUT_OF_REACH.said());
}

export function visit(address, options) {
  looking?.abort();
  looking = null;
  stopSaying();
  return inTurn(async () => {
    const found = await fetchPage(address, LONGEST_PRESS, options);
    noteReached();
    if (tabOf(found.page) !== tabOf(document)) {
      location.assign(found.address);
      return;
    }
    if (await reopensInItsLanguage(found)) return;
    show(found.page);
    history.replaceState(null, "", found.address);
  });
}

async function hasNews(news, signal) {
  if (!news) return true;
  const { text } = await ask(news.address, LONGEST_LOOK, { signal });
  return news.isNew(text);
}

async function look(news) {
  if (document.visibilityState !== "visible" || isBusy) return;
  const address = location.href.split("#")[0];
  const mine = new AbortController();
  const { signal } = mine;
  looking = mine;
  try {
    await inTurn(async () => {
      if (await hasNews(news, signal)) {
        const found = await fetchPage(address, LONGEST_LOOK, { signal });
        if (tabOf(found.page) !== tabOf(document)) location.assign(address);
        else if (!(await reopensInItsLanguage(found))) show(found.page);
      }
      noteReached();
    });
  } catch (problem) {
    if (looking !== mine) return;
    console.debug("The page couldn't be brought up to date.", problem);
    noteLost();
  }
}

export function keepCurrent(news) {
  const lookNow = () => look(news);
  setInterval(lookNow, MILLISECONDS_BETWEEN_LOOKS);
  document.addEventListener("visibilitychange", lookNow);
  document.addEventListener(
    "close",
    ({ target }) => {
      if ("gone" in target.dataset) target.remove();
      lookNow();
    },
    true,
  );
}
