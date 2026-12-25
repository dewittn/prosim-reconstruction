import {
  AMBER,
  ENAMEL,
  GREEN,
  LINE,
  PAPER,
  RED,
  STEEL,
  WALL,
  WOOD,
} from "./factory-colors.js";
import { drawCrate, fill } from "./pixels.js";

const RED_LAMP_OFF = "#6E2019";
const PRESS_DROPS = [0, 4, 9, 4];
const ARM_REACHES = [0, 3, 5, 3];
const SMOKE = ["#6F7E79", "#8C9A95"];

function lampColor({ isOn, isRunning, isStopped }, tick) {
  if (isStopped) return tick % 2 ? RED : RED_LAMP_OFF;
  if (isRunning) return GREEN;
  return isOn ? AMBER : STEEL.dark;
}

function drawLamp(pen, x, y, station, tick) {
  fill(pen, LINE, x, y, 4, 4);
  fill(pen, lampColor(station, tick), x + 1, y + 1, 2, 2);
}

export function drawBreakdown(pen, x, y, tick) {
  for (let puff = 0; puff < 3; puff++) {
    const up = (tick * 2 + puff * 7) % 20;
    const size = 4 - Math.floor(up / 7);
    const across = x + 40 + ((puff * 5 + tick) % 9);
    fill(pen, SMOKE[puff % 2], across, y + 24 - up, size, size);
  }
}

export function drawPress(pen, x, y, station, tick) {
  const { makes, isOn, isRunning } = station;
  const drop = isRunning ? PRESS_DROPS[tick % 4] : 0;
  fill(pen, LINE, x + 29, y + 25, 32, 41);
  fill(pen, ENAMEL.base, x + 30, y + 26, 30, 9);
  fill(pen, ENAMEL.light, x + 30, y + 26, 30, 2);
  fill(pen, WALL.base, x + 34, y + 35, 22, 20);
  fill(pen, ENAMEL.dark, x + 30, y + 35, 4, 20);
  fill(pen, ENAMEL.dark, x + 56, y + 35, 4, 20);
  fill(pen, STEEL.dark, x + 42, y + 35, 6, 4 + drop);
  fill(pen, STEEL.base, x + 38, y + 38 + drop, 14, 4);
  fill(pen, STEEL.light, x + 38, y + 38 + drop, 14, 1);
  fill(pen, ENAMEL.base, x + 30, y + 55, 30, 10);
  fill(pen, ENAMEL.dark, x + 30, y + 62, 30, 3);
  fill(pen, STEEL.light, x + 32, y + 54, 26, 2);
  if (isOn) drawCrate(pen, makes, x + 42, y + (drop > 8 ? 50 : 49), 5);
  drawLamp(pen, x + 54, y + 29, station, tick);
}

export function drawBench(pen, x, y, station, tick) {
  const { makes, isOn, isRunning } = station;
  const rolled = isRunning ? tick * 2 : 0;
  const reach = isRunning ? ARM_REACHES[tick % 4] : 0;
  fill(pen, LINE, x + 27, y + 52, 36, 7);
  fill(pen, STEEL.dark, x + 28, y + 53, 34, 5);
  for (let roller = 0; roller < 6; roller++) {
    fill(pen, STEEL.light, x + 28 + ((roller * 6 + rolled) % 34), y + 53, 2, 1);
  }
  fill(pen, ENAMEL.dark, x + 31, y + 59, 4, 7);
  fill(pen, ENAMEL.dark, x + 55, y + 59, 4, 7);
  fill(pen, LINE, x + 43, y + 24, 18, 11);
  fill(pen, ENAMEL.base, x + 44, y + 25, 16, 9);
  fill(pen, ENAMEL.light, x + 44, y + 25, 16, 2);
  fill(pen, STEEL.dark, x + 49, y + 34, 4, 5 + reach);
  fill(pen, STEEL.light, x + 47, y + 39 + reach, 8, 2);
  if (isOn) {
    const slid = isRunning ? rolled % 17 : 6;
    drawCrate(pen, makes, x + 28 + slid, y + 45, 7);
    drawCrate(pen, makes, x + Math.min(55, 45 + slid), y + 45, 7);
  }
  drawLamp(pen, x + 55, y + 28, station, tick);
}

export function drawTrainingBoard(pen, x, y) {
  fill(pen, WOOD.dark, x + 4, y + 30, 8, 10);
  fill(pen, PAPER, x + 5, y + 32, 6, 7);
  fill(pen, GREEN, x + 6, y + 35, 1, 2);
  fill(pen, GREEN, x + 7, y + 36, 1, 1);
  fill(pen, GREEN, x + 8, y + 34, 2, 2);
}
