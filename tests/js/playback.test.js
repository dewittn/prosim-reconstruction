import { expect, test } from "bun:test";
import {
  lengthOf,
  linesOf,
  loadWord,
  placeOfInterest,
  viewMoment,
  WEEK_LASTS,
} from "../../web/static/js/playback.js";

const names = { 1: "Walt", 2: "Ines", 5: "Mabel" };
const stock = (start, arrived, made, taken, end) => ({
  start,
  came_in: arrived,
  made,
  taken,
  end,
});
const nothing = stock(0, 0, 0, 0, 0);

function machine(number, changes = {}) {
  return {
    machine: number,
    worker: number,
    makes: number < 5 ? "X'" : "X",
    hours: 40,
    setup_hours: 0,
    repair_hours: 0,
    hours_worked: 40,
    ran_out_of: null,
    in_training: false,
    ...changes,
  };
}

function played(changes = {}) {
  return {
    week: 2,
    machines: [1, 2, 3, 4, 5, 6, 7, 8, 9].map((number) => machine(number)),
    raw_materials: stock(9000, 1000, 0, 7000, 3000),
    parts: {
      "X'": stock(500, 100, 900, 1100, 400),
      "Y'": stock(10, 0, 0, 0, 10),
      "Z'": nothing,
    },
    products: { X: stock(200, 0, 800, 0, 1000), Y: nothing, Z: nothing },
    ordered: { X: 2000, Y: 100, Z: 0 },
    truck: null,
    happened: [],
    ...changes,
  };
}

const truckWeek = played({
  products: {
    X: stock(200, 0, 800, 1000, 0),
    Y: stock(300, 0, 0, 100, 200),
    Z: nothing,
  },
  truck: {
    percent_full: 52,
    loads: {
      X: { ordered: 2000, shipped: 1000, short: 1000, fine: 650 },
      Y: { ordered: 100, shipped: 100, short: 0, fine: 0 },
      Z: { ordered: 0, shipped: 0, short: 0, fine: 0 },
    },
  },
});
const at = (week, day, hour = 0) =>
  viewMoment(week, ((day + hour) / 5) * WEEK_LASTS);

test("a week starts with what was on hand and ends with what was left", () => {
  const first = viewMoment(played(), 0);
  expect(first.rawMaterials).toBe(10000);
  expect(first.parts).toEqual({ X: 600, Y: 10, Z: 0 });
  expect(first.products).toEqual({ X: 200, Y: 0, Z: 0 });
  for (const week of [played(), truckWeek]) {
    const last = viewMoment(week, lengthOf(week));
    expect(last.rawMaterials).toBe(3000);
    expect(last.parts).toEqual({ X: 400, Y: 10, Z: 0 });
    for (const [product, { end }] of Object.entries(week.products)) {
      expect(last.products[product]).toBe(end);
    }
  }
});

test("no stock is ever told as less than nothing", () => {
  const rounded = played({
    products: { X: stock(4130, 0, 700, 4831, 0), Y: nothing, Z: nothing },
    truck: {
      ...truckWeek.truck,
      loads: { ...truckWeek.truck.loads, X: { ordered: 8904, shipped: 4831 } },
    },
  });
  for (let time = 0; time <= lengthOf(rounded); time += 50) {
    const { products } = viewMoment(rounded, time);
    expect(products.X).toBeGreaterThanOrEqual(0);
  }
});

test("the truck loads on Friday, leaves with what was shipped, and no sooner", () => {
  expect(at(truckWeek, 3, 0.99).onTruck).toEqual({ X: 0, Y: 0, Z: 0 });
  const end = viewMoment(truckWeek, lengthOf(truckWeek));
  expect(end.onTruck).toEqual({ X: 1000, Y: 100, Z: 0 });
  expect(end.truck.X).toBe(0.5);
  expect(end.truckGone).toBeGreaterThan(0);
  expect(at(truckWeek, 4, 0.7).truckGone).toBe(0);
  expect(viewMoment(played(), WEEK_LASTS).truckGone).toBe(0);
});

test("a machine only stops for what happened to it", () => {
  const week = played({
    machines: [
      machine(1, { repair_hours: 4 }),
      machine(2, { ran_out_of: "raw materials" }),
      machine(3, { setup_hours: 4 }),
      machine(4, { hours: 0, hours_worked: 0, worker: 0 }),
      machine(5),
    ],
  });
  const running = (day, hour) =>
    at(week, day, hour).stations.map(({ isRunning }) => isRunning);
  expect(running(0, 0.1)).toEqual([true, true, false, false, true]);
  expect(running(1, 0.1)).toEqual([true, true, true, false, true]);
  expect(running(2, 0.1)).toEqual([false, true, true, false, true]);
  expect(running(2, 0.9)).toEqual([true, true, true, false, true]);
  expect(running(3, 0.5)).toEqual([true, false, true, false, true]);
  const stopped = [0, 1, 2, 3, 4].map((day) =>
    at(week, day, 0.1)
      .stations.filter(({ isStopped }) => isStopped)
      .map((station) => station.machine),
  );
  expect(stopped).toEqual([[], [], [1], [], []]);
});

const told = (week) =>
  [0, 1, 2, 3, 4].map((day) =>
    linesOf(week, names, day).map(({ text }) => text),
  );

test("a quiet week tells of nothing that didn't happen", () => {
  expect(told(played())).toEqual([
    ["Machines are starting up."],
    ["Parts are coming down to the shelf."],
    ["Halfway through."],
    ["Finished products are stacking up at the dock."],
    ["That's the week done."],
  ]);
});

test("each thing that happened is told on its day, by name", () => {
  const happened = [
    { what: "broke down", machine: 5, worker: 5, hours: 4 },
    { what: "changed over", machine: 1, worker: 1, hours: 1, makes: "Y'" },
    { what: "ran out", machine: 1, worker: 1, material: "raw materials" },
    { what: "ran out", machine: 2, worker: 2, material: "raw materials" },
    { what: "ran out", machine: 5, worker: 5, material: "X'" },
  ];
  const week = { ...truckWeek, happened };
  const [monday, , wednesday, thursday, friday] = told(week);
  expect(monday[1]).toBe("Walt spends 1 hour changing over to Y'.");
  expect(wednesday).toEqual([
    "Mabel's machine has stopped. The repair takes 4 hours.",
  ]);
  expect(thursday).toEqual([
    "Walt and Ines are out of raw materials.",
    "Mabel is out of X'.",
  ]);
  expect(friday).toEqual(["The truck is loaded and leaves 52% full."]);
  expect(placeOfInterest(week, 2)).toEqual({ column: 1, span: 1 });
  expect(placeOfInterest(week, 3)).toEqual({ column: 1, span: 1 });
  expect(placeOfInterest(week, 4)).toEqual({ column: 4, span: 2 });
  expect(placeOfInterest(played(), 4)).toBeNull();
});

test("an idle week and an empty truck make sense", () => {
  const idle = played({
    machines: truckWeek.machines.map((row) => ({
      ...row,
      worker: 0,
      hours: 0,
      hours_worked: 0,
    })),
    parts: { "X'": nothing, "Y'": nothing, "Z'": nothing },
    products: { X: nothing, Y: nothing, Z: nothing },
    truck: {
      percent_full: 0,
      loads: { X: { ordered: 10, shipped: 0, short: 10, fine: 7 } },
    },
  });
  expect(told({ ...idle, happened: [] })).toEqual([
    ["Every machine is off this week."],
    ["No parts are being made."],
    ["Halfway through."],
    ["No products are being finished."],
    ["The truck leaves empty."],
  ]);
});

test("the board says what is on hand, then what was loaded and short", () => {
  const word = (day, hour, product) =>
    loadWord(truckWeek, at(truckWeek, day, hour), product).words;
  expect(word(0, 0, "X")).toBe("200 on hand");
  expect(word(4, 0.3, "X")).toMatch(/loaded$/);
  expect(word(4, 0.9, "X")).toBe("1,000 short");
  expect(word(4, 0.9, "Y")).toBe("full");
  expect(word(4, 0.9, "Z")).toBe("none ordered");
});
