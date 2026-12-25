import { change, draw, look, noteTyping, rules, write } from "./floor-page.js";
import { readSheet } from "./sheet.js";

let isPointing = false;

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

function selectionOf({ machine, number, room }) {
  if (machine) return { machine: Number(machine) };
  return number ? { worker: Number(number) } : { room };
}

function keepFocus(button) {
  if (button.isConnected) return;
  document.querySelector(".file").focus({ preventScroll: true });
}

function press(button, files) {
  const { act, number, set, value } = button.dataset;
  if (act === "look") {
    look(selectionOf(button.dataset));
    keepFocus(button);
  } else if (act === "make") {
    write({ [set]: value }, true);
  } else if (act === "leave empty") {
    write({ [set]: "0" }, true);
    keepFocus(button);
  } else if (act === "gate shows") {
    change({ gateShows: value });
  } else {
    files.settle(Number(number), act === "keep mine");
    draw();
    keepFocus(button);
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
