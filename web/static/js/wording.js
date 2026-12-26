import { say } from "./language.js";

const STARTS_LIKE_I = /^(?:[ií]|h[ií](?![ae]))/i;
const languageOfPage = () => globalThis.document?.documentElement.lang || "en";

export const count = (amount) => Math.round(amount).toLocaleString("en-US");
export const money = (amount) => `$${count(amount)}`;
export function capitalised(sentence) {
  const language = languageOfPage();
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
  const last = words.at(-1);
  if (languageOfPage() === "es" && STARTS_LIKE_I.test(last)) {
    return [items, "e", last].join(" ");
  }
  return say("{items} and {last}", { items, last });
}

export const asSentence = (words) => say("{words}.", { words });

export const inSentences = (each) =>
  each.reduce((first, next) => say("{first}. {next}", { first, next }));

export const asSentences = (each) => asSentence(inSentences(each));
