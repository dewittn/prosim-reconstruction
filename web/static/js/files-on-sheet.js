import { writeOnSheet } from "./sheet.js";

const NOT_ON_THIS_SHEET = {
  addTo: (workers) => workers,
  sendAlong: () => ({}),
  keep() {},
};

function withFiles(workers, text) {
  const files = JSON.parse(text);
  return Object.fromEntries(
    Object.entries(workers).map(([number, worker]) => [
      number,
      { ...worker, ...files[number] },
    ]),
  );
}

export function filesOnSheet(sheet) {
  const { files } = sheet.elements;
  if (!files) return NOT_ON_THIS_SHEET;
  return {
    addTo: (workers) => withFiles(workers, files.value),
    sendAlong: () => ({ files: files.value }),
    keep: (answer) => writeOnSheet({ files: answer.files }, true),
  };
}
