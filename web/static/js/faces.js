import { TEACHER, drawPerson, studentLooks } from "./people.js";
import { fill } from "./pixels.js";

const LINE = "#17302B";
const ANTENNA = "#C0392B";
const EYES = "#8DF0C0";

const RIVALS = {
  conservative: { light: "#A9C3BA", dark: "#7F9C92", coat: "#5C7D72" },
  balanced: { light: "#B9C4D6", dark: "#8C9AB1", coat: "#5F7090" },
  aggressive: { light: "#DDBE8E", dark: "#B79764", coat: "#8F6E3C" },
};

function drawRobot(pen, { light, dark, coat }) {
  fill(pen, LINE, 6, 0, 2, 3);
  fill(pen, ANTENNA, 6, 0, 2, 1);
  fill(pen, LINE, 1, 3, 12, 8);
  fill(pen, light, 2, 4, 10, 6);
  fill(pen, dark, 2, 9, 10, 1);
  fill(pen, LINE, 3, 5, 8, 3);
  fill(pen, EYES, 4, 6, 2, 1);
  fill(pen, EYES, 8, 6, 2, 1);
  fill(pen, LINE, 2, 11, 10, 8);
  fill(pen, coat, 3, 12, 8, 6);
  fill(pen, light, 5, 13, 4, 2);
}

export function drawFace(canvas, who) {
  canvas.width = 14;
  canvas.height = 14;
  const pen = canvas.getContext("2d");
  const [kind, number] = who.split("-");
  if (kind === "student") drawPerson(pen, studentLooks(Number(number)));
  else if (kind === "teacher") drawPerson(pen, TEACHER);
  else drawRobot(pen, RIVALS[who]);
}
