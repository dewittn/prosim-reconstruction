const DRAWN_SIZE = new Set(["width", "height"]);

const nameOf = (node) => node.id || node.dataset?.key || "";
const isOwnedByThePage = (node) =>
  node.matches("[data-own], dialog[open], [data-chart] > *");
const staysWithoutBeingAsked = (node) =>
  node.nodeType === Node.ELEMENT_NODE &&
  node.matches("[data-keep], dialog[open], [data-chart] > *");

function matchAttributes(old, next) {
  const isKept = ({ name }) => old.tagName === "CANVAS" && DRAWN_SIZE.has(name);
  for (const each of [...old.attributes]) {
    if (!next.hasAttribute(each.name) && !isKept(each)) {
      if (each.name !== "open") old.removeAttribute(each.name);
    }
  }
  for (const each of next.attributes) {
    if (!isKept(each) && old.getAttribute(each.name) !== each.value) {
      old.setAttribute(each.name, each.value);
    }
  }
}

function matchOptions(old, next) {
  const chosen = old.value;
  const usual = [...old.options].find((option) => option.defaultSelected);
  const isOwnChoice = chosen !== (usual ?? old.options[0])?.value;
  let isNewList = false;
  [...next.options].forEach((option, index) => {
    let match = [...old.options].find(({ value }) => value === option.value);
    if (!match) match = document.importNode(option, true);
    if (old.options[index] !== match) {
      old.insertBefore(match, old.options[index] ?? null);
      isNewList = true;
    }
    if (match.text !== option.text) match.textContent = option.textContent;
    if (match.defaultSelected !== option.defaultSelected) {
      match.defaultSelected = option.defaultSelected;
    }
  });
  while (old.options.length > next.options.length) {
    old.options[next.options.length].remove();
    isNewList = true;
  }
  if (!isNewList) return;
  const canKeep = [...old.options].some(({ value }) => value === chosen);
  old.value = isOwnChoice && canKeep ? chosen : next.value;
}

function matchChoice(old, next) {
  if (old.type === "radio" || old.type === "checkbox") {
    old.checked = next.defaultChecked;
  }
}

function areAlike(old, next) {
  return old.nodeName === next.nodeName && nameOf(old) === nameOf(next);
}

function findMatch(at, next) {
  if (!nameOf(next)) return at && areAlike(at, next) ? at : null;
  for (let old = at; old; old = old.nextSibling) {
    if (areAlike(old, next)) return old;
  }
  return null;
}

const isText = (node) => node?.nodeType === Node.TEXT_NODE;

function dropWhatLeft(old, next) {
  const names = new Set([...next.childNodes].map(nameOf));
  for (const child of [...old.children]) {
    const hasLeft = nameOf(child) && !names.has(nameOf(child));
    if (hasLeft && !staysWithoutBeingAsked(child)) child.remove();
  }
}

function mergeChildren(old, next) {
  dropWhatLeft(old, next);
  let at = old.firstChild;
  for (const child of [...next.childNodes]) {
    while (child.nodeType === Node.ELEMENT_NODE && isText(at)) {
      const spare = at;
      at = at.nextSibling;
      spare.remove();
    }
    const match = findMatch(at, child);
    if (!match) {
      old.insertBefore(document.importNode(child, true), at);
      continue;
    }
    merge(match, child);
    if (match === at) at = at.nextSibling;
    else old.insertBefore(match, at);
  }
  while (at) {
    const leaving = at;
    at = at.nextSibling;
    if (!staysWithoutBeingAsked(leaving)) leaving.remove();
    else if (leaving.open) leaving.dataset.gone = "";
  }
}

export function merge(old, next) {
  if (old.nodeType !== Node.ELEMENT_NODE) {
    if (old.data !== next.data) old.data = next.data;
    return;
  }
  if (isOwnedByThePage(old)) {
    delete old.dataset.gone;
    return;
  }
  matchAttributes(old, next);
  if (old.tagName === "INPUT") matchChoice(old, next);
  else if (old.tagName === "SELECT") matchOptions(old, next);
  else if (!old.matches("textarea, [data-chart]")) {
    mergeChildren(old, next);
  }
}

export function mergeInto(place, tags) {
  const next = document.createElement("template");
  next.innerHTML = tags;
  mergeChildren(place, next.content);
}
