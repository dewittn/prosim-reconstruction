import { ask } from "./asking.js";
import { offerBothViews } from "./both-views.js";
import { chip, face, icon, windowOf } from "./floor-parts.js";
import { hoursOnTheSign, nobodyThere } from "./floor-rooms.js";
import {
  fitScale,
  isAllInView,
  paintFactory,
  paintWorld,
} from "./floor-scene.js";
import { say, sayCount } from "./language.js";
import { drawLoads, loadRow } from "./load-board.js";
import { mergeInto } from "./merge.js";
import { drawPictures } from "./pictures.js";
import { PRODUCTS } from "./pixels.js";
import { makesParts } from "./plan-view.js";
import {
  DAYS,
  lengthOf,
  linesOf,
  loadWord,
  placeOfInterest,
  viewMoment,
} from "./playback.js";
import { html } from "./tags.js";
import { count } from "./wording.js";

const MILLISECONDS_A_FRAME = 160;
const LONGEST_STEP = 250;
const LONGEST_WAIT = 4000;
const stillness = matchMedia("(prefers-reduced-motion: reduce)");
const main = document.querySelector("main");
const { homePage, next, shown } = main.dataset;
const at = (name) => document.querySelector(`[data-${name}]`);
const places = {
  rooms: at("rooms"),
  log: at("log"),
  loads: at("loads"),
  days: at("days"),
  line: at("line"),
  scroller: at("scroller"),
};
const { week: played, names } = JSON.parse(at("facts").textContent);
const lastsFor = lengthOf(played);

let elapsed = 0;
let before = null;
let frame = -1;
let shownDay = -1;
let destination = "";

async function markWatched() {
  const body = new URLSearchParams({ week: shown });
  const options = { method: "POST", body, keepalive: true };
  try {
    await ask(`${homePage}/watched`, LONGEST_WAIT, options);
  } catch (problem) {
    console.debug("This week may play again.", problem);
  }
}

async function leaveFor(address) {
  const isLeaving = destination !== "";
  destination = address;
  if (!isLeaving) {
    const isMarked = markWatched();
    if (stillness.matches) showTheWay();
    else await isMarked;
  }
  if (destination === address) location.replace(address);
}

function showTheWay() {
  main.classList.add("still");
  for (const each of document.querySelectorAll("[data-day]")) {
    each.textContent = say("Results are in");
  }
  places.line.textContent = say("Opening the report.");
  document.getElementById("skip").textContent = say("Open the report");
}

function sign(place, body) {
  const { column, row, span = 1 } = place;
  return html`<div
    class="cell"
    style="--column: ${column}; --row: ${row}; --span: ${span}"
  >
    <span class="sign">${body}</span>
  </div>`;
}

function stationSign({ machine, worker, makes, hours }) {
  const isPart = makesParts(machine);
  const place = { column: isPart ? machine : machine - 4, row: isPart ? 0 : 1 };
  const product = hours > 0 && chip(makes.slice(0, 1), isPart);
  const name = worker ? names[worker] : nobodyThere();
  return sign(
    place,
    html`${product}<b>${name}</b><em>${hoursOnTheSign(hours)}</em>`,
  );
}

function signs(moment) {
  const pallets = PRODUCTS.map((product, index) =>
    sign(
      { column: index + 1, row: 2 },
      html`${chip(product)}<b data-stock="${product}"
          >${count(moment.products[product])}</b
        >`,
    ),
  );
  const store = html`<b>${say("Store")}</b
    ><em data-stock="raw">${count(moment.rawMaterials)}</em>`;
  return [
    sign({ column: 0, row: 0 }, store),
    sign({ column: 0, row: 1 }, html`<b>${say("Parts shelf")}</b>`),
    sign({ column: 5, row: 0 }, html`<b>${say("Office")}</b>`),
    sign({ column: 0, row: 2 }, html`<b>${say("Gate")}</b>`),
    played.machines.map(stationSign),
    pallets,
    sign({ column: 4, row: 2, span: 2 }, html`<b>${say("Truck")}</b>`),
  ];
}

function loads(moment) {
  return PRODUCTS.map((product) => {
    const need = played.ordered[product];
    const units = moment.products[product] + moment.onTruck[product];
    const share = need ? Math.min(1, units / need) : 1;
    const { look, words } = loadWord(played, moment, product);
    return loadRow({
      product,
      need,
      share,
      solid: share,
      word: html`<b class="${look}">${words}</b>`,
      spoken: `${words}, ${sayCount("{count} needed", "{count} needed", need, { count: count(need) })}`,
    });
  });
}

function logOf(day) {
  const entries = DAYS.slice(0, day + 1).flatMap(({ name }, index) =>
    linesOf(played, names, index).map(
      ({ worker, icon: picture, text }, line) => {
        const drawn = worker ? face(worker, 2) : icon(picture ?? "week");
        const title = line === 0 && html`<b>${name.said()}</b>`;
        return html`<li>
          ${drawn}
          <p>${title}${text}</p>
        </li>`;
      },
    ),
  );
  return windowOf(
    "log",
    say("Week {week}", { week: shown }),
    html`<span>${say("on your floor")}</span>`,
    html`<ol class="log">
      ${entries}
    </ol>`,
  );
}

function follow(day) {
  const place = placeOfInterest(played, day);
  if (!place || isAllInView()) return;
  const { scroller } = places;
  const room = scroller.scrollWidth / 6;
  const middle = (place.column + place.span / 2) * room;
  const left = middle - scroller.clientWidth / 2;
  scroller.scrollTo({ left, behavior: "smooth" });
}

function showDay(day) {
  shownDay = day;
  for (const each of document.querySelectorAll("[data-day]")) {
    each.textContent = DAYS[day].name.said();
  }
  const lit = (index) => (index <= day ? "lit" : "");
  mergeInto(
    places.days,
    html`${DAYS.map(({ short }, index) => html`<li class="${lit(index)}">${short.said()}</li>`)}`,
  );
  mergeInto(places.log, logOf(day));
  const lines = linesOf(played, names, day).map(({ text }) => text);
  places.line.textContent = lines.join(" ");
  drawPictures();
  follow(day);
}

function paint(moment) {
  const scene = { ...moment, budgets: played.budgets, atTheGate: [] };
  paintFactory(scene, frame);
  const leaving = { gone: moment.truckGone, shares: moment.truck };
  paintWorld(frame, moment.time, leaving);
}

function show() {
  const moment = viewMoment(played, elapsed);
  const nextFrame = Math.floor(elapsed / MILLISECONDS_A_FRAME);
  const isNewFrame = nextFrame !== frame;
  if (!isNewFrame && !moment.truckGone) return;
  frame = nextFrame;
  if (moment.day !== shownDay) showDay(moment.day);
  if (isNewFrame) {
    mergeInto(places.rooms, html`${signs(moment)}`);
    mergeInto(places.loads, html`${loads(moment)}`);
    drawLoads(places.loads);
    drawPictures();
  }
  paint(moment);
}

function play(now) {
  if (destination) return;
  elapsed += Math.min(LONGEST_STEP, now - (before ?? now));
  before = now;
  show();
  if (elapsed >= lastsFor) leaveFor(next);
  else requestAnimationFrame(play);
}

document.addEventListener("click", (event) => {
  const link = event.target.closest(".tools a, #skip");
  const isForTheBrowser =
    event.ctrlKey || event.metaKey || event.shiftKey || event.altKey;
  if (!link || isForTheBrowser) return;
  event.preventDefault();
  leaveFor(link.href);
});
offerBothViews(async (what) => {
  if (what === "view") await markWatched();
  return "";
});
stillness.addEventListener("change", () => {
  if (stillness.matches) leaveFor(next);
});
addEventListener("pageshow", ({ persisted }) => {
  if (persisted) location.reload();
});

if (stillness.matches) leaveFor(next);
else {
  fitScale();
  new ResizeObserver(() => {
    fitScale();
    paint(viewMoment(played, elapsed));
  }).observe(main);
  document.fonts.ready.then(() => requestAnimationFrame(play));
}
document.documentElement.classList.add("listening");
