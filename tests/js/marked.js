const TEMPLATE = new URL("../../web/languages/template.pot", import.meta.url);
const QUOTED = /^(?:(msgctxt|msgid_plural|msgid|msgstr)\S* )?(".*")$/;
const SHOWN_IN_TAGS =
  /\b(?:aria-label|aria-description|placeholder|title|alt)="([^"]*)"/g;
const NEVER_TRANSLATED = new Set(["X", "Y", "Z", "PROSIM"]);
const ENTITIES = {
  "&amp;": "&",
  "&lt;": "<",
  "&gt;": ">",
  "&quot;": '"',
  "&#39;": "'",
};

export const mark = (text) =>
  text
    .split(/(\{\w+\})/)
    .map((part) => (/^(\{\w+\})?$/.test(part) ? part : `⟦${part}⟧`))
    .join("");

export function readEntries(text) {
  return text.split(/\n\s*\n/).map((entry) => {
    const found = {};
    let at = "";
    for (const line of entry.split("\n")) {
      const [, name, words] = QUOTED.exec(line) ?? [];
      if (!words) continue;
      at = name ?? at;
      found[at] = (found[at] ?? "") + JSON.parse(words);
    }
    return found;
  });
}

const entries = readEntries(await Bun.file(TEMPLATE).text());

export function speakMarked() {
  const texts = {};
  for (const { msgctxt, msgid, msgid_plural: many } of entries) {
    if (!msgid) continue;
    const forms = many === undefined ? [msgid] : [msgid, many];
    const context = msgctxt === undefined ? "" : `${msgctxt}\u0004`;
    texts[`${context}${forms.join("\u0000")}`] = forms.map(mark);
  }
  globalThis.translation = { texts, whichForm: (n) => Number(n !== 1) };
}

export function speakEnglish() {
  delete globalThis.translation;
}

const decoded = (text) =>
  text.replace(/&(?:amp|lt|gt|quot|#39);/g, (entity) => ENTITIES[entity]);

export function shownIn(tags) {
  const text = `${tags}`;
  const inTags = [...text.matchAll(SHOWN_IN_TAGS)].map(([, words]) => words);
  return [text.replace(/<[^>]*>/g, " "), ...inTags].map((words) =>
    decoded(words).replace(/\s+/g, " ").trim(),
  );
}

export function unmarkedIn(words, names) {
  const outside = words.replace(/⟦[^⟦⟧]*⟧/g, " ");
  return (outside.match(/\p{L}+/gu) ?? []).filter(
    (word) => !NEVER_TRANSLATED.has(word) && !names.has(word),
  );
}
