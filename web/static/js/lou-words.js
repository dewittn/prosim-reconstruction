import {
  MACHINES,
  fieldOf,
  placeName,
  productOf,
  whatItMakes,
} from "./plan-view.js";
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

function about({ floor, rules, week_1: week1 }) {
  const { plan, machine, worker } = week1;
  const planned = (what) => plan[fieldOf(machine, what)];
  return {
    rules,
    floor,
    amount: count(plan.raw_materials_regular),
    arrives: floor.week + rules.waits.raw_materials_regular,
    name: floor.workers[worker].name,
    place: placeName(machine),
    makes: whatItMakes(machine, productOf(planned("part_type"))),
    hours: planned("hours"),
  };
}

const capital = (words) => `${words[0].toUpperCase()}${words.slice(1)}`;

const SAYS = {
  place: () =>
    "I'm Lou. The machines on the top floor turn raw material into parts, and the ones below put the parts together into products: X, Y and Z. Most of week 1 is planned already, so let's do the rest.",
  material: ({ amount, arrives, rules }) =>
    `Parts are made from raw material, and it has to be ordered ahead. Open the storeroom and put ${amount} in the regular order. It arrives in week ${arrives}, and placing it costs ${money(rules.raw_material_order_cost)}, whatever the size.`,
  worker: ({ name, place, rules }) =>
    `${capital(place)} has nobody on it, and ${name} is at the gate. Open the gate, choose ${name}, press "Pick up ${name}", then choose the machine (with a mouse, you can just drag ${name} there). Hiring costs ${money(rules.hiring_cost)}.`,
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
    `This is a forecast of your plan: how full the truck would be, and what the week costs. It takes a worker at ${floor.starting_guess}% of standard pace until you put your own estimate in their file, so for now it's only a guess.`,
  send: ({ floor }) =>
    `That's the whole plan for week ${floor.week}. Press "Run week ${floor.week}" to see how it went.`,
  differs: ({ floor }, others) =>
    `The plan for week ${floor.week} was different from yours. Still to change: ${placesIn(others)}. Put it back, or change it yourself.`,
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

export function whatLouSays({ name, isTask, others }, facts) {
  const known = about(facts);
  const wait = WAITS_FOR[name]?.(known);
  return {
    says: SAYS[name](known, others),
    waits:
      isTask && wait && others.length
        ? `Your other changes are kept. I'm still waiting for ${wait}.`
        : "",
  };
}
