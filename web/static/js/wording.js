export const count = (amount) => Math.round(amount).toLocaleString("en-US");
export const money = (amount) => `$${count(amount)}`;
export const exactMoney = (amount) => `$${amount.toFixed(2)}`;
export const plural = (amount, word) =>
  `${amount} ${word}${amount === 1 ? "" : "s"}`;

export function listed(words) {
  if (words.length < 2) return words.join("");
  return `${words.slice(0, -1).join(", ")} and ${words.at(-1)}`;
}
