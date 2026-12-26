import { say } from "./language.js";

export const count = (amount) => Math.round(amount).toLocaleString("en-US");
export const money = (amount) => `$${count(amount)}`;
export function capitalised(sentence) {
  const language = globalThis.document?.documentElement.lang || "en";
  return sentence.replace(/^[^\p{L}\p{N}]*\p{L}/u, (start) =>
    start.toLocaleUpperCase(language),
  );
}

export const exactMoney = (amount) => `$${amount.toFixed(2)}`;

export function listed(words) {
  if (words.length < 2) return words.join("");
  const last = words.at(-1);
  const items = words
    .slice(0, -1)
    .reduce((before, next) => say("{items}, {next}", { items: before, next }));
  return say("{items} and {last}", { items, last });
}
