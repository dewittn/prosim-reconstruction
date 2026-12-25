import { AT_THE_GATE, standAt } from "./factory.js";
import { GATE } from "./trades.js";

const HOP = 520;
const DUST = 360;
const HEIGHT = 30;
const STEPS_IN_A_HOP = 8;

const standIn = (place) => (place === GATE ? AT_THE_GATE : standAt(place));
let hop = null;
let dust = null;

export function startHop({ worker, from, to }, now) {
  hop = worker ? { worker, from, to, start: now } : null;
  dust = { ...standIn(from), start: now };
}

function viewHop(now) {
  const share = Math.min(1, (now - hop.start) / HOP);
  const along = share * share * (3 - 2 * share);
  const [from, to] = [standIn(hop.from), standIn(hop.to)];
  return {
    worker: hop.worker,
    to: hop.to,
    x: from.x + (to.x - from.x) * along,
    y: from.y + (to.y - from.y) * along - Math.sin(Math.PI * share) * HEIGHT,
    kick: Math.floor(share * STEPS_IN_A_HOP) % 2 ? 1 : -1,
  };
}

export function viewMotion(now) {
  if (hop && now - hop.start > HOP) {
    dust = { ...standIn(hop.to), start: now };
    hop = null;
  }
  if (dust && now - dust.start > DUST) dust = null;
  return {
    isMoving: Boolean(hop ?? dust),
    hopping: hop && viewHop(now),
    dust: dust && { ...dust, spread: ((now - dust.start) / DUST) * 2 },
  };
}
