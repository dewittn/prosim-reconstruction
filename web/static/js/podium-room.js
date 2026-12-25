import { drawHarbour } from "./harbour.js";
import { drawPodium } from "./podium-scene.js";
import { lengthOf, viewPodium } from "./podium.js";

const MILLISECONDS_A_FRAME = 160;
const LONGEST_STEP = 250;
const SETTLING = 700;
const FOOT_BELOW_GROUND = 6;
const stillness = matchMedia("(prefers-reduced-motion: reduce)");

export function showPodium(room, { pace, groundFrom, onLanding = () => {} }) {
  const canvas = room.querySelector("[data-stage]");
  const steps = JSON.parse(room.dataset.podium);
  const settled = lengthOf(steps, pace) + SETTLING;
  const skies = { dusk: null, night: null };
  const told = new Set();
  let size = null;
  let elapsed = 0;
  let before = null;
  let frame = 0;
  let tick = 0;

  function fit() {
    const { clientWidth, clientHeight } = room;
    const scale = Number(getComputedStyle(room).getPropertyValue("--k"));
    const middle = Math.ceil(clientWidth / scale / 2);
    const width = middle * 2;
    const height = Math.ceil(clientHeight / scale);
    if (!width || !height) return;
    const ground = groundFrom(scale);
    size = { width, height, middle, ground };
    canvas.width = width;
    canvas.height = height;
    canvas.style.width = `${width * scale}px`;
    canvas.style.height = `${height * scale}px`;
    canvas.style.left = `${Math.round(clientWidth / 2) - middle * scale}px`;
    for (const time of Object.keys(skies)) {
      skies[time] = document.createElement("canvas");
      skies[time].width = width;
      skies[time].height = height;
      const pen = skies[time].getContext("2d");
      drawHarbour(pen, width, height, { time, ground });
    }
    show();
  }

  function show() {
    const isStill = stillness.matches;
    if (isStill) elapsed = Math.max(elapsed, settled);
    tick = Math.floor(elapsed / MILLISECONDS_A_FRAME);
    const { width, height, middle, ground } = size;
    const foot = ground + FOOT_BELOW_GROUND;
    const place = { middle, foot, pace, isStill };
    const moment = viewPodium(steps, elapsed, place);
    const pen = canvas.getContext("2d");
    pen.drawImage(skies[moment.time], 0, 0);
    drawPodium(pen, moment, { width, height, tick, isStill });
    const news = moment.landed.filter((each) => !told.has(each));
    if (!news.length) return;
    for (const each of news) told.add(each);
    onLanding(news, told.size === steps.length);
  }

  function play(now) {
    elapsed += Math.min(LONGEST_STEP, now - (before ?? now));
    before = now;
    const isNewFrame = Math.floor(elapsed / MILLISECONDS_A_FRAME) !== tick;
    if (size && (elapsed < settled || isNewFrame)) show();
    frame = requestAnimationFrame(play);
  }

  function start() {
    cancelAnimationFrame(frame);
    before = null;
    if (!stillness.matches) frame = requestAnimationFrame(play);
    else if (size) show();
  }

  fit();
  const watcher = new ResizeObserver(fit);
  for (const each of [room, ...room.querySelectorAll("[data-plate]")]) {
    watcher.observe(each);
  }
  stillness.addEventListener("change", start);
  document.fonts.ready.then(start);
}
