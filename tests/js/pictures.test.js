import { expect, test } from "bun:test";
import {
  HEIGHT,
  TRUCK,
  WIDTH,
  drawFactory,
} from "../../web/static/js/factory.js";
import { productColor } from "../../web/static/js/pixels.js";
import { drawTruck } from "../../web/static/js/stock-rooms.js";

function draw(act) {
  const drawn = [];
  act({
    clearRect() {},
    fillRect(...place) {
      drawn.push([this.fillStyle, ...place].join(" "));
    },
  });
  return drawn;
}

const nothing = { X: 0, Y: 0, Z: 0 };
const factory = (changes = {}, tick = 0) =>
  draw((pen) => {
    const plant = {
      time: "day",
      rawMaterials: 0,
      parts: nothing,
      products: nothing,
      budgets: { quality: 0, maintenance: 0 },
      atTheGate: [],
      truck: nothing,
      stations: [],
      ...changes,
    };
    drawFactory(pen, plant, tick);
  });
const added = (after, before) => after.filter((each) => !before.includes(each));

test("smoke rises only from a machine that broke down", () => {
  const working = { machine: 2, makes: "Y", isOn: true };
  const broken = { ...working, isStopped: true };
  const smokeAt = (tick) => {
    const calm = factory({ stations: [working] }, tick);
    return added(factory({ stations: [broken] }, tick), calm)
      .map((each) => each.split(" ").slice(1).map(Number))
      .filter(([, y]) => y < 14 + 25);
  };
  const [first, next] = [smokeAt(0), smokeAt(1)];
  expect(first).toHaveLength(3);
  for (const [x] of first) {
    expect(x).toBeGreaterThan(2 * 64);
    expect(x).toBeLessThan(3 * 64);
  }
  expect(next[0][1]).toBeLessThan(first[0][1]);
});

test("the truck drives off to the right with its load", () => {
  const load = { X: 1, Y: 0.5, Z: 0 };
  const truckAt = (x) => draw((pen) => drawTruck(pen, x, TRUCK.y, load));
  const parked = factory({ truck: load });
  const leaving = factory({ truck: load, truckGone: 40 });
  expect(added(truckAt(TRUCK.x), parked)).toEqual([]);
  expect(added(truckAt(TRUCK.x + 40), leaving)).toEqual([]);
  expect(added(truckAt(TRUCK.x), leaving)).not.toEqual([]);
  expect(TRUCK.x).toBeLessThan(WIDTH);
  expect(TRUCK.y).toBeLessThan(HEIGHT);
});

test("a truck holds as many crates of each product as its share", () => {
  const cratesOf = (shares) => {
    const drawn = draw((pen) => drawTruck(pen, 0, 0, shares));
    return ["X", "Y", "Z"].map(
      (product) =>
        drawn.filter(
          (each) =>
            each.startsWith(productColor(product)) && each.endsWith(" 6 6"),
        ).length,
    );
  };
  expect(cratesOf({ X: 1, Y: 0.5, Z: 0 })).toEqual([12, 6, 0]);
  expect(cratesOf({ X: 0.99, Y: 0.25, Z: 1 })).toEqual([11, 3, 12]);
});
