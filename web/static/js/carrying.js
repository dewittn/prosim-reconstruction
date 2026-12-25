import {
  change,
  draw,
  floor,
  note,
  readPage,
  repaint,
  shownBy,
  speak,
  stillness,
  viewPage,
  write,
} from "./floor-page.js";
import { emptyHand, moveHand, tagHand, takeInHand } from "./held-worker.js";
import { startHop } from "./hop.js";
import { isNew, placeName } from "./plan-view.js";
import {
  saidOfDrop,
  saidOfOutput,
  saidOfTrade,
  tradeTag,
} from "./trade-words.js";
import {
  GATE,
  changesFor,
  memoriesThatHold,
  memoriesToKeep,
  placeOf,
  whatTheyReplaced,
  whoIsMoved,
  worksAt,
} from "./trades.js";

const NO_TRIALS = { ask() {}, stop() {} };
let hand = null;
let whoTheyReplaced;
let trials = NO_TRIALS;

const nameOf = (number) => floor.workers[number].name;
export const heldBy = () => hand?.mode ?? "";
export const comesFrom = () => hand?.from ?? 0;

export function useTrials(asker) {
  trials = asker;
}

const placeForMemories = () =>
  `hired ${location.pathname} ${readPage().values.week}`;

export function rememberHires() {
  const kept = JSON.parse(sessionStorage.getItem(placeForMemories()) ?? "[]");
  whoTheyReplaced = memoriesThatHold(kept, readPage());
}

function keepMemories() {
  const kept = memoriesToKeep(whoTheyReplaced, readPage());
  sessionStorage.setItem(placeForMemories(), JSON.stringify(kept));
}

export function lift({ worker, mode, hasFist, x, y }) {
  const before = readPage();
  const from = placeOf(before, worker);
  hand = { worker, from, to: null, mode, hasFist, before, answers: new Map() };
  takeInHand(hand);
  moveHand({ x, y }, hand);
  if (from) note({ selection: { machine: from } });
  const isWorking = worksAt(before.stations, worker) > 0;
  const place = isWorking ? placeName(from) : "the gate";
  hand.opening = `${nameOf(worker)} picked up from ${place}. Choose ${isWorking ? "another" : "a"} machine, or press Escape to put them back.`;
  speak(hand.opening);
  change({ hand });
}

export function carryTo(point, { hasFist, kick }) {
  hand.hasFist = hasFist;
  moveHand(point, hand, stillness.matches ? 0 : kick);
}

function showTag() {
  const { before } = hand;
  if (!hand.trial || !before.showsForecasts) return tagHand("");
  tagHand(tradeTag(readPage(), viewPage(), hand));
}

export function canDropAt(place) {
  if (place !== GATE) return true;
  return worksAt(hand.before.stations, hand.worker) > 0;
}

export function hover(place) {
  if (hand.to === place) return;
  const { before, worker, answers, mode } = hand;
  const remembered = whoTheyReplaced.get(worker);
  hand.to = place;
  hand.changes = place ? changesFor(before, worker, place, remembered) : {};
  const isTrade = Object.keys(hand.changes).length > 0;
  hand.trial = isTrade ? { ...before.values, ...hand.changes } : null;
  hand.forecast = answers.get(place) ?? null;
  trials.stop();
  if (isTrade && !hand.forecast) trials.ask(hand.trial, place);
  draw();
  showTag();
  if (isTrade && before.showsForecasts && mode === "button") {
    const after = viewPage();
    const told = [hand.opening, saidOfTrade(before, after, hand)];
    told.push(saidOfOutput(readPage(), after, hand));
    speak(told.filter(Boolean).join(" "));
  }
  hand.opening = "";
}

export function noteTrial(place, forecast) {
  if (hand?.to !== place) return;
  hand.answers.set(place, forecast);
  hand.forecast = forecast;
  draw();
  showTag();
  if (hand.mode === "button") {
    speak(saidOfOutput(readPage(), viewPage(), hand));
  }
}

export function askInHandAgain() {
  if (!hand) return;
  hand.answers.clear();
  hand.forecast = null;
  trials.stop();
  if (hand.trial) trials.ask(hand.trial, hand.to);
  draw();
  showTag();
}

export function noteForecast() {
  if (hand) showTag();
}

function letGo() {
  const mine = hand;
  trials.stop();
  emptyHand();
  hand = null;
  note({ hand: null });
  return mine;
}

export function release() {
  const mine = letGo();
  const selection = shownBy(mine);
  if (selection) note({ selection });
  speak(`${nameOf(mine.worker)} is back where they were.`);
}

export function putBack({ isStaying } = {}) {
  if (isStaying) release();
  else speak(`${nameOf(letGo().worker)} is back where they were.`);
  draw();
}

function rememberWhoWasReplaced(before, after, { worker, to }) {
  if (to === GATE) {
    whoTheyReplaced.delete(worker);
    return;
  }
  const isHired =
    isNew(floor.workers[worker]) &&
    !worksAt(before.stations, worker) &&
    worksAt(after.stations, worker);
  if (!isHired) return;
  whoTheyReplaced.set(worker, whatTheyReplaced(before, to, whoTheyReplaced));
}

function settle(before, after, { worker, to }) {
  if (stillness.matches) return;
  const moved = whoIsMoved(before, after, worker);
  const isFromHere = ({ from }) => from === (to === GATE ? 0 : to);
  const other = moved.find(isFromHere);
  const hop = other && { worker: other.number, to: other.to || GATE };
  startHop({ from: to, ...hop }, performance.now());
  repaint();
}

function carryOut(mine, after) {
  const { before, changes, to, forecast } = mine;
  rememberWhoWasReplaced(before, after, mine);
  const selection = to === GATE ? { room: GATE } : { machine: to };
  note({ selection, ...(forecast && { forecast }) });
  write(changes, true);
  keepMemories();
  speak(saidOfDrop(before, after, mine));
  settle(before, after, mine);
}

export function drop() {
  if (!hand.trial) return putBack();
  const after = viewPage();
  carryOut(letGo(), after);
}

export function undoHire(machine) {
  const before = readPage();
  const { worker } = before.stations[machine - 1];
  const remembered = whoTheyReplaced.get(worker);
  const changes = changesFor(before, worker, GATE, remembered);
  const mine = { worker, from: machine, to: GATE, before, changes };
  const after = readPage({ ...before.values, ...changes });
  carryOut(mine, after);
  change({ selection: { machine } });
}
