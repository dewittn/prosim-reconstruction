import { recall, remember } from "./remembering.js";

const CARRIED = "typed before the page reopened";
const LONGEST_WAIT = 30000;
let isLeaving = false;
let isSafeToLeave = () => true;
let findBox = () => null;

export function beforeReopening(save) {
  isSafeToLeave = save;
}

export function carryTyping(find) {
  findBox = find;
  const [path, typed] = recall(CARRIED, (kept) => kept);
  if (!path) return;
  remember(CARRIED, []);
  const box = find();
  if (!box || path !== location.pathname || box.defaultValue) return;
  if (box.value !== typed) box.value = typed + box.value;
}

function carry() {
  const typed = findBox()?.value;
  if (typed) remember(CARRIED, [location.pathname, typed]);
}

function leave(go) {
  isLeaving = true;
  setTimeout(() => {
    isLeaving = false;
  }, LONGEST_WAIT);
  go();
}

addEventListener("pagehide", () => {
  if (isLeaving) carry();
});

export function openAgain(address) {
  leave(() => location.assign(address));
}

export async function reopen(address) {
  if (isLeaving) return true;
  const isSafe = await isSafeToLeave();
  if (isSafe) leave(() => location.replace(address));
  return isSafe;
}
