import { drawFace } from "./faces.js";
import { drawFigure } from "./figures.js";
import { drawIcon } from "./icons.js";
import { CREW } from "./crew.js";
import { drawClock, drawLaneTruck, drawRunButton } from "./machines.js";
import { drawCrate } from "./pixels.js";

function drawWorker(canvas, number) {
  const pen = canvas.getContext("2d");
  pen.clearRect(0, 0, canvas.width, canvas.height);
  drawFigure(pen, CREW[number], -1, 0);
}

function drawOneCrate(canvas, product) {
  drawCrate(canvas.getContext("2d"), product, 0, 0, canvas.width);
}

const PICTURES = {
  worker: drawWorker,
  crate: drawOneCrate,
  icon: drawIcon,
  face: drawFace,
  clock: drawClock,
  run: drawRunButton,
  truck: drawLaneTruck,
};

export function drawPictures() {
  for (const [kind, draw] of Object.entries(PICTURES)) {
    for (const canvas of document.querySelectorAll(`canvas[data-${kind}]`)) {
      draw(canvas, canvas.dataset[kind]);
    }
  }
}

export function blinkRunButton(tick) {
  const canvas = document.querySelector('[data-run="ready"]');
  if (canvas) drawRunButton(canvas, "ready", tick);
}
