import { expect, test } from "bun:test";
import { plotChart } from "../../web/static/js/chart.js";

const line = (number, efficiency) => ({
  number,
  name: `Company ${number}`,
  efficiency,
});
const few = {
  weeks: [1, 2, 3],
  lines: [line(1, [60, 62, 64]), line(2, [60, 61, 63.9])],
  middle: null,
  lowest: null,
  highest: null,
  picked: 2,
};

test("better weeks are higher and later weeks further right", () => {
  const { lines, left, right } = plotChart(few, 900);
  const [first, , last] = lines[0].points;
  expect([first[0], last[0]]).toEqual([left, right]);
  expect(last[1]).toBeLessThan(first[1]);
});

test("labels never cover each other or leave the chart", () => {
  const level = {
    ...few,
    lines: [1, 2, 3, 4].map((n) => line(n, [60, 60, 55])),
  };
  const plot = plotChart(level, 900);
  const places = plot.lines.map(({ labelY }) => labelY).sort((a, b) => a - b);
  for (let index = 1; index < places.length; index++) {
    expect(places[index] - places[index - 1]).toBeGreaterThanOrEqual(20);
  }
  expect(places.at(-1)).toBeLessThanOrEqual(plot.bottom);
});

test("a full class shows the picked company, the leader, the middle and the range", () => {
  const plot = plotChart(
    {
      ...few,
      middle: [60, 60, 60],
      lowest: [50, 50, 50],
      highest: [64, 65, 66],
    },
    900,
  );
  expect(plot.lines.map(({ kind }) => kind)).toEqual([
    "leader",
    "chosen",
    "middle",
  ]);
  expect(plot.range).toHaveLength(6);
});

test("one week, all level, still has a scale", () => {
  const plot = plotChart({ ...few, weeks: [1], lines: [line(1, [60])] }, 300);
  expect(plot.levels.map(({ value }) => value)).toEqual([60, 65]);
  expect(Number.isFinite(plot.lines[0].points[0][0])).toBe(true);
});
