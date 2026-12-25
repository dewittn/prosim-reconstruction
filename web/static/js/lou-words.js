import {
  MACHINES,
  fieldOf,
  machineOf,
  placeName,
  productOf,
  whatItMakes,
  workerOn,
} from "./plan-view.js";
import { workingOf } from "./week-1-reading.js";
import { count, exactMoney, listed, money, plural } from "./wording.js";

const MOST_PLACES_NAMED = 3;
const AMOUNTS = {
  quality_budget: "the quality checks",
  maintenance_budget: "the machine upkeep",
  raw_materials_regular: "the regular order",
  raw_materials_expedited: "the rush order",
  part_orders_x: "the X' order",
  part_orders_y: "the Y' order",
  part_orders_z: "the Z' order",
};
const ON_A_MACHINE = {
  operator: "worker",
  part_type: "product",
  hours: "hours",
  training: "training",
};

const capital = (words) => `${words[0].toUpperCase()}${words.slice(1)}`;

function whereTheyAre(values, workers, machine, worker) {
  const there = workers[workerOn(values, machine)];
  const { name } = workers[worker];
  const place = placeName(machine);
  const now = machineOf(values, worker);
  const onIt = there
    ? `${there.name} is on ${place}`
    : `${capital(place)} has nobody on it`;
  const whereabouts = now
    ? `${name} is on ${placeName(now)}`
    : `${name} is at the gate`;
  const toFind = now
    ? `Open ${name}'s machine`
    : `Open the gate, choose ${name}`;
  return {
    whereabouts: `${onIt}, and ${whereabouts}`,
    toFind,
    isSomeoneElseThere: Boolean(there),
  };
}

function about({ floor, rules, week_1: week1 }, values) {
  const { plan, machine, worker } = week1;
  const planned = (what) => plan[fieldOf(machine, what)];
  return {
    rules,
    floor,
    ...whereTheyAre(values, floor.workers, machine, worker),
    amount: plan.raw_materials_regular,
    arrives: floor.week + rules.waits.raw_materials_regular,
    name: floor.workers[worker].name,
    machine,
    place: placeName(machine),
    makes: whatItMakes(machine, productOf(planned("part_type"))),
    hours: planned("hours"),
  };
}

const SAYS = {
  place: () =>
    "I'm Lou. The machines on the top floor turn raw material into parts, and the ones below put the parts together into products: X, Y and Z. Most of week 1 is planned already, and I'll show you the rest.",
  material: ({ amount, arrives, rules }) =>
    `Parts are made from raw material, and it has to be ordered ahead. Open the storeroom and put ${amount} in the regular order. It arrives in week ${arrives}, and placing it costs ${money(rules.raw_material_order_cost)}, whatever the size.`,
  worker: ({ name, place, whereabouts, toFind, rules }) =>
    `${whereabouts}. ${toFind}, press "Pick up ${name}", then choose ${place} (with a mouse, you can just drag ${name} there). Hiring costs ${money(rules.hiring_cost)}.`,
  product: ({ name, place, makes }) =>
    `A machine makes one thing all week. ${capital(place)} makes ${makes} this week, so open ${name}'s machine and choose ${makes}.`,
  hours: ({ name, hours, rules }) =>
    `Now open ${name}'s machine and set the hours to ${hours}. Anything above ${rules.regular_hours} is overtime, and those hours cost more.`,
  training: ({ name, rules }) =>
    `Tick "Train while working" for ${name}. It costs ${money(rules.training_cost)}, and ${name} still works the whole week. Training raises a worker's pace from the next week on, up to a point.`,
  office: () =>
    "The office has two budgets for the week. More money for quality checks means less of the work is rejected, up to a point. How the upkeep budget worked in the original game isn't known.",
  truck: ({ floor, rules }) =>
    `A truck collects what customers ordered every ${plural(rules.weeks_between_trucks, "week")}. The first one leaves at the end of week ${floor.truck_week}. Each product that's late costs ${listed(Object.entries(rules.late_products).map(([product, cost]) => `${exactMoney(cost)} for ${product}`))}, and you still owe it on the next truck.`,
  forecast: ({ floor }) =>
    `This is a forecast of your plan: how full the truck would be, and what the week costs. It takes a worker at ${floor.starting_guess}% of standard pace until you put your own estimate in their file, so it's only as good as those guesses.`,
  send: ({ floor }) =>
    `That's the whole plan for week ${floor.week}. Press "Run week ${floor.week}" to see how it went.`,
  differs: ({ floor }, others) =>
    `The plan for week ${floor.week} was different from yours. Still to change: ${placesIn(others)}. Put it back, or change it yourself.`,
};

const SAYS_AGAIN = {
  worker: ({ name, place, rules }) =>
    `You put ${name} on ${place}. Anyone can be moved the same way: open their machine, press "Pick up", then choose where they go (with a mouse, you can just drag them). Hiring costs ${money(rules.hiring_cost)}.`,
};

const INSTEAD = {
  material: ({ amount }, typed) =>
    `The regular order ${typed.trim() ? `says ${typed.trim()}` : "is empty"}. Make it ${amount}.`,
  product: ({ makes, machine }, typed) =>
    `${capital(placeName(machine))} is set to ${whatItMakes(machine, productOf(typed)) || "nothing"}. Make it ${makes}.`,
  hours: ({ hours, place }, typed) =>
    `The hours for ${place} ${typed.trim() ? `say ${typed.trim()}` : "are empty"}. Make them ${hours}.`,
};

const WAITS_FOR = {
  material: ({ amount }) => `${amount} in the regular order`,
  worker: ({ name, place }) => `${name} on ${place}`,
  product: ({ makes, place }) => `${makes} on ${place}`,
  hours: ({ hours, place }) => `${hours} hours on ${place}`,
  training: ({ name }) => `${name}'s training`,
};

export function placesIn(fields) {
  const amounts = Object.keys(AMOUNTS)
    .filter((field) => fields.includes(field))
    .map((field) => AMOUNTS[field]);
  const machines = MACHINES.map((machine) => {
    const changed = Object.keys(ON_A_MACHINE)
      .filter((what) => fields.includes(fieldOf(machine, what)))
      .map((what) => ON_A_MACHINE[what]);
    return changed.length
      ? `the ${listed(changed)} on ${placeName(machine)}`
      : "";
  }).filter(Boolean);
  const places = [...amounts, ...machines];
  const more = places.length - MOST_PLACES_NAMED;
  if (more <= 0) return listed(places);
  const named = places.slice(0, MOST_PLACES_NAMED);
  return `${named.join(", ")} and ${more} more`;
}

function whatIsThereNow({ name, boxes = [] }, known, { start }, values) {
  const [field] = boxes;
  const isUntouched = values[field] === start[field];
  return isUntouched || !INSTEAD[name]
    ? ""
    : INSTEAD[name](known, values[field] ?? "");
}

export function whatLouSays(step, facts, values) {
  const { name, others } = step;
  const known = about(facts, values);
  const wait = WAITS_FOR[name]?.(known);
  if (step.isSeenAgain) {
    return {
      says: (SAYS_AGAIN[name] ?? SAYS[name])(known, others),
      waits: wait ? `Done: ${wait}.` : "",
      isAboutTheBox: true,
    };
  }
  const isTaken = name === "worker" && known.isSomeoneElseThere;
  const kept = others.length ? "Your other changes are kept. " : "";
  const instead = whatIsThereNow(step, known, facts.week_1, values);
  const waiting =
    wait && (kept || isTaken) ? `I'm still waiting for ${wait}.` : "";
  const waits = instead || waiting;
  return {
    says: SAYS[name](known, others),
    waits: waits && kept + waits,
    isAboutTheBox: Boolean(instead),
  };
}

const stockWords = (amount) => (amount ? count(amount) : "no");

function orderWords({ coming }) {
  const rows = coming.filter(({ what }) => what.startsWith("Raw material"));
  const each = rows.map(
    ({ amount, week, what }) =>
      `${count(amount)}${what.endsWith("rush") ? " by rush order" : ""} in week ${week}`,
  );
  return listed(each);
}

const hoursIn = (hours) => Number(hours.toFixed(1));

function workingLines(worker) {
  const { good, rejects, hours, rate } = worker;
  const { made, anHour, pace } = workingOf(worker);
  const inAnHour = Number(anHour.toFixed(2));
  return [
    `${good} + ${rejects} = ${made} pieces.`,
    `${made} ÷ ${hoursIn(hours)} = ${inAnHour} an hour.`,
    `${inAnHour} ÷ ${rate} × 100 = ${pace}% of standard pace.`,
  ];
}

const READS = {
  made: ({ slowed }) => ({
    says: `This is week 1's report. Good pieces can be used, and rejects are lost. A machine can lose hours to changing over, repairs or missing material: ${placeName(slowed.machine)} was set for ${slowed.hours} hours and worked ${slowed.hours_worked}.`,
  }),
  cost: (report) => ({
    says: `The week cost ${report.actual_cost}. What was made should have cost ${report.standard_cost}, and that's the standard cost. Efficiency is the standard cost divided by the actual cost, ${report.efficiency} here.`,
  }),
  stock: ({ raw_materials: raw, products }) => ({
    says: `"Left" is what the next week starts with. There's ${stockWords(raw)} raw material left. The finished ${listed(Object.entries(products).map(([product, amount]) => `${product} (${count(amount)})`))} wait for the truck.`,
  }),
  coming: (report) => ({
    says: `These orders are still on their way. Raw material comes in lots: ${orderWords(report)}. The bought parts are listed below it.`,
  }),
  sum: ({ worker }) => ({
    says: `The report doesn't say how fast anyone works, but you can work it out. Try it for ${worker.name}:`,
    lines: [
      `Rejects take time too, so add them to the good pieces: ${worker.good} + ${worker.rejects}.`,
      `Divide by the hours worked, ${hoursIn(worker.hours)}. That's how many ${worker.name} makes in an hour.`,
      `Divide by the standard pace for ${worker.makes}, ${worker.rate} an hour, and multiply by 100.`,
    ],
  }),
  wrong: ({ worker, answer }) => ({
    says: `It isn't ${answer}%. Here's the working:`,
    lines: workingLines(worker),
  }),
  solved: ({ worker }) => ({
    says: `Here's how ${worker.name}'s pace works out:`,
    lines: workingLines(worker),
  }),
  file: ({ worker, answer }) => ({
    says: `That's right: ${answer}%. Every worker has a file for your own estimate, and the forecast uses it. Choose ${worker.name} in the table to open the file.`,
  }),
  write: ({ worker, answer, is_practice: isPractice }) => ({
    says: `This is where you keep what you find out. In ${worker.name}'s file, type ${answer ? Math.round(answer) : "the pace you worked out"} under "Your estimate".${isPractice ? " This is practice, so the file isn't kept." : ""}`,
  }),
  goodbye: ({ is_practice: isPractice, has_files: hasFiles }) => {
    const howTo = "Any worker's pace can be worked out the same way.";
    const end = isPractice
      ? "This was practice, so nothing is kept."
      : hasFiles
        ? "What you wrote in the workers' files goes with you into your game, and nothing else from this week does."
        : "Your game starts at week 2, right after this report.";
    return { says: `That's all I have to show you. ${howTo} ${end}` };
  },
};

export const whatLouReads = (name, report) => ({
  lines: [],
  ...READS[name](report),
});
