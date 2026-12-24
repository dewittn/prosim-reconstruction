import { describe, expect, test } from "bun:test";
import {
  describeVisit,
  fullLink,
  linkList,
} from "../../web/static/js/links.js";

test("a link uses the address the teacher is on", () => {
  expect(fullLink("https://plant.example:8443", "/s/a-_1")).toBe(
    "https://plant.example:8443/s/a-_1",
  );
});

test("every link is copied with its name, one on each line", () => {
  const students = [
    { name: "Ana Silva", link: "https://plant.example/s/a" },
    { name: "Ben", link: "https://plant.example/s/b" },
  ];
  expect(linkList(students)).toBe(
    "Ana Silva\thttps://plant.example/s/a\nBen\thttps://plant.example/s/b",
  );
});

describe("the last visit", () => {
  const now = new Date(2026, 11, 24, 9, 0);
  test.each([
    [new Date(2026, 11, 24, 0, 1), "Today"],
    [new Date(2026, 11, 24, 9, 1), "Today"],
    [new Date(2026, 11, 23, 23, 59), "Yesterday"],
    [new Date(2026, 11, 22, 23, 59), "Tuesday"],
    [new Date(2026, 11, 18, 0, 0), "Friday"],
    [new Date(2026, 11, 17, 23, 59), "Dec 17, 2026"],
  ])("%p is %s", (visit, words) => {
    expect(describeVisit(visit, now, "en-US")).toBe(words);
  });
});
