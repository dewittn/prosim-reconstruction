const DAY = 24 * 60 * 60 * 1000;

export const fullLink = (origin, path) => new URL(path, origin).href;

export const linkList = (students) =>
  students.map(({ name, link }) => `${name}\t${link}`).join("\n");

const startOfDay = (date) =>
  new Date(date.getFullYear(), date.getMonth(), date.getDate());

export function describeVisit(visit, now, language) {
  const daysAgo = Math.round((startOfDay(now) - startOfDay(visit)) / DAY);
  if (daysAgo <= 0) return "Today";
  if (daysAgo === 1) return "Yesterday";
  const style =
    daysAgo < 7
      ? { weekday: "long" }
      : { day: "numeric", month: "short", year: "numeric" };
  return new Intl.DateTimeFormat(language, style).format(visit);
}
