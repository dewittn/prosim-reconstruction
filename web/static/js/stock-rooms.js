import {
  AMBER,
  DRUM,
  ENAMEL,
  GLASS,
  LINE,
  PAPER,
  STEEL,
  TYRE,
  WOOD,
} from "./factory-colors.js";
import { PRODUCTS, drawCrate, fill } from "./pixels.js";

const UNITS_A_DRUM = 2000;
const MOST_DRUMS = 18;
const PARTS_A_BOX = 500;
const MOST_BOXES = 18;
const UNITS_A_CRATE = 400;
const MOST_CRATES = 30;
const CRATES_IN_A_LOAD = 12;
const TRUCK_BED = "#35504A";
const EMPTY_PLACE = "#466159";
const WHEELS = [8, 22, 66, 94];

const pieces = (units, each, most) => Math.min(most, Math.ceil(units / each));

export function drawDrums(pen, x, y, units) {
  const count = pieces(units, UNITS_A_DRUM, MOST_DRUMS);
  for (let index = 0; index < count; index++) {
    const left = x + 3 + (index % 6) * 10;
    const top = y + 53 - Math.floor(index / 6) * 13;
    fill(pen, LINE, left, top, 9, 13);
    fill(pen, DRUM.base, left + 1, top + 1, 7, 11);
    fill(pen, DRUM.light, left + 2, top + 1, 2, 11);
    fill(pen, DRUM.dark, left + 1, top + 4, 7, 1);
    fill(pen, DRUM.dark, left + 1, top + 8, 7, 1);
  }
}

export function drawShelves(pen, x, y, parts) {
  fill(pen, WOOD.dark, x + 3, y + 16, 2, 50);
  fill(pen, WOOD.dark, x + 59, y + 16, 2, 50);
  PRODUCTS.forEach((product, row) => {
    const shelf = y + 32 + row * 16;
    fill(pen, WOOD.base, x + 3, shelf, 58, 2);
    fill(pen, WOOD.dark, x + 3, shelf + 2, 58, 1);
    const count = pieces(parts[product], PARTS_A_BOX, MOST_BOXES);
    for (let index = 0; index < count; index++) {
      const top = shelf - 5 - Math.floor(index / 9) * 5;
      drawCrate(pen, product, x + 6 + (index % 9) * 6, top, 5);
    }
  });
}

export function drawPallet(pen, product, x, y, units) {
  fill(pen, WOOD.base, x + 6, y + 63, 52, 2);
  for (const foot of [8, 29, 50]) {
    fill(pen, WOOD.dark, x + foot, y + 65, 6, 2);
  }
  const count = pieces(units, UNITS_A_CRATE, MOST_CRATES);
  for (let index = 0; index < count; index++) {
    const top = y + 55 - Math.floor(index / 6) * 8;
    drawCrate(pen, product, x + 8 + (index % 6) * 8, top, 8);
  }
}

function drawLoad(pen, product, x, y, share) {
  const isFull = share >= 0.999;
  const crates = Math.floor(share * CRATES_IN_A_LOAD);
  const count = isFull ? CRATES_IN_A_LOAD : Math.min(11, crates);
  for (let index = 0; index < CRATES_IN_A_LOAD; index++) {
    const left = x + (index % 3) * 8;
    const top = y + 44 - Math.floor(index / 3) * 8;
    if (index < count) {
      drawCrate(pen, product, left, top, 8);
    } else {
      fill(pen, EMPTY_PLACE, left + 1, top + 1, 6, 6);
      fill(pen, TRUCK_BED, left + 2, top + 2, 4, 4);
    }
  }
}

export function drawTruck(pen, x, y, shares) {
  fill(pen, LINE, x, y + 14, 88, 42);
  fill(pen, PAPER, x + 1, y + 15, 86, 40);
  fill(pen, TRUCK_BED, x + 3, y + 18, 82, 35);
  PRODUCTS.forEach((product, index) => {
    drawLoad(pen, product, x + 5 + index * 27, y, shares[product]);
  });
  fill(pen, LINE, x + 88, y + 28, 24, 28);
  fill(pen, ENAMEL.base, x + 89, y + 29, 22, 26);
  fill(pen, ENAMEL.light, x + 89, y + 29, 22, 2);
  fill(pen, GLASS.base, x + 97, y + 32, 13, 10);
  fill(pen, AMBER, x + 109, y + 47, 2, 3);
  fill(pen, STEEL.dark, x, y + 56, 112, 3);
  for (const wheel of WHEELS) {
    fill(pen, TYRE, x + wheel, y + 55, 12, 12);
    fill(pen, STEEL.base, x + wheel + 4, y + 59, 4, 4);
  }
}
