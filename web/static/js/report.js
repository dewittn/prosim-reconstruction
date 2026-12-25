import { drawHarbour } from "./harbour.js";
import { ROAD } from "./factory-colors.js";
import { afterEachChange } from "./live.js";
import { INK, PRODUCTS, fill } from "./pixels.js";
import { drawTruck } from "./stock-rooms.js";

const MILLISECONDS_A_FRAME = 160;
const SCREEN_PIXELS_EACH = 2;
const HEIGHT = 78;
const GROUND = 62;
const ROAD_TOP = 60;
const PAINTED_LINE = "#d9d0b0";
const HALF_A_TRUCK = 58;
const stillness = matchMedia("(prefers-reduced-motion: reduce)");
const strip = document.querySelector("[data-strip]");
const still = document.createElement("canvas");
let costsShown = "week";
let tick = 0;

function drawStrip() {
  const pen = strip.getContext("2d");
  const { width } = strip;
  pen.drawImage(still, 0, 0);
  fill(pen, ROAD, 0, ROAD_TOP, width, HEIGHT - ROAD_TOP);
  fill(pen, INK, 0, ROAD_TOP - 1, width, 1);
  for (let x = -((tick * 4) % 24); x < width; x += 24) {
    fill(pen, PAINTED_LINE, x, ROAD_TOP + 13, 12, 1);
  }
  const shares = strip.dataset.strip.split(",").map(Number);
  const load = PRODUCTS.map((product, index) => [product, shares[index]]);
  const left = Math.round(width / 2) - HALF_A_TRUCK;
  const bump = tick % 3 === 0 ? 1 : 0;
  drawTruck(pen, left, 5 + bump, Object.fromEntries(load));
}

function fitStrip() {
  const width = Math.ceil(strip.clientWidth / SCREEN_PIXELS_EACH);
  if (!width) return;
  for (const each of [strip, still]) {
    each.width = width;
    each.height = HEIGHT;
  }
  drawHarbour(still.getContext("2d"), width, HEIGHT, { ground: GROUND });
  drawStrip();
}

function showCosts() {
  for (const table of document.querySelectorAll("[data-costs]")) {
    table.hidden = table.dataset.costs !== costsShown;
  }
  for (const button of document.querySelectorAll("[data-shows]")) {
    button.ariaPressed = String(button.dataset.shows === costsShown);
  }
}

document.addEventListener("click", ({ target }) => {
  const button = target.closest("[data-shows]");
  if (!button) return;
  costsShown = button.dataset.shows;
  showCosts();
});
afterEachChange(showCosts);

if (strip) {
  new ResizeObserver(fitStrip).observe(strip);
  setInterval(() => {
    if (stillness.matches) return;
    tick++;
    drawStrip();
  }, MILLISECONDS_A_FRAME);
}
