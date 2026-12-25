const sheet = document.getElementById("plan");

export function readSheet() {
  return Object.fromEntries(new FormData(sheet));
}

function tellTheKeeper(what) {
  sheet.dispatchEvent(new Event(what));
}

export function writeOnSheet(changes, isDone) {
  let isChanged = false;
  for (const [field, value] of Object.entries(changes)) {
    const box = sheet.elements[field];
    if (box.value === value) continue;
    box.value = value;
    isChanged = true;
  }
  if (isChanged) tellTheKeeper("input");
  if (isDone) tellTheKeeper("change");
  return isChanged;
}
