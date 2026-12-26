import { afterEach, expect, test } from "bun:test";
import { factoryRooms } from "../../web/static/js/floor-rooms.js";
import { followForecast } from "../../web/static/js/forecasts.js";
import { forecastWords } from "../../web/static/js/load-board.js";
import { viewCrew, viewStations } from "../../web/static/js/plan-view.js";
import { truckWindow } from "../../web/static/js/room-windows.js";
import { html } from "../../web/static/js/tags.js";
import { stationWindow } from "../../web/static/js/worker-windows.js";

const realFetch = globalThis.fetch;
afterEach(() => {
  globalThis.fetch = realFetch;
});

const rules = {
  regular_hours: 40,
  most_hours: 60,
  overtime_multiplier: 1.5,
  rates: { "X'": 60, "Y'": 50, "Z'": 40, X: 40, Y: 30, Z: 20 },
  late_products: { X: 1, Y: 2, Z: 3 },
  weeks_between_trucks: 4,
  weeks_off_before_leaving: 2,
};
const row = {
  machine: 3,
  worker: 3,
  makes: "Z'",
  setup_hours: 2,
  good: 1018,
  rejects: 77,
  runs_out_of: "",
};

function pageWith(typed = {}, more = {}) {
  const values = {
    m3_operator: "3",
    m3_part_type: "3",
    m3_hours: "40",
    quality_budget: "750",
    maintenance_budget: "1250",
    ...typed,
  };
  const workers = {
    1: { name: "Walt", standing: "on the payroll", weeks_off: 0 },
    3: { name: "Rosa", standing: "on the payroll", weeks_off: 0 },
  };
  for (const worker of Object.values(workers)) worker.last_weeks = [];
  const stations = viewStations(values, workers);
  return {
    values,
    stations,
    crew: viewCrew(stations, values, workers, 2),
    rules,
    floor: {
      week: 2,
      truck_week: 4,
      workers,
      raw_materials: 0,
      parts: { "X'": 5, "Y'": 0, "Z'": 0 },
      products: { X: 0, Y: 0, Z: 0 },
      next_orders: {
        X: { estimate: 6000, owed: 70 },
        Y: { estimate: 5000, owed: 0 },
        Z: { estimate: 4000, owed: 0 },
      },
      on_the_way: [
        { what: "Raw Materials (Reg)", amount: 10000, week_due: 2 },
        { what: "Raw Materials (Exp)", amount: 300, week_due: 3 },
        { what: "Finished Part Y'", amount: 200, week_due: 2 },
        { what: "Finished Part Z'", amount: 900, week_due: 3 },
      ],
    },
    selection: { machine: 3 },
    limits: { longest_box: 12, longest_note: 200 },
    mistakes: {},
    isOpen: true,
    showsForecasts: true,
    fileOf: () => ({ estimate: "", note: "", says: "" }),
    forecast: { machines: [row, row, row, row, row, row, row, row, row] },
    ...more,
  };
}

const plain = (tags) =>
  `${tags}`
    .replace(/<[^>]*>/g, " ")
    .replaceAll("&#39;", "'")
    .replace(/\s+/g, " ");
const labels = (page) =>
  [...`${factoryRooms(page)}`.matchAll(/aria-label="([^"]*)"/g)].map(
    ([, label]) => label.replaceAll("&#39;", "'"),
  );
const machine3 = (page) => plain(stationWindow(page, page.stations[2]));

test("a machine shows the good pieces of the plan on screen", () => {
  expect(machine3(pageWith())).toContain("At your estimate, 1,018 good Z'");
  expect(machine3(pageWith({ m3_part_type: "2" }))).toContain("? good Y'");
  expect(machine3(pageWith({ m3_operator: "1" }))).toContain("? good Z'");
  const waiting = { isBehind: true, isWaiting: true };
  expect(machine3(pageWith({}, waiting))).toContain("? good Z'");
});

test("overtime starts after the regular hours and reads as typed", () => {
  const hint = (hours) => machine3(pageWith({ m3_hours: hours }));
  expect(hint("40")).toContain("No overtime, 2 lost changing over");
  expect(hint("35")).toContain("No overtime");
  expect(hint("42.3")).toContain("2.3 hours at time and a half");
});

test("only a worker who is off the plan waits at the gate", () => {
  const off = { m3_hours: "0" };
  expect(machine3(pageWith(off))).toContain("Rosa waits at the gate");
  const elsewhere = { ...off, m1_operator: "3", m1_hours: "40" };
  expect(machine3(pageWith(elsewhere))).not.toContain("gate");
});

test("rooms say what the picture shows, with only today's arrivals", () => {
  const told = labels(pageWith());
  expect(told).toContain(
    "Storeroom, 10,000 units of raw material on hand, counting what arrives today",
  );
  expect(told).toContain(
    "Parts shelf, 5 X', 200 Y' and 0 Z' on hand, counting what arrives today",
  );
  expect(told).toContain(
    "Office, $750 for quality checks and $1,250 for machine upkeep",
  );
});

test("a part type that isn't on the list is told as nothing chosen", () => {
  expect(labels(pageWith({ m3_part_type: "" }))[2]).toStartWith(
    "Rosa, parts machine 3, with nothing chosen to make for 40 hours",
  );
});

test("the truck tells the new order and what is owed apart", () => {
  expect(plain(truckWindow(pageWith({}, { keepLink: "" })))).toContain(
    "New order Owed Late, each X 6,000 70",
  );
});

test("a worker nobody has seen has an empty file and a starting guess", () => {
  const file = machine3(pageWith());
  expect(file).toContain("Just a starting guess");
  expect(file).toContain("Nobody has seen Rosa work yet.");
  expect(file).not.toContain("Worked out");
});

test("a known worker's file holds the record and the pace shown by the rule", () => {
  const page = pageWith({}, { fileOf: () => ({ estimate: "90", says: "" }) });
  page.floor.workers[3].last_weeks = [
    { week: 1, makes: "Z'", hours_worked: 38, good: 1201, rejects: 9 },
  ];
  page.floor.workers[3].worked_out = { week: 1, percent: 87 };
  const file = machine3(page);
  expect(file).toContain("of standard pace");
  expect(file).toContain("1,201");
  expect(file).not.toMatch(/Just a starting guess|Nobody has seen/);
  expect(file).toContain("Worked out from week 1: 87%");
});

test("the words about the forecast are safe to put on the page", () => {
  const told = (more) => {
    const words = forecastWords(pageWith({}, more));
    expect(words).toBeObject();
    return `${html`${words}`}`.replace(/\s+/g, " ").replaceAll("&#39;", "'");
  };
  expect(told({ isWaiting: true })).toContain("The site can't be reached");
  expect(told({ forecast: null })).toContain("it's only as good as those");
  expect(told({ forecastProblem: "<i>No & no" })).toBe("&lt;i&gt;No &amp; no");
  const machines = [{ worker: 3, runs_out_of: "raw materials" }];
  expect(told({ forecast: { machines } })).toContain('<b class="bad">Rosa');
});

test("a forecast of an older plan is never used", async () => {
  const answers = [];
  globalThis.fetch = () =>
    new Promise((answer) => {
      answers.push((good) => answer(new Response(JSON.stringify({ good }))));
    });
  const news = [];
  const refresh = followForecast({
    address: "http://plant.test/forecast",
    readPlan: () => ({}),
    onNews: (told) => news.push(told),
  });
  const asked = async (count) => {
    while (answers.length < count) await Bun.sleep(5);
  };
  refresh();
  await asked(1);
  refresh();
  answers[0]("old");
  await asked(2);
  answers[1]("new");
  while (!news.length) await Bun.sleep(5);
  expect(news).toEqual([{ forecast: { good: "new" } }]);
});
