import { afterEach, beforeEach, expect, test } from "bun:test";
import { namedLines } from "../../web/static/js/chart.js";
import { factoryRooms } from "../../web/static/js/floor-rooms.js";
import {
  costBoard,
  forecastWords,
  loadsBoard,
} from "../../web/static/js/load-board.js";
import { whatLouReads, whatLouSays } from "../../web/static/js/lou-words.js";
import * as playback from "../../web/static/js/playback.js";
import * as rooms from "../../web/static/js/room-windows.js";
import * as trades from "../../web/static/js/trade-words.js";
import { stepsOf, viewAgain } from "../../web/static/js/week-1-steps.js";
import * as workers from "../../web/static/js/worker-windows.js";
import {
  mark,
  readEntries,
  shownIn,
  speakEnglish,
  speakMarked,
  unmarkedIn,
} from "./marked.js";
import { NAMES, RULES, pageOf, tradesFrom, weekPlayed } from "./states.js";
import report from "./week-1-report.json";

const SEEDS = Array.from({ length: 150 }, (_, seed) => seed);
beforeEach(speakMarked);
afterEach(speakEnglish);

function isAllMarked(tags) {
  for (const words of shownIn(tags)) {
    expect({ words, unmarked: unmarkedIn(words, NAMES) }).toEqual({
      words,
      unmarked: [],
    });
  }
}

test("a language is made of every text, and a forgotten word is found", () => {
  const [entry] = readEntries(
    'msgctxt "a"\nmsgid ""\n"One "\n"two"\nmsgstr ""',
  );
  expect(entry).toEqual({ msgctxt: "a", msgid: "One two", msgstr: "" });
  expect(mark("{name} makes {count} parts.")).toBe(
    "{name}⟦ makes ⟧{count}⟦ parts.⟧",
  );
  const told = "Walt⟦ is on ⟧parts machine 3⟦.⟧";
  expect(unmarkedIn(told, NAMES)).toEqual(["parts", "machine"]);
  expect(shownIn('<b title="a &lt; b">c</b>')).toEqual(["c", "a < b"]);
});

test("every sign and window of the floor is translated", () => {
  for (const page of SEEDS.map(pageOf)) {
    for (const station of page.stations) {
      isAllMarked(workers.stationWindow(page, station));
    }
    for (const number of Object.keys(page.floor.workers)) {
      isAllMarked(workers.freeWorkerWindow(page, Number(number)));
    }
    for (const show of [
      factoryRooms,
      workers.gateWindow,
      rooms.storeWindow,
      rooms.shelfWindow,
      rooms.officeWindow,
      rooms.truckWindow,
      loadsBoard,
      costBoard,
      forecastWords,
    ]) {
      isAllMarked(show(page));
    }
  }
});

test("every trade is told in the player's language", () => {
  for (const seed of SEEDS) {
    const before = pageOf(seed);
    for (const { hand, after } of tradesFrom(before, seed)) {
      isAllMarked(trades.tradeTag(before, after, hand));
      isAllMarked(trades.saidOfTrade(before, after, hand));
      isAllMarked(trades.saidOfOutput(before, after, hand));
      isAllMarked(trades.saidOfDrop(before, after, hand));
    }
  }
});

test("every day of a week that is played back is translated", () => {
  const names = Object.fromEntries(
    [...NAMES].map((name, at) => [at + 1, name]),
  );
  for (const week of SEEDS.map(weekPlayed)) {
    playback.DAYS.forEach(({ name, short }, day) => {
      isAllMarked(`${name.said()} ${short.said()}`);
      const time = ((day + 0.5) / 5) * playback.WEEK_LASTS;
      for (const at of [time, playback.lengthOf(week)]) {
        const moment = playback.viewMoment(week, at);
        for (const product of ["X", "Y", "Z"]) {
          isAllMarked(playback.loadWord(week, moment, product).words);
        }
      }
      for (const { text } of playback.linesOf(week, names, day)) {
        isAllMarked(text);
      }
    });
  }
});

test("Lou says everything in the player's language", () => {
  const steps = [...stepsOf(9), { name: "send" }, { name: "differs" }];
  for (const { values, floor } of SEEDS.map(pageOf)) {
    const facts = {
      floor,
      rules: RULES,
      week_1: { plan: { ...values, m9_hours: "1" }, start: {}, machine: 9 },
    };
    facts.week_1.worker = 9;
    for (const others of [[], ["m1_hours"], Object.keys(values)]) {
      for (const step of steps) {
        const { says, waits } = whatLouSays({ ...step, others }, facts, values);
        isAllMarked(`${says} ${waits}`);
      }
      for (const { name } of stepsOf(9)) {
        const { says, waits } = whatLouSays(viewAgain(name, 9), facts, values);
        isAllMarked(`${says} ${waits}`);
      }
    }
  }
});

test("Lou reads the report in the player's language", () => {
  const stops =
    "made cost stock coming sum wrong solved file write goodbye".split(" ");
  const names = new Set([...NAMES, report.worker.name]);
  for (const answer of ["", "65"]) {
    for (const isTrue of [true, false]) {
      const told = {
        ...report,
        answer,
        is_practice: isTrue,
        has_files: !isTrue || answer !== "",
        raw_materials: isTrue ? 0 : 900,
      };
      for (const stop of stops) {
        const { says, lines } = whatLouReads(stop, told);
        for (const each of [says, ...lines]) {
          expect(unmarkedIn(each, names)).toEqual([]);
        }
      }
    }
  }
});

test("Lou tells raw material from parts when their names are translated", () => {
  speakEnglish();
  const coming = [
    { kind: "Raw Materials (Reg)", what: "Materia prima", amount: 9, week: 4 },
    { kind: "Raw Materials (Exp)", what: "Urgente", amount: 8, week: 2 },
    { kind: "Finished Part X'", what: "X' comprada", amount: 7, week: 2 },
  ];
  expect(whatLouReads("coming", { ...report, coming }).says).toContain(
    "in lots: 9 in week 4 and 8 by rush order in week 2. The bought",
  );
});

test("the chart names the middle of the class in the page's language", () => {
  const [line] = namedLines({ lines: [], middle: [60], picked: 1 });
  isAllMarked(line.name);
});

function speakWith(texts) {
  globalThis.translation = { texts, whichForm: (n) => Number(n !== 1) };
}

function outputWith(good, was) {
  const values = { m1_operator: "1", m1_part_type: "1", m1_hours: "40" };
  const machines = (pieces) => [{ machine: 1, good: pieces }];
  const page = (pieces) => ({
    ...pageOf(1),
    isBehind: false,
    forecast: { machines: machines(pieces) },
    stations: [{ machine: 1, isOn: true, makes: "X'", number: 1, hours: 40 }],
    values,
  });
  const hand = { worker: 1, to: 1, forecast: { machines: machines(good) } };
  return trades.saidOfOutput(page(was), page(good), hand);
}

test("a sentence starts with a capital in any order of words", () => {
  const nobody = "{place} has nobody on it, and {name} is at the gate.";
  const stands = "{place} stands empty";
  const recipe = "a finished {product} needs {parts}";
  const before = pageOf(1);
  const values = { ...before.values, m9_operator: "0" };
  const { floor } = before;
  const plan = { ...values, m9_hours: "1", m9_operator: "12" };
  const week = { plan, start: {}, machine: 9, worker: 12 };
  const facts = { floor, rules: RULES, week_1: week };
  const step = { name: "worker", others: [] };
  const lou = () => whatLouSays(step, facts, values).says;
  const recipes = () => shownIn(rooms.shelfWindow(before))[0];
  speakEnglish();
  expect(lou()).toStartWith("Assembly machine 5 has nobody on it, and");
  expect(recipes()).toContain("A finished X needs an X', a finished Y needs");
  speakWith({
    [nobody]: ["nobody is on {place}, and {name} waits."],
    [stands]: ["empty stands {place}"],
    [recipe]: ["{parts}: for {product}"],
    "an {part}": ["one {part}"],
  });
  expect(lou()).toStartWith("Nobody is on assembly machine 5, and Hank waits.");
  expect(recipes()).toContain("One X': for X, ");
});

test("a count picks its form and its place in the sentence", () => {
  const stock = "{count} finished {product} in stock";
  const made = "{place} makes {count} {product}, {change}.";
  const fewer = "{count} fewer";
  speakWith({
    [`${stock}\u0000${stock}`]: [
      "{product}: {count} terminado",
      "{product}: {count} terminados",
    ],
    [`${made}\u0000${made}`]: ["una: {change}", "muchas: {change}"],
    [`${fewer}\u0000${fewer}`]: ["{count} menos", "menos {count}"],
  });
  const page = pageOf(1);
  page.floor.products = { X: 1, Y: 12, Z: 0 };
  const [signs] = shownIn(factoryRooms(page));
  expect(signs).toContain("X: 1 terminado ");
  expect(signs).toContain("Y: 12 terminados");
  expect(outputWith(1, 2)).toBe("Una: 1 menos");
  expect(outputWith(5, 12)).toBe("Muchas: menos 7");
});
