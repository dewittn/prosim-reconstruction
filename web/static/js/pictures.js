import { drawFace } from "./faces.js";
import { drawIcon } from "./icons.js";
import { drawClock, drawLaneTruck, drawRunButton } from "./machines.js";

const PICTURES = {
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
