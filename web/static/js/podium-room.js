import { drawHarbour } from "./harbour.js";
import { drawPodium } from "./podium-scene.js";
import { lengthOf, viewPodium } from "./podium.js";

const MILLISECONDS_A_FRAME = 160;
const LONGEST_STEP = 250;
const LONGEST_WAIT_FOR_LETTERS = 1000;
const SETTLING = 700;
const FOOT_BELOW_GROUND = 6;
const TIMES = ["dusk", "night"];
const stillness = matchMedia("(prefers-reduced-motion: reduce)");

const lettersAreIn = () =>
  Promise.race([
    document.fonts.ready,
    new Promise((resolve) => setTimeout(resolve, LONGEST_WAIT_FOR_LETTERS)),
  ]);

function scaleOf(room, canvas) {
  const scale = Number(getComputedStyle(room).getPropertyValue("--k"));
  const canGrowTheRoom = getComputedStyle(canvas).position !== "absolute";
  if (!(scale >= 1) || canGrowTheRoom) throw new Error("There is no stage.");
  return scale;
}

function drawSkies({ width, height, ground }) {
  const skies = {};
  for (const time of TIMES) {
    skies[time] = document.createElement("canvas");
    skies[time].width = width;
    skies[time].height = height;
    const pen = skies[time].getContext("2d");
    drawHarbour(pen, width, height, { time, ground });
  }
  return skies;
}

export function showPodium(
  room,
  { pace, groundFrom, onLanding = () => {}, onFailure },
) {
  const canvas = room.querySelector("[data-stage]");
  const told = new Set();
  let steps = [];
  let settled = 0;
  let size = null;
  let skies = null;
  let elapsed = 0;
  let before = null;
  let frame = 0;
  let tick = 0;
  let watcher = null;
  let isOn = true;

  function carefully(act) {
    if (!isOn) return;
    try {
      act();
    } catch (problem) {
      isOn = false;
      cancelAnimationFrame(frame);
      watcher?.disconnect();
      canvas.remove();
      console.debug("The podium is left out.", problem);
      onFailure();
    }
  }

  function fit() {
    const { clientWidth, clientHeight } = room;
    const scale = scaleOf(room, canvas);
    const middle = Math.ceil(clientWidth / scale / 2);
    const width = middle * 2;
    const height = Math.ceil(clientHeight / scale);
    if (!width || !height) return;
    size = { width, height, middle, ground: groundFrom(scale) };
    canvas.width = width;
    canvas.height = height;
    canvas.style.width = `${width * scale}px`;
    canvas.style.height = `${height * scale}px`;
    canvas.style.left = `${Math.round(clientWidth / 2) - middle * scale}px`;
    skies = drawSkies(size);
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
    frame = requestAnimationFrame(play);
    elapsed += Math.min(LONGEST_STEP, now - (before ?? now));
    before = now;
    const isNewFrame = Math.floor(elapsed / MILLISECONDS_A_FRAME) !== tick;
    if (size && (elapsed < settled || isNewFrame)) carefully(show);
  }

  function start() {
    if (!isOn) return;
    cancelAnimationFrame(frame);
    before = null;
    if (!stillness.matches) frame = requestAnimationFrame(play);
    else if (size) carefully(show);
  }

  carefully(() => {
    steps = JSON.parse(room.dataset.podium);
    settled = lengthOf(steps, pace) + SETTLING;
    watcher = new ResizeObserver(() => carefully(fit));
    fit();
    for (const each of [room, ...room.querySelectorAll("[data-plate]")]) {
      watcher.observe(each);
    }
    stillness.addEventListener("change", start);
    lettersAreIn().then(start);
  });
  return isOn;
}
