import { chip } from "./floor-parts.js";
import { say, sayCount, sayIn } from "./language.js";
import { PRODUCTS, dither, drawCrate, fill } from "./pixels.js";
import { RAW_MATERIALS } from "./plan-view.js";
import { html } from "./tags.js";
import { count, listed, money } from "./wording.js";

const CRATES_IN_A_BAY = 20;
const CRATES_A_ROW = 10;
const WORTH_SAYING = 50;
const WELL = "#17242f";
const EMPTY_PLACE = "#2b3f4d";

export function viewLoads({ floor, forecast }) {
  return PRODUCTS.map((product) => {
    const { estimate, owed } = floor.next_orders[product];
    const need = estimate + owed;
    const stock = floor.products[product];
    const total = stock + (forecast?.loads[product].made ?? 0);
    const share = (units) => (need > 0 ? units / need : 1);
    return {
      product,
      need,
      stock,
      total,
      shareOnHand: share(stock),
      share: share(total),
    };
  });
}

export const onHand = (units) =>
  sayCount("{count} on hand", "{count} on hand", units, {
    count: count(units),
  });

const onHandNow = (units) =>
  sayCount("{count} on hand now", "{count} on hand now", units, {
    count: count(units),
  });

export const missing = (units) =>
  sayCount("{count} short", "{count} short", units, { count: count(units) });

export const full = () => sayIn("load of the truck", "full");

const spare = (units) =>
  sayCount("{count} spare", "{count} spare", units, { count: count(units) });

const toGo = (units) =>
  sayCount("{count} to go", "{count} to go", units, { count: count(units) });

function wordFor(page, { need, stock, total }) {
  if (!page.forecast) return html`<b>${onHand(stock)}</b>`;
  const gap = need - total;
  if (gap > 0) {
    return page.floor.truck_week === page.floor.week
      ? html`<b class="bad">${missing(gap)}</b>`
      : html`<b>${toGo(gap)}</b>`;
  }
  const words = -gap > WORTH_SAYING ? spare(-gap) : full();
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
    ><span class="vh"
      >${say("{label}: {words}.", { label: product, words: spoken })}</span
    >
  </div>`;

function plannedLoad(page, load) {
  const { product, need, stock, total, shareOnHand, share } = load;
  const spoken = page.forecast
    ? sayCount(
        "{count} of {need} with this plan, {stock}",
        "{count} of {need} with this plan, {stock}",
        total,
        { count: count(total), need: count(need), stock: onHandNow(stock) },
      )
    : sayCount(
        "{count} of {need} on hand",
        "{count} of {need} on hand",
        stock,
        { count: count(stock), need: count(need) },
      );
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

const inHundreds = (cost) => money(Math.round(cost / 100) * 100);

export const costBoard = ({ forecast }) =>
  html`<span>${say("Plan costs")}</span>
    <b>${forecast ? inHundreds(forecast.cost) : "?"}</b>`;

function willRunOut(names, what) {
  const values = { names: listed(names) };
  return what === RAW_MATERIALS
    ? sayCount(
        "{names} will run out of raw materials.",
        "{names} will run out of raw materials.",
        names.length,
        values,
      )
    : sayCount(
        "{names} will run out of {part}.",
        "{names} will run out of {part}.",
        names.length,
        { ...values, part: what },
      );
}

function runningShort({ forecast, floor }) {
  const byWhat = new Map();
  for (const { worker, runs_out_of: what } of forecast.machines) {
    if (!what) continue;
    const names = byWhat.get(what) ?? [];
    byWhat.set(what, [...names, floor.workers[worker].name]);
  }
  return [...byWhat].map(([what, names]) => willRunOut(names, what)).join(" ");
}

export function forecastWords(page) {
  const mistakes = Object.keys(page.mistakes).length;
  if (mistakes) {
    const words = sayCount(
      "{count} box needs a change. The forecast waits for that.",
      "{count} boxes need a change. The forecast waits for that.",
      mistakes,
    );
    return html`<b class="bad">${words}</b>`;
  }
  if (page.isWaiting) {
    return html`${say("The site can't be reached, so this forecast is waiting. You can still change the plan.")}`;
  }
  if (page.forecastProblem) return html`${page.forecastProblem}`;
  const short = page.forecast && runningShort(page);
  if (short) return html`<b class="bad">${short}</b>`;
  return html`${say("This forecast uses your estimate of each worker, so it's only as good as those.")}`;
}
