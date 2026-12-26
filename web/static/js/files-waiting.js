import { say } from "./language.js";

const WAITS = {
  sending: (name) =>
    say("{name}'s file isn't saved, so the plan wasn't sent.", { name }),
  view: (name) =>
    say("{name}'s file isn't saved, so the view wasn't changed.", { name }),
  language: (name) =>
    say("{name}'s file isn't saved, so the language wasn't changed.", { name }),
};

export function whyFileWaits(whatWaits, name, { newer, says }) {
  const why = newer ? say("Choose which one to keep.") : says;
  return `${WAITS[whatWaits](name)} ${why}`;
}
