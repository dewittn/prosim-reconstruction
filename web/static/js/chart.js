import { say } from "./language.js";

const NARROW = 460;
const LABEL_GAP = 20;
const LABEL_AT = 22;
const NEAR_ENOUGH = 3;
const STEP = 5;
const WEEK_ROOM = 26;
const SVG = "http://www.w3.org/2000/svg";

const middleOf = (group) =>
  group.reduce((sum, line) => sum + line.endY, 0) / group.length;

function firstLabel(group, top, bottom) {
  const height = (group.length - 1) * LABEL_GAP;
  const wanted = middleOf(group) - height / 2;
  return Math.max(top, Math.min(wanted, bottom - height));
}

function spreadLabels(lines, top, bottom) {
  const groups = [];
  for (const line of [...lines].sort((a, b) => a.endY - b.endY)) {
    let group = [line];
    while (groups.length) {
      const above = groups.at(-1);
      const free = firstLabel(above, top, bottom) + above.length * LABEL_GAP;
      if (firstLabel(group, top, bottom) >= free) break;
      group = [...groups.pop(), ...group];
    }
    groups.push(group);
  }
  for (const group of groups) {
    const first = firstLabel(group, top, bottom);
    group.forEach((line, index) => {
      line.labelY = first + index * LABEL_GAP;
    });
  }
}

function kindOf(number, picked, isCrowd) {
  if (number === picked) return "chosen";
  return isCrowd ? "leader" : "other";
}

export function namedLines({ lines, middle, picked }) {
  const named = lines.map(({ number, name, efficiency }) => ({
    name,
    values: efficiency,
    kind: kindOf(number, picked, middle !== null),
  }));
  if (middle) {
    named.push({
      name: say("Middle of class"),
      values: middle,
      kind: "middle",
    });
  }
  return named;
}

export function plotChart(data, width) {
  const { weeks, lowest, highest } = data;
  const isNarrow = width < NARROW;
  const height = isNarrow ? 230 : 270;
  const left = 46;
  const right = width - (isNarrow ? 110 : 150);
  const [top, bottom] = [14, height - 30];
  const lines = namedLines(data);
  const values = [...lines, { values: lowest ?? [] }, { values: highest ?? [] }]
    .map((line) => line.values)
    .flat();
  const low = Math.floor(Math.min(...values) / STEP) * STEP;
  const high = Math.max(
    low + STEP,
    Math.ceil(Math.max(...values) / STEP) * STEP,
  );
  const x = (index) =>
    left + (index / Math.max(1, weeks.length - 1)) * (right - left);
  const y = (value) => top + ((high - value) / (high - low)) * (bottom - top);
  const points = (list) => list.map((value, index) => [x(index), y(value)]);

  for (const line of lines) {
    line.points = points(line.values);
    line.endY = line.points.at(-1)[1];
  }
  spreadLabels(lines, top, bottom);
  for (const line of lines) {
    const isMoved = Math.abs(line.labelY - line.endY) > NEAR_ENOUGH;
    line.lead = isMoved && [
      [right + 6, line.endY],
      [right + LABEL_AT - 4, line.labelY],
    ];
  }
  const apart = (right - left) / Math.max(1, weeks.length - 1);
  const stride = Math.ceil(WEEK_ROOM / apart);
  const levels = Array.from(
    { length: (high - low) / STEP + 1 },
    (_, index) => low + index * STEP,
  );
  return {
    ...{ width, height, left, right, top, bottom, lines },
    range: lowest && [...points(highest), ...points(lowest).reverse()],
    levels: levels.map((value) => ({ value, y: y(value) })),
    ticks: weeks
      .map((week, index) => ({ week, x: x(index) }))
      .filter((_, index) => (weeks.length - 1 - index) % stride === 0),
    weeksX: weeks.map((_, index) => x(index)),
  };
}

function add(parent, name, attributes, text = "") {
  const element = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) {
    element.setAttribute(key, value);
  }
  element.textContent = text;
  parent.append(element);
  return element;
}

const joined = (points) =>
  points.map((point) => point.map((each) => each.toFixed(1)).join()).join(" ");

function drawLine(svg, line, right) {
  const group = add(svg, "g", { class: line.kind });
  add(group, "polyline", { points: joined(line.points) });
  add(group, "circle", { cx: right, cy: line.endY, r: 4 });
  if (line.lead) {
    add(group, "polyline", { class: "lead", points: joined(line.lead) });
  }
  add(group, "text", { x: right + LABEL_AT, y: line.labelY + 5 }, line.name);
}

function shorten(text, room) {
  const whole = text.textContent;
  for (let length = whole.length; length > 1; length--) {
    if (text.getComputedTextLength() <= room) return;
    text.textContent = `${whole.slice(0, length - 1).trimEnd()}…`;
  }
}

function drawSvg(plot, words) {
  const { width, height, left, right, top, bottom } = plot;
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("width", width);
  svg.setAttribute("height", height);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", words);
  for (const { value, y } of plot.levels) {
    add(svg, "line", { class: "grid", x1: left, x2: right, y1: y, y2: y });
    const label = { class: "tick", x: left - 8, y: y + 5 };
    add(svg, "text", { ...label, "text-anchor": "end" }, `${value}%`);
  }
  for (const { week, x } of plot.ticks) {
    const label = { class: "tick", x, y: height - 8 };
    add(svg, "text", { ...label, "text-anchor": "middle" }, week);
  }
  if (plot.range) {
    add(svg, "polygon", { class: "range", points: joined(plot.range) });
  }
  const chosenLast = [...plot.lines].sort(
    (a, b) => (a.kind === "chosen") - (b.kind === "chosen"),
  );
  for (const line of chosenLast) drawLine(svg, line, right);
  add(svg, "line", { class: "hair", y1: top, y2: bottom, x1: -9, x2: -9 });
  return svg;
}

function fillTip(tip, data, plot, index) {
  const title = document.createElement("b");
  title.textContent = say("After week {week}", {
    week: data.weeks[index],
  });
  const rows = [...plot.lines]
    .sort((a, b) => b.values[index] - a.values[index])
    .map((line) => {
      const row = document.createElement("span");
      const value = document.createElement("em");
      value.textContent = `${line.values[index].toFixed(1)}%`;
      row.append(line.name, value);
      return row;
    });
  tip.replaceChildren(title, ...rows);
}

const drawn = new WeakMap();

export function drawChart(figure, isAnew = false) {
  const style = getComputedStyle(figure);
  const padding =
    parseFloat(style.paddingLeft) + parseFloat(style.paddingRight);
  const width = Math.max(260, figure.clientWidth - padding);
  const looks = `${width} ${figure.dataset.chart}`;
  if (!isAnew && drawn.get(figure) === looks) return;
  drawn.set(figure, looks);
  const data = JSON.parse(figure.dataset.chart);
  const plot = plotChart(data, width);
  const svg = drawSvg(
    plot,
    say("Efficiency by week. The table below has the same numbers."),
  );
  const tip = document.createElement("div");
  tip.className = "tip";
  tip.ariaHidden = "true";
  figure.replaceChildren(svg, tip);
  for (const text of svg.querySelectorAll("g text")) {
    shorten(text, width - plot.right - LABEL_AT);
  }
  figure.onpointermove = (event) => {
    const across = event.clientX - svg.getBoundingClientRect().left;
    const distances = plot.weeksX.map((x) => Math.abs(x - across));
    const index = distances.indexOf(Math.min(...distances));
    const x = plot.weeksX[index];
    const hair = svg.querySelector(".hair");
    hair.setAttribute("x1", x);
    hair.setAttribute("x2", x);
    fillTip(tip, data, plot, index);
    tip.style.left = `${Math.min(x + 24, figure.clientWidth - 214)}px`;
  };
}
