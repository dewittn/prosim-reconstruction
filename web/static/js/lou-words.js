import { say, sayCount, toSay, toSayIn } from "./language.js";
import {
  MACHINES,
  fieldOf,
  machineOf,
  placeName,
  productOf,
  whatItMakes,
  workerOn,
} from "./plan-view.js";
import { RUSH_ORDER, isRawMaterial } from "./room-windows.js";
import { workingOf } from "./week-1-reading.js";
import { capitalised, count, exactMoney, listed, money } from "./wording.js";

const MOST_PLACES_NAMED = 3;
const AMOUNTS = {
  quality_budget: toSay("the quality checks"),
  maintenance_budget: toSay("the machine upkeep"),
  raw_materials_regular: toSay("the regular order"),
  raw_materials_expedited: toSay("the rush order"),
  part_orders_x: toSay("the X' order"),
  part_orders_y: toSay("the Y' order"),
  part_orders_z: toSay("the Z' order"),
};
const ON_A_MACHINE = {
  operator: toSayIn("changed on a machine", "worker"),
  part_type: toSayIn("changed on a machine", "product"),
  hours: toSayIn("changed on a machine", "hours"),
  training: toSayIn("changed on a machine", "training"),
};

const ORDERS_IN_ENGLISH = {
  "Raw material": "Raw Materials (Reg)",
  "Raw material, rush": RUSH_ORDER,
};

function whoIsWhere(there, name, machine, ownMachine) {
  if (there && ownMachine) {
    return say("{other} is on {place}, and {name} is on {own_place}.", {
      other: there.name,
      place: placeName(machine),
      name,
      own_place: placeName(ownMachine),
    });
  }
  if (there) {
    return say("{other} is on {place}, and {name} is at the gate.", {
      other: there.name,
      place: placeName(machine),
      name,
    });
  }
  if (ownMachine) {
    return say("{place} has nobody on it, and {name} is on {own_place}.", {
      place: placeName(machine),
      name,
      own_place: placeName(ownMachine),
    });
  }
  return say("{place} has nobody on it, and {name} is at the gate.", {
    place: placeName(machine),
    name,
  });
}

function whereTheyAre(values, workers, machine, worker) {
  const there = workers[workerOn(values, machine)];
  const { name } = workers[worker];
  const now = machineOf(values, worker);
  return {
    whereabouts: whoIsWhere(there, name, machine, now),
    isOnAMachine: now > 0,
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

const together = (...sentences) =>
  sentences.filter(Boolean).map(capitalised).join(" ");

const whatHiringCosts = ({ hiring_cost: cost }) =>
  say("Hiring costs {cost}.", { cost: money(cost) });

const pickUp = (name) => say("Pick up {name}", { name });

const howToMove = ({ isOnAMachine, name, place }) =>
  isOnAMachine
    ? say(
        'Open {name}\'s machine, press "{key}", then choose {place} (with a mouse, you can just drag {name} there).',
        { name, key: pickUp(name), place },
      )
    : say(
        'Open the gate, choose {name}, press "{key}", then choose {place} (with a mouse, you can just drag {name} there).',
        { name, key: pickUp(name), place },
      );

const lateCosts = ({ late_products: costs }) =>
  listed(
    Object.entries(costs).map(([product, cost]) =>
      say("{price} for {product}", { price: exactMoney(cost), product }),
    ),
  );

const SAYS = {
  place: () =>
    say(
      "I'm Lou. The machines on the top floor turn raw material into parts, and the ones below put the parts together into products: X, Y and Z. Most of week 1 is planned already, and I'll show you the rest.",
    ),
  material: ({ amount, arrives, rules }) =>
    say(
      "Parts are made from raw material, and it has to be ordered ahead. Open the storeroom and put {amount} in the regular order. It arrives in week {week}, and placing it costs {cost}, whatever the size.",
      { amount, week: arrives, cost: money(rules.raw_material_order_cost) },
    ),
  worker: (known) =>
    together(known.whereabouts, howToMove(known), whatHiringCosts(known.rules)),
  product: ({ name, machine, makes }) =>
    together(
      say("A machine makes one thing all week."),
      say(
        "{place} makes {product} this week, so open {name}'s machine and choose {product}.",
        { place: placeName(machine), product: makes, name },
      ),
    ),
  hours: ({ name, hours, rules }) =>
    say(
      "Now open {name}'s machine and set the hours to {hours}. Anything above {regular_hours} is overtime, and those hours cost more.",
      { name, hours, regular_hours: rules.regular_hours },
    ),
  training: ({ name, rules }) =>
    say(
      'Tick "Train while working" for {name}. It costs {cost}, and {name} still works the whole week. Training raises a worker\'s pace from the next week on, up to a point.',
      { name, cost: money(rules.training_cost) },
    ),
  office: () =>
    say(
      "The office has two budgets for the week. More money for quality checks means less of the work is rejected, up to a point. How the upkeep budget worked in the original game isn't known.",
    ),
  truck: ({ floor, rules }) =>
    together(
      sayCount(
        "A truck collects what customers ordered every {count} week.",
        "A truck collects what customers ordered every {count} weeks.",
        rules.weeks_between_trucks,
      ),
      say("The first one leaves at the end of week {week}.", {
        week: floor.truck_week,
      }),
      say(
        "Each product that's late costs {prices}, and you still owe it on the next truck.",
        { prices: lateCosts(rules) },
      ),
    ),
  forecast: ({ floor }) =>
    say(
      "This is a forecast of your plan: how full the truck would be, and what the week costs. It takes a worker at {guess}% of standard pace until you put your own estimate in their file, so it's only as good as those guesses.",
      { guess: floor.starting_guess },
    ),
  send: ({ floor }) =>
    say(
      'That\'s the whole plan for week {week}. Press "{key}" to see how it went.',
      { week: floor.week, key: say("Run week {week}", { week: floor.week }) },
    ),
  differs: ({ floor }, others) =>
    together(
      say("The plan for week {week} was different from yours.", {
        week: floor.week,
      }),
      say("Still to change: {places}.", { places: placesIn(others) }),
      say("Put it back, or change it yourself."),
    ),
};

const SAYS_AGAIN = {
  worker: ({ name, place, rules }) =>
    together(
      say(
        'You put {name} on {place}. Anyone can be moved the same way: open their machine, press "Pick up", then choose where they go (with a mouse, you can just drag them).',
        { name, place },
      ),
      whatHiringCosts(rules),
    ),
};

const INSTEAD = {
  material: ({ amount }, typed) =>
    typed.trim()
      ? say("The regular order says {typed}. Make it {amount}.", {
          typed: typed.trim(),
          amount,
        })
      : say("The regular order is empty. Make it {amount}.", { amount }),
  product({ makes, machine }, typed) {
    const place = placeName(machine);
    const now = whatItMakes(machine, productOf(typed));
    return now
      ? say("{place} is set to {now}. Make it {product}.", {
          place,
          now,
          product: makes,
        })
      : say("{place} is set to nothing. Make it {product}.", {
          place,
          product: makes,
        });
  },
  hours: ({ hours, place }, typed) =>
    typed.trim()
      ? say("The hours for {place} say {typed}. Make them {hours}.", {
          place,
          typed: typed.trim(),
          hours,
        })
      : say("The hours for {place} are empty. Make them {hours}.", {
          place,
          hours,
        }),
};

const STILL_WAITS = {
  material: ({ amount }) =>
    sayCount(
      "I'm still waiting for {count} in the regular order.",
      "I'm still waiting for {count} in the regular order.",
      Number(amount),
      { count: amount },
    ),
  worker: ({ name, place }) =>
    say("I'm still waiting for {name} on {place}.", { name, place }),
  product: ({ makes, place }) =>
    say("I'm still waiting for {product} on {place}.", {
      product: makes,
      place,
    }),
  hours: ({ hours, place }) =>
    sayCount(
      "I'm still waiting for {count} hour on {place}.",
      "I'm still waiting for {count} hours on {place}.",
      Number(hours),
      { place },
    ),
  training: ({ name }) =>
    say("I'm still waiting for {name}'s training.", { name }),
};

const IS_DONE = {
  material: ({ amount }) =>
    sayCount(
      "Done: {count} in the regular order.",
      "Done: {count} in the regular order.",
      Number(amount),
      { count: amount },
    ),
  worker: ({ name, place }) => say("Done: {name} on {place}.", { name, place }),
  product: ({ makes, place }) =>
    say("Done: {product} on {place}.", { product: makes, place }),
  hours: ({ hours, place }) =>
    sayCount(
      "Done: {count} hour on {place}.",
      "Done: {count} hours on {place}.",
      Number(hours),
      { place },
    ),
  training: ({ name }) => say("Done: {name}'s training.", { name }),
};

export function placesIn(fields) {
  const amounts = Object.keys(AMOUNTS)
    .filter((field) => fields.includes(field))
    .map((field) => AMOUNTS[field].said());
  const machines = MACHINES.map((machine) => {
    const changed = Object.keys(ON_A_MACHINE)
      .filter((what) => fields.includes(fieldOf(machine, what)))
      .map((what) => ON_A_MACHINE[what].said());
    return changed.length
      ? say("the {things} on {place}", {
          things: listed(changed),
          place: placeName(machine),
        })
      : "";
  }).filter(Boolean);
  const places = [...amounts, ...machines];
  const more = places.length - MOST_PLACES_NAMED;
  if (more <= 0) return listed(places);
  const named = places
    .slice(0, MOST_PLACES_NAMED)
    .reduce((items, next) => say("{items}, {next}", { items, next }));
  return sayCount(
    "{places} and {count} more",
    "{places} and {count} more",
    more,
    { places: named },
  );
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
  if (step.isSeenAgain) {
    return {
      says: capitalised((SAYS_AGAIN[name] ?? SAYS[name])(known, others)),
      waits: capitalised(IS_DONE[name]?.(known) ?? ""),
      isAboutTheBox: true,
    };
  }
  const isTaken = name === "worker" && known.isSomeoneElseThere;
  const hasOthers = others.length > 0;
  const instead = whatIsThereNow(step, known, facts.week_1, values);
  const waiting = hasOthers || isTaken ? STILL_WAITS[name]?.(known) : "";
  const waits = instead || waiting;
  const kept = hasOthers && say("Your other changes are kept.");
  return {
    says: capitalised(SAYS[name](known, others)),
    waits: waits ? together(kept, waits) : "",
    isAboutTheBox: Boolean(instead),
  };
}

const whatIsLeft = (amount) =>
  amount
    ? sayCount(
        "There's {count} raw material left.",
        "There's {count} raw material left.",
        amount,
        { count: count(amount) },
      )
    : say("There's no raw material left.");

const kindOf = ({ kind, what }) => kind ?? ORDERS_IN_ENGLISH[what];

const rawMaterialComing = ({ coming }) =>
  listed(
    coming
      .map((order) => ({ ...order, what: kindOf(order) }))
      .filter(isRawMaterial)
      .map(({ what, week, amount }) => {
        const values = { count: count(amount), week };
        return what === RUSH_ORDER
          ? sayCount(
              "{count} by rush order in week {week}",
              "{count} by rush order in week {week}",
              amount,
              values,
            )
          : sayCount(
              "{count} in week {week}",
              "{count} in week {week}",
              amount,
              values,
            );
      }),
  );

const hoursIn = (hours) => Number(hours.toFixed(1));

function workingLines(worker) {
  const { good, rejects, hours, rate } = worker;
  const { made, anHour, pace } = workingOf(worker);
  const inAnHour = Number(anHour.toFixed(2));
  return [
    sayCount(
      "{good} + {rejects} = {count} piece.",
      "{good} + {rejects} = {count} pieces.",
      made,
      { good, rejects },
    ),
    say("{made} ÷ {hours} = {an_hour} an hour.", {
      made,
      hours: hoursIn(hours),
      an_hour: inAnHour,
    }),
    say("{an_hour} ÷ {rate} × 100 = {pace}% of standard pace.", {
      an_hour: inAnHour,
      rate,
      pace,
    }),
  ];
}

const PRACTICE_FILE = toSay("This is practice, so the file isn't kept.");

function whatToWrite({ name }, answer) {
  const label = say("Your estimate");
  return answer
    ? say(
        'This is where you keep what you find out. In {name}\'s file, type {pace} under "{label}".',
        { name, pace: Math.round(answer), label },
      )
    : say(
        'This is where you keep what you find out. In {name}\'s file, type the pace you worked out under "{label}".',
        { name, label },
      );
}

function whatGoesAlong({ is_practice: isPractice, has_files: hasFiles }) {
  if (isPractice) return say("This was practice, so nothing is kept.");
  return hasFiles
    ? say(
        "What you wrote in the workers' files goes with you into your game, and nothing else from this week does.",
      )
    : say("Your game starts at week 2, right after this report.");
}

const READS = {
  made: ({ slowed }) => ({
    says: together(
      say(
        "This is week 1's report. Good pieces can be used, and rejects are lost.",
      ),
      sayCount(
        "A machine can lose hours to changing over, repairs or missing material: {place} was set for {count} hour and worked {worked}.",
        "A machine can lose hours to changing over, repairs or missing material: {place} was set for {count} hours and worked {worked}.",
        slowed.hours,
        { place: placeName(slowed.machine), worked: slowed.hours_worked },
      ),
    ),
  }),
  cost: (report) => ({
    says: say(
      "The week cost {actual}. What was made should have cost {standard}, and that's the standard cost. Efficiency is the standard cost divided by the actual cost, {efficiency} here.",
      {
        actual: report.actual_cost,
        standard: report.standard_cost,
        efficiency: report.efficiency,
      },
    ),
  }),
  stock: ({ raw_materials: raw, products }) => ({
    says: together(
      say('"Left" is what the next week starts with.'),
      whatIsLeft(raw),
      say("The finished {products} wait for the truck.", {
        products: listed(
          Object.entries(products).map(
            ([product, amount]) => `${product} (${count(amount)})`,
          ),
        ),
      }),
    ),
  }),
  coming: (report) => ({
    says: say(
      "These orders are still on their way. Raw material comes in lots: {orders}. The bought parts are listed below it.",
      { orders: rawMaterialComing(report) },
    ),
  }),
  sum: ({ worker }) => ({
    says: say(
      "The report doesn't say how fast anyone works, but you can work it out. Try it for {name}:",
      { name: worker.name },
    ),
    lines: [
      say(
        "Rejects take time too, so add them to the good pieces: {good} + {rejects}.",
        { good: worker.good, rejects: worker.rejects },
      ),
      say(
        "Divide by the hours worked, {hours}. That's how many {name} makes in an hour.",
        { hours: hoursIn(worker.hours), name: worker.name },
      ),
      say(
        "Divide by the standard pace for {product}, {rate} an hour, and multiply by 100.",
        { product: worker.makes, rate: worker.rate },
      ),
    ],
  }),
  wrong: ({ worker, answer }) => ({
    says: say("It isn't {answer}%. Here's the working:", { answer }),
    lines: workingLines(worker),
  }),
  solved: ({ worker }) => ({
    says: say("Here's how {name}'s pace works out:", { name: worker.name }),
    lines: workingLines(worker),
  }),
  file: ({ worker, answer }) => ({
    says: say(
      "That's right: {answer}%. Every worker has a file for your own estimate, and the forecast uses it. Choose {name} in the table to open the file.",
      { answer, name: worker.name },
    ),
  }),
  write: ({ worker, answer, is_practice: isPractice }) => ({
    says: together(
      whatToWrite(worker, answer),
      isPractice && PRACTICE_FILE.said(),
    ),
  }),
  goodbye: (report) => ({
    says: together(
      say(
        "That's all I have to show you. Any worker's pace can be worked out the same way.",
      ),
      whatGoesAlong(report),
    ),
  }),
};

export const whatLouReads = (name, report) => ({
  lines: [],
  ...READS[name](report),
});
