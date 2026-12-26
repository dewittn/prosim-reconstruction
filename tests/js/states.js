import {
  MACHINES,
  fieldOf,
  viewCrew,
  viewStations,
  whatItMakes,
} from "../../web/static/js/plan-view.js";
import { changesFor, placeOf } from "../../web/static/js/trades.js";

const PRODUCTS = ["X", "Y", "Z"];
const PEOPLE = "Walt Ines Rosa Gus Mabel Theo Nadia Earl Pim Otis Fern Hank";
const NOTE = "Zzz";
export const NAMES = new Set([...PEOPLE.split(" "), NOTE]);

export const RULES = {
  regular_hours: 40,
  most_hours: 60,
  overtime_multiplier: 1.5,
  rates: { "X'": 60, "Y'": 50, "Z'": 40, X: 40, Y: 30, Z: 20 },
  raw_materials_per_part: { "X'": 1, "Y'": 2, "Z'": 3 },
  recipes: { X: { "X'": 1 }, Y: { "Y'": 1 }, Z: { "X'": 1, "Y'": 2, "Z'": 1 } },
  share_of_new_parts_usable: 0.6,
  waits: {
    raw_materials_regular: 3,
    raw_materials_expedited: 1,
    purchased_parts: 1,
  },
  raw_material_order_cost: 1200,
  parts_order_cost: 100,
  part_prices: { "X'": 0.8, "Y'": 1.5, "Z'": 2.25 },
  late_products: { X: 0.65, Y: 1.5, Z: 2.8 },
  weeks_between_trucks: 4,
  hiring_cost: 2700,
  training_cost: 1000,
  week_off_cost: 200,
  leaving_cost: 400,
  weeks_off_before_leaving: 2,
  repair_cost: 400,
};

function dice(seed) {
  let state = seed;
  const roll = () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state / 2 ** 32;
  };
  return {
    oneOf: (list) => list[Math.floor(roll() * list.length)],
    upTo: (most) => Math.floor(roll() * (most + 1)),
    happens: (share) => roll() < share,
  };
}

const each = (names, view) =>
  Object.fromEntries(names.map((name) => [name, view(name)]));

function peopleOf({ oneOf, upTo, happens }) {
  const everyone = PEOPLE.split(" ").map((name, index) => {
    const isOnThePayroll = index < 9;
    const other = happens(0.3) ? "left for good" : "to hire";
    const weeks = [
      {
        week: 1,
        machine: 1,
        makes: "X",
        hours_worked: 38,
        good: 90,
        rejects: 1,
      },
    ];
    const worked = upTo(2);
    return {
      name,
      standing: isOnThePayroll && happens(0.95) ? "on the payroll" : other,
      weeks_off: upTo(1),
      last_weeks: isOnThePayroll && happens(0.5) ? weeks : [],
      weeks_worked: worked,
      weeks_in_training: Math.min(worked, upTo(2)),
      worked_out: oneOf([null, { week: 1, percent: 87 }]),
    };
  });
  return Object.fromEntries(everyone.map((who, index) => [index + 1, who]));
}

function planOf({ oneOf, upTo, happens }) {
  const values = {
    week: "2",
    quality_budget: String(upTo(2500)),
    maintenance_budget: "500",
    raw_materials_regular: "0",
    raw_materials_expedited: "",
    part_orders_x: "0",
    part_orders_y: "12",
    part_orders_z: "0",
  };
  for (const machine of MACHINES) {
    const other = oneOf(["0", "77", "3", "11", "12"]);
    values[fieldOf(machine, "operator")] = happens(0.8)
      ? String(machine)
      : other;
    values[fieldOf(machine, "part_type")] = oneOf(["1", "2", "3", ""]);
    values[fieldOf(machine, "hours")] = oneOf(["0", "1", "40", "41", "52.5"]);
    values[fieldOf(machine, "training")] = oneOf(["0", "1"]);
  }
  return values;
}

function forecastOf({ oneOf, upTo }, stations) {
  const supply = () => ({ ready: upTo(900), needed: upTo(900) });
  return {
    cost: 40000 + upTo(9000),
    reject_rate: 0.123,
    loads: each(PRODUCTS, () => ({ made: upTo(9000) })),
    raw_materials: { used: upTo(9000), left: upTo(9000) },
    parts: each(["X'", "Y'", "Z'"], supply),
    machines: stations.map(({ machine, worker, makes }) => ({
      machine,
      worker,
      makes,
      setup_hours: oneOf([0, 1, 2, 4.5]),
      good: oneOf([1, 1018, upTo(2000)]),
      rejects: upTo(1),
      runs_out_of: worker ? oneOf(["", "", "raw materials", "X'"]) : "",
    })),
  };
}

function fileFor({ oneOf }) {
  const newer = {
    estimate: oneOf(["", "80"]),
    note: oneOf(["", NOTE]),
  };
  const file = { estimate: oneOf(["", "90"]), note: "", isBad: false };
  return oneOf([
    { ...file, says: "", newer: null },
    { ...file, says: NOTE, newer: null },
    { ...file, says: NOTE, newer },
  ]);
}

function orders({ upTo }) {
  return [
    ["Raw Materials (Reg)", 2],
    ["Raw Materials (Exp)", 3],
    ["Finished Part Y'", 2],
    ["Finished Part Z'", 3],
  ]
    .filter(() => upTo(1))
    .map(([what, week]) => ({ what, amount: upTo(9000), week_due: week }));
}

function floorOf(chance, workers) {
  const { oneOf, upTo } = chance;
  return {
    week: 2,
    weeks: oneOf([2, 4, 16]),
    truck_week: oneOf([2, 4]),
    starting_guess: 75,
    workers,
    raw_materials: upTo(3),
    parts: each(["X'", "Y'", "Z'"], () => upTo(900)),
    products: each(PRODUCTS, () => oneOf([0, 1, upTo(9000)])),
    next_orders: each(PRODUCTS, () => ({
      estimate: upTo(9000),
      owed: upTo(70),
    })),
    on_the_way: orders(chance),
  };
}

export function pageOf(seed) {
  const chance = dice(seed);
  const { oneOf, happens } = chance;
  const workers = peopleOf(chance);
  const values = planOf(chance);
  const stations = viewStations(values, workers);
  const showsForecasts = happens(0.7);
  const isMistaken = happens(0.3);
  const files = each(Object.keys(workers), () => fileFor(chance));
  return {
    values,
    stations,
    crew: viewCrew(stations, values, workers, 2),
    rules: { ...RULES, overtime_multiplier: oneOf([1.5, 1.5, 2]) },
    floor: floorOf(chance, workers),
    selection: oneOf([{ machine: 3 }, { worker: 12 }, { room: "gate" }]),
    gateShows: oneOf(["gate", "crew"]),
    limits: { longest_box: 12, longest_note: 60 },
    mistakes: isMistaken
      ? each(
          ["m2_hours", "quality_budget"].slice(0, 1 + (seed % 2)),
          () => NOTE,
        )
      : {},
    isSolo: happens(0.5),
    isOpen: happens(0.8),
    keepsFiles: true,
    showsForecasts,
    isWaiting: happens(0.1),
    isBehind: happens(0.2),
    forecastProblem: happens(0.1) ? NOTE : "",
    fileOf: (number) => files[number],
    keepLink: "",
    hand: happens(0.2) ? { worker: 1, mode: "button", from: 1, to: 3 } : null,
    forecast:
      showsForecasts && happens(0.9) ? forecastOf(chance, stations) : null,
  };
}

export function tradesFrom(before, seed) {
  const isFree = (number) =>
    before.floor.workers[number].standing !== "left for good";
  const chance = dice(seed);
  return Object.keys(before.floor.workers)
    .map(Number)
    .filter(isFree)
    .map((worker) => {
      const to = chance.oneOf([...MACHINES, "gate"]);
      const changes = changesFor(before, worker, to);
      const values = { ...before.values, ...changes };
      const { workers } = before.floor;
      const stations = viewStations(values, workers);
      const crew = viewCrew(stations, values, workers, 2);
      const forecast = chance.happens(0.8)
        ? forecastOf(chance, stations)
        : null;
      const hand = { worker, from: placeOf(before, worker), to, forecast };
      const after = { ...before, values, stations, crew, forecast };
      return { hand, after, hasChanges: Object.keys(changes).length > 0 };
    })
    .filter(({ hasChanges }) => hasChanges);
}

function whatHappened({ oneOf, happens }) {
  return MACHINES.filter(() => happens(0.4)).map((machine) => ({
    what: oneOf(["broke down", "changed over", "ran out"]),
    machine,
    worker: machine,
    hours: oneOf([1, 2, 4.5]),
    makes: whatItMakes(machine, "X"),
    material: oneOf(["raw materials", "X'"]),
  }));
}

export function weekPlayed(seed) {
  const chance = dice(seed);
  const { oneOf, upTo, happens } = chance;
  const isIdle = happens(0.2);
  const stock = () => {
    const [start, made] = [upTo(900), isIdle ? 0 : upTo(1) * 400];
    return { start, came_in: 0, made, taken: 0, end: start + made };
  };
  const load = () => {
    const [short, shipped] = [oneOf([0, 1, 40]), oneOf([0, 1, 700])];
    return { short, shipped };
  };
  return {
    machines: MACHINES.map((machine) => ({
      machine,
      worker: isIdle ? 0 : machine,
      makes: whatItMakes(machine, "Z"),
      hours: isIdle ? 0 : oneOf([0, 40]),
      setup_hours: 1,
      repair_hours: 0,
      hours_worked: 30,
      ran_out_of: null,
    })),
    raw_materials: stock(),
    parts: each(["X'", "Y'", "Z'"], stock),
    products: each(PRODUCTS, stock),
    ordered: each(PRODUCTS, () => oneOf([0, 1, 2000])),
    truck: happens(0.6)
      ? { percent_full: oneOf([0, 52, 100]), loads: each(PRODUCTS, load) }
      : null,
    happened: whatHappened(chance),
  };
}
