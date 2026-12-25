import { CREW } from "./crew.js";
import {
  DADO,
  FLOOR,
  GLASS,
  PAPER,
  ROAD,
  SLAB,
  STEEL,
  WALL,
} from "./factory-colors.js";
import { drawFigure } from "./figures.js";
import { drawGate, drawOffice } from "./office-and-gate.js";
import { PRODUCTS, fill } from "./pixels.js";
import {
  drawDrums,
  drawPallet,
  drawShelves,
  drawTruck,
} from "./stock-rooms.js";
import {
  drawBench,
  drawBreakdown,
  drawPress,
  drawTrainingBoard,
} from "./work-stations.js";

export const WIDTH = 384;
export const HEIGHT = 244;
const ROOM = 64;
const ROOMS = 6;
const [UPSTAIRS, DOWNSTAIRS, GROUND] = [14, 90, 166];
const PARTS_MACHINES = 4;
const HEAD = 42;
const PLACES_AT_THE_GATE = [11, 29, 46];
const SKIES = {
  morning: GLASS.base,
  day: GLASS.base,
  dusk: "#E6B48C",
  night: "#41586B",
};
const STEPS_AT_WORK = 3;
export const TRUCK = { x: 261, y: GROUND + 4 };

const isAbove = (machine) => machine <= PARTS_MACHINES;

function placeOf(machine) {
  return isAbove(machine)
    ? { x: machine * ROOM, y: UPSTAIRS }
    : { x: (machine - PARTS_MACHINES) * ROOM, y: DOWNSTAIRS };
}

function drawWindow(pen, x, y, sky) {
  fill(pen, SLAB.dark, x, y + 12, 20, 11);
  fill(pen, sky, x + 1, y + 13, 18, 9);
  fill(pen, GLASS.light, x + 3, y + 14, 2, 4);
  fill(pen, SLAB.dark, x + 9, y + 13, 1, 9);
  fill(pen, SLAB.dark, x + 1, y + 17, 18, 1);
}

function drawRoom(pen, x, y) {
  fill(pen, WALL.base, x, y, ROOM, 44);
  fill(pen, WALL.light, x, y, ROOM, 2);
  fill(pen, DADO.base, x, y + 44, ROOM, 20);
  fill(pen, DADO.dark, x, y + 44, ROOM, 1);
  fill(pen, FLOOR.base, x, y + 64, ROOM, 8);
  fill(pen, FLOOR.dark, x, y + 64, ROOM, 1);
}

function drawStorey(pen, y, rooms, windows, sky) {
  for (let room = 0; room < rooms; room++) {
    drawRoom(pen, room * ROOM, y);
    if (room === 0 || room > windows) continue;
    drawWindow(pen, room * ROOM + 8, y, sky);
    drawWindow(pen, room * ROOM + 36, y, sky);
  }
  fill(pen, SLAB.base, 0, y + 72, WIDTH, 4);
  fill(pen, SLAB.light, 0, y + 72, WIDTH, 1);
  fill(pen, SLAB.dark, 0, y + 75, WIDTH, 1);
}

function drawRoof(pen) {
  fill(pen, SLAB.dark, 0, 6, WIDTH, 8);
  fill(pen, SLAB.light, 0, 6, WIDTH, 2);
  for (let light = 0; light < 12; light++) {
    fill(pen, SLAB.base, 10 + light * 32, 1, 18, 5);
    fill(pen, GLASS.base, 12 + light * 32, 2, 14, 3);
  }
}

function drawDock(pen, sky) {
  fill(pen, sky, 256, GROUND, 128, 62);
  fill(pen, GLASS.light, 256, GROUND + 34, 128, 28);
  fill(pen, ROAD, 256, GROUND + 62, 128, 12);
  for (let mark = 0; mark < 6; mark++) {
    fill(pen, STEEL.light, 260 + mark * 22, GROUND + 69, 10, 1);
  }
}

function drawBuilding(pen, sky) {
  drawRoof(pen);
  drawStorey(pen, UPSTAIRS, ROOMS, 4, sky);
  drawStorey(pen, DOWNSTAIRS, ROOMS, 5, sky);
  drawStorey(pen, GROUND, 4, 0, sky);
  drawDock(pen, sky);
}

export function standAt(machine) {
  const { x, y } = placeOf(machine);
  return { x: x + 9, y: y + HEAD };
}

export const AT_THE_GATE = { x: PLACES_AT_THE_GATE[0], y: GROUND + HEAD };

function drawEmptyStand(pen, x, y) {
  for (let across = 1; across < 17; across += 4) {
    fill(pen, PAPER, x + 8 + across, y + 41, 2, 1);
    fill(pen, PAPER, x + 8 + across, y + 66, 2, 1);
  }
  for (let down = 0; down < 24; down += 4) {
    fill(pen, PAPER, x + 8, y + HEAD + down, 1, 2);
    fill(pen, PAPER, x + 25, y + HEAD + down, 1, 2);
  }
}

function drawWhoIsThere(pen, station, tick) {
  const { x, y } = placeOf(station.machine);
  const stand = standAt(station.machine);
  const draw = (worker, pose) =>
    drawFigure(pen, CREW[worker], stand.x, stand.y, pose);
  if (station.isAway) {
    drawEmptyStand(pen, x, y);
    if (station.ghost) draw(station.ghost, { isGhost: true });
  } else if (station.worker) {
    const isBlinking = (tick + (station.machine - 1) * 5) % 17 === 0;
    const step = 1 + ((tick + station.machine - 1) % STEPS_AT_WORK);
    draw(station.worker, station.isRunning ? { step } : { isBlinking });
  }
}

function drawDust(pen, { x, y, spread }) {
  for (let speck = 0; speck < 6; speck++) {
    const across = x + 8 + (speck - 3) * (2 + spread * 3);
    fill(pen, PAPER, across, y + 23 - (speck % 3) * spread * 2, 2, 1);
  }
}

function drawMotion(pen, { hopping, dust }) {
  if (hopping) {
    const { worker, x, y, kick } = hopping;
    drawFigure(pen, CREW[worker], Math.round(x), Math.round(y), { kick });
  }
  if (dust) drawDust(pen, dust);
}

function drawStation(pen, station, tick) {
  const { x, y } = placeOf(station.machine);
  const drawMachine = isAbove(station.machine) ? drawPress : drawBench;
  drawMachine(pen, x, y, station, tick + station.machine - 1);
  drawWhoIsThere(pen, station, tick);
  if (station.trains) drawTrainingBoard(pen, x, y);
  if (station.isStopped) drawBreakdown(pen, x, y, tick);
}

function drawWalls(pen) {
  fill(pen, SLAB.base, 63, UPSTAIRS, 2, 72);
  fill(pen, SLAB.base, 319, UPSTAIRS, 2, 72);
  fill(pen, SLAB.base, 63, DOWNSTAIRS, 2, 72);
  fill(pen, SLAB.base, 254, GROUND, 3, 72);
}

export function drawFactory(pen, plant, tick) {
  pen.clearRect(0, 0, WIDTH, HEIGHT);
  drawBuilding(pen, SKIES[plant.time]);
  drawDrums(pen, 0, UPSTAIRS, plant.rawMaterials);
  drawOffice(pen, 5 * ROOM, UPSTAIRS, plant.budgets, tick);
  drawShelves(pen, 0, DOWNSTAIRS, plant.parts);
  drawGate(pen, 0, GROUND);
  PLACES_AT_THE_GATE.forEach((x, index) => {
    const worker = plant.atTheGate[index];
    if (!worker || worker === plant.hopping?.worker) return;
    const isBlinking = (tick + index * 7) % 19 === 0;
    drawFigure(pen, CREW[worker], x, GROUND + HEAD, { isBlinking });
  });
  PRODUCTS.forEach((product, index) => {
    const units = plant.products[product];
    drawPallet(pen, product, (index + 1) * ROOM, GROUND, units);
  });
  for (const station of plant.stations) {
    const isAwaited = station.machine === plant.hopping?.to;
    const isAway = station.isAway || isAwaited;
    drawStation(pen, { ...station, isAway }, tick);
  }
  drawWalls(pen);
  drawTruck(pen, TRUCK.x + (plant.truckGone ?? 0), TRUCK.y, plant.truck);
  drawMotion(pen, plant);
}
