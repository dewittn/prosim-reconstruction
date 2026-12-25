import { chip } from "./floor-parts.js";
import { PRODUCTS } from "./pixels.js";
import { LEFT, fieldOf, makesParts, placeName, rowFor } from "./plan-view.js";
import {
  FIELDS_IN_ROOMS,
  arrivalsToday,
  isPart,
  isRawMaterial,
} from "./room-windows.js";
import { html } from "./tags.js";
import { count, listed } from "./wording.js";

const PARTS_MACHINES = 4;
const ROOMS = [
  { room: "store", name: "Storeroom", column: 0, row: 0 },
  { room: "office", name: "Office", column: 5, row: 0 },
  { room: "shelf", name: "Parts shelf", column: 0, row: 1 },
  { room: "gate", name: "Gate", column: 0, row: 2 },
  { room: "truck", name: "Truck", column: 4, row: 2, span: 2 },
];
const FIELDS_ON_MACHINES = ["operator", "part_type", "hours"];
const pressed = (isIt) => (isIt ? "true" : "false");

const fieldsOf = (selection) =>
  selection.machine
    ? FIELDS_ON_MACHINES.map((what) => fieldOf(selection.machine, what))
    : (FIELDS_IN_ROOMS[selection.room] ?? []);

const isUnderHand = (page, place) => page.hand?.to === place;

function whoCanBeLifted(page, { number, why }) {
  if (!page.isOpen || why === "on two machines") return "";
  const standing = page.floor.workers[number]?.standing;
  return standing && standing !== LEFT ? number : "";
}

const isWrong = (page, selection) =>
  fieldsOf(selection).some((field) => page.mistakes[field]);

export function whereMistakesAre(page) {
  const places = [
    ...page.stations.map(({ machine }) => ({ machine })),
    ...ROOMS.map(({ room }) => ({ room })),
  ];
  return places.filter((place) => isWrong(page, place));
}

function doing({ hours, isOn, why, makes }) {
  if (hours <= 0) return "not working";
  if (!isOn || why) return "standing empty, because nobody will come";
  return makes
    ? `making ${makes} for ${hours} hours`
    : `with nothing chosen to make for ${hours} hours`;
}

function stationButton(page, station) {
  const { machine, number, why, hours, product, isOn, trains } = station;
  const name = why ? "Empty" : page.floor.workers[number].name;
  const runsOut = rowFor(page, station)?.runs_out_of;
  const isMistaken = isWrong(page, { machine });
  const isChosen = page.selection.machine === machine;
  const label = [
    `${why ? "Nobody" : name}, ${placeName(machine)}, ${doing(station)}`,
    isOn && trains && "in training",
    isOn && runsOut && `will run out of ${runsOut}`,
    isMistaken && "needs a change",
  ].filter(Boolean);
  const column = makesParts(machine) ? machine : machine - PARTS_MACHINES;
  const looks = [
    isChosen && "chosen",
    ((isOn && runsOut) || isMistaken) && "wrong",
    isUnderHand(page, machine) && "over",
  ].filter(Boolean);
  const lifted = whoCanBeLifted(page, station);
  const hoursWords = isMistaken ? "fix" : hours > 0 ? `${hours}h` : "off";
  return html`<button
    type="button"
    class="cell station ${looks.join(" ")}"
    style="--column: ${column}; --row: ${makesParts(machine) ? 0 : 1}"
    data-key="station-${machine}"
    data-act="look"
    data-machine="${machine}"
    ${lifted && html`data-lift="${lifted}"`}
    aria-pressed="${pressed(isChosen)}"
    aria-label="${label.join(", ")}"
  >
    <span class="sign"
      >${isOn && chip(product, makesParts(machine))}<b>${name}</b
      ><em>${hoursWords}</em></span
    ><span class="grab"></span>
  </button>`;
}

function aboutTheGate(off, leaving) {
  const all = `${off} of your workers off the plan`;
  if (!leaving) return [`${off} off`, all];
  return [
    `${leaving} leaving`,
    `${all}, ${leaving} leaving for good this week`,
  ];
}

const withToday = (isArriving) =>
  isArriving ? ", counting what arrives today" : "";

function aboutTheStore(page) {
  const today = arrivalsToday(page, isRawMaterial);
  const units = count(page.floor.raw_materials + today);
  return `${units} units of raw material on hand${withToday(today)}`;
}

function aboutTheShelf(page) {
  const today = PRODUCTS.map((each) => arrivalsToday(page, isPart(`${each}'`)));
  const parts = PRODUCTS.map(
    (each, index) =>
      `${count(page.floor.parts[`${each}'`] + today[index])} ${each}'`,
  );
  return `${listed(parts)} on hand${withToday(today.some(Boolean))}`;
}

function aboutTheOffice({ values }) {
  const inDollars = (field) => `$${count(Number(values[field]) || 0)}`;
  return `${inDollars("quality_budget")} for quality checks and ${inDollars("maintenance_budget")} for machine upkeep`;
}

function aboutRoom(page, room) {
  const { floor, crew } = page;
  const off = crew.leftOff.length;
  const leaving = crew.leftOff.filter(({ leaves }) => leaves).length;
  const words = {
    truck: [
      `week ${floor.truck_week}`,
      `leaves at the end of week ${floor.truck_week}`,
    ],
    gate: off > 0 && aboutTheGate(off, page.showsForecasts ? leaving : 0),
    store: ["", aboutTheStore(page)],
    shelf: ["", aboutTheShelf(page)],
    office: ["", aboutTheOffice(page)],
  };
  return words[room] || ["", ""];
}

function roomButton(page, { room, name, column, row, span = 1 }) {
  const { selection } = page;
  const isChosen =
    (selection.room === room && !selection.isUnchosen) ||
    (room === "gate" && selection.worker);
  const isMistaken = isWrong(page, { room });
  const [short, long] = aboutRoom(page, room);
  const label = [name, long, isMistaken && "needs a change"].filter(Boolean);
  const more = isMistaken ? "fix" : short;
  const looks = [
    isChosen && "chosen",
    isMistaken && "wrong",
    isUnderHand(page, room) && "over",
  ].filter(Boolean);
  return html`<button
    type="button"
    class="cell ${looks.join(" ")}"
    style="--column: ${column}; --row: ${row}; --span: ${span}"
    data-key="room-${room}"
    data-act="look"
    data-room="${room}"
    aria-pressed="${pressed(isChosen)}"
    aria-label="${label.join(", ")}"
  >
    <span class="sign"><b>${name}</b>${more && html`<em>${more}</em>`}</span>
  </button>`;
}

const pallet = (page, product, index) =>
  html`<div
    class="cell flat"
    style="--column: ${index + 1}; --row: 2"
    data-key="pallet-${product}"
  >
    <span class="sign"
      >${chip(product)}<b
        >${count(page.floor.products[product])}<span class="vh">
          finished ${product} in stock</span
        ></b
      ></span
    >
  </div>`;

export const factoryRooms = (page) =>
  html`${page.stations.map((station) => stationButton(page, station))}${ROOMS.map((room) => roomButton(page, room))}${PRODUCTS.map((product, index) => pallet(page, product, index))}`;
