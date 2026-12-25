import { ask } from "./asking.js";

const LONGEST_WAIT = 8000;
const PAUSE = 120;
const PAUSE_OVER_A_MACHINE = 80;
const MILLISECONDS_BEFORE_TRYING_AGAIN = 4000;
const SITE_TROUBLE = 500;
const MISTAKES_FOUND = 422;

export function followForecast({ address, readPlan, onNews }) {
  let isAsking = false;
  let isWanted = false;
  let timer;

  function wait(pause) {
    clearTimeout(timer);
    timer = setTimeout(askNow, pause);
  }

  async function askNow() {
    if (isAsking) return;
    isAsking = true;
    isWanted = false;
    let news;
    try {
      const body = new URLSearchParams(readPlan());
      const options = { method: "POST", body };
      const { status, text } = await ask(address, LONGEST_WAIT, options);
      if (status >= SITE_TROUBLE) throw new Error("No answer");
      const answer = JSON.parse(text);
      if (status === MISTAKES_FOUND) news = { mistakes: answer.mistakes };
      else if (status < 400) news = { forecast: answer };
      else news = { problem: answer.problem };
    } catch {
      news = { isWaiting: true };
    }
    isAsking = false;
    if (news.isWaiting) wait(MILLISECONDS_BEFORE_TRYING_AGAIN);
    else if (isWanted) wait(0);
    if (!isWanted || news.isWaiting) onNews(news);
  }

  return function refresh() {
    isWanted = true;
    if (!isAsking) wait(PAUSE);
  };
}

export function tryPlans({ address, onAnswer }) {
  let timer;
  let asking;

  function stop() {
    clearTimeout(timer);
    asking?.abort();
    asking = null;
  }

  async function askNow(plan, place) {
    const mine = new AbortController();
    asking = mine;
    const { signal } = mine;
    const body = new URLSearchParams(plan);
    let forecast = null;
    try {
      const options = { method: "POST", body, signal };
      const { status, text } = await ask(address, LONGEST_WAIT, options);
      if (status < 400) forecast = JSON.parse(text);
    } catch (problem) {
      console.debug("This trade couldn't be worked out.", problem);
    }
    if (asking === mine && forecast) onAnswer(place, forecast);
  }

  function ofPlan(plan, place) {
    stop();
    timer = setTimeout(() => askNow(plan, place), PAUSE_OVER_A_MACHINE);
  }

  return { ask: ofPlan, stop };
}
