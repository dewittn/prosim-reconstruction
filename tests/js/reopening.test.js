import { afterAll, beforeEach, expect, test } from "bun:test";

const before = {
  addEventListener: globalThis.addEventListener,
  location: globalThis.location,
  sessionStorage: globalThis.sessionStorage,
};
const kept = new Map();
const went = [];
let hide;
globalThis.addEventListener = (type, act) => {
  if (type === "pagehide") hide = act;
};
globalThis.location = {
  pathname: "/t/one/students",
  replace: (address) => went.push(address),
};
globalThis.sessionStorage = {
  getItem: (place) => kept.get(place) ?? null,
  setItem: (place, text) => kept.set(place, text),
};
const { beforeReopening, carryTyping, reopen } =
  await import("../../web/static/js/reopening.js");

afterAll(() => Object.assign(globalThis, before));
beforeEach(() => {
  location.pathname = "/t/one/students";
});

test("a page that can't be left stays, and carries nothing", async () => {
  carryTyping(() => ({ value: "Dee" }));
  beforeReopening(() => false);
  expect(await reopen("/there")).toBe(false);
  hide();
  expect([went.length, kept.size]).toEqual([0, 0]);
});

test("a slow page is asked for once and gets the last typing", async () => {
  const box = { value: "Dee" };
  carryTyping(() => box);
  beforeReopening(() => true);
  expect(await reopen("/there")).toBe(true);
  box.value = "Dee and Eli";
  expect(await reopen("/there")).toBe(true);
  expect(went).toEqual(["/there"]);
  hide();

  const again = { value: ", Fay", defaultValue: "" };
  carryTyping(() => again);
  expect(again.value).toBe("Dee and Eli, Fay");
});

test("typing goes back only to the page it came from, and once", () => {
  const box = { value: "Dee", defaultValue: "" };
  carryTyping(() => box);
  hide();
  location.pathname = "/t/two/students";
  const other = { value: "", defaultValue: "" };
  carryTyping(() => other);
  location.pathname = "/t/one/students";
  carryTyping(() => other);
  expect(other.value).toBe("");
});
