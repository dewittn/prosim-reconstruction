import {
  amountRow,
  box,
  chip,
  problemWith,
  slider,
  windowOf,
} from "./floor-parts.js";
import { say, sayCount } from "./language.js";
import { PRODUCTS } from "./pixels.js";
import { alreadyTags, html } from "./tags.js";
import {
  asSentence,
  capitalised,
  count,
  exactMoney,
  listed,
  money,
} from "./wording.js";

export const RUSH_ORDER = "Raw Materials (Exp)";
const RAW_MATERIAL = ["Raw Materials (Reg)", RUSH_ORDER];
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
  return { week, isTooLate: week > floor.weeks };
}

function regularOrder(page) {
  const { week, isTooLate } = arrival(
    page,
    page.rules.waits.raw_materials_regular,
  );
  return isTooLate
    ? say("Regular order, arrives after the last week")
    : say("Regular order, arrives week {week}", { week });
}

function rushOrder(page) {
  const { week, isTooLate } = arrival(
    page,
    page.rules.waits.raw_materials_expedited,
  );
  return isTooLate
    ? say("Rush order, arrives after the last week")
    : say("Rush order, arrives week {week}", { week });
}

function whenBoughtPartsArrive(page) {
  const { week, isTooLate } = arrival(page, page.rules.waits.purchased_parts);
  return isTooLate
    ? say("Bought parts arrive after the last week.")
    : say("Bought parts arrive week {week}.", { week });
}

function fact(name, amount) {
  return html`<dt>${name}</dt>
    <dd>${count(amount)}</dd>`;
}

export function storeWindow(page) {
  const { rules, floor, forecast } = page;
  const coming = floor.on_the_way
    .filter(isRawMaterial)
    .sort((one, other) => one.week_due - other.week_due);
  const uses = Object.entries(rules.raw_materials_per_part).map(
    ([part, units]) =>
      sayCount("{part} uses {count}", "{part} uses {count}", units, { part }),
  );
  const toPlace = say("{cost} to place, any size", {
    cost: money(rules.raw_material_order_cost),
  });
  return windowOf(
    "store",
    say("Storeroom"),
    "",
    html`<p>
        ${say("Parts are made from raw material. In units, {uses}.", { uses: listed(uses) })}
      </p>
      <dl class="facts well">
        ${fact(capitalised(say("on hand")), floor.raw_materials)}${coming.map(
          ({ week_due: week, amount }) =>
            fact(
              week === floor.week
                ? say("Arrives today")
                : say("Arrives week {week}", { week }),
              amount,
            ),
        )}${
          forecast && [
            fact(say("This plan uses"), forecast.raw_materials.used),
            fact(
              say("Left at the end of the week"),
              forecast.raw_materials.left,
            ),
          ]
        }
      </dl>
      ${amountRow(page, "raw_materials_regular", regularOrder(page), toPlace)}
      ${amountRow(page, "raw_materials_expedited", rushOrder(page), toPlace)}`,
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
    <td>${box(page, field, say("Buy {part}", { part }))}</td>
  </tr>`;
}

const onePart = (part) =>
  part === "X'" ? say("an {part}", { part }) : say("a {part}", { part });

function recipesOf({ recipes }) {
  const made = Object.entries(recipes).map(([product, parts]) => {
    const values = { product, parts: listed(Object.keys(parts).map(onePart)) };
    return say("a finished {product} needs {parts}", values);
  });
  return asSentence(capitalised(listed(made)));
}

export function shelfWindow(page) {
  const { rules, forecast } = page;
  const usable = `${Math.round(rules.share_of_new_parts_usable * 100)}%`;
  const prices = listed(
    KINDS.map(({ part }) =>
      say("{price} for {product}", {
        price: exactMoney(rules.part_prices[part]),
        product: part,
      }),
    ),
  );
  const [first, second] = forecast
    ? [say("Ready"), say("Needed")]
    : [capitalised(say("on hand")), say("Arrives today")];
  return windowOf(
    "shelf",
    say("Parts shelf"),
    "",
    html`<p>${say("Assembly takes parts from here.")} ${recipesOf(rules)}</p>
      <table class="mini">
        <thead>
          <tr>
            <th scope="col">${say("Part")}</th>
            <th scope="col">${first}</th>
            <th scope="col">${second}</th>
            <th scope="col">${say("Buy")}</th>
          </tr>
        </thead>
        <tbody>
          ${KINDS.map((kind) => shelfRow(page, kind))}
        </tbody>
      </table>
      ${KINDS.map(({ field }) => problemWith(page, field))}
      ${forecast && html`<p class="quiet">${say("Ready means on the shelf, arriving today, and {share} of the good parts made this week.", { share: usable })}</p>`}
      <p class="quiet">
        ${whenBoughtPartsArrive(page)}
        ${say("Each kind you order costs {cost} to place, and each part costs {prices} when it's used.", { cost: money(rules.parts_order_cost), prices })}
      </p>`,
  );
}

function rejectWords({ forecast }) {
  if (!forecast) {
    return say(
      "A higher quality budget lowers the share that is rejected, up to a point.",
    );
  }
  const rejects = forecast.machines.reduce((sum, row) => sum + row.rejects, 0);
  const share = (forecast.reject_rate * 100).toFixed(1);
  return sayCount(
    "About {share}% of work gets rejected, or {count} piece this week.",
    "About {share}% of work gets rejected, or {count} pieces this week.",
    rejects,
    { share, count: count(rejects) },
  );
}

export function officeWindow(page) {
  const upkeepHint = say(
    "How the maintenance budget worked in the original isn't known. Each repair costs {cost}.",
    { cost: money(page.rules.repair_cost) },
  );
  return windowOf(
    "office",
    say("Office"),
    "",
    html`<p>
        ${say("Two budgets cover the whole plant for the week, in dollars.")}
      </p>
      ${slider(page, { field: "quality_budget", label: say("Quality checks"), hint: rejectWords(page), ...BUDGETS.quality_budget })}
      ${slider(page, { field: "maintenance_budget", label: say("Machine upkeep"), hint: upkeepHint, ...BUDGETS.maintenance_budget })}`,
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
    : say("Only you and your teacher can see this plant.");
  return windowOf(
    "truck",
    say("Truck, week {week}", { week: floor.truck_week }),
    "",
    html`<p>
        ${sayCount("One truck every {count} week takes what customers ordered.", "One truck every {count} weeks takes what customers ordered.", rules.weeks_between_trucks)}
        ${say("You pay for each product that's late, and it's owed on the next truck.")}
      </p>
      <table class="mini">
        <thead>
          <tr>
            <th scope="col">${say("Product")}</th>
            <th scope="col">${say("New order")}</th>
            <th scope="col">${say("Owed")}</th>
            <th scope="col">${say("Late, each")}</th>
          </tr>
        </thead>
        <tbody>
          ${orders}
        </tbody>
      </table>
      <p class="quiet">
        ${say("The new order is an estimate until the truck leaves.")}
      </p>
      ${page.isOpen && html`<p class="quiet">${say("Click a worker or a room to look inside. To move someone, drag them onto another machine, or open their file and pick them up.")} ${others}</p>`}
      <p class="quiet">${alreadyTags(page.keepLink)}</p>`,
  );
}
