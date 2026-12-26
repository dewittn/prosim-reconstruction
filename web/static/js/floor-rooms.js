import { chip } from "./floor-parts.js";
import { say, sayCount, sayIn, toSay } from "./language.js";
import { PRODUCTS } from "./pixels.js";
import {
  LEFT,
  RAW_MATERIALS,
  fieldOf,
  makesParts,
  placeName,
  rowFor,
} from "./plan-view.js";
import {
  FIELDS_IN_ROOMS,
  arrivalsToday,
  isPart,
  isRawMaterial,
} from "./room-windows.js";
import { html } from "./tags.js";
import { count, inARow, listed, money } from "./wording.js";

const PARTS_MACHINES = 4;
const ROOMS = [
  { room: "store", name: toSay("Storeroom"), column: 0, row: 0 },
  { room: "office", name: toSay("Office"), column: 5, row: 0 },
  { room: "shelf", name: toSay("Parts shelf"), column: 0, row: 1 },
  { room: "gate", name: toSay("Gate"), column: 0, row: 2 },
  { room: "truck", name: toSay("Truck"), column: 4, row: 2, span: 2 },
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
  if (hours <= 0) return say("not working");
  if (!isOn || why) return say("standing empty, because nobody will come");
  return makes
    ? sayCount(
        "making {product} for {count} hour",
        "making {product} for {count} hours",
        hours,
        { product: makes },
      )
    : sayCount(
        "with nothing chosen to make for {count} hour",
        "with nothing chosen to make for {count} hours",
        hours,
      );
}

const willRunOut = (what) =>
  what === RAW_MATERIALS
    ? say("will run out of raw materials")
    : say("will run out of {part}", { part: what });

const needsAChange = () => say("needs a change");
const toFix = () => sayIn("sign in the plant", "fix");

export const nobodyThere = () => sayIn("sign in the plant", "Empty");
export const hoursOnTheSign = (hours) =>
  hours > 0 ? say("{hours}h", { hours }) : sayIn("sign in the plant", "off");

function stationButton(page, station) {
  const { machine, number, why, hours, product, isOn, trains } = station;
  const name = why ? nobodyThere() : page.floor.workers[number].name;
  const runsOut = rowFor(page, station)?.runs_out_of;
  const isMistaken = isWrong(page, { machine });
  const isChosen = page.selection.machine === machine;
  const label = [
    why ? say("Nobody") : name,
    placeName(machine),
    doing(station),
    isOn && trains && say("in training"),
    isOn && runsOut && willRunOut(runsOut),
    isMistaken && needsAChange(),
  ].filter(Boolean);
  const column = makesParts(machine) ? machine : machine - PARTS_MACHINES;
  const looks = [
    isChosen && "chosen",
    ((isOn && runsOut) || isMistaken) && "wrong",
    isUnderHand(page, machine) && "over",
  ].filter(Boolean);
  const lifted = whoCanBeLifted(page, station);
  const hoursWords = isMistaken ? toFix() : hoursOnTheSign(hours);
  return html`<button
    type="button"
    class="cell station ${looks.join(" ")}"
    style="--column: ${column}; --row: ${makesParts(machine) ? 0 : 1}"
    data-key="station-${machine}"
    data-act="look"
    data-machine="${machine}"
    ${lifted && html`data-lift="${lifted}"`}
    aria-pressed="${pressed(isChosen)}"
    aria-label="${inARow(label)}"
  >
    <span class="sign"
      >${isOn && chip(product, makesParts(machine))}<b>${name}</b
      ><em>${hoursWords}</em></span
    ><span class="grab"></span>
  </button>`;
}

function aboutTheGate(off, leaving) {
  const all = sayCount(
    "{count} of your workers off the plan",
    "{count} of your workers off the plan",
    off,
  );
  if (!leaving) return [sayCount("{count} off", "{count} off", off), all];
  return [
    sayCount("{count} leaving", "{count} leaving", leaving),
    all,
    sayCount(
      "{count} leaving for good this week",
      "{count} leaving for good this week",
      leaving,
    ),
  ];
}

function aboutTheStore(page) {
  const today = arrivalsToday(page, isRawMaterial);
  const units = page.floor.raw_materials + today;
  const values = { count: count(units) };
  return today
    ? sayCount(
        "{count} unit of raw material on hand, counting what arrives today",
        "{count} units of raw material on hand, counting what arrives today",
        units,
        values,
      )
    : sayCount(
        "{count} unit of raw material on hand",
        "{count} units of raw material on hand",
        units,
        values,
      );
}

function aboutTheShelf(page) {
  const today = PRODUCTS.map((each) => arrivalsToday(page, isPart(`${each}'`)));
  const parts = listed(
    PRODUCTS.map(
      (each, index) =>
        `${count(page.floor.parts[`${each}'`] + today[index])} ${each}'`,
    ),
  );
  return today.some(Boolean)
    ? say("{parts} on hand, counting what arrives today", { parts })
    : say("{parts} on hand", { parts });
}

function aboutTheOffice({ values }) {
  const inDollars = (field) => money(Number(values[field]) || 0);
  return say("{quality} for quality checks and {upkeep} for machine upkeep", {
    quality: inDollars("quality_budget"),
    upkeep: inDollars("maintenance_budget"),
  });
}

function aboutRoom(page, room) {
  const { floor, crew } = page;
  const off = crew.leftOff.length;
  const leaving = crew.leftOff.filter(({ leaves }) => leaves).length;
  const words = {
    truck: [
      say("week {week}", { week: floor.truck_week }),
      say("leaves at the end of week {week}", { week: floor.truck_week }),
    ],
    gate: off > 0 && aboutTheGate(off, page.showsForecasts ? leaving : 0),
    store: ["", aboutTheStore(page)],
    shelf: ["", aboutTheShelf(page)],
    office: ["", aboutTheOffice(page)],
  };
  return words[room] || [""];
}

function roomButton(page, { room, name, column, row, span = 1 }) {
  const { selection } = page;
  const isChosen =
    (selection.room === room && !selection.isUnchosen) ||
    (room === "gate" && selection.worker);
  const isMistaken = isWrong(page, { room });
  const [short, ...told] = aboutRoom(page, room);
  const label = [name.said(), ...told, isMistaken && needsAChange()].filter(
    Boolean,
  );
  const more = isMistaken ? toFix() : short;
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
    aria-label="${inARow(label)}"
  >
    <span class="sign"
      ><b>${name.said()}</b>${more && html`<em>${more}</em>`}</span
    >
  </button>`;
}

const inStock = (units, product) =>
  sayCount(
    "{count} finished {product} in stock",
    "{count} finished {product} in stock",
    units,
    { count: count(units), product },
  );

const pallet = (page, product, index) =>
  html`<div
    class="cell flat"
    style="--column: ${index + 1}; --row: 2"
    data-key="pallet-${product}"
  >
    <span class="sign"
      >${chip(product)}<b aria-hidden="true"
        >${count(page.floor.products[product])}</b
      ></span
    >
    <span class="vh">${inStock(page.floor.products[product], product)}</span>
  </div>`;

export const factoryRooms = (page) =>
  html`${page.stations.map((station) => stationButton(page, station))}${ROOMS.map((room) => roomButton(page, room))}${PRODUCTS.map((product, index) => pallet(page, product, index))}`;
