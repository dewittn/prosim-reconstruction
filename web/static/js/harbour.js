import {
  CREAM,
  INK,
  PRODUCTS,
  blend,
  dither,
  fill,
  productColor,
} from "./pixels.js";

const PALETTES = {
  morning: {
    sky: ["#86bfd2", "#a3d0d8", "#c5e0d8", "#e8ead0", "#f5dcae"],
    cloud: "#f3f6ea",
    hills: "#9dbcc0",
    farShore: "#7a9ea6",
    sea: "#5d9aa8",
    glint: "#8fc0c2",
    quay: { base: "#8d978f", light: "#a3ada3", dark: "#76817a" },
  },
  day: {
    sky: ["#5aa9cb", "#78bcd4", "#9accdb", "#bbdcdf", "#dbeae0"],
    cloud: "#f3f6ea",
    hills: "#84b0bf",
    farShore: "#5f8fa2",
    sea: "#3f89a6",
    glint: "#79b6c6",
    quay: { base: "#8d978f", light: "#a3ada3", dark: "#76817a" },
  },
  dusk: {
    sky: ["#3f4674", "#6d5881", "#ab6c7c", "#dd8c6c", "#f4bd7e"],
    cloud: "#e8a587",
    hills: "#7a5a78",
    farShore: "#55466a",
    windows: "#ffc13b",
    sea: "#6a5a7c",
    glint: "#d99a80",
    quay: { base: "#6b6068", light: "#7f7178", dark: "#564c55" },
  },
  night: {
    sky: ["#0f1830", "#15223b", "#1c2d48", "#263b57", "#314a65"],
    hills: "#1a2942",
    farShore: "#101b30",
    windows: "#ffc13b",
    sea: "#14233c",
    glint: "#35527a",
    quay: { base: "#2b3642", light: "#364350", dark: "#202a34" },
  },
};
const STAR = "#8fa6c4";
const CRANE_LOAD = "#b8432e";
const HULLS = ["#8c3324", "#2f5a4c"];
const CABIN = "#d9d0b0";
const BOLLARD = "#45555d";
const GULL = "#fbf7ea";
const SEA_DEPTH = 46;

function drawStars(pen, width, horizon) {
  for (let index = 0; index < width / 7; index++) {
    const x = (index * 97) % width;
    fill(pen, index % 3 ? STAR : CREAM, x, (index * 53) % (horizon - 30));
  }
}

function drawSky(pen, width, horizon, { sky, cloud }) {
  const colors = blend(sky);
  const band = Math.ceil(horizon / colors.length);
  colors.forEach((color, index) => {
    fill(pen, color, 0, index * band, width, band);
    if (index > 0) {
      const blur = Math.min(6, band >> 1);
      dither(pen, colors[index - 1], 0, index * band, width, blur);
    }
  });
  if (!cloud) {
    drawStars(pen, width, horizon);
    return;
  }
  for (let index = 0; index < 6; index++) {
    const x = ((index * 173) % (width + 60)) - 30;
    const y = 10 + ((index * 41) % Math.max(20, horizon * 0.45));
    fill(pen, cloud, x, y + 4, 44, 5);
    fill(pen, cloud, x + 7, y, 22, 4);
    fill(pen, cloud, x + 26, y + 2, 12, 2);
    dither(pen, cloud, x - 4, y + 9, 50, 2);
  }
}

function drawFarShore(pen, width, horizon, { hills, farShore, windows }) {
  for (let x = 0; x < width; x += 2) {
    const wave = 6 * Math.sin(x / 37) + 4 * Math.sin(x / 13 + 2);
    const height = 9 + Math.round(wave);
    fill(pen, hills, x, horizon - height, 2, height);
  }
  for (let index = 0; index < width / 26; index++) {
    const height = 7 + ((index * 7) % 9);
    const x = index * 26 + ((index * 11) % 9);
    fill(pen, farShore, x, horizon - height, 18, height);
    if (windows) {
      fill(pen, windows, x + 4 + (index % 3) * 4, horizon - height + 3, 2, 2);
    }
  }
  for (let x = 22; x < 22 + Math.ceil(width / 190) * 190; x += 190) {
    drawCrane(pen, x, horizon, farShore);
  }
}

function drawCrane(pen, x, horizon, farShore) {
  fill(pen, farShore, x, horizon - 52, 3, 52);
  fill(pen, farShore, x + 12, horizon - 52, 3, 52);
  fill(pen, farShore, x, horizon - 40, 15, 2);
  fill(pen, farShore, x - 12, horizon - 55, 50, 3);
  fill(pen, farShore, x + 5, horizon - 64, 4, 9);
  for (let step = 0; step < 18; step++) {
    const y = horizon - 64 + (step >> 1);
    fill(pen, farShore, x + 8 + step, y);
    fill(pen, farShore, x + 5 - step, y);
  }
  fill(pen, farShore, x + 32, horizon - 52, 1, 20);
  fill(pen, CRANE_LOAD, x + 28, horizon - 32, 9, 5);
}

function drawShip(pen, index, x, y) {
  fill(pen, INK, x, y, 58, 8);
  fill(pen, HULLS[index], x + 1, y, 56, 6);
  fill(pen, CABIN, x + 42, y - 9, 10, 9);
  fill(pen, INK, x + 44, y - 7, 6, 2);
  for (let stack = 0; stack < 6; stack++) {
    const tall = (stack % 2) * 4;
    const color = productColor(PRODUCTS[(stack + index) % 3]);
    fill(pen, color, x + 4 + stack * 6, y - 4 - tall, 5, 4 + tall);
  }
}

function drawQuay(pen, width, height, ground, { quay }) {
  fill(pen, quay.dark, 0, ground - 7, width, 3);
  fill(pen, quay.light, 0, ground - 4, width, 2);
  fill(pen, quay.base, 0, ground - 2, width, height - ground + 2);
  for (let y = ground + 8, row = 0; y < height; y += 14, row++) {
    fill(pen, quay.dark, 0, y, width, 1);
    for (let x = (row % 2) * 20; x < width; x += 40) {
      fill(pen, quay.dark, x, y - 14, 1, 14);
    }
  }
  for (let x = 14; x < width; x += 70) {
    fill(pen, INK, x, ground - 13, 6, 8);
    fill(pen, BOLLARD, x + 1, ground - 12, 4, 7);
    fill(pen, INK, x - 1, ground - 14, 8, 2);
  }
}

const usualGround = (height) => height - 34;

export function drawHarbour(
  pen,
  width,
  height,
  { time = "morning", ground = usualGround(height) } = {},
) {
  const palette = PALETTES[time];
  const horizon = ground - SEA_DEPTH;
  drawSky(pen, width, horizon, palette);
  drawFarShore(pen, width, horizon, palette);
  fill(pen, palette.sea, 0, horizon, width, SEA_DEPTH);
  dither(pen, palette.glint, 0, horizon, width, 2);
  drawShip(pen, 0, Math.round(width * 0.06), horizon + 8);
  drawShip(pen, 1, Math.round(width * 0.78), horizon + 14);
  drawQuay(pen, width, height, ground, palette);
}

export function drawHarbourLife(
  pen,
  width,
  height,
  tick,
  { time = "morning", ground = usualGround(height) } = {},
) {
  const { glint } = PALETTES[time];
  const horizon = ground - SEA_DEPTH;
  for (let index = 0; index < width / 9; index++) {
    const drift = (tick >> 2) * (index % 2 ? 1 : -1);
    const x = (index * 47 + drift + width * 4) % width;
    fill(pen, glint, x, horizon + 4 + ((index * 17) % 34), 3 + (index % 3), 1);
  }
  if (time === "night") return;
  for (let index = 0; index < 3; index++) {
    const x = ((tick + index * 160) % (width + 40)) - 20;
    const y = 16 + index * 13 + ((tick + index) % 3);
    const wing = (tick + index) % 4 < 2 ? 1 : -1;
    fill(pen, GULL, x, y, 2, 1);
    fill(pen, GULL, x - 2, y - wing, 2, 1);
    fill(pen, GULL, x + 2, y - wing, 2, 1);
  }
}
