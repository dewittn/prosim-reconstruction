const ESCAPED = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

class Tags {
  constructor(text) {
    this.text = text;
  }

  toString() {
    return this.text;
  }
}

export function written(value) {
  if (value === null || value === undefined || value === false) return "";
  if (Array.isArray(value)) return value.map(written).join("");
  if (value instanceof Tags) return value.text;
  return String(value).replace(/[&<>"']/g, (letter) => ESCAPED[letter]);
}

export const areTags = (value) => value instanceof Tags;

export const alreadyTags = (text) => new Tags(text);

export const html = (texts, ...values) =>
  new Tags(
    texts.reduce((all, text, index) => all + written(values[index - 1]) + text),
  );
