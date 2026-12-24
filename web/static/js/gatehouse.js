import { INK, blend, dither, drawCrate, fill } from "./pixels.js";

const TILE = { base: "#9db8a8", light: "#b5cbbb", line: "#93ae9e" };
const PANEL = {
  base: "#5f8474",
  dark: "#4b6c5e",
  light: "#83a694",
  groove: "#547767",
  edge: "#6f9584",
};
const FLOOR = { base: "#a7b8ac", light: "#c3d0c5", dark: "#93a69a" };
const CABINET = {
  base: "#6f8fa0",
  light: "#94afbc",
  drawer: "#4d6c7d",
  edge: "#86a4b3",
};
const BEIGE = "#d9d0b0";
const FRAME = "#cdd9cd";
const SKY = blend(["#5aa9cb", "#78bcd4", "#9accdb", "#bbdcdf", "#dbeae0"]);
const VIEW = {
  hills: "#84b0bf",
  shore: "#5f8fa2",
  sea: "#3f89a6",
  glint: "#79b6c6",
};
const NARROWEST_WITH_WINDOWS = 704;

function drawWall(pen, width, height) {
  const rail = Math.round(height * 0.56);
  fill(pen, TILE.base, 0, 0, width, rail);
  fill(pen, TILE.light, 0, 0, width, 3);
  for (let y = 10; y < rail; y += 10) {
    for (let x = (y / 10) % 2 ? 0 : 12; x < width; x += 24) {
      fill(pen, TILE.line, x, y, 23, 1);
      fill(pen, TILE.line, x, y, 1, 9);
    }
  }
  fill(pen, PANEL.base, 0, rail, width, height - rail);
  fill(pen, PANEL.dark, 0, rail, width, 2);
  fill(pen, PANEL.light, 0, rail + 2, width, 1);
  for (let x = 0; x < width; x += 32) {
    fill(pen, PANEL.groove, x, rail + 3, 1, height - rail);
    fill(pen, PANEL.edge, x + 1, rail + 3, 1, height - rail);
  }
}

function drawFloor(pen, width, floor) {
  fill(pen, PANEL.dark, 0, floor - 4, width, 4);
  fill(pen, FLOOR.base, 0, floor, width, 26);
  fill(pen, FLOOR.light, 0, floor, width, 1);
  for (let x = 0; x < width; x += 26) {
    fill(pen, FLOOR.dark, x, floor + 1, 13, 13);
    fill(pen, FLOOR.dark, x + 13, floor + 14, 13, 13);
  }
}

function drawCabinet(pen, x, floor) {
  fill(pen, INK, x, floor - 44, 24, 48);
  fill(pen, CABINET.base, x + 1, floor - 43, 22, 46);
  fill(pen, CABINET.light, x + 1, floor - 43, 22, 2);
  for (let y = floor - 39; y < floor + 3; y += 14) {
    fill(pen, CABINET.drawer, x + 3, y, 18, 12);
    fill(pen, CABINET.edge, x + 3, y, 18, 1);
    fill(pen, BEIGE, x + 9, y + 4, 6, 2);
  }
}

function drawPottedPlant(pen, x, floor) {
  fill(pen, INK, x + 3, floor - 11, 14, 15);
  fill(pen, "#b8432e", x + 4, floor - 10, 12, 13);
  fill(pen, "#d86f52", x + 4, floor - 10, 12, 2);
  for (let leaf = 0; leaf < 9; leaf++) {
    const angle = (leaf / 8) * Math.PI;
    for (let reach = 2; reach < 19; reach++) {
      const lift = reach > 12 ? 0 : reach * 0.3;
      fill(
        pen,
        reach % 5 < 3 ? "#2f7a4c" : "#4fc274",
        Math.round(x + 9 + Math.cos(angle) * reach * 0.8),
        Math.round(floor - 11 - Math.sin(angle) * reach - lift),
        2,
        2,
      );
    }
  }
}

function drawCrates(pen, x, floor) {
  const stack = [
    [0, 0, "X"],
    [9, 0, "Z"],
    [18, 0, "Y"],
    [4, 9, "Y"],
    [13, 9, "X"],
    [9, 18, "Z"],
  ];
  for (const [across, up, product] of stack) {
    drawCrate(pen, product, x + across, floor - 5 - up, 9);
  }
}

function drawWindow(pen, x) {
  fill(pen, INK, x - 2, 42, 40, 62);
  fill(pen, FRAME, x - 1, 43, 38, 60);
  SKY.slice(3, 11).forEach((color, index) => {
    fill(pen, color, x + 1, 45 + index * 5, 34, 5);
  });
  fill(pen, VIEW.hills, x + 1, 80, 34, 5);
  fill(pen, VIEW.shore, x + 8, 77, 9, 8);
  fill(pen, VIEW.shore, x + 24, 79, 7, 6);
  fill(pen, VIEW.sea, x + 1, 85, 34, 16);
  dither(pen, VIEW.glint, x + 1, 85, 34, 2);
  fill(pen, FRAME, x + 17, 45, 2, 56);
  fill(pen, FRAME, x + 1, 70, 34, 2);
  fill(pen, INK, x - 4, 104, 44, 4);
  fill(pen, BEIGE, x - 3, 105, 42, 2);
}

export function drawGatehouse(pen, width, height) {
  const floor = height - 26;
  drawWall(pen, width, height);
  drawFloor(pen, width, floor);
  drawCabinet(pen, 6, floor);
  drawCabinet(pen, 30, floor);
  drawPottedPlant(pen, 58, floor);
  drawCrates(pen, width - 34, floor);
  drawCabinet(pen, width - 62, floor);
  drawPottedPlant(pen, width - 88, floor);
  if (width > NARROWEST_WITH_WINDOWS) {
    drawWindow(pen, 7);
    drawWindow(pen, width - 43);
  }
}
