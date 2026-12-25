import { afterEach, expect, test } from "bun:test";
import { recall, remember } from "../../web/static/js/remembering.js";

const numbers = (list) => list.map(Number);
const refuse = () => {
  throw new Error("Not allowed");
};
const useStorage = (get) =>
  Object.defineProperty(globalThis, "sessionStorage", {
    configurable: true,
    get,
  });
afterEach(() => delete globalThis.sessionStorage);

test("what was kept is read back", () => {
  const kept = new Map();
  const storage = {
    getItem: (place) => kept.get(place) ?? null,
    setItem: (place, text) => kept.set(place, text),
  };
  useStorage(() => storage);
  expect(recall("kept", numbers)).toEqual([]);
  remember("kept", [1, 2]);
  expect(kept.get("kept")).toBe("[1,2]");
  expect(recall("kept", numbers)).toEqual([1, 2]);
});

test("refused storage only remembers until the page closes", () => {
  useStorage(refuse);
  expect(recall("refused", numbers)).toEqual([]);
  remember("refused", [3]);
  expect(recall("refused", numbers)).toEqual([3]);
});

test("full storage never gives back something older", () => {
  useStorage(() => ({ getItem: () => "[1]", setItem: refuse }));
  expect(recall("full", numbers)).toEqual([1]);
  remember("full", [1, 2]);
  expect(recall("full", numbers)).toEqual([1, 2]);
});

test("broken contents count as nothing", () => {
  for (const broken of ["", "{", "5", "null", '{"a":1}', '"words"']) {
    useStorage(() => ({ getItem: () => broken }));
    expect(recall("broken", numbers)).toEqual([]);
  }
});
