import { alreadyTags, areTags, written } from "./tags.js";

const NAMED_VALUE = /\{(\w+)\}/g;
const JOINS_CONTEXT = "\u0004";
const JOINS_FORMS = "\u0000";

function formsOf(text, context) {
  const texts = globalThis.translation?.texts ?? {};
  const key = context ? `${context}${JOINS_CONTEXT}${text}` : text;
  return Object.hasOwn(texts, key) ? texts[key] : null;
}

function fill(text, values) {
  const valueOf = (name) => {
    if (Object.hasOwn(values, name)) return values[name];
    throw new Error(`Nothing was given for {${name}} in: ${text}`);
  };
  if (!Object.values(values).some(areTags)) {
    return text.replace(NAMED_VALUE, (_, name) => String(valueOf(name)));
  }
  const safe = written(text);
  return alreadyTags(
    safe.replace(NAMED_VALUE, (_, name) => written(valueOf(name))),
  );
}

const translated = (text, context = "") => formsOf(text, context)?.[0] ?? text;

class ToSay {
  constructor(text, context) {
    this.text = text;
    this.context = context;
  }

  said(values = {}) {
    return fill(translated(this.text, this.context), values);
  }
}

export const say = (text, values = {}) => fill(translated(text), values);

export const sayIn = (context, text, values = {}) =>
  fill(translated(text, context), values);

function numberShown(count, words = count) {
  const shown = Number.parseFloat(String(words).replaceAll(",", ""));
  return Number.isNaN(shown) ? count : shown;
}

export function sayCount(one, many, count, values = {}) {
  const forms = formsOf(`${one}${JOINS_FORMS}${many}`);
  const shown = numberShown(count, values.count);
  const usual = shown === 1 ? one : many;
  const text = forms ? forms[globalThis.translation.whichForm(shown)] : usual;
  return fill(text, { count, ...values });
}

export const toSay = (text) => new ToSay(text, "");
export const toSayIn = (context, text) => new ToSay(text, context);

export const isOtherLanguage = (code) =>
  code !== undefined && code !== document.documentElement.lang;
