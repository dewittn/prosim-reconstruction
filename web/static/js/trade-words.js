import { chip } from "./floor-parts.js";
import { say, sayCount } from "./language.js";
import { isNew, makesParts, placeName } from "./plan-view.js";
import { html } from "./tags.js";
import { GATE, whoIsMoved, worksAt } from "./trades.js";
import {
  asSentence,
  asSentences,
  capitalised,
  count,
  money,
} from "./wording.js";

const nameOf = (page, number) => page.floor.workers[number].name;
const isHire = (page, number) => isNew(page.floor.workers[number]);

const isLeaving = (page, number) =>
  page.crew.leftOff.some((each) => each.number === number && each.leaves);

export function leftOffWords(page, number) {
  const name = nameOf(page, number);
  const { showsForecasts, rules } = page;
  if (isHire(page, number))
    return say("{name} isn't hired after all", { name });
  if (!showsForecasts) return say("{name} is left off", { name });
  return isLeaving(page, number)
    ? say("{name} leaves for good, {cost}", {
        name,
        cost: money(rules.leaving_cost),
      })
    : say("{name} is left off, {cost}", {
        name,
        cost: money(rules.week_off_cost),
      });
}

const isStillOff = (before, after, { worker, to }) =>
  to !== GATE &&
  !worksAt(before.stations, worker) &&
  !worksAt(after.stations, worker);

const tradeOrMove = (page, other, to) =>
  other
    ? say("Trade with {name}", { name: nameOf(page, other) })
    : say("Move to {place}", { place: placeName(to) });

function titleOf(before, after, { worker, from, to }) {
  const name = nameOf(before, worker);
  if (isStillOff(before, after, { worker, to })) {
    return tradeOrMove(before, after.stations[from - 1]?.number, to);
  }
  if (!worksAt(after.stations, worker)) return leftOffWords(after, worker);
  const target = before.stations[to - 1];
  if (worksAt(before.stations, worker)) {
    return tradeOrMove(before, target.worker, to);
  }
  if (isHire(before, worker)) {
    const cost = money(before.rules.hiring_cost);
    return say("Hire {name} for {cost}", { name, cost });
  }
  return target.number === worker
    ? say("{name} is back at work", { name })
    : say("Bring {name} back", { name });
}

function noteOn(before, after, hand, { number, from, to }) {
  const name = nameOf(before, number);
  if (!to) return leftOffWords(after, number);
  if (hand.to === GATE) {
    return say("{name} takes the machine back", { name });
  }
  if (from) {
    const isTold =
      hand.to === from &&
      worksAt(before.stations, hand.worker) &&
      worksAt(after.stations, hand.worker);
    return isTold
      ? ""
      : say("{name} moves to {place}", { name, place: placeName(to) });
  }
  return isHire(before, number)
    ? say("{name} is hired, {cost}", {
        name,
        cost: money(before.rules.hiring_cost),
      })
    : say("{name} is back at work", { name });
}

export function tellTrade(before, after, hand) {
  const notes = whoIsMoved(before, after, hand.worker).map((moved) =>
    noteOn(before, after, hand, moved),
  );
  if (hand.to === GATE && after.stations[hand.from - 1].hours <= 0) {
    notes.push(say("The machine is switched off"));
  }
  return {
    title: titleOf(before, after, hand),
    notes: notes.filter(Boolean),
    machines: [hand.to, hand.from].filter(
      (place, index, places) =>
        place && place !== GATE && places.indexOf(place) === index,
    ),
  };
}

function outputOf(before, after, forecast, machine) {
  const station = after.stations[machine - 1];
  if (!station.isOn || !station.makes) return null;
  const good = forecast?.machines[machine - 1].good;
  const was = before.isBehind
    ? undefined
    : before.forecast?.machines[machine - 1].good;
  const isKnown = good !== undefined && was !== undefined;
  return { station, good, change: isKnown ? good - was : null };
}

function changeTag(change) {
  if (change === null) return "";
  if (!change) return ` ${say("no change")}`;
  const [look, sign] = change < 0 ? ["bad", "−"] : ["good", "+"];
  return html` <b class="${look}">${sign}${count(Math.abs(change))}</b>`;
}

export function tradeTag(before, after, hand) {
  const { title, notes, machines } = tellTrade(before, after, hand);
  const lines = machines.map((machine) => {
    const output = outputOf(before, after, hand.forecast, machine);
    if (!output) {
      const { hours } = after.stations[machine - 1];
      const place = placeName(machine);
      const words =
        hours > 0
          ? say("{place} stands empty", { place })
          : say("{place} is off", { place });
      return html`<span>${capitalised(words)}</span>`;
    }
    const { station, good, change } = output;
    return html`<span
      >${chip(station.product, makesParts(machine))}${good === undefined ? "?" : count(good)}${changeTag(change)}</span
    >`;
  });
  return html`<p>${capitalised(title)}</p>
    ${notes.map((note) => html`<span>${capitalised(note)}</span>`)}${hand.to === GATE ? "" : lines}`;
}

export function saidOfTrade(before, after, hand) {
  const { title, notes } = tellTrade(before, after, hand);
  return asSentences([title, ...notes].map(capitalised));
}

function saidOfChange(change) {
  if (!change) return say("no change");
  const difference = Math.abs(change);
  const shown = { count: count(difference) };
  return change > 0
    ? sayCount("{count} more", "{count} more", difference, shown)
    : sayCount("{count} fewer", "{count} fewer", difference, shown);
}

function saidOfMachine({ station, good, change }) {
  const made = {
    place: placeName(station.machine),
    count: count(good),
    product: station.makes,
  };
  return change === null
    ? sayCount(
        "{place} makes {count} {product}.",
        "{place} makes {count} {product}.",
        good,
        made,
      )
    : sayCount(
        "{place} makes {count} {product}, {change}.",
        "{place} makes {count} {product}, {change}.",
        good,
        { ...made, change: saidOfChange(change) },
      );
}

export function saidOfOutput(before, after, hand) {
  if (hand.to === GATE) return "";
  const { machines } = tellTrade(before, after, hand);
  return machines
    .map((machine) => outputOf(before, after, hand.forecast, machine))
    .filter((output) => output?.good !== undefined)
    .map(saidOfMachine)
    .map(capitalised)
    .join(" ");
}

function whatBecame(before, after, { number, to }) {
  const name = nameOf(before, number);
  if (to) {
    return say("{name} is now on {place}.", { name, place: placeName(to) });
  }
  if (isHire(before, number)) {
    return asSentence(say("{name} isn't hired after all", { name }));
  }
  return isLeaving(after, number) && after.showsForecasts
    ? say("{name} is at the gate, and leaves for good this week.", { name })
    : say("{name} is at the gate.", { name });
}

export function saidOfDrop(before, after, hand) {
  const { worker, to } = hand;
  const itself = { number: worker, to: worksAt(after.stations, worker) };
  const first = isStillOff(before, after, hand)
    ? say("{name} is now on {place}, which is off.", {
        name: nameOf(before, worker),
        place: placeName(to),
      })
    : whatBecame(before, after, itself);
  const others = whoIsMoved(before, after, worker).map((moved) =>
    whatBecame(before, after, moved),
  );
  return [first, ...others].map(capitalised).join(" ");
}
