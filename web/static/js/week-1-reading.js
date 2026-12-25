const PLACES = ["made", "cost", "stock", "coming", "sum", "file", "goodbye"];
const NUMBER = /^(\d+(?:\.\d+)?|\.\d+)\s*%?$/;
const WITH_THOUSANDS = /^\d{1,3}(,\d{3})+(?=\.)/;
const CLOSE_ENOUGH = 1;
export const LONGEST_ANSWER = 10;

export function workingOf({ good, rejects, hours, rate }) {
  const made = good + rejects;
  const anHour = made / hours;
  return { made, anHour, pace: Math.round((anHour / rate) * 100) };
}

export function readAnswer(typed) {
  const plain = typed
    .trim()
    .replace(WITH_THOUSANDS, (whole) => whole.replaceAll(",", ""))
    .replace(",", ".");
  const found = NUMBER.exec(plain);
  return found ? Number(found[1]) : null;
}

export const viewReading = ({ place, answer }) =>
  place === "sum" && answer ? "wrong" : place;

export function isWrittenIn({ place, answer }, estimate) {
  if (!estimate) return false;
  const isTheAnswer = answer && Math.round(answer) === Number(estimate);
  return place === "goodbye" || Boolean(isTheAnswer);
}

export const afterWriting = (now, worker, file, typed) =>
  file.worker === worker.number && typed.estimate
    ? { ...now, place: "goodbye" }
    : now;

export const goOn = (now) => ({
  ...now,
  place: PLACES[PLACES.indexOf(now.place) + 1],
});

export const tryAgain = (now) => ({ ...now, answer: "" });

export const moveOn = (now) => ({ ...now, place: "goodbye", answer: "" });

const isRight = (worker, answer) =>
  Math.abs(answer - workingOf(worker).pace) <= CLOSE_ENOUGH;

export function pathTo(now, worker) {
  const before = PLACES.slice(0, PLACES.indexOf(now.place));
  const isSolved = now.answer !== "" && isRight(worker, Number(now.answer));
  const seen = isSolved
    ? before.map((place) => (place === "sum" ? "solved" : place))
    : before.filter((place) => place !== "file");
  return [...seen, viewReading(now)];
}

export const sumAgain = (now) => ({ ...now, place: "sum", answer: "" });

export function giveAnswer(now, worker, answer) {
  const place = isRight(worker, answer) ? "file" : "sum";
  return { ...now, place, answer: String(answer).slice(0, LONGEST_ANSWER) };
}
