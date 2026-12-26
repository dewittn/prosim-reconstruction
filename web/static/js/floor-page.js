import { viewMotion } from "./hop.js";
import { factoryRooms, whereMistakesAre } from "./floor-rooms.js";
import {
  fitScale,
  paintFactory,
  paintWorld,
  viewScene,
} from "./floor-scene.js";
import { say } from "./language.js";
import {
  costBoard,
  drawLoads,
  forecastWords,
  loadsBoard,
} from "./load-board.js";
import { mergeInto } from "./merge.js";
import { drawPictures } from "./pictures.js";
import { machineOf, viewCrew, viewStations } from "./plan-view.js";
import {
  officeWindow,
  shelfWindow,
  storeWindow,
  truckWindow,
} from "./room-windows.js";
import { readSheet, writeOnSheet } from "./sheet.js";
import { html } from "./tags.js";
import {
  freeWorkerWindow,
  gateWindow,
  stationWindow,
} from "./worker-windows.js";

const MILLISECONDS_A_FRAME = 160;
const WINDOW_BELOW = 760;
const ONLY_ONCE = ["worker", "sent", "stay"];
export const stillness = matchMedia("(prefers-reduced-motion: reduce)");
const at = (name) => document.querySelector(`[data-${name}]`);
const places = {
  rooms: at("rooms"),
  file: at("file"),
  loads: at("loads"),
  cost: at("cost"),
  forecast: at("forecast"),
  hand: at("hand"),
  scroller: at("scroller"),
  spoken: at("spoken"),
};
const WINDOWS = {
  store: storeWindow,
  shelf: shelfWindow,
  office: officeWindow,
  truck: truckWindow,
  gate: gateWindow,
};

export let facts;
export let floor;
export let rules;
const now = {
  selection: { room: "truck", isUnchosen: false },
  gateShows: "gate",
  mistakes: {},
  checked: {},
  forecast: null,
  isWaiting: false,
  forecastProblem: "",
  isBehind: false,
  hand: null,
};

export function readFacts() {
  facts = JSON.parse(at("facts").textContent);
  ({ floor, rules } = facts);
  const { mistakes, forecast } = facts;
  Object.assign(now, { mistakes, forecast, checked: readSheet() });
}
readFacts();
now.selection.isUnchosen = Boolean(facts.week_1);

let fileOf;
let isOpen;
let keepsFiles;
let scene;
let tick = 0;
let typing = "";
const followers = [];

export const afterEachDraw = (follow) => followers.push(follow);

export function readPage(values = readSheet()) {
  const stations = viewStations(values, floor.workers);
  const isStillThere = ([field]) =>
    field !== typing && values[field] === now.checked[field];
  const mistakes = Object.fromEntries(
    Object.entries(now.mistakes).filter(isStillThere),
  );
  return {
    ...now,
    mistakes,
    floor,
    rules,
    limits: facts.limits,
    isSolo: facts.is_solo,
    showsForecasts: floor.shows_forecasts,
    isOpen,
    keepsFiles,
    fileOf,
    typing,
    values,
    stations,
    crew: viewCrew(
      stations,
      values,
      floor.workers,
      rules.weeks_off_before_leaving,
    ),
    keepLink: at("keep-link").innerHTML,
  };
}

export function shownBy({ from, to }) {
  const place = to ?? from;
  if (!place) return null;
  return place === "gate" ? { room: "gate" } : { machine: place };
}

export function viewPage() {
  const { hand } = now;
  if (!hand) return readPage();
  return {
    ...readPage(hand.trial ?? undefined),
    selection: shownBy(hand) ?? now.selection,
    forecast: hand.forecast ?? now.forecast,
  };
}

function chosenWindow(page) {
  const { machine, worker, room } = page.selection;
  if (machine) return stationWindow(page, page.stations[machine - 1]);
  if (worker) return freeWorkerWindow(page, worker);
  return WINDOWS[room](page);
}

function matchBoxes(page) {
  for (const box of places.file.querySelectorAll("input")) {
    const { field, slider, file, workerFile } = box.dataset;
    if (box === document.activeElement && !slider) continue;
    if (field ?? slider) box.value = page.values[field ?? slider];
    if (file) box.value = fileOf(Number(workerFile))[file];
  }
}

function handWords({ hand }) {
  if (!hand) return html``;
  const { name } = floor.workers[hand.worker];
  const words = hand.from
    ? say(
        "{name} is in your hand. Drop them on a machine to trade places, or press Escape.",
        { name },
      )
    : say("{name} is in your hand. Drop them on a machine, or press Escape.", {
        name,
      });
  return html`${words}`;
}

export function draw() {
  const page = viewPage();
  mergeInto(places.rooms, factoryRooms(page));
  mergeInto(places.file, chosenWindow(page));
  matchBoxes(page);
  mergeInto(places.loads, loadsBoard(page));
  drawLoads(places.loads);
  if (places.cost) mergeInto(places.cost, costBoard(page));
  if (places.hand) mergeInto(places.hand, handWords(page));
  if (places.forecast && !page.hand) {
    const words = forecastWords(page);
    if (places.forecast.dataset.words !== `${words}`) {
      places.forecast.dataset.words = `${words}`;
      mergeInto(places.forecast, words);
    }
  }
  drawPictures();
  scene = viewScene(page);
  paint();
  for (const follow of followers) follow(page);
}

function paintPlant() {
  const motion = viewMotion(performance.now());
  paintFactory({ ...scene, ...motion }, tick);
  return motion.isMoving;
}

function paint() {
  paintPlant();
  paintWorld(tick);
}

export function repaint() {
  if (paintPlant()) requestAnimationFrame(repaint);
}

export function note(changes) {
  Object.assign(now, changes);
}

export function change(changes) {
  note(changes);
  draw();
}

export function noteTyping(field) {
  typing = field;
}

export function write(changes, isDone) {
  writeOnSheet(changes, isDone);
  draw();
}

function bringIntoView() {
  const { scroller, file } = places;
  const chosen = scroller.querySelector(".chosen");
  if (scroller.scrollWidth > scroller.clientWidth) {
    const middle = chosen.offsetLeft + chosen.offsetWidth / 2;
    scroller.scrollLeft = middle - scroller.clientWidth / 2;
  }
  if (document.documentElement.clientWidth >= WINDOW_BELOW) return;
  const behavior = stillness.matches ? "auto" : "smooth";
  file.scrollIntoView({ block: "start", behavior });
}

export function look(selection) {
  const machine = selection.worker && machineOf(readSheet(), selection.worker);
  const isWorking =
    machine && viewPage().stations[machine - 1].worker === selection.worker;
  change({ selection: isWorking ? { machine } : selection });
  bringIntoView();
}

export function speak(words) {
  places.spoken.textContent = words;
}

function whoWasAskedFor() {
  const address = new URL(location.href);
  const worker = Number(address.searchParams.get("worker"));
  for (const name of ONLY_ONCE) address.searchParams.delete(name);
  history.replaceState(null, "", address);
  return floor.workers[worker] ? worker : 0;
}

export function openFloor(options) {
  ({ isOpen, fileOf, keepsFiles = isOpen } = options);
  const worker = whoWasAskedFor();
  const [mistaken] = whereMistakesAre(viewPage());
  if (mistaken) now.selection = mistaken;
  fitScale();
  if (worker && !mistaken) look({ worker });
  else draw();
  new ResizeObserver(() => {
    fitScale();
    paint();
  }).observe(document.querySelector("main"));
  document.fonts.ready.then(paint);
  setInterval(() => {
    if (stillness.matches) return;
    tick++;
    paint();
  }, MILLISECONDS_A_FRAME);
}
