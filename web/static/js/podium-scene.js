import { drawSomeone, isShort } from "./faces.js";
import { drawSmall } from "./icons.js";
import {
  CREAM,
  INK,
  drawCrate,
  fill,
  lightColor,
  productColor,
} from "./pixels.js";
import { FIGURE_HEIGHT, STEP_WIDTH } from "./podium.js";

const GOLD = "#ffc13b";
const GREEN = "#4fc274";
const ROPE = "#d9d0b0";
const BOARD_SHADE = "#d9cc9f";
const WOOD = { light: "#C4935F", dark: "#7E5534" };
const CRATE = 12;
const CRATES_ACROSS = STEP_WIDTH / CRATE;
const ROPE_ROWS = 20;
const SHORTER = 5;
const NUMBERS = {
  1: ["010", "110", "010", "010", "111"],
  2: ["111", "001", "111", "100", "111"],
  3: ["111", "001", "111", "001", "111"],
};
const ROCKETS = [GOLD, GREEN, "#ff6d52", "#7fb6e6"];
const FADING = "#8a7a5a";
const TICKS_A_ROCKET = 26;
const SPARKS = 14;
const FULLY_OPEN = 12;
const PAPER = [
  productColor("X"),
  lightColor("Y"),
  lightColor("Z"),
  GREEN,
  CREAM,
];
const PAPER_SQUARES = 90;

function drawRocket(pen, color, x, y, age) {
  const sunk = age * age * 0.02;
  for (let spark = 0; spark < SPARKS; spark++) {
    const angle = (spark / SPARKS) * Math.PI * 2;
    const isFading = age > 11 && spark % 2;
    for (const reach of [age, age * 0.7]) {
      const across = Math.round(x + Math.cos(angle) * reach);
      const down = Math.round(y + Math.sin(angle) * reach + sunk);
      fill(pen, isFading ? FADING : color, across, down);
    }
  }
}

function drawFireworks(pen, width, tick, isStill) {
  for (let index = 0; index < ROCKETS.length; index++) {
    const time = (isStill ? 0 : tick) + index * 7;
    const age = isStill ? FULLY_OPEN : time % TICKS_A_ROCKET;
    if (age >= 16) continue;
    const count = Math.floor(time / TICKS_A_ROCKET) + index;
    const x = Math.round(width * (0.12 + ((count * 37) % 77) / 100));
    const y = 14 + ((count * 23) % 34);
    drawRocket(pen, ROCKETS[count % ROCKETS.length], x, y, age);
  }
}

function drawPaper(pen, width, height, tick) {
  for (let index = 0; index < PAPER_SQUARES; index++) {
    const fallen = tick * (2 + (index % 3)) + index * 37;
    const y = (fallen % (height + 20)) - 10;
    const sway = Math.round(Math.sin((tick + index * 5) / 4) * 5);
    const x = (index * 53 + sway + width) % width;
    const wide = (tick + index) % 4 < 2 ? 2 : 1;
    fill(pen, PAPER[index % PAPER.length], x, y, wide, 2);
  }
}

function drawStep(pen, { place, product, left, middle, top, height }) {
  fill(pen, INK, left - 1, top - 1, STEP_WIDTH + 2, height + 2);
  for (let up = CRATE; up <= height; up += CRATE) {
    for (let column = 0; column < CRATES_ACROSS; column++) {
      const x = left + column * CRATE;
      drawCrate(pen, product, x, top + height - up, CRATE);
    }
  }
  const [x, y] = [middle - 8, top + 4];
  fill(pen, INK, x, y, 16, 17);
  fill(pen, CREAM, x + 1, y + 1, 14, 15);
  fill(pen, BOARD_SHADE, x + 1, y + 14, 14, 2);
  NUMBERS[place].forEach((row, down) => {
    [...row].forEach((dot, across) => {
      if (dot === "1") {
        fill(pen, INK, x + 5 + across * 2, y + 3 + down * 2, 2, 2);
      }
    });
  });
}

function drawHook(pen, middle, { hook, hasRopes, width }) {
  fill(pen, INK, middle, 0, 1, Math.max(0, hook));
  fill(pen, GOLD, middle - 2, hook, 5, 4);
  fill(pen, INK, middle - 1, hook + 1, 3, 2);
  if (!hasRopes) return;
  const spread = (width / 2 - 1) / ROPE_ROWS;
  for (let row = 0; row < ROPE_ROWS; row++) {
    const out = Math.round(row * spread);
    const y = hook + 4 + Math.round(row * 1.95);
    fill(pen, ROPE, middle - out, y, 1, 2);
    fill(pen, ROPE, middle + out, y, 1, 2);
  }
}

function drawPeople(pen, { people, isWinner }) {
  for (const { who, middle, y } of people) {
    const top = y + (isShort(who) ? SHORTER : 0);
    drawSomeone(pen, who, middle - 8, top);
    if (isWinner) drawSmall(pen, "standings", middle - 6, top - 13);
  }
}

function drawDust(pen, middle, top, age) {
  for (let index = 0; index < 6; index++) {
    const x = middle + (index - 3) * (4 + (age >> 6));
    fill(pen, CREAM, x, top - 2 - (index % 3), 2, 1);
  }
}

function drawLoad(pen, { middle, top, load }) {
  if (load.hook !== null) drawHook(pen, middle, load);
  const left = middle - load.width / 2;
  const board = load.y + FIGURE_HEIGHT - 2;
  fill(pen, WOOD.dark, left, board, load.width, 2);
  fill(pen, WOOD.light, left, board - 1, load.width, 1);
  drawPeople(pen, load);
  if (load.dust !== null) drawDust(pen, middle, top, load.dust);
}

export function drawPodium(pen, moment, { width, height, tick, isStill }) {
  if (moment.isWon) drawFireworks(pen, width, tick, isStill);
  for (const step of moment.steps) {
    drawStep(pen, step);
    if (step.load) drawLoad(pen, step);
  }
  if (moment.isWon && !isStill) drawPaper(pen, width, height, tick);
}
