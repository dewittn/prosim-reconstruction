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

const labels = (ends) =>
  plotChart({ ...few, lines: ends.map((end, n) => line(n, [60, end])) }, 900);

test("a label stays at its own line when there is room", () => {
  for (const { labelY, endY } of labels([80, 70, 60]).lines) {
    expect(labelY).toBeCloseTo(endY);
  }
});

test("a crowded group spreads around its own middle", () => {
  const { lines } = labels([90, 70, 70, 70, 50]);
  const moved = lines.map(({ labelY, endY }) => Math.round(labelY - endY));
  expect(moved.toSorted((a, b) => a - b)).toEqual([-20, 0, 0, 0, 20]);
  const joined = lines.filter(({ lead }) => lead);
  expect(joined.map(({ labelY, endY }) => labelY !== endY)).toEqual([
    true,
    true,
  ]);
  for (const { lead, labelY, endY } of joined) {
    expect(lead.map(([, y]) => y)).toEqual([endY, labelY]);
  }
});

test("a crowd at the bottom or the top stays inside", () => {
  for (const crowd of [
    [90, 60, 60, 60],
    [90, 90, 90, 60],
  ]) {
    const plot = labels(crowd);
    const places = plot.lines.map(({ labelY }) => labelY);
    expect(Math.min(...places)).toBeGreaterThanOrEqual(plot.top);
    expect(Math.max(...places)).toBeLessThanOrEqual(plot.bottom);
  }
});

test("the band runs from the lowest to the highest of each week", () => {
  const plot = plotChart(
    {
      ...few,
      middle: [60, 60, 60],
      lowest: [50, 51, 52],
      highest: [60, 65, 70],
    },
    900,
  );
  const [high, low] = [plot.range.slice(0, 3), plot.range.slice(3).reverse()];
  const heights = high.map(([, y], week) => Math.round(low[week][1] - y));
  const oneStep = (plot.bottom - plot.top) / 20;
  expect(heights).toEqual([10, 14, 18].map((n) => Math.round(n * oneStep)));
  expect(high.map(([x]) => x)).toEqual(plot.weeksX);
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

test("week numbers never touch, and the last week is always there", () => {
  const widthOfTwoDigits = 18;
  for (const length of [1, 2, 8, 12, 16, 20, 24]) {
    const weeks = Array.from({ length }, (_, index) => index + 1);
    const efficiency = weeks.map(() => 60);
    const data = { ...few, weeks, lines: [line(1, efficiency)] };
    for (let width = 260; width <= 1200; width += 20) {
      const { ticks } = plotChart(data, width);
      expect(ticks.at(-1).week).toBe(length);
      for (let index = 1; index < ticks.length; index++) {
        const apart = ticks[index].x - ticks[index - 1].x;
        expect(apart).toBeGreaterThan(widthOfTwoDigits + 6);
      }
    }
    expect(plotChart(data, 1200).ticks).toHaveLength(length);
  }
});
