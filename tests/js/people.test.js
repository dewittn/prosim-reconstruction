import { expect, test } from "bun:test";
import { CREW } from "../../web/static/js/crew.js";
import { LOU, TEACHER, studentLooks } from "../../web/static/js/people.js";

test("nobody in a class of 25 looks like anybody else", () => {
  const looks = Array.from({ length: 25 }, (_, index) =>
    JSON.stringify(studentLooks(index + 1)),
  );
  expect(new Set(looks).size).toBe(25);
});

test("nobody else looks like Lou", () => {
  const shape = ({ cut, extras = [], hat = [] }) =>
    JSON.stringify([cut, extras, hat]);
  const students = Array.from({ length: 25 }, (_, index) =>
    studentLooks(index + 1),
  );
  const others = [...Object.values(CREW), TEACHER, ...students];
  expect(others).toHaveLength(28 + 1 + 25);
  expect(others.map(shape)).not.toContain(shape(LOU));
});
