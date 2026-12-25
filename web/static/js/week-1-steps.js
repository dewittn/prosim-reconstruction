import { fieldOf } from "./plan-view.js";

const NUMBER = /^\s*\d+(\.\d*)?\s*$/;

export const stepsOf = (machine) => [
  { name: "place" },
  { name: "material", boxes: ["raw_materials_regular"] },
  { name: "worker", boxes: [fieldOf(machine, "operator")] },
  { name: "product", boxes: [fieldOf(machine, "part_type")] },
  { name: "hours", boxes: [fieldOf(machine, "hours")] },
  { name: "training", boxes: [fieldOf(machine, "training")] },
  { name: "office" },
  { name: "truck" },
  { name: "forecast" },
];

const isAsPlanned = (typed = "", planned) =>
  NUMBER.test(typed) && Number(typed) === Number(planned);

export const shownOn = (values) => values.shown.split(" ").filter(Boolean);

export function viewStep(values, { plan, machine }) {
  const steps = stepsOf(machine);
  const shown = shownOn(values);
  const differs = Object.keys(plan).filter(
    (field) => !isAsPlanned(values[field], plan[field]),
  );
  const asked = steps.flatMap(({ boxes = [] }) => boxes);
  const others = differs.filter((field) => !asked.includes(field));
  const isWaiting = ({ name, boxes }) =>
    boxes
      ? boxes.some((field) => differs.includes(field))
      : !shown.includes(name);
  const step = steps.find(isWaiting);
  if (step) {
    const { name, boxes = [] } = step;
    return { name, isTask: boxes.length > 0, boxes, others };
  }
  const name = others.length ? "differs" : "send";
  return { name, isTask: true, boxes: [], others };
}

export function pathTo(live, machine) {
  const names = stepsOf(machine).map(({ name }) => name);
  const at = names.indexOf(live.name);
  return [...(at < 0 ? names : names.slice(0, at)), live.name];
}

export const viewAgain = (name, machine) => ({
  boxes: [],
  others: [],
  ...stepsOf(machine).find((step) => step.name === name),
  isTask: false,
  isSeenAgain: true,
});

export const markShown = (values, name) =>
  [...new Set([...shownOn(values), name])].join(" ");

export const asItWas = (plan, fields) =>
  Object.fromEntries(fields.map((field) => [field, plan[field]]));
