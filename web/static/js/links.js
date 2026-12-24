export const fullLink = (origin, path) => new URL(path, origin).href;

export const linkList = (students) =>
  students.map(({ name, link }) => `${name}\t${link}`).join("\n");
