export const INK = "#101a24";
export const CREAM = "#fbf0cf";

const CRATES = {
  X: { base: "#D9541E", light: "#F07E49", dark: "#A33A10" },
  Y: { base: "#E0AC10", light: "#F5CD4C", dark: "#A67C00" },
  Z: { base: "#2C6BA8", light: "#5A95CD", dark: "#1B4A78" },
};

export const PRODUCTS = ["X", "Y", "Z"];
export const productColor = (product) => CRATES[product].base;
export const lightColor = (product) => CRATES[product].light;

export function fill(pen, color, x, y, width = 1, height = 1) {
  pen.fillStyle = color;
  pen.fillRect(x, y, width, height);
}

export function dither(pen, color, x, y, width, height) {
  for (let row = 0; row < height; row++) {
    for (let column = (x + y + row) % 2; column < width; column += 2) {
      fill(pen, color, x + column, y + row);
    }
  }
}

export function drawRows(pen, rows, colors, left = 0, top = 0) {
  rows.forEach((row, y) => {
    [...row].forEach((letter, x) => {
      if (letter !== ".") fill(pen, colors[letter], left + x, top + y);
    });
  });
}

export function drawCrate(pen, product, x, y, size) {
  const { base, light, dark } = CRATES[product];
  fill(pen, dark, x, y, size, size);
  fill(pen, base, x + 1, y + 1, size - 2, size - 2);
  fill(pen, light, x + 1, y + 1, size - 2, 1);
  fill(pen, dark, x + 1, y + Math.floor(size / 2), size - 2, 1);
}

const channel = (color, index) =>
  parseInt(color.slice(1 + index * 2, 3 + index * 2), 16);

function mix(from, to, share) {
  const channels = [0, 1, 2].map((index) => {
    const start = channel(from, index);
    return Math.round(start + (channel(to, index) - start) * share);
  });
  return `#${channels.map((value) => value.toString(16).padStart(2, "0")).join("")}`;
}

export function blend(colors) {
  return colors.flatMap((color, index) => {
    const next = colors[index + 1];
    if (!next) return [color];
    return [0, 1 / 3, 2 / 3].map((share) => mix(color, next, share));
  });
}
