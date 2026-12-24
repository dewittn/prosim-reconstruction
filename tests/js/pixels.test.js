import { expect, test } from "bun:test";
import { blend } from "../../web/static/js/pixels.js";

test("two steps are added between each pair of colors", () => {
  expect(blend(["#000000", "#030609", "#030609"])).toEqual([
    "#000000",
    "#010203",
    "#020406",
    "#030609",
    "#030609",
    "#030609",
    "#030609",
  ]);
});
