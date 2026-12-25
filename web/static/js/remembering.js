const notKept = new Map();

export function recall(place, read) {
  try {
    const text = notKept.get(place) ?? sessionStorage.getItem(place);
    return read(JSON.parse(text ?? "[]"));
  } catch (problem) {
    console.debug("What was remembered can't be read.", problem);
    return read([]);
  }
}

export function remember(place, list) {
  const text = JSON.stringify(list);
  try {
    sessionStorage.setItem(place, text);
    notKept.delete(place);
  } catch (problem) {
    notKept.set(place, text);
    console.debug("This is only remembered until the page closes.", problem);
  }
}
