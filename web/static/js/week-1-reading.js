const PLACES = ["made", "cost", "stock", "coming", "sum", "file", "goodbye"];
const NUMBER = /^(\d{1,3}(?:\.\d+)?)\s*%?$/;
const CLOSE_ENOUGH = 1;
export const LONGEST_ANSWER = 10;

export function workingOf({ good, rejects, hours, rate }) {
  const made = good + rejects;
  const anHour = made / hours;
  return { made, anHour, pace: Math.round((anHour / rate) * 100) };
}

export function readAnswer(typed) {
  const found = NUMBER.exec(typed.trim().replace(",", "."));
  return found ? Number(found[1]) : null;
}

export const viewReading = ({ place, answer }) =>
  place === "sum" && answer ? "wrong" : place;

export function isWrittenIn({ place, answer }, estimate) {
  if (!estimate) return false;
  const isTheAnswer = answer && Math.round(answer) === Number(estimate);
  return place === "goodbye" || Boolean(isTheAnswer);
}

export const goOn = (now) => ({
  ...now,
  place: PLACES[PLACES.indexOf(now.place) + 1],
});

export const tryAgain = (now) => ({ ...now, answer: "" });

export const moveOn = (now) => ({ ...now, place: "goodbye", answer: "" });

export function giveAnswer(now, worker, answer) {
  const isRight = Math.abs(answer - workingOf(worker).pace) <= CLOSE_ENOUGH;
  const place = isRight ? "file" : "sum";
  return { ...now, place, answer: String(answer).slice(0, LONGEST_ANSWER) };
}
