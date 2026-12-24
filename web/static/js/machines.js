import { CREAM, INK, fill } from "./pixels.js";

const BUTTONS = {
  lit: ["#1f8a48", "#4fc274", "#a5efb8"],
  ready: ["#17603a", "#38a45c", "#6fd08a"],
  early: ["#6d2218", "#b8432e", "#e08a70"],
  off: ["#3a464d", "#55646c", "#6b7c85"],
};
const TRUCKS = {
  picked: {
    cab: "#d9482f",
    roof: "#f58a6c",
    box: CREAM,
    shade: "#d9cc9f",
  },
  plain: {
    cab: "#8fa3a8",
    roof: "#b9c8cb",
    box: "#cfd6cf",
    shade: "#a9b4ae",
  },
};
const TICKS_A_BLINK = 6;
const TICKS_LIT = 4;

function drawDisc(pen, x, y, radius, color) {
  for (let row = -radius; row <= radius; row++) {
    const half = Math.floor(
      Math.sqrt(radius * radius - row * row + radius * 0.6),
    );
    fill(pen, color, x - half, y + row, half * 2 + 1, 1);
  }
}

function drawHand(pen, middle, degrees, length, thickness) {
  const angle = ((degrees - 90) * Math.PI) / 180;
  for (let step = 0; step <= length; step += 0.5) {
    const x = Math.round(middle + Math.cos(angle) * step);
    const y = Math.round(middle + Math.sin(angle) * step);
    fill(pen, INK, x, y, thickness, thickness);
  }
}

export function drawClock(canvas, time) {
  const [hours, minutes] = time.split(":").map(Number);
  const pen = canvas.getContext("2d");
  pen.clearRect(0, 0, 60, 60);
  drawDisc(pen, 30, 30, 28, INK);
  drawDisc(pen, 30, 30, 26, "#b8432e");
  drawDisc(pen, 30, 29, 25, "#cf6248");
  drawDisc(pen, 30, 30, 23, INK);
  drawDisc(pen, 30, 30, 22, CREAM);
  for (let hour = 0; hour < 12; hour++) {
    const angle = (hour * Math.PI) / 6;
    const size = hour % 3 ? 1 : 3;
    const x = Math.round(30 + Math.sin(angle) * 19) - (size >> 1);
    const y = Math.round(30 - Math.cos(angle) * 19) - (size >> 1);
    fill(pen, INK, x, y, size, size);
  }
  drawHand(pen, 29, ((hours % 12) + minutes / 60) * 30, 11, 3);
  drawHand(pen, 30, minutes * 6, 17, 1);
  drawDisc(pen, 30, 30, 2, "#b8432e");
}

export function drawRunButton(canvas, state, tick = 0) {
  const isLit = state === "ready" && tick % TICKS_A_BLINK < TICKS_LIT;
  const [dark, middle, light] = BUTTONS[isLit ? "lit" : state];
  const pen = canvas.getContext("2d");
  pen.clearRect(0, 0, 76, 76);
  fill(pen, INK, 2, 2, 72, 72);
  for (let y = 0; y < 70; y++) {
    for (let x = 0; x < 70; x++) {
      const isYellow = ((x + y) >> 3) % 2;
      fill(pen, isYellow ? "#ffc13b" : "#2a2a26", x + 3, y + 3);
    }
  }
  drawDisc(pen, 38, 39, 31, INK);
  drawDisc(pen, 38, 38, 29, "#6f8fa0");
  drawDisc(pen, 38, 39, 28, "#3b5363");
  drawDisc(pen, 38, 40, 25, INK);
  drawDisc(pen, 38, 39, 24, dark);
  drawDisc(pen, 38, 36, 23, middle);
  for (let step = 0; step < 26; step++) {
    const angle = Math.PI * (1.12 + step * 0.017);
    const x = Math.round(38 + Math.cos(angle) * 20);
    const y = Math.round(36 + Math.sin(angle) * 20);
    fill(pen, light, x, y, 2, 1);
  }
}

export function drawLaneTruck(canvas, look) {
  const { cab, roof, box, shade } = TRUCKS[look];
  const pen = canvas.getContext("2d");
  pen.clearRect(0, 0, 34, 16);
  fill(pen, INK, 0, 0, 23, 13);
  fill(pen, box, 1, 1, 21, 11);
  fill(pen, shade, 1, 9, 21, 3);
  fill(pen, INK, 22, 3, 11, 10);
  fill(pen, cab, 23, 4, 9, 8);
  fill(pen, roof, 23, 4, 9, 1);
  fill(pen, "#bfe0e6", 27, 5, 4, 3);
  for (const wheel of [3, 8, 25]) {
    fill(pen, INK, wheel, 11, 5, 5);
    fill(pen, "#a9c0c8", wheel + 2, 13, 1, 1);
  }
}
