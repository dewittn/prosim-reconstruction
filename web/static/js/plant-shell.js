import { INK, dither, fill } from "./pixels.js";

const BY_DAY = { base: "#a04a36", light: "#b9604a", dark: "#7c3527" };
const BY_NIGHT = { base: "#5a2c28", light: "#6d3831", dark: "#3f1d1d" };
const STONE = { base: "#cdbf98", dark: "#8f8364" };
const SMOKE = { day: "#eef0e6", night: "#5f7288" };
const WALL = 8;
const CHIMNEYS = [6, 26];

function drawWall(pen, brick, x, y, height) {
  fill(pen, brick.base, x, y, WALL, height);
  for (let row = 0; row < height; row += 4) {
    fill(pen, brick.dark, x, y + row, WALL, 1);
    fill(pen, brick.light, x + (row % 8 ? 1 : 5), y + row + 1, 3, 1);
    fill(pen, brick.dark, x + (row % 8 ? 5 : 2), y + row, 1, 4);
  }
}

function drawChimney(pen, brick, x, y) {
  fill(pen, INK, x - 1, y - 31, 14, 27);
  fill(pen, brick.base, x, y - 30, 12, 26);
  for (let row = 0; row < 26; row += 4) {
    fill(pen, brick.dark, x, y - 30 + row, 12, 1);
  }
  fill(pen, STONE.base, x - 1, y - 32, 14, 3);
}

export function drawShell(pen, { x, y, width, height }, signWidth, time) {
  const brick = time === "night" ? BY_NIGHT : BY_DAY;
  fill(pen, INK, x - 9, y - 1, width + 18, height + 2);
  drawWall(pen, brick, x - WALL, y, height);
  drawWall(pen, brick, x + width, y, height);
  fill(pen, INK, x - 12, y - 5, width + 24, 6);
  fill(pen, STONE.base, x - 11, y - 4, width + 22, 3);
  fill(pen, STONE.dark, x - 11, y - 2, width + 22, 1);
  for (const at of CHIMNEYS) drawChimney(pen, brick, x + at, y);
  const left = Math.round(x + width / 2 - signWidth / 2);
  for (let post = 0; post < signWidth; post += 16) {
    fill(pen, INK, left + post, y - 9, 2, 5);
  }
  fill(pen, INK, left - 2, y - 10, signWidth + 4, 2);
}

export function drawSmoke(pen, { x, y }, time, tick) {
  const color = SMOKE[time] ?? SMOKE.day;
  for (const at of CHIMNEYS) {
    const middle = x + at + 6;
    for (let puff = 0; puff < 5; puff++) {
      const up = (tick + puff * 6 + (middle % 5)) % 30;
      const size = 3 + (up >> 2);
      dither(pen, color, middle - 2 + (up >> 1), y - 34 - up, size + 3, size);
    }
  }
}
