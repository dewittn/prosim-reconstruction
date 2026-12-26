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

export const inARow = (words) =>
  words.reduce((items, next) => say("{items}, {next}", { items, next }));

export function listed(words) {
  if (words.length < 2) return words.join("");
  const items = inARow(words.slice(0, -1));
  return say("{items} and {last}", { items, last: words.at(-1) });
}

export const asSentence = (words) => say("{words}.", { words });

export const asSentences = (each) =>
  asSentence(
    each.reduce((first, next) => say("{first}. {next}", { first, next })),
  );
