import { HEIGHT, TRUCK, WIDTH, drawFactory } from "./factory.js";
import { drawHarbour, drawHarbourLife } from "./harbour.js";
import { ROAD } from "./factory-colors.js";
import { viewLoads } from "./load-board.js";
import { INK, PRODUCTS, fill } from "./pixels.js";
import { drawShell, drawSmoke } from "./plant-shell.js";
import { arrivalsToday, isPart, isRawMaterial } from "./room-windows.js";
import { drawTruck } from "./stock-rooms.js";

const SCREEN_PIXELS_EACH = 2;
const SMALLEST_SCALE = 2;
const LARGEST_SCALE = 3;
const WIDE = 1180;
const ROOM_FOR_THE_FILE = 460;
const ROOM_AT_THE_SIDES = 40;
const ROOM_ABOVE_AND_BELOW = 340;
const PALLETS_BELOW = 2;
const OUTER_WALL = 9;
const WHEELS_BELOW = 58;
const ROAD_WIDTH = 14;
const TIMES = { open: "day", sent: "night", "being run": "dusk" };

const world = document.querySelector("[data-world]");
const canvas = document.querySelector("[data-scene]");
const scroller = document.querySelector("[data-scroller]");
const sign = document.querySelector(".roof span");
const lot = document.querySelector(".lot");
const still = document.createElement("canvas");
let drawnFor = "";

export function fitScale() {
  const width = document.documentElement.clientWidth;
  const beside = width > WIDE ? ROOM_FOR_THE_FILE : ROOM_AT_THE_SIDES;
  const across = (width - beside) / WIDTH;
  const down = (innerHeight - ROOM_ABOVE_AND_BELOW) / HEIGHT;
  const steps = devicePixelRatio >= 2 ? 2 : 1;
  const whole = Math.floor(Math.min(across, down) * steps) / steps;
  const scale = Math.max(SMALLEST_SCALE, Math.min(LARGEST_SCALE, whole));
  lot.style.setProperty("--scale", scale);
  const sharp = Math.max(1, Math.ceil(scale * devicePixelRatio));
  if (canvas.width !== WIDTH * sharp) {
    canvas.width = WIDTH * sharp;
    canvas.height = HEIGHT * sharp;
    canvas.getContext("2d").scale(sharp, sharp);
  }
}

const timeNow = () => TIMES[document.querySelector("main").dataset.stage];

function viewStation(page, station) {
  const { machine, worker, number, why, product, isOn, trains } = station;
  const { hand } = page;
  const view = {
    machine,
    worker,
    makes: product,
    isOn: isOn && product !== "",
    trains,
  };
  if (!hand || ![hand.from, hand.to].includes(machine)) return view;
  const isShown = hand.trial && !why && (machine === hand.to || worker);
  return { ...view, isAway: true, ghost: isShown ? number : 0 };
}

export function viewScene(page) {
  const { floor, values, stations, crew, hand } = page;
  const loads = viewLoads(page);
  return {
    time: timeNow(),
    rawMaterials: floor.raw_materials + arrivalsToday(page, isRawMaterial),
    parts: Object.fromEntries(
      PRODUCTS.map((product) => {
        const part = `${product}'`;
        const arriving = arrivalsToday(page, isPart(part));
        return [product, floor.parts[part] + arriving];
      }),
    ),
    products: floor.products,
    budgets: {
      quality: Number(values.quality_budget) || 0,
      maintenance: Number(values.maintenance_budget) || 0,
    },
    atTheGate: crew.leftOff
      .map(({ number }) => number)
      .filter((number) => number !== hand?.worker),
    truck: Object.fromEntries(
      loads.map(({ product, share }) => [product, share]),
    ),
    stations: stations.map((station) => viewStation(page, station)),
  };
}

export function paintFactory(scene, tick) {
  drawFactory(canvas.getContext("2d"), scene, tick);
}

function placeOfThePlant() {
  const around = world.getBoundingClientRect();
  const plant = scroller.getBoundingClientRect();
  const inArt = (length) => Math.round(length / SCREEN_PIXELS_EACH);
  return {
    x: inArt(plant.left - around.left),
    y: inArt(plant.top - around.top),
    width: inArt(plant.width),
    height: inArt(plant.height),
  };
}

function drawTruckOutside(pen, plant, { gone, shares }) {
  const scale = plant.height / HEIGHT;
  const wall = plant.x + plant.width + OUTER_WALL;
  const top = plant.y + TRUCK.y * scale;
  pen.save();
  pen.beginPath();
  pen.rect(wall, 0, world.width, world.height);
  pen.clip();
  const road = Math.round(top + WHEELS_BELOW * scale);
  fill(pen, ROAD, wall, road, world.width, ROAD_WIDTH * scale);
  fill(pen, INK, wall, road, world.width, 1);
  const left = plant.x + (TRUCK.x + gone) * scale;
  pen.translate(Math.round(left), Math.round(top));
  pen.scale(scale, scale);
  drawTruck(pen, 0, 0, shares);
  pen.restore();
}

export const isAllInView = () => scroller.scrollWidth <= scroller.clientWidth;

export function paintWorld(tick, time = timeNow(), leaving = null) {
  const width = Math.ceil(world.clientWidth / SCREEN_PIXELS_EACH);
  const height = Math.ceil(world.clientHeight / SCREEN_PIXELS_EACH);
  if (!width || !height) return;
  const plant = placeOfThePlant();
  const signWidth = Math.round((sign.offsetWidth + 20) / SCREEN_PIXELS_EACH);
  const view = { time, ground: plant.y + plant.height - PALLETS_BELOW };
  const looks = JSON.stringify([width, height, view, plant, signWidth]);
  if (looks !== drawnFor) {
    drawnFor = looks;
    for (const each of [world, still]) {
      each.width = width;
      each.height = height;
    }
    const pen = still.getContext("2d");
    drawHarbour(pen, width, height, view);
    drawShell(pen, plant, signWidth, time);
  }
  const pen = world.getContext("2d");
  pen.drawImage(still, 0, 0);
  drawHarbourLife(pen, width, height, tick, view);
  drawSmoke(pen, plant, time, tick);
  if (leaving?.gone && isAllInView()) drawTruckOutside(pen, plant, leaving);
}
