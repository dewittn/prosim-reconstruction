import { expect, test } from "bun:test";
import { lookFrom } from "../../web/static/js/looking-back.js";
import { whatLouReads } from "../../web/static/js/lou-words.js";
import {
  afterWriting,
  giveAnswer,
  goOn,
  isWrittenIn,
  moveOn,
  pathTo,
  readAnswer,
  sumAgain,
  tryAgain,
  viewReading,
  workingOf,
} from "../../web/static/js/week-1-reading.js";
import report from "./week-1-report.json";

const { worker } = report;
const NAMES =
  "made cost stock coming sum wrong solved file write goodbye".split(" ");
const numbersIn = (text) =>
  (text.match(/\d[\d,]*(?:\.\d+)?/g) ?? []).map((each) =>
    Number(each.replaceAll(",", "")),
  );
const said = (name, more = {}) => {
  const { says, lines } = whatLouReads(name, { ...report, ...more });
  return [says, ...lines].join(" ");
};
const atTheSum = { place: "sum", answer: "" };

test("every figure Lou reads out is on the printed report", async () => {
  const file = new URL("../../archive/data/week1.txt", import.meta.url);
  const printed = numbersIn(await Bun.file(file).text());
  for (const name of ["made", "cost", "stock", "coming"]) {
    const figures = numbersIn(said(name));
    expect(figures.length).toBeGreaterThan(2);
    for (const figure of figures) expect(printed).toContain(figure);
  }
  const { good, rejects, hours, rate } = worker;
  expect(numbersIn(said("sum"))).toEqual([good, rejects, hours, rate, 100]);
});

test("the sum leaves the answer to the player", () => {
  const { made, pace } = workingOf(worker);
  expect(pace).toBe(65);
  for (const answer of [made, pace, 13]) {
    expect(numbersIn(said("sum"))).not.toContain(answer);
  }
  expect(numbersIn(said("wrong", { answer: "80" }))).toContain(pace);
});

test("only this worker's pace is ever given", () => {
  for (const name of NAMES) {
    expect(said(name, { answer: "65" })).not.toMatch(
      /Walt|Ines|Rosa|Gus|Theo|Nadia|Earl|Pim/,
    );
  }
});

test("an answer within a point is right", () => {
  for (const answer of [64, 65, 65.1, 66]) {
    const next = giveAnswer(atTheSum, worker, answer);
    expect(viewReading(next)).toBe("file");
    expect(next.answer).toBe(String(answer));
  }
  for (const answer of [0, 13, 63.9, 66.1, 650]) {
    const next = giveAnswer(atTheSum, worker, answer);
    expect(viewReading(next)).toBe("wrong");
    expect(viewReading(tryAgain(next))).toBe("sum");
    expect(viewReading(moveOn(next))).toBe("goodbye");
    expect(moveOn(next).answer).toBe("");
  }
});

test("an answer can be typed in more than one way", () => {
  expect(["65", " 65 % ", "65%", "65.1", "65,1"].map(readAnswer)).toEqual([
    65, 65, 65, 65.1, 65.1,
  ]);
  const wrong = ["1000", "1302.5", "1,302.5", ".65", "0,65"];
  expect(wrong.map(readAnswer)).toEqual([1000, 1302.5, 1302.5, 0.65, 0.65]);
  expect(readAnswer("65,125")).toBe(65.125);
  for (const answer of wrong.map(readAnswer))
    expect(viewReading(giveAnswer(atTheSum, worker, answer))).toBe("wrong");
  for (const other of ["", ".", "fast", "-65", "1e2", "6 5"])
    expect(readAnswer(other)).toBeNull();
});

test("Lou's stops come in turn", () => {
  let now = { place: "made", answer: "" };
  const seen = [];
  while (viewReading(now) !== "goodbye") {
    seen.push(viewReading(now));
    now = goOn(now);
  }
  expect(seen).toEqual(["made", "cost", "stock", "coming", "sum", "file"]);
});

test("only this worker's own estimate ends the reading", () => {
  const now = { place: "file", answer: "65" };
  const after = (number, typed) =>
    afterWriting(now, worker, { worker: number }, typed).place;
  expect(after(5, { estimate: "65" })).toBe("goodbye");
  expect(after(3, { estimate: "65" })).toBe("file");
  expect(after(5, { note: "Steady" })).toBe("file");
  expect(after(5, { estimate: "" })).toBe("file");
});

test("a rush order is called one", () => {
  expect(said("coming")).toContain("10,000 by rush order in week 2");
  expect(said("coming").match(/rush/g)).toHaveLength(1);
});

test("an earlier guess in the file isn't taken for the answer", () => {
  const now = { place: "file", answer: "65.2" };
  expect(isWrittenIn(now, "")).toBe(false);
  expect(isWrittenIn(now, "90")).toBe(false);
  expect(isWrittenIn(now, "65")).toBe(true);
  expect(isWrittenIn({ ...now, place: "goodbye" }, "90")).toBe(true);
  expect(isWrittenIn({ ...now, place: "goodbye" }, "")).toBe(false);
  expect(isWrittenIn({ place: "made", answer: "" }, "90")).toBe(false);
});

test("Lou has something finished to say at every stop", () => {
  for (const isPractice of [true, false]) {
    for (const answer of ["", "65"]) {
      for (const name of NAMES) {
        const facts = { ...report, answer, is_practice: isPractice };
        const { says, lines } = whatLouReads(name, facts);
        expect([says, ...lines].join(" ")).not.toMatch(
          /undefined|NaN|null|\[object/,
        );
        expect(says).toMatch(/^[A-Z"].*[.:]$/);
        expect(lines).toHaveLength(
          ["sum", "wrong", "solved"].includes(name) ? 3 : 0,
        );
      }
    }
  }
});

test("the goodbye says what goes along", () => {
  const goodbye = (more) => said("goodbye", more);
  expect(goodbye({ is_practice: false, has_files: true })).toContain(
    "What you wrote in the workers' files goes with you",
  );
  expect(goodbye({ is_practice: false, has_files: false })).not.toContain(
    "files",
  );
  expect(goodbye({ is_practice: true, has_files: true })).toContain(
    "nothing is kept",
  );
  expect(said("write", { is_practice: true, answer: "65" })).toContain(
    "the file isn't kept",
  );
});

test("the way back through the report depends on how the sum went", () => {
  const read = ["made", "cost", "stock", "coming"];
  const pathAt = (place, answer) => pathTo({ place, answer }, worker);
  expect(pathAt("made", "")).toEqual(["made"]);
  expect(pathAt("coming", "")).toEqual(read);
  expect(pathAt("sum", "")).toEqual([...read, "sum"]);
  expect(pathAt("sum", "80")).toEqual([...read, "wrong"]);
  expect(pathAt("file", "65")).toEqual([...read, "solved", "file"]);
  const finished = [...read, "solved", "file", "goodbye"];
  expect(pathAt("goodbye", "65")).toEqual(finished);
  expect(pathAt("goodbye", "")).toEqual([...read, "sum", "goodbye"]);
  expect(pathAt("goodbye", "80")).toEqual([...read, "sum", "goodbye"]);
  expect(lookFrom(finished, "solved")).toEqual({
    before: "coming",
    after: "file",
  });
});

test("the sum can be tried after moving on from it", () => {
  const movedOn = moveOn({ place: "sum", answer: "80" });
  expect(viewReading(sumAgain(movedOn))).toBe("sum");
});
