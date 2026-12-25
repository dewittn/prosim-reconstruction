import { drawRows, fill } from "./pixels.js";

const LINE = "#17302B";
const PAPER = "#F4F7EF";
const LAST_ROW_ABOVE_THE_LEGS = 17;
const FIRST_ROW_STANDING_STILL = 16;

const BODY = [
  "................",
  "................",
  ".....KKKKKK.....",
  "....KssssssK....",
  "....KssssssK....",
  "....KssssssK....",
  "....KsesseSK....",
  "....KssssssK....",
  "....KSsmmsSK....",
  ".....KSSSSK.....",
  "....KcSSSScK....",
  "...KccoccoccK...",
  "..KccooooooccK..",
  "..KcCoowwooCcK..",
  "..KcCooooooCcK..",
  "..KssooooooSsK..",
  "...KKoooooOKK...",
  "....KoooooOK....",
  "....KooKKoOK....",
  "....KooKKoOK....",
  "....KooKKoOK....",
  "....KbbKKbbK....",
  "...KbbbKKbbbK...",
  "...KKKKKKKKKK...",
];
const CUTS = {
  short: {
    1: ".....KKKKKK.....",
    2: "....KhhhhhhK....",
    3: "....KhhhhhhK....",
    4: "....KhhsshhK....",
    5: "....Kh....hK....",
  },
  side: {
    1: ".....KKKKKK.....",
    2: "....KhhhhhhK....",
    3: "....KhhhhhhK....",
    4: "....KhhhhssK....",
    5: "....KhhsssSK....",
  },
  bun: {
    0: "......KhhK......",
    1: ".....KKhhKK.....",
    2: "....KhhhhhhK....",
    3: "....KhhhhhhK....",
    4: "....KhsssshK....",
    5: "....Kh....hK....",
    6: "....Kh....hK....",
  },
  long: {
    1: ".....KKKKKK.....",
    2: "....KhhhhhhK....",
    3: "...KhhhhhhhhK...",
    4: "...KhhsssshhK...",
    5: "...Khh....hhK...",
    6: "...Kh......hK...",
    7: "...Kh......hK...",
    8: "...Kh......hK...",
    9: "...Khh....hhK...",
  },
  curly: {
    0: ".....KKKKKK.....",
    1: "....KhhHhhhK....",
    2: "...KhHhhhHhhK...",
    3: "...KhhhHhhhhK...",
    4: "...KhhsssshhK...",
    5: "...Kh......hK...",
    6: "...KK......KK...",
  },
  bald: { 3: "....KsnsssSK....", 5: "....h......h....", 6: "....h......h...." },
  cap: {
    1: ".....KKKKKK.....",
    2: "....KppppppK....",
    3: "...KppppppppK...",
    4: "..KPPPPPPPPPK...",
    5: "....Kh....hK....",
  },
  bandana: {
    1: ".....KKKKKK.K...",
    2: "....KppppppKpK..",
    3: "....KpwppwpppK..",
    4: "....KppppppKK...",
    5: "....Kh....hK....",
    6: "....Kh....hK....",
  },
  hardhat: {
    0: ".....KKKKKK.....",
    1: "....KpppwppK....",
    2: "...KpppppwppK...",
    3: "...KppppppppK...",
    4: "..KPPPPPPPPPPK..",
    5: "....KhsssshK....",
  },
};
const EXTRAS = {
  glasses: { 6: ".....GgGGgG....." },
  beard: {
    7: "....KhssssHK....",
    8: "....KhhmmhhK....",
    9: ".....KhhhhK.....",
  },
  moustache: { 7: ".....shhhhs....." },
  muffs: {
    5: "...KM......MK...",
    6: "...KM......MK...",
    7: "....K......K....",
  },
};

const usual = { hat: [], extras: [] };

function colorsOf({ skin, hair, shirt, overalls, hat }) {
  return {
    K: LINE,
    G: LINE,
    e: LINE,
    n: "#FFF3E2",
    m: "#8E4A3A",
    w: PAPER,
    b: "#4A372B",
    g: "#DCEFF0",
    M: "#C0392B",
    s: skin[0],
    S: skin[1],
    h: hair[0],
    H: hair[1] ?? hair[0],
    c: shirt[0],
    C: shirt[1],
    o: overalls[0],
    O: overalls[1],
    p: hat[0],
    P: hat[1],
  };
}

const everyOtherPixel = (letters, row) =>
  [...letters]
    .map((letter, column) => ((column + row) % 2 ? "." : letter))
    .join("");

function drawArm(pen, { shirt, skin }, x, y, isLow) {
  const down = isLow ? 2 : 0;
  fill(pen, LINE, x + 13, y + 11 + down, 5, 4);
  fill(pen, shirt[0], x + 13, y + 12 + down, 3, 2);
  fill(pen, skin[0], x + 16, y + 12 + down, 2, 2);
}

export function drawFigure(pen, looks, x, y, pose = {}) {
  const { isBlinking, isGhost, kick = 0, step = 0 } = pose;
  const bob = step % 2;
  const whole = { ...usual, ...looks };
  const colors = colorsOf(whole);
  const extras = whole.extras.map((extra) => EXTRAS[extra]);
  for (const layer of [BODY, CUTS[whole.cut], ...extras]) {
    for (const [key, letters] of Object.entries(layer)) {
      const row = Number(key);
      const shown = isGhost ? everyOtherPixel(letters, row) : letters;
      const across = row > LAST_ROW_ABOVE_THE_LEGS ? x + kick : x;
      const sunk = row < FIRST_ROW_STANDING_STILL ? bob : 0;
      drawRows(pen, [shown], colors, across, y + row + sunk);
    }
  }
  if (step) drawArm(pen, whole, x, y, step > 1);
  if (isBlinking) drawRows(pen, ["ssss"], colors, x + 6, y + 6);
}
