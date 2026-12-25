import { expect, test } from "bun:test";
import {
  putOnMachine,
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

test("two workers trade places and take their training with them", () => {
  const values = sheet({ m3_training: "1", m3_hours: "50" });
  expect(putOnMachine(values, 8, 3, 40)).toEqual({
    m8_operator: "3",
    m8_training: "1",
    m3_operator: "8",
    m3_training: "0",
  });
});

test("someone from the gate takes the place and the hours", () => {
  expect(putOnMachine(sheet(), 4, 12, 40)).toEqual({ m4_operator: "12" });
  expect(putOnMachine(sheet({ m4_hours: "0" }), 4, 12, 40)).toEqual({
    m4_operator: "12",
    m4_hours: "40",
  });
  expect(putOnMachine(sheet({ m4_hours: "0" }), 4, 4, 40)).toEqual({
    m4_hours: "40",
  });
  expect(putOnMachine(sheet(), 4, 4, 40)).toEqual({});
  expect(putOnMachine(sheet(), 4, 0, 40)).toEqual({ m4_operator: "0" });
});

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

test("what people type never becomes a tag", () => {
  const note = `<b title="x">'&'</b>`;
  expect(`${html`<p>${note}${[1, html`<i>2</i>`]}${false}${null}</p>`}`).toBe(
    "<p>&lt;b title=&quot;x&quot;&gt;&#39;&amp;&#39;&lt;/b&gt;1<i>2</i></p>",
  );
});
