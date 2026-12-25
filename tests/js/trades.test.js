import { expect, test } from "bun:test";
import { viewCrew, viewStations } from "../../web/static/js/plan-view.js";
import {
  saidOfDrop,
  tellTrade,
  tradeTag,
} from "../../web/static/js/trade-words.js";
import {
  changesFor,
  memoriesThatHold,
  memoriesToKeep,
  placeOf,
  whatTheyReplaced,
} from "../../web/static/js/trades.js";

const NAMES = ["Walt", "Ines", "Rosa", "Gus", "Mabel", "Theo", "Nadia", "Earl"];
const rules = {
  hiring_cost: 300,
  week_off_cost: 200,
  leaving_cost: 400,
  regular_hours: 40,
};

function crewOf(changes) {
  const nine = [...NAMES, "Pim"].map((name, index) => [
    index + 1,
    {
      name,
      standing: "on the payroll",
      weeks_off: 0,
      last_weeks: [{ week: 1, machine: index + 1 }],
    },
  ]);
  const free = { standing: "to hire", weeks_off: 0, last_weeks: [] };
  return {
    ...Object.fromEntries(nine),
    13: { ...free, name: "Vera", standing: "left for good" },
    26: { ...free, name: "Zeb" },
    27: { ...free, name: "Yun" },
    ...changes,
  };
}

function pageWith(typed = {}, { people, ...more } = {}) {
  const values = {};
  for (let machine = 1; machine <= 9; machine++) {
    values[`m${machine}_operator`] = String(machine);
    values[`m${machine}_training`] = "0";
    values[`m${machine}_part_type`] = "2";
    values[`m${machine}_hours`] = "40";
  }
  Object.assign(values, typed);
  const workers = crewOf(people);
  const stations = viewStations(values, workers);
  return {
    values,
    stations,
    crew: viewCrew(stations, values, workers, 2),
    floor: { workers, week: 2 },
    rules,
    showsForecasts: true,
    ...more,
  };
}

function dropOn(page, worker, to, people) {
  const changes = changesFor(page, worker, to);
  const after = pageWith({ ...page.values, ...changes }, { people });
  const hand = { worker, from: placeOf(page, worker), to };
  const { title, notes } = tellTrade(page, after, hand);
  return {
    changes,
    told: [title, ...notes],
    said: saidOfDrop(page, after, hand),
  };
}

test("two workers trade places and take their training with them", () => {
  const page = pageWith({ m3_training: "1", m3_hours: "50" });
  expect(dropOn(page, 3, 8)).toEqual({
    changes: {
      m8_operator: "3",
      m8_training: "1",
      m3_operator: "8",
      m3_training: "0",
    },
    told: ["Trade with Earl"],
    said: "Rosa is now on assembly machine 4. Earl is now on parts machine 3.",
  });
  expect(changesFor(page, 3, 3)).toEqual({});
});

test("a new worker takes the place of whoever is there", () => {
  const { changes, told, said } = dropOn(pageWith(), 26, 9);
  expect(changes).toEqual({ m9_operator: "26" });
  expect(told).toEqual(["Hire Zeb for $300", "Pim is left off, $200"]);
  expect(said).toBe("Zeb is now on assembly machine 5. Pim is at the gate.");
});

test("the second week off is told as leaving for good", () => {
  const people = {
    9: { ...crewOf()[9], weeks_off: 1 },
  };
  const page = pageWith({}, { people });
  const { told, said } = dropOn(page, 26, 9, people);
  expect(told[1]).toBe("Pim leaves for good, $400");
  expect(said).toContain("Pim is at the gate, and leaves for good this week.");
});

test("someone left at the gate switches the machine off, and back on", () => {
  const off = dropOn(pageWith(), 5, "gate");
  expect(off.changes).toEqual({ m5_hours: "0" });
  expect(off.told).toEqual([
    "Mabel is left off, $200",
    "The machine is switched off",
  ]);
  const page = pageWith(off.changes);
  expect(changesFor(page, 5, "gate")).toEqual({});
  const on = dropOn(page, 5, 5);
  expect(on.changes).toEqual({ m5_hours: "40" });
  expect(on.told).toEqual(["Mabel is back at work"]);
  expect(dropOn(page, 5, 7).told).toEqual([
    "Bring Mabel back",
    "Nadia is left off, $200",
  ]);
});

test("a trade with a machine that is off leaves the hours alone", () => {
  const { changes, told } = dropOn(pageWith({ m4_hours: "0" }), 3, 4);
  expect(changes).toEqual({ m4_operator: "3", m3_operator: "4" });
  expect(told).toEqual(["Rosa is left off, $200", "Gus is back at work"]);
});

test("two machines that are off trade workers and stay off", () => {
  const page = pageWith({ m3_hours: "0", m4_hours: "0" });
  expect(dropOn(page, 3, 4)).toEqual({
    changes: { m4_operator: "3", m3_operator: "4" },
    told: ["Trade with Gus"],
    said: "Rosa is now on parts machine 4, which is off.",
  });
  const empty = pageWith({ m3_hours: "0", m4_hours: "0", m4_operator: "0" });
  expect(dropOn(empty, 3, 4)).toMatchObject({
    changes: { m4_operator: "3", m3_operator: "0" },
    told: ["Move to parts machine 4"],
  });
});

test("undoing a hire leaves the machine as it was", () => {
  const hired = { m3_operator: "26" };
  const before = pageWith({ m3_hours: "0" });
  const memory = whatTheyReplaced(before, 3, new Map());
  expect(memory).toEqual({ number: 3, wasOff: true });
  expect(dropOn(before, 26, 3).changes).toEqual({ ...hired, m3_hours: "40" });
  expect(changesFor(pageWith(hired), 26, "gate", memory)).toEqual({
    m3_operator: "3",
    m3_hours: "0",
  });
  const again = whatTheyReplaced(pageWith(hired), 3, new Map([[26, memory]]));
  expect(again).toBe(memory);
  const nobody = whatTheyReplaced(pageWith({ m3_operator: "0" }), 3, new Map());
  const waiting = pageWith({ ...hired, m9_operator: "0" });
  expect(changesFor(waiting, 26, "gate", nobody)).toEqual({ m3_operator: "0" });
});

test("the tag tells more from less, against a forecast that is current", () => {
  const forecastOf = (good) => ({
    machines: Array.from({ length: 9 }, () => ({ good })),
  });
  const tagOf = (good, more) => {
    const page = pageWith({}, { forecast: forecastOf(1000), ...more });
    const after = pageWith({ ...page.values, ...changesFor(page, 3, 8) });
    const hand = { worker: 3, from: 3, to: 8, forecast: forecastOf(good) };
    return `${tradeTag(page, after, hand)}`;
  };
  expect(tagOf(1200)).toContain('<b class="good">+200</b>');
  expect(tagOf(900)).toContain('<b class="bad">−100</b>');
  expect(tagOf(1000)).toContain("no change");
  const behind = tagOf(1200, { isBehind: true });
  expect(behind).toContain("1,200");
  expect(behind).not.toContain("200</b>");
});

test("undoing a hire gives the machine its own worker back", () => {
  const page = pageWith({ m5_operator: "27", m9_operator: "26" });
  const undone = dropOn(page, 26, "gate");
  const on = (number) => ({ number, wasOff: false });
  expect(undone.changes).toEqual({ m9_operator: "9", m9_hours: "0" });
  expect(undone.told).toEqual([
    "Zeb isn't hired after all",
    "The machine is switched off",
  ]);
  const known = pageWith({ ...page.values, m9_operator: "9" });
  const hand = { worker: 26, from: 9, to: "gate" };
  expect(tellTrade(page, known, hand).notes).toEqual([
    "Pim takes the machine back",
  ]);
  expect(saidOfDrop(page, known, hand)).toBe(
    "Zeb isn't hired after all. Pim is now on assembly machine 5.",
  );
  expect(changesFor(page, 26, "gate", on(5))).toEqual({ m9_operator: "5" });
  expect(changesFor(page, 26, "gate", on(3))).toEqual({ m9_operator: "9" });
  const moved = pageWith({ m9_operator: "3", m3_operator: "26" });
  expect(changesFor(moved, 26, "gate", on(9))).toEqual({ m3_operator: "9" });
});

test("a hire is remembered as long as they stay on that machine", () => {
  const memory = { number: 3, wasOff: true };
  const memories = new Map([
    [26, memory],
    [27, { number: 5, wasOff: false }],
  ]);
  const page = pageWith({ m3_operator: "26" });
  const kept = JSON.parse(JSON.stringify(memoriesToKeep(memories, page)));
  expect([...memoriesThatHold(kept, page)]).toEqual([[26, memory]]);
  const elsewhere = pageWith({ m4_operator: "26" });
  expect(memoriesThatHold(kept, elsewhere).size).toBe(0);
  const people = { 26: { ...crewOf()[1], name: "Zeb" } };
  const nextWeek = pageWith({ m3_operator: "26" }, { people });
  expect(memoriesThatHold(kept, nextWeek).size).toBe(0);
});

test("nobody else is pulled in when a hire is undone", () => {
  const gusIsOff = { m4_hours: "0", m9_operator: "26" };
  const pimLeft = { 9: { ...crewOf()[13], name: "Pim" } };
  const page = pageWith(gusIsOff, { people: pimLeft });
  expect(changesFor(page, 26, "gate")).toEqual({
    m9_hours: "0",
    m9_operator: "0",
  });
});

test("any plan typed in Classic can be put right by hand", () => {
  const twice = pageWith({ m5_operator: "6" });
  expect(dropOn(twice, 5, 5)).toMatchObject({
    changes: { m5_operator: "5" },
    told: ["Bring Mabel back", "Theo is back at work"],
  });
  expect(changesFor(twice, 6, 5)).toEqual({ m6_operator: "0" });
  expect(changesFor(twice, 6, 6)).toEqual({ m5_operator: "0" });
  expect(dropOn(twice, 6, 3)).toMatchObject({
    changes: { m3_operator: "6", m5_operator: "3", m6_operator: "0" },
    told: ["Bring Theo back", "Rosa moves to assembly machine 1"],
  });
  expect(changesFor(twice, 3, 5)).toEqual({
    m5_operator: "3",
    m3_operator: "0",
  });
  for (const odd of ["", "0", "40", "13", "lots"]) {
    const page = pageWith({ m2_operator: odd, m2_training: "1" });
    expect(changesFor(page, 2, 2)).toEqual({ m2_operator: "2" });
    const { changes, told } = dropOn(page, 1, 2);
    expect(changes).toMatchObject({ m2_operator: "1", m1_operator: "0" });
    expect(told).toEqual(["Move to parts machine 2"]);
  }
  const blank = pageWith({ m2_operator: "", m2_hours: "" });
  expect(changesFor(blank, 2, 2)).toEqual({ m2_operator: "2", m2_hours: "40" });
  const half = pageWith({ m1_operator: "3", m3_hours: "0" });
  expect(changesFor(half, 3, 3)).toEqual({});
  expect(changesFor(half, 8, 3)).toEqual({
    m3_operator: "8",
    m8_operator: "0",
  });
});

test("without forecasts nothing is said about costs", () => {
  const page = pageWith({}, { showsForecasts: false });
  const after = pageWith({ m9_operator: "26" }, { showsForecasts: false });
  const people = { 9: { ...crewOf()[9], weeks_off: 1 } };
  const last = pageWith(after.values, { people, showsForecasts: false });
  for (const next of [after, last]) {
    expect(saidOfDrop(page, next, { worker: 26 })).toBe(
      "Zeb is now on assembly machine 5. Pim is at the gate.",
    );
  }
});

function ordersOf(all) {
  if (all.length < 2) return [all];
  return all.flatMap((first) =>
    ordersOf(all.filter((each) => each !== first)).map((rest) => [
      first,
      ...rest,
    ]),
  );
}

test("hires undone in any order bring the first plan back", () => {
  const third = { name: "June", standing: "to hire", weeks_off: 0 };
  const people = { 28: { ...third, last_weeks: [] } };
  const first = { m3_hours: "0", m5_hours: "0", m9_operator: "8" };
  first.m8_operator = "9";
  const hires = [26, 27, 28];
  for (const places of [
    [3, 5, 9],
    [3, 3, 8],
    [9, 8, 8],
    [5, 5, 5],
  ]) {
    for (const order of ordersOf(hires)) {
      const memories = new Map();
      let page = pageWith(first, { people });
      const start = page.values;
      hires.forEach((worker, index) => {
        const place = places[index];
        memories.set(worker, whatTheyReplaced(page, place, memories));
        const changes = changesFor(page, worker, place);
        page = pageWith({ ...page.values, ...changes }, { people });
      });
      for (const worker of order) {
        const changes = changesFor(page, worker, "gate", memories.get(worker));
        page = pageWith({ ...page.values, ...changes }, { people });
      }
      expect(page.values).toEqual(start);
    }
  }
});
