import { drawFigure } from "./figures.js";
import { LOU, TEACHER, drawPerson, studentLooks } from "./people.js";
import { fill } from "./pixels.js";

const LINE = "#17302B";
const ANTENNA = "#C0392B";
const EYES = "#8DF0C0";

const RIVALS = {
  conservative: { light: "#A9C3BA", dark: "#7F9C92", coat: "#5C7D72" },
  balanced: { light: "#B9C4D6", dark: "#8C9AB1", coat: "#5F7090" },
  aggressive: { light: "#DDBE8E", dark: "#B79764", coat: "#8F6E3C" },
};

function drawRobot(pen, { light, dark, coat }, x, y) {
  fill(pen, LINE, x + 7, y, 2, 3);
  fill(pen, ANTENNA, x + 7, y, 2, 1);
  fill(pen, LINE, x + 2, y + 3, 12, 8);
  fill(pen, light, x + 3, y + 4, 10, 6);
  fill(pen, dark, x + 3, y + 9, 10, 1);
  fill(pen, LINE, x + 4, y + 5, 8, 3);
  fill(pen, EYES, x + 5, y + 6, 2, 1);
  fill(pen, EYES, x + 9, y + 6, 2, 1);
  fill(pen, LINE, x + 3, y + 11, 10, 8);
  fill(pen, coat, x + 4, y + 12, 8, 6);
  fill(pen, light, x + 6, y + 13, 4, 2);
}

export const isShort = (who) => who in RIVALS;

export function drawSomeone(pen, who, x, y) {
  const [kind, number] = who.split("-");
  if (isShort(who)) drawRobot(pen, RIVALS[who], x, y);
  else if (who === "lou") drawFigure(pen, LOU, x, y);
  else {
    const looks = kind === "teacher" ? TEACHER : studentLooks(Number(number));
    drawPerson(pen, looks, x, y);
  }
}

export function drawFace(canvas, who) {
  canvas.width = 14;
  canvas.height = 14;
  drawSomeone(canvas.getContext("2d"), who, -1, 0);
}
