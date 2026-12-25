import { MACHINES, fieldOf, isNew, workerOn } from "./plan-view.js";

export const GATE = "gate";
const NOBODY = "0";

export const worksAt = (stations, number) =>
  stations.find(({ worker }) => worker === number)?.machine ?? 0;

const isListedOn = (values, number) => (machine) =>
  workerOn(values, machine) === number;

export const placeOf = ({ stations, values }, number) =>
  worksAt(stations, number) || (MACHINES.find(isListedOn(values, number)) ?? 0);

const canTakeOver = (stations, { number, why, worker }) =>
  !why && (worker === number || !worksAt(stations, number));

function putOnMachine({ values, stations, rules }, number, machine) {
  const from = worksAt(stations, number);
  const target = stations[machine - 1];
  const isTheirs = target.number === number;
  if (from && isTheirs) return {};
  const changes = { [fieldOf(machine, "operator")]: String(number) };
  const elsewhere = MACHINES.filter(isListedOn(values, number)).filter(
    (each) => each !== machine,
  );
  const old = from || elsewhere[0];
  for (const each of elsewhere) {
    if (each !== old && stations[each - 1].hours > 0) {
      changes[fieldOf(each, "operator")] = NOBODY;
    }
  }
  if (old) {
    const isTrade = !isTheirs && canTakeOver(stations, target);
    const tick = fieldOf(machine, "training");
    changes[fieldOf(old, "operator")] = isTrade
      ? String(target.number)
      : NOBODY;
    changes[fieldOf(old, "training")] = isTrade ? values[tick] : "0";
    if (!isTheirs) changes[tick] = values[fieldOf(old, "training")];
  }
  const isBackAtWork = isTheirs || !old;
  if (!from && isBackAtWork && target.hours <= 0) {
    changes[fieldOf(machine, "hours")] = String(rules.regular_hours);
  }
  return changes;
}

function whoComesBack({ crew, floor }, machine, remembered) {
  if (remembered && !remembered.number) return 0;
  const waiting = crew.leftOff.filter((each) => !each.machine);
  const ranItLast = ({ number }) => {
    const last = floor.workers[number].last_weeks.at(-1);
    return last?.week === floor.week - 1 && last.machine === machine;
  };
  const back =
    waiting.find(({ number }) => number === remembered?.number) ??
    waiting.find(ranItLast) ??
    waiting[0];
  return back?.number;
}

function takeOff(page, number, remembered) {
  const machine = worksAt(page.stations, number);
  if (!machine) return {};
  const switchOff = { [fieldOf(machine, "hours")]: "0" };
  if (!isNew(page.floor.workers[number])) return switchOff;
  const operator = fieldOf(machine, "operator");
  const back = whoComesBack(page, machine, remembered);
  const isOff = remembered ? remembered.wasOff : !back;
  return { ...(isOff && switchOff), [operator]: String(back || NOBODY) };
}

export function whatTheyReplaced({ stations, floor }, machine, memories) {
  const { number, why, hours } = stations[machine - 1];
  const isHire = !why && hours > 0 && isNew(floor.workers[number]);
  if (isHire) return memories.get(number);
  return { number: why ? 0 : number, wasOff: hours <= 0 };
}

export const memoriesToKeep = (memories, { stations }) =>
  [...memories]
    .map(([hire, memory]) => [hire, memory, worksAt(stations, hire)])
    .filter(([, memory, machine]) => memory && machine);

export const memoriesThatHold = (kept, { stations, floor }) =>
  new Map(
    kept.filter(
      ([hire, , machine]) =>
        isNew(floor.workers[hire]) && worksAt(stations, hire) === machine,
    ),
  );

export function changesFor(page, number, place, remembered) {
  const changes =
    place === GATE
      ? takeOff(page, number, remembered)
      : putOnMachine(page, number, place);
  const isNews = ([field, value]) => page.values[field] !== value;
  return Object.fromEntries(Object.entries(changes).filter(isNews));
}

export function whoIsMoved(before, after, but) {
  const numbers = new Set(
    [...before.stations, ...after.stations].map(({ worker }) => worker),
  );
  return [...numbers]
    .filter((number) => number && number !== but)
    .map((number) => ({
      number,
      from: worksAt(before.stations, number),
      to: worksAt(after.stations, number),
    }))
    .filter(({ from, to }) => from !== to);
}
