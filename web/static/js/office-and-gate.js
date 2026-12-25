import {
  AMBER,
  ENAMEL,
  GLASS,
  LINE,
  PAPER,
  RED,
  SLAB,
  STEEL,
  WOOD,
} from "./factory-colors.js";
import { fill } from "./pixels.js";

const LAMPLIGHT = ["#F6DC83", "#FBE9A8"];
const FULL_DIALS = { quality: 2500, maintenance: 1500 };

function drawDial(pen, x, y, share) {
  fill(pen, LINE, x, y + 14, 10, 10);
  fill(pen, PAPER, x + 1, y + 15, 8, 8);
  const angle = Math.PI * (1 - Math.max(0, Math.min(1, share)));
  for (let step = 1; step < 4; step++) {
    const across = Math.round(x + 4 + Math.cos(angle) * step);
    fill(pen, RED, across, Math.round(y + 20 - Math.sin(angle) * step));
  }
}

function drawDesk(pen, x, y) {
  fill(pen, LINE, x + 8, y + 45, 46, 3);
  fill(pen, WOOD.light, x + 9, y + 45, 44, 2);
  fill(pen, WOOD.base, x + 11, y + 48, 14, 17);
  fill(pen, WOOD.dark, x + 13, y + 52, 10, 1);
  fill(pen, WOOD.dark, x + 13, y + 58, 10, 1);
  fill(pen, WOOD.base, x + 48, y + 48, 4, 17);
  fill(pen, PAPER, x + 18, y + 43, 10, 2);
  fill(pen, WOOD.dark, x + 31, y + 50, 10, 3);
  fill(pen, WOOD.dark, x + 35, y + 53, 2, 12);
}

export function drawOffice(pen, x, y, budgets, tick) {
  fill(pen, SLAB.dark, x + 6, y + 13, 26, 15);
  fill(pen, GLASS.base, x + 7, y + 14, 24, 13);
  for (let blind = 0; blind < 4; blind++) {
    fill(pen, PAPER, x + 7, y + 15 + blind * 3, 24, 1);
  }
  drawDial(pen, x + 40, y, budgets.quality / FULL_DIALS.quality);
  drawDial(pen, x + 52, y, budgets.maintenance / FULL_DIALS.maintenance);
  drawDesk(pen, x, y);
  fill(pen, ENAMEL.dark, x + 40, y + 36, 9, 3);
  fill(pen, STEEL.dark, x + 44, y + 39, 2, 6);
  fill(pen, LAMPLIGHT[tick % 6 ? 1 : 0], x + 41, y + 39, 7, 1);
}

export function drawGate(pen, x, y) {
  fill(pen, LINE, x + 6, y + 22, 26, 44);
  fill(pen, ENAMEL.dark, x + 7, y + 23, 24, 43);
  fill(pen, ENAMEL.base, x + 9, y + 25, 20, 18);
  fill(pen, GLASS.base, x + 11, y + 27, 16, 12);
  fill(pen, AMBER, x + 26, y + 47, 2, 4);
  fill(pen, LINE, x + 40, y + 24, 16, 20);
  fill(pen, STEEL.base, x + 41, y + 25, 14, 18);
  fill(pen, PAPER, x + 43, y + 27, 10, 9);
  fill(pen, LINE, x + 48, y + 29, 1, 3);
  fill(pen, LINE, x + 48, y + 31, 3, 1);
  fill(pen, LINE, x + 44, y + 39, 8, 1);
  for (let card = 0; card < 4; card++) {
    fill(pen, PAPER, x + 39 + card * 5, y + 49, 3, 6);
  }
  fill(pen, STEEL.dark, x + 38, y + 54, 20, 2);
}
