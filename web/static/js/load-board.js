import { chip } from "./floor-parts.js";
import { PRODUCTS, dither, drawCrate, fill } from "./pixels.js";
import { html } from "./tags.js";
import { count, listed, money, plural } from "./wording.js";

const CRATES_IN_A_BAY = 20;
const CRATES_A_ROW = 10;
const WORTH_SAYING = 50;
const WELL = "#17242f";
const EMPTY_PLACE = "#2b3f4d";

export function viewLoads({ floor, forecast }) {
  return PRODUCTS.map((product) => {
    const { estimate, owed } = floor.next_orders[product];
    const need = estimate + owed;
    const onHand = floor.products[product];
    const total = onHand + (forecast?.loads[product].made ?? 0);
    const share = (units) => (need > 0 ? units / need : 1);
    return {
      product,
      need,
      onHand,
      total,
      shareOnHand: share(onHand),
      share: share(total),
    };
  });
}

function wordFor(page, { need, onHand, total }) {
  if (!page.forecast) return html`<b>${count(onHand)} on hand</b>`;
  const gap = need - total;
  if (gap > 0) {
    return page.floor.truck_week === page.floor.week
      ? html`<b class="bad">${count(gap)} short</b>`
      : html`<b>${count(gap)} to go</b>`;
  }
  const words = -gap > WORTH_SAYING ? `${count(-gap)} spare` : "full";
  return html`<b class="good">${words}</b>`;
}

export const loadRow = ({ product, need, word, solid, share, spoken }) =>
  html`<div class="load" data-key="load-${product}">
    <p aria-hidden="true">${chip(product)}<span>${count(need)}</span>${word}</p>
    <canvas
      data-load="${product}"
      data-on-hand="${solid.toFixed(4)}"
      data-total="${share.toFixed(4)}"
      width="82"
      height="18"
      aria-hidden="true"
    ></canvas
    ><span class="vh">${product}: ${spoken}.</span>
  </div>`;

function plannedLoad(page, load) {
  const { product, need, onHand, total, shareOnHand, share } = load;
  const spoken = page.forecast
    ? `${count(total)} of ${count(need)} with this plan, ${count(onHand)} on hand now`
    : `${count(onHand)} of ${count(need)} on hand`;
  const word = wordFor(page, load);
  return loadRow({ product, need, word, solid: shareOnHand, share, spoken });
}

export const loadsBoard = (page) =>
  html`${viewLoads(page).map((load) => plannedLoad(page, load))}`;

export function drawLoads(place) {
  for (const canvas of place.querySelectorAll("canvas[data-load]")) {
    const { load, onHand, total } = canvas.dataset;
    const pen = canvas.getContext("2d");
    pen.clearRect(0, 0, canvas.width, canvas.height);
    const crates = Math.floor(Number(total) * CRATES_IN_A_BAY + 1e-6);
    const filled = Number(total) >= 1 ? CRATES_IN_A_BAY : Math.min(19, crates);
    const solid = Math.floor(Number(onHand) * CRATES_IN_A_BAY + 1e-6);
    for (let index = 0; index < CRATES_IN_A_BAY; index++) {
      const x = 1 + (index % CRATES_A_ROW) * 8;
      const y = index < CRATES_A_ROW ? 9 : 1;
      if (index < filled) {
        drawCrate(pen, load, x, y, 8);
        if (index >= solid) dither(pen, WELL, x + 1, y + 1, 6, 6);
      } else {
        fill(pen, EMPTY_PLACE, x + 1, y + 1, 6, 6);
        fill(pen, WELL, x + 2, y + 2, 4, 4);
      }
    }
  }
}

export const costBoard = ({ forecast }) =>
  forecast
    ? html`<span>Plan costs</span>
        <b>${money(Math.round(forecast.cost / 100) * 100)}</b>`
    : html`<span>Plan costs</span> <b>?</b>`;

function runningShort({ forecast, floor }) {
  const byWhat = new Map();
  for (const { worker, runs_out_of: what } of forecast.machines) {
    if (!what) continue;
    const names = byWhat.get(what) ?? [];
    byWhat.set(what, [...names, floor.workers[worker].name]);
  }
  return [...byWhat]
    .map(([what, names]) => `${listed(names)} will run out of ${what}.`)
    .join(" ");
}

export function forecastWords(page) {
  const mistakes = Object.keys(page.mistakes).length;
  if (mistakes) {
    return html`<b class="bad"
      >${plural(mistakes, "box").replace("boxs", "boxes")}
      ${mistakes === 1 ? "needs" : "need"} a change. The forecast waits for
      that.</b
    >`;
  }
  if (page.isWaiting) {
    return html`The site can't be reached, so this forecast is waiting. You can
    still change the plan.`;
  }
  if (page.forecastProblem) return html`${page.forecastProblem}`;
  const short = page.forecast && runningShort(page);
  if (short) return html`<b class="bad">${short}</b>`;
  return html`This forecast uses your estimate of each worker, so it's only as
  good as those.`;
}
