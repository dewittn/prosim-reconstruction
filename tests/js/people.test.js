import { expect, test } from "bun:test";
import { studentLooks } from "../../web/static/js/people.js";

test("nobody in a class of 25 looks like anybody else", () => {
  const looks = Array.from({ length: 25 }, (_, index) =>
    JSON.stringify(studentLooks(index + 1)),
  );
  expect(new Set(looks).size).toBe(25);
});
