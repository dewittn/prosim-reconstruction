export const DROP = 1300;
export const FIGURE_HEIGHT = 26;
export const STEP_WIDTH = 60;
export const MOST_ON_A_STEP = 4;

const FROM_THE_LEFT = [2, 1, 3];
const STEPS = {
  1: { height: 48, product: "Y" },
  2: { height: 36, product: "Z" },
  3: { height: 24, product: "X" },
};
const APART = [0, 0, 20, 18, 14];
const PLATFORM = 30;
const WIDEST_PLATFORM = 58;
const START = -34;
const ROPES = 20;
const HOOK_SPEED = 260 / 500;
const DUST_LASTS = 420;
const HOPS_LAST = 6000;
const HOPS = {
  winner: { height: 4, pace: 190 },
  other: { height: 2, pace: 260 },
};

export const lengthOf = (steps, { wait, gap }) =>
  wait + (steps.length - 1) * gap + DROP;

function hopAt(place, after) {
  const { height, pace } = place === 1 ? HOPS.winner : HOPS.other;
  const isHopping = after > 0 && (place === 1 || after < HOPS_LAST);
  return isHopping
    ? Math.round(Math.abs(Math.sin(after / pace)) * height) || 0
    : 0;
}

function peopleAt(people, middle, y, hop) {
  const shown = people.slice(0, MOST_ON_A_STEP);
  const apart = APART[shown.length];
  return shown.map((who, index) => ({
    who,
    middle: middle + (index - (shown.length - 1) / 2) * apart,
    y: y - hop,
  }));
}

function loadAt({ place, people }, { middle, top }, sinceStart, isStill) {
  if (sinceStart < 0) return null;
  const share = Math.min(1, sinceStart / DROP);
  const slowing = 1 - (1 - share) ** 3;
  const y = Math.round(START + (top - FIGURE_HEIGHT - START) * slowing);
  const after = sinceStart - DROP;
  const rise = after > 0 ? after * HOOK_SPEED : 0;
  const hook = Math.round(y - ROPES - rise);
  const shown = Math.min(people.length, MOST_ON_A_STEP);
  const width = PLATFORM + (shown - 1) * APART[shown];
  return {
    y,
    width: Math.min(WIDEST_PLATFORM, width),
    people: peopleAt(people, middle, y, isStill ? 0 : hopAt(place, after)),
    hook: !isStill && hook > -ROPES ? hook : null,
    hasRopes: after <= 0,
    dust: !isStill && after > 0 && after < DUST_LASTS ? after : null,
    isWinner: place === 1 && after > 0,
  };
}

export function viewPodium(steps, elapsed, { middle, foot, pace, isStill }) {
  const shown = FROM_THE_LEFT.filter((place) =>
    steps.some((step) => step.place === place),
  );
  const left = middle - (shown.length * STEP_WIDTH) / 2;
  const sinceStart = ({ place }) => {
    const before = steps.filter((step) => step.place > place).length;
    return elapsed - pace.wait - before * pace.gap;
  };
  const hasLanded = (step) => sinceStart(step) >= DROP;
  const isWon = steps.some((step) => step.place === 1 && hasLanded(step));
  return {
    time: isWon ? "night" : "dusk",
    isWon,
    landed: steps.filter(hasLanded).map(({ place }) => place),
    steps: steps.map((step) => {
      const { height, product } = STEPS[step.place];
      const from = left + shown.indexOf(step.place) * STEP_WIDTH;
      const at = { middle: from + STEP_WIDTH / 2, top: foot - height };
      return {
        place: step.place,
        product,
        left: from,
        height,
        ...at,
        load: loadAt(step, at, sinceStart(step), isStill),
      };
    }),
  };
}
