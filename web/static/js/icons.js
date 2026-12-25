import { CREAM, INK, drawRows } from "./pixels.js";

const COLORS = {
  K: INK,
  W: CREAM,
  S: "#6f8fa0",
  H: "#a9c0c8",
  R: "#b8432e",
  Y: "#ffc13b",
  G: "#4fc274",
  B: "#4d8cc4",
};

const ICONS = {
  plan: [
    "....KKKK....",
    ".KKKKSSKKKK.",
    ".KWWKKKKWWK.",
    ".KWWWWWWWWK.",
    ".KWGWSSSSWK.",
    ".KWWWWWWWWK.",
    ".KWGWSSSSWK.",
    ".KWWWWWWWWK.",
    ".KWRWSSSSWK.",
    ".KWWWWWWWWK.",
    ".KKKKKKKKKK.",
    "............",
  ],
  report: [
    "..KKKKKKKK..",
    "..KWWWWWWK..",
    "..KWSSSWWK..",
    "..KWWWWWWK..",
    "KKKKKKKKKKKK",
    "KHHHHHHHHGHK",
    "KSSSSSSSSSSK",
    "KKKKKKKKKKKK",
    "..KWWWWWWK..",
    "..KWSSSSWK..",
    "..KWWWWWWK..",
    "..KKKKKKKK..",
  ],
  week: [
    "...KKKKKK...",
    "..KWWWWWWK..",
    ".KWWWKWWWWK.",
    "KWWWWKWWWWWK",
    "KWWWWKWWWWWK",
    "KWWWWKKKKWWK",
    "KWWWWWWWWWWK",
    "KWWWWWWWWWWK",
    ".KWWWWWWWWK.",
    "..KWWWWWWK..",
    "...KKKKKK...",
    "............",
  ],
  rules: [
    "KKKKKKKKKKKK",
    "KSSSSSSSSSSK",
    "KSKKKKKKKKSK",
    "KSSYYSSSSSSK",
    "KSSYYSSSSSSK",
    "KSKKKKKKKKSK",
    "KSSSSSSGGSSK",
    "KSSSSSSGGSSK",
    "KSKKKKKKKKSK",
    "KSSSSRRSSSSK",
    "KSSSSRRSSSSK",
    "KKKKKKKKKKKK",
  ],
  students: [
    "............",
    "..KKK..KKK..",
    ".KWWWKKWWWK.",
    ".KWWWKKWWWK.",
    ".KWWWKKWWWK.",
    "..KKK..KKK..",
    ".KBBBKKRRRK.",
    "KBBBBBKRRRRK",
    "KBBBBBKRRRRK",
    "KBBBBBKRRRRK",
    "KKKKKKKKKKKK",
    "............",
  ],
  standings: [
    "..KKKKKKKK..",
    ".KKYYYYYYKK.",
    "K.KYWYYYYK.K",
    "K.KYWYYYYK.K",
    ".KKYWYYYYKK.",
    "..KYYYYYYK..",
    "...KYYYYK...",
    "....KYYK....",
    "....KYYK....",
    "...KRRRRK...",
    "..KRRRRRRK..",
    "..KKKKKKKK..",
  ],
  truck: [
    "KKKKKKKKKK......",
    "KWWWWWWWWK......",
    "KWWWWWWWWKKKKK..",
    "KWWWWWWWWKRHHRK.",
    "KWWWWWWWWKRHHRRK",
    "KWWWWWWWWKRRRRRK",
    "KKKKKKKKKKKKKKKK",
    "KKSSKKKKKKKSSKK.",
    "..KKK.....KKK...",
    "................",
  ],
  hand: [
    ".....KK.........",
    "....KWWK........",
    "....KWWKKK......",
    "....KWWKWWKK....",
    "....KWWKWWKWK...",
    "....KWWKWWKWWK..",
    ".KK.KWWWWWWWWK..",
    "KWWKKWWWWWWWWK..",
    "KWWWKWWWWWWWWK..",
    ".KWWWWWWWWWWWK..",
    "..KWWWWWWWWWWK..",
    "..KWWWWWWWWWK...",
    "...KWWWWWWWWK...",
    "....KWWWWWWK....",
    "....KWWWWWWK....",
    "....KKKKKKKK....",
  ],
  fist: [
    "................",
    "................",
    "....KK.KK.KK....",
    "...KWWKWWKWWKK..",
    "...KWWKWWKWWKWK.",
    "..KKWWWWWWWWWWK.",
    ".KWKWWWWWWWWWWK.",
    ".KWWWWWWWWWWWWK.",
    "..KWWWWWWWWWWWK.",
    "..KWWWWWWWWWWK..",
    "...KWWWWWWWWWK..",
    "...KWWWWWWWWK...",
    "....KWWWWWWWK...",
    "....KWWWWWWWK...",
    "....KKKKKKKKK...",
    "................",
  ],
  arrow: [
    "K...........",
    "KK..........",
    "KWK.........",
    "KWWK........",
    "KWWWK.......",
    "KWWWWK......",
    "KWWWWWK.....",
    "KWWWWWWK....",
    "KWWWWWWWK...",
    "KWWWWWKKKK..",
    "KWWKWWK.....",
    "KWK.KWWK....",
    "KK..KWWK....",
    ".....KWWK...",
    ".....KWWK...",
    "......KK....",
  ],
  check: [
    "..........",
    "........KK",
    ".......KKK",
    "......KKK.",
    "KK...KKK..",
    "KKK.KKK...",
    ".KKKKK....",
    "..KKK.....",
    "...K......",
    "..........",
  ],
};

export const drawSmall = (pen, name, x, y) =>
  drawRows(pen, ICONS[name], COLORS, x, y);

export function drawIcon(canvas, name, scale = 1) {
  const rows = ICONS[name];
  canvas.width = rows[0].length * scale;
  canvas.height = rows.length * scale;
  const pen = canvas.getContext("2d");
  pen.scale(scale, scale);
  drawRows(pen, rows, COLORS);
}

function iconUrl(name) {
  const canvas = document.createElement("canvas");
  drawIcon(canvas, name, 2);
  return `url(${canvas.toDataURL()})`;
}

export function setCursors() {
  const style = document.documentElement.style;
  style.setProperty("--cursor", `${iconUrl("arrow")} 0 0, default`);
  style.setProperty("--cursor-hand", `${iconUrl("hand")} 12 4, pointer`);
  style.setProperty("--cursor-fist", `${iconUrl("fist")} 16 8, grabbing`);
  style.setProperty("--check", iconUrl("check"));
}
