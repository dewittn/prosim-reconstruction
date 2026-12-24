import { drawRows } from "./pixels.js";

const LINE = "#17302B";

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
];
const HAIR = {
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
};
const GLASSES = { 6: ".....GgGGgG....." };

const FIRST_FIVE = [
  {
    cut: "short",
    hasGlasses: false,
    skin: ["#C68E62", "#A16D45"],
    hair: ["#2A1C16", "#2A1C16"],
    shirt: ["#EDEBDD", "#CFCCB8"],
  },
  {
    cut: "side",
    hasGlasses: true,
    skin: ["#EFC8A6", "#CC9F7C"],
    hair: ["#A6552B", "#A6552B"],
    shirt: ["#3F5E50", "#2E463C"],
  },
  {
    cut: "curly",
    hasGlasses: false,
    skin: ["#F1CFB4", "#CFA487"],
    hair: ["#C98A3C", "#E2AE62"],
    shirt: ["#54718A", "#3D556A"],
  },
  {
    cut: "long",
    hasGlasses: true,
    skin: ["#A86F49", "#855235"],
    hair: ["#1B1512", "#1B1512"],
    shirt: ["#A8485E", "#833447"],
  },
  {
    cut: "bun",
    hasGlasses: true,
    skin: ["#DFB08A", "#BD8D67"],
    hair: ["#5B4637", "#5B4637"],
    shirt: ["#7A6A9C", "#5E5080"],
  },
];
export const TEACHER = {
  cut: "curly",
  hasGlasses: true,
  skin: ["#D8A67C", "#B5835A"],
  hair: ["#6B6A72", "#8D8C95"],
  shirt: ["#8C5A3C", "#6E442C"],
};

const CUTS = ["short", "long", "bun", "side", "curly"];
const SKINS = [
  ["#F0CBB0", "#CDA084"],
  ["#DDAE86", "#BB8A62"],
  ["#C98F62", "#A66F46"],
  ["#A56E49", "#835233"],
  ["#7B4E34", "#5D3823"],
];
const HAIR_COLORS = [
  "#1E1714",
  "#5B3A22",
  "#8A4A26",
  "#C9973F",
  "#2E2A38",
  "#8E8A84",
  "#3A2418",
];
const HAIR_SHINE = "#A8774E";
const SHIRTS = [
  ["#A94F3C", "#83392A"],
  ["#54718A", "#3D556A"],
  ["#D8DED2", "#B4BFB0"],
  ["#5F8A5A", "#456A42"],
  ["#C99A3A", "#A07824"],
  ["#6E5A92", "#524270"],
  ["#3F6B72", "#2C4F55"],
];

const pick = (list, index) => list[index % list.length];

export function studentLooks(number) {
  if (number <= FIRST_FIVE.length) return FIRST_FIVE[number - 1];
  const index = number - FIRST_FIVE.length - 1;
  return {
    cut: pick(CUTS, index + Math.floor(index / 5)),
    hasGlasses: index % 4 === 1,
    skin: pick(SKINS, index * 3 + 4),
    hair: [pick(HAIR_COLORS, index * 4 + 1), HAIR_SHINE],
    shirt: pick(SHIRTS, index * 5),
  };
}

export function drawPerson(pen, { cut, hasGlasses, skin, hair, shirt }) {
  const colors = {
    K: LINE,
    G: LINE,
    e: LINE,
    g: "#DCEFF0",
    m: "#8E4A3A",
    w: "#F4F7EF",
    s: skin[0],
    S: skin[1],
    h: hair[0],
    H: hair[1],
    c: shirt[0],
    C: shirt[1],
    o: shirt[0],
    O: shirt[1],
  };
  for (const layer of [BODY, HAIR[cut], hasGlasses ? GLASSES : {}]) {
    for (const [row, letters] of Object.entries(layer)) {
      drawRows(pen, [letters], colors, -1, Number(row));
    }
  }
}
