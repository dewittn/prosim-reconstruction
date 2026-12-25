import { expect, test } from "bun:test";
import { drawPodium } from "../../web/static/js/podium-scene.js";
import {
  DROP,
  MOST_ON_A_STEP,
  lengthOf,
  viewPodium,
} from "../../web/static/js/podium.js";

const PACE = { wait: 300, gap: 1100 };
const SIZE = { width: 188, height: 116 };
const step = (place, ...people) => ({ place, people });
const three = [
  step(1, "student-4"),
  step(2, "student-1"),
  step(3, "aggressive"),
];
const view = (steps, elapsed, isStill = false) =>
  viewPodium(steps, elapsed, { middle: 94, foot: 102, pace: PACE, isStill });
const stepOf = (moment, place) =>
  moment.steps.find((each) => each.place === place);

function draw(steps, elapsed, tick = 0, isStill = false) {
  const drawn = [];
  const pen = {
    fillRect(...place) {
      drawn.push([this.fillStyle, ...place].join(" "));
    },
  };
  drawPodium(pen, view(steps, elapsed, isStill), { ...SIZE, tick, isStill });
  return drawn;
}

test("third lands first, then second, then first", () => {
  const landedAt = (elapsed) => view(three, elapsed).landed;
  expect(landedAt(PACE.wait + DROP - 1)).toEqual([]);
  expect(landedAt(PACE.wait + DROP)).toEqual([3]);
  expect(landedAt(PACE.wait + PACE.gap + DROP)).toEqual([2, 3]);
  expect(landedAt(lengthOf(three, PACE) - 1)).toEqual([2, 3]);
  expect(landedAt(lengthOf(three, PACE))).toEqual([1, 2, 3]);
});

test("night falls only once first place has landed", () => {
  const end = lengthOf(three, PACE);
  expect(view(three, end - 1)).toMatchObject({ time: "dusk", isWon: false });
  expect(view(three, end)).toMatchObject({ time: "night", isWon: true });
});

test("nobody is in sight before the crane brings them down", () => {
  expect(view(three, 0).steps.map(({ load }) => load)).toEqual([
    null,
    null,
    null,
  ]);
  const heights = [300, 600, 900, 1600].map(
    (elapsed) => stepOf(view(three, elapsed), 3).load.y,
  );
  expect(heights[0]).toBe(-34);
  expect(heights).toEqual([...heights].sort((one, other) => one - other));
  expect(heights.at(-1)).toBe(102 - 24 - 26);
});

test("second stands on the left, first in the middle, third on the right", () => {
  const { steps } = view(three, 0);
  expect(steps.map(({ place, left }) => [place, left])).toEqual([
    [1, 64],
    [2, 4],
    [3, 124],
  ]);
});

test("a place nobody has gets no step, and the rest stay in the middle", () => {
  const lefts = (...steps) => view(steps, 0).steps.map(({ left }) => left);
  expect(lefts(step(1, "student-1"))).toEqual([64]);
  expect(lefts(step(1, "student-1"), step(2, "student-2"))).toEqual([94, 34]);
  const shared = [step(1, "student-1", "student-2"), step(3, "student-3")];
  expect(lefts(...shared)).toEqual([34, 94]);
  expect(lengthOf(shared, PACE)).toBe(300 + 1100 + DROP);
  expect(view(shared, 300 + DROP).landed).toEqual([3]);
});

test("level companies share a step without leaving it", () => {
  for (let count = 1; count <= 25; count++) {
    const people = Array.from({ length: count }, (_, index) => {
      return `student-${index + 1}`;
    });
    const [{ left, middle, load }] = view([step(1, ...people)], 9000).steps;
    expect(load.people).toHaveLength(Math.min(count, MOST_ON_A_STEP));
    for (const each of load.people) {
      expect(Number.isInteger(each.middle)).toBe(true);
      expect(each.middle - 8).toBeGreaterThanOrEqual(left);
      expect(each.middle + 8).toBeLessThanOrEqual(left + 60);
    }
    const sum = load.people.reduce((total, each) => total + each.middle, 0);
    expect(sum / load.people.length).toBe(middle);
  }
});

test("only first place holds a trophy, one for each who shares it", () => {
  const winners = (steps, elapsed) =>
    view(steps, elapsed)
      .steps.filter(({ load }) => load?.isWinner)
      .flatMap(({ load }) => load.people.map(({ who }) => who));
  expect(winners(three, 3000)).toEqual([]);
  expect(winners(three, 9000)).toEqual(["student-4"]);
  const shared = [step(1, "student-1", "student-2"), step(3, "student-3")];
  expect(winners(shared, 9000)).toEqual(["student-1", "student-2"]);
});

test("first place keeps hopping after the others have stopped", () => {
  const heights = (place) => {
    const seen = new Set();
    for (let elapsed = 12000; elapsed < 14000; elapsed += 50) {
      seen.add(stepOf(view(three, elapsed), place).load.people[0].y);
    }
    return seen.size;
  };
  expect(heights(1)).toBeGreaterThan(1);
  expect(heights(2)).toBe(1);
  expect(heights(3)).toBe(1);
});

test("with less motion nothing changes from one moment to the next", () => {
  const settled = draw(three, 4500, 28, true);
  for (const [elapsed, tick] of [
    [4700, 29],
    [5000, 31],
    [90000, 562],
  ]) {
    expect(draw(three, elapsed, tick, true)).toEqual(settled);
  }
  expect(draw(three, 4500, 28)).not.toEqual(draw(three, 4700, 29));
});

test("fireworks and paper wait for first place", () => {
  const green = (elapsed) =>
    draw(three, elapsed, 3).filter((each) => each.startsWith("#4fc274"));
  expect(green(3500)).toEqual([]);
  expect(green(4000).length).toBeGreaterThan(18);
});

test("a computer rival is drawn shorter and still stands on its step", () => {
  const topOf = (who) => {
    const own = draw([step(3, who)], 1000000, 0, true).slice(
      draw([step(3, who)], 0).length + 2,
    );
    const rows = own.map((each) => each.split(" ").slice(1).map(Number));
    return [
      Math.min(...rows.map(([, y]) => y)),
      Math.max(...rows.map(([, y, , height]) => y + height)),
    ];
  };
  const [person, robot] = [topOf("student-1"), topOf("balanced")];
  expect(robot[0]).toBeGreaterThan(person[0]);
  expect(robot[1]).toBe(person[1]);
});

const placesOf = (drawn) =>
  drawn.map((each) => {
    const [color, ...place] = each.split(" ");
    return [color, ...place.map(Number)];
  });

test("each step carries its own number", () => {
  const dots = (place) => {
    const [{ middle, top }] = view([step(place, "student-1")], 0).steps;
    return placesOf(draw([step(place, "student-1")], 0))
      .filter(([color, , , width, height]) => {
        return color === "#101a24" && width === 2 && height === 2;
      })
      .map(([, x, y]) => [(x - middle + 3) / 2, (y - top - 7) / 2].join());
  };
  const [one, two, three] = [1, 2, 3].map(dots);
  expect(one).toEqual(["1,0", "0,1", "1,1", "1,2", "1,3", "0,4", "1,4", "2,4"]);
  expect(two).toContain("0,3");
  expect(two).not.toContain("2,3");
  expect(three).toContain("2,3");
  expect(three).not.toContain("0,3");
});

test("each who shares first place gets a trophy above their head", () => {
  const cup = "#b8432e";
  const cupsAt = (steps) =>
    placesOf(draw(steps, 100_000, 0, true))
      .filter(([color, , y]) => color === cup && y < 102 - 48)
      .map(([, x]) => x);
  const alone = cupsAt([step(1, "student-1")]);
  const shared = cupsAt([step(1, "student-1", "student-2")]);
  expect(alone.length).toBeGreaterThan(0);
  expect(shared).toEqual([
    ...alone.map((x) => x - 10),
    ...alone.map((x) => x + 10),
  ]);
});

test("ninety squares of paper fall, and none with less motion", () => {
  const papers = (tick, isStill = false) => {
    const drawn = draw(three, 100_000, tick, isStill);
    return placesOf(drawn).slice(drawn.length - 90);
  };
  const [now, next] = [papers(1), papers(2)];
  for (const [, x, , width, height] of now) {
    expect([1, 2]).toContain(width);
    expect(height).toBe(2);
    expect(x).toBeGreaterThanOrEqual(0);
    expect(x).toBeLessThan(SIZE.width);
  }
  const falling = now.filter(([, , y], index) => next[index][2] > y);
  expect(falling.length).toBeGreaterThan(80);
  const still = draw(three, 100_000, 1, true);
  expect(draw(three, 100_000, 1).length).toBeGreaterThan(still.length);
  expect(papers(1, true)).toEqual(papers(2, true));
});
