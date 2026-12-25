import { fieldOf } from "./plan-view.js";
import { FIELDS_IN_ROOMS } from "./room-windows.js";

const cell = (room) => `.cell[data-room="${room}"]`;
const station = (machine) => `.station[data-machine="${machine}"]`;
const openWindow = (room) => `.file [data-key="${room}"]`;
const machineIn = (field) => Number(/^m(\d+)_/.exec(field)?.[1]);

function boxPlaces(field) {
  const machine = machineIn(field);
  if (machine) {
    const what = field.slice(field.indexOf("_") + 1);
    const inTheWindow = {
      hours: `#${field}`,
      training: `.file [data-check="${field}"]`,
      part_type: `.file .pick-product:has([data-set="${field}"])`,
    }[what];
    return [inTheWindow, station(machine)].filter(Boolean);
  }
  const [room] = Object.entries(FIELDS_IN_ROOMS).find(([, fields]) =>
    fields.includes(field),
  );
  return [`#${field}`, cell(room)];
}

function workerPlaces({ hand }, { machine, worker }) {
  if (hand?.worker === worker) return [station(machine)];
  return [
    `.file [data-act="lift"][data-number="${worker}"]`,
    `.file [data-lift="${worker}"]`,
    `.station[data-lift="${worker}"]`,
    cell("gate"),
  ];
}

export function placesOf({ name, others }, page, week1) {
  const { machine } = week1;
  const places = {
    place: () => ["[data-plant]"],
    material: () => boxPlaces("raw_materials_regular"),
    worker: () => workerPlaces(page, week1),
    product: () => boxPlaces(fieldOf(machine, "part_type")),
    hours: () => boxPlaces(fieldOf(machine, "hours")),
    training: () => boxPlaces(fieldOf(machine, "training")),
    office: () => [openWindow("office"), cell("office")],
    truck: () => [openWindow("truck"), cell("truck")],
    forecast: () => [".dock"],
    send: () => [".dock .go"],
    differs: () => boxPlaces(others[0]),
  };
  return places[name]();
}
