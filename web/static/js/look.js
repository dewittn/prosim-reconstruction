import { drawFace } from "./faces.js";
import { drawGatehouse } from "./gatehouse.js";
import { drawHarbour, drawHarbourLife } from "./harbour.js";
import { drawIcon, setCursors } from "./icons.js";

const SCREEN_PIXELS_EACH = 2;
const MILLISECONDS_A_FRAME = 160;
const stillness = matchMedia("(prefers-reduced-motion: reduce)");

const SCENES = {
  harbour: { drawStill: drawHarbour, drawLife: drawHarbourLife },
  gatehouse: { drawStill: drawGatehouse },
};

function showBackdrop(canvas) {
  const { drawStill, drawLife } = SCENES[canvas.dataset.backdrop];
  const still = document.createElement("canvas");
  let tick = 0;

  function fitToPage() {
    const width = Math.ceil(canvas.clientWidth / SCREEN_PIXELS_EACH);
    const height = Math.ceil(canvas.clientHeight / SCREEN_PIXELS_EACH);
    if (!width || !height) return;
    for (const each of [canvas, still]) {
      each.width = width;
      each.height = height;
    }
    drawStill(still.getContext("2d"), width, height);
    draw();
  }

  function draw() {
    if (!still.width || !still.height) return;
    const pen = canvas.getContext("2d");
    pen.drawImage(still, 0, 0);
    drawLife?.(pen, canvas.width, canvas.height, tick);
  }

  new ResizeObserver(fitToPage).observe(canvas);
  if (!drawLife) return;
  setInterval(() => {
    if (stillness.matches) return;
    tick++;
    draw();
  }, MILLISECONDS_A_FRAME);
}

setCursors();
for (const canvas of document.querySelectorAll("[data-icon]")) {
  drawIcon(canvas, canvas.dataset.icon);
}
for (const canvas of document.querySelectorAll("[data-face]")) {
  drawFace(canvas, canvas.dataset.face);
}
for (const canvas of document.querySelectorAll("[data-backdrop]")) {
  showBackdrop(canvas);
}
