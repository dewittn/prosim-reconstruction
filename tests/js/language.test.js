import { afterEach, expect, test } from "bun:test";
import {
  say,
  sayCount,
  sayIn,
  toSay,
  toSayIn,
} from "../../web/static/js/language.js";
import { html } from "../../web/static/js/tags.js";
import { listed } from "../../web/static/js/wording.js";

afterEach(() => {
  delete globalThis.translation;
  delete globalThis.document;
});

test("Spanish says and in another way before the same sound", () => {
  expect(listed(["Rosa", "Gus", "Ines"])).toBe("Rosa, Gus and Ines");
  globalThis.document = { documentElement: { lang: "es" } };
  globalThis.translation = {
    texts: { "{items} and {last}": ["{items} y {last}"] },
  };
  expect(listed(["Rosa", "Gus", "Ines"])).toBe("Rosa, Gus e Ines");
  expect(listed(["Ines", "Rosa"])).toBe("Ines y Rosa");
  expect(listed(["X", "Hielo"])).toBe("X y Hielo");
  expect(listed(["Iris"])).toBe("Iris");
});

function speakPolish() {
  globalThis.translation = {
    texts: {
      "1 plan\u0000{count} plans": [
        "jeden plan",
        "{count} plany",
        "{count} planów",
      ],
      Send: ["Wyślij"],
      "truck\u0004Send": ["Odpraw"],
      "{name} is in place {place}": ["Miejsce {place}: {name}"],
    },
    whichForm: (n) => Number(n === 1 ? 0 : n < 5 ? 1 : 2),
  };
}

test("without a language file every text is the English", () => {
  expect(say("Week {week}", { week: 3 })).toBe("Week 3");
  expect(sayCount("1 plan", "{count} plans", 1)).toBe("1 plan");
  expect(sayCount("1 plan", "{count} plans", 0)).toBe("0 plans");
  expect(say("constructor")).toBe("constructor");
});

test("texts are said in the page's language, also when marked earlier", () => {
  const [marked, inContext] = [toSay("Send"), toSayIn("truck", "Send")];
  speakPolish();
  expect([say("Send"), marked.said()]).toEqual(["Wyślij", "Wyślij"]);
  expect([sayIn("truck", "Send"), inContext.said()]).toEqual([
    "Odpraw",
    "Odpraw",
  ]);
  expect(sayCount("1 plan", "{count} plans", 3)).toBe("3 plany");
  expect(sayCount("1 plan", "{count} plans", 7)).toBe("7 planów");
  expect(sayCount("1 plan", "{count} plans in all", 3)).toBe("3 plans in all");
  expect(say("Not translated")).toBe("Not translated");
});

test("a count takes the form of the number that is shown", () => {
  const hours = (count, values) =>
    sayCount("{count} hour", "{count} hours", count, values);
  expect(hours(1.04)).toBe("1.04 hours");
  expect(hours(1.04, { count: "1" })).toBe("1 hour");
  expect(hours(0.96, { count: html`<b>1</b>` }).toString()).toContain("hour");
  speakPolish();
  const plans = (count, shown) =>
    sayCount("1 plan", "{count} plans", count, { count: shown });
  expect(plans(1.3, "1")).toBe("jeden plan");
  expect(plans(1000, "1,000")).toBe("1,000 planów");
});

test("a value is written as text unless it is already tags", () => {
  speakPolish();
  const said = say("{name} is in place {place}", {
    name: "<i>",
    place: html`<b>${2}</b>`,
  });
  expect(`${html`${said}`}`).toBe("Miejsce <b>2</b>: &lt;i&gt;");
  expect(say("{a} {b}", { a: "{b}", b: 1 })).toBe("{b} 1");
});

test("a value that was not given is a mistake", () => {
  expect(() => say("Week {week}")).toThrow("{week}");
});
