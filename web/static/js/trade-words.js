import { chip } from "./floor-parts.js";
import { isNew, makesParts, placeName } from "./plan-view.js";
import { html } from "./tags.js";
import { GATE, whoIsMoved, worksAt } from "./trades.js";
import { count, money } from "./wording.js";

const capital = (words) => `${words[0].toUpperCase()}${words.slice(1)}`;
const nameOf = (page, number) => page.floor.workers[number].name;
const isHire = (page, number) => isNew(page.floor.workers[number]);

const isLeaving = (page, number) =>
  page.crew.leftOff.some((each) => each.number === number && each.leaves);

export function leftOffWords(page, number) {
  const name = nameOf(page, number);
  if (isHire(page, number)) return `${name} isn't hired after all`;
  if (!page.showsForecasts) return `${name} is left off`;
  return isLeaving(page, number)
    ? `${name} leaves for good, ${money(page.rules.leaving_cost)}`
    : `${name} is left off, ${money(page.rules.week_off_cost)}`;
}

const isStillOff = (before, after, { worker, to }) =>
  to !== GATE &&
  !worksAt(before.stations, worker) &&
  !worksAt(after.stations, worker);

function titleOf(before, after, { worker, from, to }) {
  const name = nameOf(before, worker);
  if (isStillOff(before, after, { worker, to })) {
    const other = after.stations[from - 1]?.number;
    return other
      ? `Trade with ${nameOf(before, other)}`
      : `Move to ${placeName(to)}`;
  }
  if (!worksAt(after.stations, worker)) return leftOffWords(after, worker);
  const target = before.stations[to - 1];
  if (worksAt(before.stations, worker)) {
    return target.worker
      ? `Trade with ${nameOf(before, target.worker)}`
      : `Move to ${placeName(to)}`;
  }
  if (isHire(before, worker)) {
    return `Hire ${name} for ${money(before.rules.hiring_cost)}`;
  }
  return target.number === worker
    ? `${name} is back at work`
    : `Bring ${name} back`;
}

function noteOn(before, after, hand, { number, from, to }) {
  const name = nameOf(before, number);
  if (!to) return leftOffWords(after, number);
  if (hand.to === GATE) return `${name} takes the machine back`;
  if (from) {
    const isTold =
      hand.to === from &&
      worksAt(before.stations, hand.worker) &&
      worksAt(after.stations, hand.worker);
    return isTold ? "" : `${name} moves to ${placeName(to)}`;
  }
  return isHire(before, number)
    ? `${name} is hired, ${money(before.rules.hiring_cost)}`
    : `${name} is back at work`;
}

export function tellTrade(before, after, hand) {
  const notes = whoIsMoved(before, after, hand.worker).map((moved) =>
    noteOn(before, after, hand, moved),
  );
  if (hand.to === GATE && after.stations[hand.from - 1].hours <= 0) {
    notes.push("The machine is switched off");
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
  if (!change) return " no change";
  const [look, sign] = change < 0 ? ["bad", "−"] : ["good", "+"];
  return html` <b class="${look}">${sign}${count(Math.abs(change))}</b>`;
}

export function tradeTag(before, after, hand) {
  const { title, notes, machines } = tellTrade(before, after, hand);
  const lines = machines.map((machine) => {
    const output = outputOf(before, after, hand.forecast, machine);
    if (!output) {
      const { hours } = after.stations[machine - 1];
      const state = hours > 0 ? "stands empty" : "is off";
      return html`<span>${capital(placeName(machine))} ${state}</span>`;
    }
    const { station, good, change } = output;
    return html`<span
      >${chip(station.product, makesParts(machine))}${good === undefined ? "?" : count(good)}${changeTag(change)}</span
    >`;
  });
  return html`<p>${title}</p>
    ${notes.map((note) => html`<span>${note}</span>`)}${hand.to === GATE ? "" : lines}`;
}

export function saidOfTrade(before, after, hand) {
  const { title, notes } = tellTrade(before, after, hand);
  return `${[title, ...notes].join(". ")}.`;
}

export function saidOfOutput(before, after, hand) {
  if (hand.to === GATE) return "";
  const { machines } = tellTrade(before, after, hand);
  return machines
    .map((machine) => {
      const output = outputOf(before, after, hand.forecast, machine);
      if (output?.good === undefined) return "";
      const { station, good, change } = output;
      const more = change > 0 ? "more" : "fewer";
      const difference = change
        ? `, ${count(Math.abs(change))} ${more}`
        : change === 0 && ", no change";
      return `${capital(placeName(machine))} makes ${count(good)} ${station.makes}${difference || ""}.`;
    })
    .filter(Boolean)
    .join(" ");
}

function whatBecame(before, after, { number, to }) {
  const name = nameOf(before, number);
  if (to) return `${name} is now on ${placeName(to)}.`;
  if (isHire(before, number)) return `${name} isn't hired after all.`;
  return isLeaving(after, number) && after.showsForecasts
    ? `${name} is at the gate, and leaves for good this week.`
    : `${name} is at the gate.`;
}

export function saidOfDrop(before, after, hand) {
  const { worker, to } = hand;
  const itself = { number: worker, to: worksAt(after.stations, worker) };
  const first = isStillOff(before, after, hand)
    ? `${nameOf(before, worker)} is now on ${placeName(to)}, which is off.`
    : whatBecame(before, after, itself);
  const others = whoIsMoved(before, after, worker).map((moved) =>
    whatBecame(before, after, moved),
  );
  return [first, ...others].join(" ");
}
