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

function matchUsualOption(old, next) {
  [...old.options].forEach((option, index) => {
    const isUsual = next.options[index]?.defaultSelected ?? false;
    if (option.defaultSelected !== isUsual) option.defaultSelected = isUsual;
  });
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

function mergeChildren(old, next) {
  let at = old.firstChild;
  for (const child of [...next.childNodes]) {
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
  else if (old.tagName === "SELECT") matchUsualOption(old, next);
  else if (!old.matches("textarea, [data-chart]")) {
    mergeChildren(old, next);
  }
}
