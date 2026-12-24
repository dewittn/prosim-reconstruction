import { expect, test } from "bun:test";
import { fullLink, linkList } from "../../web/static/js/links.js";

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
