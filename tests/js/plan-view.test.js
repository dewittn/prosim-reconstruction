import { expect, test } from "bun:test";
import {
  nextPlace,
  viewCrew,
  viewStations,
} from "../../web/static/js/plan-view.js";
import { html } from "../../web/static/js/tags.js";

const hired = { standing: "on the payroll", weeks_off: 0 };
const free = { standing: "to hire", weeks_off: 0 };
const workers = {
  ...Object.fromEntries([1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => [n, hired])),
  12: free,
  13: { standing: "left for good", weeks_off: 0 },
};

function sheet(changes = {}) {
  const values = {};
  for (let machine = 1; machine <= 9; machine++) {
    values[`m${machine}_operator`] = String(machine);
    values[`m${machine}_training`] = "0";
    values[`m${machine}_part_type`] = "2";
    values[`m${machine}_hours`] = "40";
  }
  return { ...values, ...changes };
}

test("a machine whose worker won't come stands empty", () => {
  const values = sheet({
    m1_operator: "0",
    m2_operator: "40",
    m3_operator: "13",
    m4_operator: "5",
    m6_operator: "lots",
    m7_hours: "0",
    m8_operator: "7",
  });
  const stations = viewStations(values, workers);
  expect(stations.map(({ worker }) => worker)).toEqual([
    0, 0, 0, 0, 0, 0, 0, 7, 9,
  ]);
  expect(stations.map(({ why }) => why)).toEqual([
    "nobody",
    "no such worker",
    "left",
    "on two machines",
    "on two machines",
    "nobody",
    "",
    "",
    "",
  ]);
  const { leftOff } = viewCrew(stations, values, workers, 2);
  expect(leftOff.map(({ number }) => number)).toEqual([1, 2, 3, 4, 5, 6, 8]);
});

test("the last week off is told apart from the first", () => {
  const values = sheet({ m1_operator: "12", m2_hours: "0" });
  const tired = { ...workers, 1: { ...hired, weeks_off: 1 } };
  const stations = viewStations(values, tired);
  const { leftOff, toHire, gone } = viewCrew(stations, values, tired, 2);
  expect(leftOff).toEqual([
    { number: 1, machine: 0, leaves: true },
    { number: 2, machine: 2, leaves: false },
  ]);
  expect([toHire, gone]).toEqual([[], [13]]);
});

test("the arrows go from machine to machine and to the gate", () => {
  const walk = (place, ...keys) =>
    keys.map((key) => nextPlace(place, `Arrow${key}`));
  const all = ["Up", "Right", "Down", "Left"];
  expect(walk(1, ...all)).toEqual([null, 2, 5, null]);
  expect(walk(4, ...all)).toEqual([null, 5, 8, 3]);
  expect(walk(9, ...all)).toEqual([4, "gate", "gate", 8]);
  expect(walk("gate", ...all)).toEqual([5, null, null, 9]);
  expect(nextPlace(3, "Enter")).toBe(null);
});

test("what people type never becomes a tag", () => {
  const note = `<b title="x">'&'</b>`;
  expect(`${html`<p>${note}${[1, html`<i>2</i>`]}${false}${null}</p>`}`).toBe(
    "<p>&lt;b title=&quot;x&quot;&gt;&#39;&amp;&#39;&lt;/b&gt;1<i>2</i></p>",
  );
});
