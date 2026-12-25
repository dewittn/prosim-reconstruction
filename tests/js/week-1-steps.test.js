import { expect, test } from "bun:test";
import { lookFrom } from "../../web/static/js/looking-back.js";
import { placesIn, whatLouSays } from "../../web/static/js/lou-words.js";
import { placesOf } from "../../web/static/js/week-1-places.js";
import {
  asItWas,
  markShown,
  pathTo,
  stepsOf,
  viewAgain,
  viewStep,
} from "../../web/static/js/week-1-steps.js";

const MACHINES = [1, 2, 3, 4, 5, 6, 7, 8, 9];
const plan = {
  quality_budget: "750",
  maintenance_budget: "500",
  raw_materials_regular: "10000",
  raw_materials_expedited: "10000",
  part_orders_x: "600",
  part_orders_y: "500",
  part_orders_z: "400",
};
for (const machine of MACHINES) {
  plan[`m${machine}_operator`] = String(machine);
  plan[`m${machine}_training`] = "0";
  plan[`m${machine}_part_type`] = "3";
  plan[`m${machine}_hours`] = "40";
}
plan.m9_training = "1";
const week1 = { plan, machine: 9, worker: 9 };
const start = {
  ...plan,
  raw_materials_regular: "0",
  m9_operator: "0",
  m9_training: "0",
  m9_part_type: "1",
  m9_hours: "20",
  shown: "",
  files: "{}",
};
const facts = {
  week_1: { ...week1, start },
  floor: {
    week: 1,
    truck_week: 7,
    starting_guess: 75,
    workers: { 9: { name: "Pim" }, 10: { name: "Otis" } },
  },
  rules: {
    waits: { raw_materials_regular: 3 },
    raw_material_order_cost: 1200,
    hiring_cost: 310,
    training_cost: 200,
    regular_hours: 40,
    weeks_between_trucks: 4,
    late_products: { X: 0.65, Y: 1.5, Z: 2.8 },
  },
};
const does = {
  material: { raw_materials_regular: "10000" },
  worker: { m9_operator: "9" },
  product: { m9_part_type: "3" },
  hours: { m9_hours: "40" },
  training: { m9_training: "1" },
};
const ORDER = [
  "place",
  "material",
  "worker",
  "product",
  "hours",
  "training",
  "office",
  "truck",
  "forecast",
];
const nameOf = (values) => viewStep(values, week1).name;
const done = (values, name) => ({
  ...values,
  ...(does[name] ?? { shown: markShown(values, name) }),
});
const finished = ORDER.reduce(done, start);

test("the steps come one after another", () => {
  expect(stepsOf(9).map(({ name }) => name)).toEqual(ORDER);
  let values = start;
  for (const name of ORDER) {
    expect(nameOf(values)).toBe(name);
    values = done(values, name);
  }
  expect(nameOf(values)).toBe("send");
});

test("a step done early counts, whichever it is", () => {
  for (const early of ORDER) {
    let values = done(start, early);
    const asked = [];
    while (nameOf(values) !== "send") {
      asked.push(nameOf(values));
      values = done(values, nameOf(values));
    }
    expect(asked).toEqual(ORDER.filter((name) => name !== early));
  }
});

test("a step that is undone is asked for again", () => {
  for (const [name, boxes] of Object.entries(does)) {
    const [field] = Object.keys(boxes);
    expect(nameOf({ ...finished, [field]: start[field] })).toBe(name);
    expect(nameOf({ ...finished, [field]: "" })).toBe(name);
  }
});

test("a step done differently is still waited for", () => {
  const otherwise = {
    material: { raw_materials_regular: "9000" },
    worker: { m9_operator: "10" },
    product: { m9_part_type: "2" },
    hours: { m9_hours: "45" },
    training: { m9_training: "0" },
  };
  for (const [name, boxes] of Object.entries(otherwise))
    expect(nameOf({ ...finished, ...boxes })).toBe(name);
});

test("the same number can be written another way, but not as something else", () => {
  for (const same of ["10000.0", " 10000 ", "010000"])
    expect(nameOf({ ...finished, raw_materials_regular: same })).toBe("send");
  for (const other of ["1e4", "0x2710", "10,000", "-10000", "ten"])
    expect(nameOf({ ...finished, raw_materials_regular: other })).toBe(
      "material",
    );
});

test("any other change is found at the end, and only that is put back", () => {
  const asked = Object.values(does).flatMap(Object.keys);
  const others = Object.keys(plan).filter((field) => !asked.includes(field));
  expect(others).toHaveLength(Object.keys(plan).length - 5);
  for (const field of others) {
    const changed = { ...finished, [field]: "77" };
    const step = viewStep(changed, week1);
    expect(step).toMatchObject({ name: "differs", others: [field] });
    expect(asItWas(plan, step.others)).toEqual({ [field]: plan[field] });
    expect(nameOf({ ...changed, ...asItWas(plan, step.others) })).toBe("send");
  }
});

test("a change elsewhere does not stop a step, and Lou says what is waited for", () => {
  const step = viewStep({ ...start, shown: "place", m1_hours: "50" }, week1);
  expect(step).toEqual({
    name: "material",
    isTask: true,
    boxes: ["raw_materials_regular"],
    others: ["m1_hours"],
  });
  expect(whatLouSays(step, facts, start).waits).toBe(
    "Your other changes are kept. I'm still waiting for 10000 in the regular order.",
  );
});

test("Lou has something finished to say at every step", () => {
  for (const name of [...ORDER, "send", "differs"]) {
    const step = { name, isTask: Boolean(does[name]), others: ["m1_hours"] };
    const { says, waits } = whatLouSays(step, facts, start);
    expect(`${says} ${waits}`).not.toMatch(/undefined|NaN|null|\[object/);
    expect(says).toMatch(/^[A-Z].*[.]$/);
    const sentences = says.split(/[.?!](?: |$)/).filter(Boolean);
    expect(sentences.length).toBeLessThanOrEqual(3);
    expect(Boolean(waits)).toBe(Boolean(does[name]));
  }
});

test("the places that differ are named in words, and only the first few", () => {
  expect(placesIn(["m1_hours"])).toBe("the hours on parts machine 1");
  expect(placesIn(["m5_operator", "quality_budget"])).toBe(
    "the quality checks and the worker on assembly machine 1",
  );
  expect(placesIn(["m2_operator", "m2_training"])).toBe(
    "the worker and training on parts machine 2",
  );
  expect(placesIn(MACHINES.map((machine) => `m${machine}_hours`))).toBe(
    "the hours on parts machine 1, the hours on parts machine 2, the hours on parts machine 3 and 6 more",
  );
});

const saysAt = (changes) => {
  const values = { ...start, shown: "place", ...does.material, ...changes };
  return whatLouSays(viewStep(values, week1), facts, values);
};

test("Lou says who really stands where", () => {
  const empty = saysAt({});
  expect(empty.says).toStartWith(
    "Assembly machine 5 has nobody on it, and Pim is at the gate. Open the gate, choose Pim,",
  );
  expect(empty.waits).toBe("");

  const taken = saysAt({ m9_operator: "10" });
  expect(taken.says).toStartWith(
    "Otis is on assembly machine 5, and Pim is at the gate. Open the gate,",
  );
  expect(taken.waits).toBe("I'm still waiting for Pim on assembly machine 5.");

  const elsewhere = saysAt({ m3_operator: "9" });
  expect(elsewhere.says).toStartWith(
    "Assembly machine 5 has nobody on it, and Pim is on parts machine 3. Open Pim's machine,",
  );
  expect(elsewhere.waits).toBe(
    "Your other changes are kept. I'm still waiting for Pim on assembly machine 5.",
  );
  expect(saysAt({ m9_operator: "10", m3_operator: "9" }).says).toStartWith(
    "Otis is on assembly machine 5, and Pim is on parts machine 3.",
  );
});

test("Lou's prices and weeks come from the game", () => {
  const says = (name) =>
    whatLouSays({ name, others: ["m1_hours"] }, facts, start).says;
  expect(says("material")).toContain("put 10000 in the regular order");
  expect(says("material")).toContain("arrives in week 4,");
  expect(says("material")).toContain("costs $1,200,");
  expect(says("worker")).toContain("Hiring costs $310.");
  expect(says("training")).toContain("costs $200,");
  expect(says("truck")).toContain("at the end of week 7.");
  expect(says("truck")).toContain("every 4 weeks");
  expect(says("forecast")).toContain("75%");
});

test("every step points somewhere", () => {
  const page = { hand: null };
  for (const name of [...ORDER, "send"]) {
    const [first] = placesOf({ name, others: [] }, page, week1);
    expect(first).toBeTruthy();
  }
  const pointsAt = (field) =>
    placesOf({ name: "differs", others: [field] }, page, week1).at(-1);
  expect(pointsAt("m1_hours")).toBe('.station[data-machine="1"]');
  expect(pointsAt("quality_budget")).toBe('.cell[data-room="office"]');
  expect(pointsAt("part_orders_x")).toStartWith(".cell[data-room=");
});

test("Lou says what a box holds instead", () => {
  const waitsAt = (changes) => {
    const values = { ...start, shown: "place", ...changes };
    return whatLouSays(viewStep(values, week1), facts, values).waits;
  };
  const typed = (text, more) =>
    waitsAt({ raw_materials_regular: text, ...more });
  expect(typed("100000")).toBe("The regular order says 100000. Make it 10000.");
  expect(typed("lots ")).toBe("The regular order says lots. Make it 10000.");
  expect(typed("")).toBe("The regular order is empty. Make it 10000.");
  expect(typed("0")).toBe("");
  expect(typed("9000", { m1_hours: "50" })).toBe(
    "Your other changes are kept. The regular order says 9000. Make it 10000.",
  );
  const there = { ...does.material, ...does.worker };
  expect(waitsAt({ ...there, m9_part_type: "2" })).toBe(
    "Assembly machine 5 is set to Y. Make it Z.",
  );
  const hours = { ...there, ...does.product };
  expect(waitsAt({ ...hours, m9_hours: "4020" })).toBe(
    "The hours for assembly machine 5 say 4020. Make them 40.",
  );
  expect(waitsAt(hours)).toBe("");
});

test("every step before this one can be seen again, and no later one", () => {
  let values = start;
  ORDER.forEach((name, index) => {
    const path = pathTo(viewStep(values, week1), 9);
    expect(path).toEqual(ORDER.slice(0, index + 1));
    expect(lookFrom(path, name)).toEqual({
      before: ORDER[index - 1],
      after: undefined,
    });
    values = done(values, name);
  });
  expect(pathTo(viewStep(values, week1), 9)).toEqual([...ORDER, "send"]);
  const changed = viewStep({ ...values, m1_hours: "50" }, week1);
  expect(pathTo(changed, 9)).toEqual([...ORDER, "differs"]);
});

test("a step seen again says what was done and asks for nothing", () => {
  for (const name of ORDER) {
    const step = viewAgain(name, 9);
    const { says, waits } = whatLouSays(step, facts, finished);
    expect(step.isTask).toBe(false);
    expect(`${says} ${waits}`).not.toMatch(
      /undefined|NaN|null|waiting|\[object/,
    );
    expect(waits.startsWith("Done: ")).toBe(Boolean(does[name]));
  }
  const { says } = whatLouSays(viewAgain("worker", 9), facts, finished);
  expect(says).toStartWith("You put Pim on assembly machine 5.");
});
