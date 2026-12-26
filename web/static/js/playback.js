import { say, sayCount, sayIn, toSay } from "./language.js";
import { full, missing, onHand } from "./load-board.js";
import { PRODUCTS } from "./pixels.js";
import { RAW_MATERIALS, makesParts } from "./plan-view.js";
import { count, listed } from "./wording.js";

export const DAYS = [
  { name: toSay("Monday"), short: toSay("Mon") },
  { name: toSay("Tuesday"), short: toSay("Tue") },
  { name: toSay("Wednesday"), short: toSay("Wed") },
  { name: toSay("Thursday"), short: toSay("Thu") },
  { name: toSay("Friday"), short: toSay("Fri") },
];
export const WEEK_LASTS = 9000;
const TRUCK_IS_GONE_AFTER = 10600;
const TRUCK_LEAVES_AT = 8700;
const [TUESDAY, WEDNESDAY, THURSDAY, FRIDAY] = [1, 2, 3, 4];
const REPAIRED_AT = WEDNESDAY + 0.8;
const RUNS_OUT_AT = THURSDAY + 0.3;
const EVERYONE_STOPS_AT = 4.85;
const LOADING_TAKES = 0.6;
const STOCK_SETTLES_EARLY = 1.15;
const FULL = 100;

const isIdle = ({ machines }) => machines.every(({ hours }) => !hours);
const madeOf = (stock) =>
  Object.values(stock).reduce((sum, { made }) => sum + made, 0);
const limited = (share) => Math.max(0, Math.min(1, share));

export const lengthOf = ({ truck }) =>
  truck ? TRUCK_IS_GONE_AFTER : WEEK_LASTS;

function skyAt(day) {
  if (day >= DAYS.length) return "dusk";
  const hour = day % 1;
  if (hour > 0.86) return "night";
  if (hour > 0.7) return "dusk";
  return hour < 0.14 ? "morning" : "day";
}

function viewMachine(row, day) {
  const { machine, worker, makes, hours, in_training: trains } = row;
  const isWorkedOn = hours > 0;
  const changed = isWorkedOn
    ? Math.min(TUESDAY, (row.setup_hours / hours) * DAYS.length)
    : 0;
  const isStopped =
    row.repair_hours > 0 && day >= WEDNESDAY && day < REPAIRED_AT;
  const stopsAt = row.ran_out_of ? RUNS_OUT_AT : EVERYONE_STOPS_AT;
  const isAtWork = row.hours_worked > 0 && day >= changed && day < stopsAt;
  return {
    machine,
    worker: isWorkedOn ? worker : 0,
    makes: makes.slice(0, 1),
    isOn: isWorkedOn,
    trains,
    isStopped,
    isRunning: isAtWork && !isStopped,
  };
}

function gone(milliseconds) {
  const seconds = Math.max(0, milliseconds - TRUCK_LEAVES_AT) / 1000;
  return Math.round(seconds * seconds * 90 + seconds * 12);
}

export function viewMoment(played, milliseconds) {
  const share = limited(milliseconds / WEEK_LASTS);
  const day = share * DAYS.length;
  const { truck } = played;
  const settled = limited(share * STOCK_SETTLES_EARLY);
  const between = (start, end) => Math.round(start + (end - start) * settled);
  const loaded = truck ? limited((day - FRIDAY) / LOADING_TAKES) : 0;
  const each = (view) =>
    Object.fromEntries(PRODUCTS.map((product) => [product, view(product)]));
  const onTruck = each((product) =>
    Math.round((truck?.loads[product].shipped ?? 0) * loaded),
  );
  const { raw_materials: raw, parts, products, ordered } = played;
  return {
    day: Math.min(FRIDAY, Math.floor(day)),
    time: skyAt(day),
    stations: played.machines.map((row) => viewMachine(row, day)),
    rawMaterials: between(raw.start + raw.came_in, raw.end),
    parts: each((product) => {
      const { start, came_in: arrived, end } = parts[`${product}'`];
      return between(start + arrived, end);
    }),
    products: each((product) => {
      const { start, taken, end } = products[product];
      return between(start, end + taken) - onTruck[product];
    }),
    onTruck,
    truck: each((product) =>
      ordered[product] ? onTruck[product] / ordered[product] : loaded,
    ),
    truckGone: truck ? gone(milliseconds) : 0,
    isLoaded: loaded === 1,
  };
}

const about = (what, wanted) =>
  what.happened.filter((event) => event.what === wanted);

function monday(played, names) {
  if (isIdle(played)) return [{ text: say("Every machine is off this week.") }];
  const changing = about(played, "changed over").map((event) => ({
    worker: event.worker,
    text: sayCount(
      "{name} spends {count} hour changing over to {product}.",
      "{name} spends {count} hours changing over to {product}.",
      event.hours,
      { name: names[event.worker], product: event.makes },
    ),
  }));
  return [{ text: say("Machines are starting up.") }, ...changing];
}

function tuesday(played) {
  if (madeOf(played.parts)) {
    return [{ text: say("Parts are coming down to the shelf.") }];
  }
  return [{ text: say("No parts are being made.") }];
}

function wednesday(played, names) {
  const broken = about(played, "broke down").map((event) => ({
    worker: event.worker,
    text: sayCount(
      "{name}'s machine has stopped. The repair takes {count} hour.",
      "{name}'s machine has stopped. The repair takes {count} hours.",
      event.hours,
      { name: names[event.worker] },
    ),
  }));
  return broken.length ? broken : [{ text: say("Halfway through.") }];
}

function isOutOf(names, what) {
  const values = { names: listed(names) };
  return what === RAW_MATERIALS
    ? sayCount(
        "{names} is out of raw materials.",
        "{names} are out of raw materials.",
        names.length,
        values,
      )
    : sayCount(
        "{names} is out of {part}.",
        "{names} are out of {part}.",
        names.length,
        { ...values, part: what },
      );
}

function thursday(played, names) {
  const short = Map.groupBy(
    about(played, "ran out"),
    ({ material }) => material,
  );
  if (short.size) {
    return [...short].map(([material, events]) => ({
      worker: events[0].worker,
      text: isOutOf(
        events.map(({ worker }) => names[worker]),
        material,
      ),
    }));
  }
  const text = madeOf(played.products)
    ? say("Finished products are stacking up at the dock.")
    : say("No products are being finished.");
  return [{ text }];
}

function howItLeaves({ loads, percent_full: percent }) {
  if (Object.values(loads).every(({ shipped }) => !shipped)) {
    return say("The truck leaves empty.");
  }
  return percent >= FULL
    ? say("The truck is loaded and leaves full.")
    : say("The truck is loaded and leaves {percent}% full.", { percent });
}

function friday({ truck }) {
  if (!truck) return [{ text: say("That's the week done.") }];
  return [{ icon: "truck", text: howItLeaves(truck) }];
}

const TELLERS = [monday, tuesday, wednesday, thursday, friday];

export const linesOf = (played, names, day) => TELLERS[day](played, names);

export function placeOfInterest(played, day) {
  if (day === FRIDAY && played.truck) return { column: 4, span: 2 };
  const wanted = { [WEDNESDAY]: "broke down", [THURSDAY]: "ran out" }[day];
  const [event] = wanted ? about(played, wanted) : [];
  if (!event) return null;
  const { machine } = event;
  return { column: makesParts(machine) ? machine : machine - 4, span: 1 };
}

export function loadWord({ truck, ordered }, moment, product) {
  if (!truck || moment.day < FRIDAY) {
    return { look: "", words: onHand(moment.products[product]) };
  }
  if (!moment.isLoaded) {
    const loaded = moment.onTruck[product];
    const words = sayCount("{count} loaded", "{count} loaded", loaded, {
      count: count(loaded),
    });
    return { look: "", words };
  }
  const { short } = truck.loads[product];
  return short > 0
    ? { look: "bad", words: missing(short) }
    : {
        look: "good",
        words: ordered[product]
          ? full()
          : sayIn("load of the truck", "none ordered"),
      };
}
