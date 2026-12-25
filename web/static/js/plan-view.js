export const MACHINES = [1, 2, 3, 4, 5, 6, 7, 8, 9];
const PARTS_MACHINES = 4;
const PRODUCTS_BY_CODE = { 1: "X", 2: "Y", 3: "Z" };
const LEFT = "left for good";
const HIRED = "on the payroll";

export const fieldOf = (machine, what) => `m${machine}_${what}`;
export const makesParts = (machine) => machine <= PARTS_MACHINES;
export const partOf = (product) => `${product}'`;
export const productOf = (code) => PRODUCTS_BY_CODE[code] ?? "";

export function placeName(machine) {
  return makesParts(machine)
    ? `parts machine ${machine}`
    : `assembly machine ${machine - PARTS_MACHINES}`;
}

export function whatItMakes(machine, product) {
  return makesParts(machine) && product ? partOf(product) : product;
}

function wholeNumber(typed) {
  const text = (typed ?? "").trim();
  return /^\d+$/.test(text) ? Number(text) : 0;
}

export const workerOn = (values, machine) =>
  wholeNumber(values[fieldOf(machine, "operator")]);

export const machineOf = (values, worker) =>
  MACHINES.find((machine) => workerOn(values, machine) === worker) ?? 0;

const hoursOn = (values, machine) =>
  Number(values[fieldOf(machine, "hours")]) || 0;

function whyEmpty(number, isTwice, workers) {
  if (!number) return "nobody";
  if (!workers[number]) return "no such worker";
  if (workers[number].standing === LEFT) return "left";
  return isTwice ? "on two machines" : "";
}

export function viewStations(values, workers) {
  const working = MACHINES.filter((machine) => hoursOn(values, machine) > 0);
  return MACHINES.map((machine) => {
    const number = workerOn(values, machine);
    const same = working.filter((each) => workerOn(values, each) === number);
    const hours = hoursOn(values, machine);
    const why = whyEmpty(number, hours > 0 && same.length > 1, workers);
    const product = productOf(values[fieldOf(machine, "part_type")]);
    return {
      machine,
      number,
      why,
      hours,
      product,
      makes: whatItMakes(machine, product),
      worker: hours > 0 && !why ? number : 0,
      isOn: hours > 0 && !why,
      trains: values[fieldOf(machine, "training")] === "1",
    };
  });
}

export function viewCrew(stations, values, workers, weeksOffBeforeLeaving) {
  const working = new Set(stations.map(({ worker }) => worker));
  const everyone = Object.entries(workers).map(([number, worker]) => ({
    number: Number(number),
    ...worker,
  }));
  const isHired = ({ standing }) => standing === HIRED;
  const isAway = ({ number }) => !working.has(number);
  return {
    leftOff: everyone
      .filter((worker) => isHired(worker) && isAway(worker))
      .map(({ number, weeks_off: weeksOff }) => ({
        number,
        machine: machineOf(values, number),
        leaves: weeksOff + 1 >= weeksOffBeforeLeaving,
      })),
    toHire: everyone
      .filter(({ standing }) => standing === "to hire")
      .filter(isAway)
      .map(({ number }) => number),
    gone: everyone
      .filter(({ standing }) => standing === LEFT)
      .map(({ number }) => number),
  };
}

export const isNew = (worker) => worker?.standing === "to hire";

function trade(values, one, other) {
  const changes = {};
  for (const what of ["operator", "training"]) {
    changes[fieldOf(one, what)] = values[fieldOf(other, what)];
    changes[fieldOf(other, what)] = values[fieldOf(one, what)];
  }
  return changes;
}

export function putOnMachine(values, machine, worker, usualHours) {
  const from = worker ? machineOf(values, worker) : 0;
  if (from && from !== machine) return trade(values, machine, from);
  const changes = {};
  if (workerOn(values, machine) !== worker) {
    changes[fieldOf(machine, "operator")] = String(worker);
  }
  if (worker && values[fieldOf(machine, "hours")].trim() === "0") {
    changes[fieldOf(machine, "hours")] = String(usualHours);
  }
  return changes;
}
