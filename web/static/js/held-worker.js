import { CREW } from "./crew.js";
import { drawFigure } from "./figures.js";
import { drawSmall } from "./icons.js";
import { html } from "./tags.js";

const [WIDTH, HEIGHT] = [28, 42];
const FIGURE = { x: 6, y: 14 };
const [ABOVE_THE_HAND, BELOW_THE_HAND] = [16, 26];
const BESIDE = { left: 40, top: -30 };
const GAP = 6;
let held = null;
let scale = 2;

function draw({ worker, hasFist }, kick) {
  const pen = held.querySelector("canvas").getContext("2d");
  pen.clearRect(0, 0, WIDTH, HEIGHT);
  drawFigure(pen, CREW[worker], FIGURE.x, FIGURE.y, { kick });
  if (hasFist) drawSmall(pen, "fist", FIGURE.x, 0);
}

export function takeInHand(looks) {
  held = document.createElement("div");
  held.className = "held";
  held.setAttribute("aria-hidden", "true");
  held.innerHTML = html`<canvas width="${WIDTH}" height="${HEIGHT}"></canvas>
    <div class="tag" hidden></div>`;
  const lot = document.querySelector(".lot");
  scale = Number(getComputedStyle(lot).getPropertyValue("--scale"));
  held.style.setProperty("--scale", scale);
  document.body.append(held);
  document.body.classList.add("carrying");
  draw(looks, 0);
}

function keepTagInSight() {
  const tag = held.querySelector(".tag");
  if (tag.hidden) return;
  const { x, y } = held.getBoundingClientRect();
  const { offsetWidth: width, offsetHeight: height } = tag;
  const room = innerWidth - GAP - width - x;
  const left = Math.max(GAP - x, Math.min(BESIDE.left, room));
  let { top } = BESIDE;
  if (left < BESIDE.left) top = -ABOVE_THE_HAND * scale - GAP - height;
  if (y + top < GAP) {
    top = left < BESIDE.left ? BELOW_THE_HAND * scale + GAP : GAP - y;
  }
  tag.style.left = `${left}px`;
  tag.style.top = `${Math.min(top, innerHeight - GAP - height - y)}px`;
}

export function moveHand({ x, y }, looks, kick = 0) {
  draw(looks, kick);
  held.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
  keepTagInSight();
}

export function tagHand(words) {
  const tag = held.querySelector(".tag");
  tag.innerHTML = words;
  tag.hidden = !`${words}`;
  keepTagInSight();
}

export function emptyHand() {
  held?.remove();
  held = null;
  document.body.classList.remove("carrying");
}
