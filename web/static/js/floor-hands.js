import {
  change,
  draw,
  floor,
  forgetMistakes,
  look,
  noteTyping,
  rules,
  speak,
} from "./floor-page.js";
import { machineOf, placeName, putOnMachine, workerOn } from "./plan-view.js";
import { say } from "./saying.js";
import { readSheet, writeOnSheet } from "./sheet.js";

const LONG_ENOUGH_TO_READ = 6000;
let isPointing = false;

const nameOf = (number) => floor.workers[number]?.name ?? "Nobody";

function write(changes, isDone) {
  if (Object.keys(changes).length) forgetMistakes(Object.keys(changes));
  writeOnSheet(changes, isDone);
  draw();
}

function snapHours(field, wanted) {
  const { least_hours: least } = rules;
  if (!field.endsWith("_hours") || wanted <= 0 || wanted >= least)
    return wanted;
  if (isPointing) return wanted < least / 2 ? 0 : least;
  return wanted > Number(readSheet()[field]) ? least : 0;
}

function slide(box, isDone) {
  const field = box.dataset.slider;
  if (isDone) write({}, true);
  else write({ [field]: String(snapHours(field, Number(box.value))) }, false);
}

function put(worker, machine) {
  const values = readSheet();
  const other = workerOn(values, machine);
  const changes = putOnMachine(values, machine, worker, rules.regular_hours);
  if (!Object.keys(changes).length) {
    say(`${nameOf(worker)} is already there.`, LONG_ENOUGH_TO_READ);
    return;
  }
  const from = worker ? machineOf(values, worker) : 0;
  write(changes, true);
  look({ machine });
  const told = [`${nameOf(worker)} is now on ${placeName(machine)}.`];
  if (from && from !== machine) {
    told.push(`${nameOf(other)} is on ${placeName(from)}.`);
  }
  speak(told.join(" "));
}

const chosenIn = (id) => Number(document.getElementById(id).value);

function focusOn(selector) {
  document.querySelector(selector)?.focus({ preventScroll: true });
}

function selectionOf({ machine, number, room }) {
  if (machine) return { machine: Number(machine) };
  return number ? { worker: Number(number) } : { room };
}

function press(button, files) {
  const { act, machine, number, set, value } = button.dataset;
  if (act === "look") {
    look(selectionOf(button.dataset));
    if (!button.isConnected) focusOn(".file");
  } else if (act === "put here") {
    put(chosenIn("pick-worker"), Number(machine));
    focusOn('[data-act="put here"]');
  } else if (act === "put to work") {
    put(Number(number), chosenIn("pick-machine"));
    focusOn("#pick-worker");
  } else if (act === "make") {
    write({ [set]: value }, true);
  } else if (act === "gate shows") {
    change({ gateShows: value });
  } else {
    files.settle(Number(number), act === "keep mine");
    draw();
  }
}

export function listen(main, files) {
  main.addEventListener("input", ({ target }) => {
    const { field, slider, file, workerFile } = target.dataset;
    if (field) {
      noteTyping(field);
      write({ [field]: target.value }, false);
    } else if (slider) {
      slide(target, false);
    } else if (file) {
      files.type(Number(workerFile), file, target.value, false);
      draw();
    }
  });
  main.addEventListener("change", ({ target }) => {
    const { field, slider, file, workerFile, check } = target.dataset;
    if (field) {
      noteTyping("");
      write({ [field]: target.value }, true);
    } else if (slider) {
      slide(target, true);
    } else if (check) {
      write({ [check]: target.checked ? "1" : "0" }, true);
    } else if (file) {
      files.type(Number(workerFile), file, target.value, true);
      draw();
    }
  });
  main.addEventListener("click", ({ target }) => {
    const button = target.closest("[data-act]");
    if (button) press(button, files);
  });
  for (const type of ["pointerdown", "pointerup", "pointercancel"]) {
    addEventListener(type, () => {
      isPointing = type === "pointerdown";
    });
  }
}
