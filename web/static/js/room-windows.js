import {
  amountRow,
  box,
  chip,
  problemWith,
  slider,
  windowOf,
} from "./floor-parts.js";
import { PRODUCTS } from "./pixels.js";
import { alreadyTags, html } from "./tags.js";
import { count, exactMoney, listed, money, plural } from "./wording.js";

const RAW_MATERIAL = ["Raw Materials (Reg)", "Raw Materials (Exp)"];
const BUDGETS = {
  quality_budget: { most: 2500, step: 50 },
  maintenance_budget: { most: 1500, step: 50 },
};
const KINDS = PRODUCTS.map((product) => ({
  product,
  part: `${product}'`,
  field: `part_orders_${product.toLowerCase()}`,
}));

export const FIELDS_IN_ROOMS = {
  store: ["raw_materials_regular", "raw_materials_expedited"],
  shelf: KINDS.map(({ field }) => field),
  office: Object.keys(BUDGETS),
};

const sumOf = (orders) => orders.reduce((sum, { amount }) => sum + amount, 0);

export function arrivalsToday({ floor }, isWanted) {
  const isToday = ({ week_due: week }) => week === floor.week;
  return sumOf(floor.on_the_way.filter(isToday).filter(isWanted));
}

export const isRawMaterial = ({ what }) => RAW_MATERIAL.includes(what);
export const isPart =
  (part) =>
  ({ what }) =>
    what === `Finished Part ${part}`;

function arrival({ floor }, wait) {
  const week = floor.week + wait;
  return week > floor.weeks ? "after the last week" : `week ${week}`;
}

function fact(name, amount) {
  return html`<dt>${name}</dt>
    <dd>${count(amount)}</dd>`;
}

export function storeWindow(page) {
  const { rules, floor, forecast } = page;
  const waits = rules.waits;
  const coming = floor.on_the_way
    .filter(isRawMaterial)
    .sort((one, other) => one.week_due - other.week_due);
  const uses = Object.entries(rules.raw_materials_per_part).map(
    ([part, units]) => `${part} uses ${units}`,
  );
  const toPlace = `${money(rules.raw_material_order_cost)} to place, any size`;
  return windowOf(
    "store",
    "Storeroom",
    "",
    html`<p>Parts are made from raw material. In units, ${listed(uses)}.</p>
      <dl class="facts well">
        ${fact("On hand", floor.raw_materials)}${coming.map(
          ({ week_due: week, amount }) =>
            fact(
              week === floor.week ? "Arrives today" : `Arrives week ${week}`,
              amount,
            ),
        )}${
          forecast && [
            fact("This plan uses", forecast.raw_materials.used),
            fact("Left at the end of the week", forecast.raw_materials.left),
          ]
        }
      </dl>
      ${amountRow(page, "raw_materials_regular", `Regular order, arrives ${arrival(page, waits.raw_materials_regular)}`, toPlace)}
      ${amountRow(page, "raw_materials_expedited", `Rush order, arrives ${arrival(page, waits.raw_materials_expedited)}`, toPlace)}`,
  );
}

function shelfRow(page, { product, part, field }) {
  const supply = page.forecast?.parts[part];
  const [first, second] = supply
    ? [supply.ready, supply.needed]
    : [page.floor.parts[part], arrivalsToday(page, isPart(part))];
  const isShort = supply && supply.needed > supply.ready;
  return html`<tr data-key="${part}">
    <th scope="row">${chip(product, true)}</th>
    <td>${count(first)}</td>
    <td class="${isShort ? "bad" : ""}">${count(second)}</td>
    <td>${box(page, field, `Buy ${part}`)}</td>
  </tr>`;
}

function recipesOf({ recipes }) {
  const made = Object.entries(recipes).map(
    ([product, parts]) =>
      `a finished ${product} needs ${listed(Object.keys(parts).map((part) => (part === "X'" ? `an ${part}` : `a ${part}`)))}`,
  );
  const words = listed(made);
  return `${words[0].toUpperCase()}${words.slice(1)}.`;
}

export function shelfWindow(page) {
  const { rules, forecast } = page;
  const usable = `${Math.round(rules.share_of_new_parts_usable * 100)}%`;
  const prices = listed(
    KINDS.map(
      ({ part }) => `${exactMoney(rules.part_prices[part])} for ${part}`,
    ),
  );
  const [first, second] = forecast
    ? ["Ready", "Needed"]
    : ["On hand", "Arrives today"];
  return windowOf(
    "shelf",
    "Parts shelf",
    "",
    html`<p>Assembly takes parts from here. ${recipesOf(rules)}</p>
      <table class="mini">
        <thead>
          <tr>
            <th scope="col">Part</th>
            <th scope="col">${first}</th>
            <th scope="col">${second}</th>
            <th scope="col">Buy</th>
          </tr>
        </thead>
        <tbody>
          ${KINDS.map((kind) => shelfRow(page, kind))}
        </tbody>
      </table>
      ${KINDS.map(({ field }) => problemWith(page, field))}
      ${forecast && html`<p class="quiet">Ready means on the shelf, arriving today, and ${usable} of the good parts made this week.</p>`}
      <p class="quiet">
        Bought parts arrive ${arrival(page, rules.waits.purchased_parts)}. Each
        kind you order costs ${money(rules.parts_order_cost)} to place, and each
        part costs ${prices} when it's used.
      </p>`,
  );
}

function rejectWords({ forecast }) {
  if (!forecast) {
    return "A higher quality budget lowers the share that is rejected, up to a point.";
  }
  const rejects = forecast.machines.reduce((sum, row) => sum + row.rejects, 0);
  const share = (forecast.reject_rate * 100).toFixed(1);
  return `About ${share}% of work gets rejected, or ${count(rejects)} pieces this week.`;
}

export function officeWindow(page) {
  return windowOf(
    "office",
    "Office",
    "",
    html`<p>Two budgets cover the whole plant for the week, in dollars.</p>
      ${slider(page, { field: "quality_budget", label: "Quality checks", hint: rejectWords(page), ...BUDGETS.quality_budget })}
      ${slider(page, { field: "maintenance_budget", label: "Machine upkeep", hint: `How the maintenance budget worked in the original isn't known. Each repair costs ${money(page.rules.repair_cost)}.`, ...BUDGETS.maintenance_budget })}`,
  );
}

export function truckWindow(page) {
  const { floor, rules } = page;
  const orders = PRODUCTS.map((product) => {
    const { estimate, owed } = floor.next_orders[product];
    return html`<tr>
      <th scope="row">${chip(product)}</th>
      <td>${count(estimate)}</td>
      <td>${count(owed)}</td>
      <td>${exactMoney(rules.late_products[product])}</td>
    </tr>`;
  });
  const others = page.isSolo
    ? ""
    : " Only you and your teacher can see this plant.";
  return windowOf(
    "truck",
    `Truck, week ${floor.truck_week}`,
    "",
    html`<p>
        One truck every ${plural(rules.weeks_between_trucks, "week")} takes what
        customers ordered. You pay for each product that's late, and it's owed
        on the next truck.
      </p>
      <table class="mini">
        <thead>
          <tr>
            <th scope="col">Product</th>
            <th scope="col">New order</th>
            <th scope="col">Owed</th>
            <th scope="col">Late, each</th>
          </tr>
        </thead>
        <tbody>
          ${orders}
        </tbody>
      </table>
      <p class="quiet">The new order is an estimate until the truck leaves.</p>
      ${page.isOpen && html`<p class="quiet">Click a worker or a room to look inside. To move someone, drag them onto another machine, or open their file and pick them up.${others}</p>`}
      <p class="quiet">${alreadyTags(page.keepLink)}</p>`,
  );
}
