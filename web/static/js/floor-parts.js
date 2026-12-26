import { say } from "./language.js";
import { html } from "./tags.js";
import { asSentence } from "./wording.js";

export const chip = (product, isPart = false) =>
  html`<i class="chip ${product.slice(0, 1)}"
    >${product}${isPart ? "'" : ""}</i
  >`;

export const face = (worker, size) =>
  html`<canvas
    class="face"
    style="--size: ${size}"
    data-worker="${worker}"
    width="14"
    height="14"
    aria-hidden="true"
  ></canvas>`;

export const crate = (product) =>
  html`<canvas
    data-crate="${product}"
    width="8"
    height="8"
    aria-hidden="true"
  ></canvas>`;

export const icon = (name) =>
  html`<canvas
    data-icon="${name}"
    width="12"
    height="12"
    aria-hidden="true"
  ></canvas>`;

export const windowOf = (key, title, note, body) =>
  html`<section class="win" data-key="${key}">
    <header class="bar">
      <h2>${title}</h2>
      ${note}
    </header>
    <div class="in">${body}</div>
  </section>`;

export const note = (words) => html`<span>${words}</span>`;

const problemId = (field) => `${field}-problem`;

export function problemWith(page, field) {
  const mistake = page.mistakes[field];
  if (!mistake) return "";
  return html`<p
    class="problem"
    id="${problemId(field)}"
    data-key="${problemId(field)}"
  >
    ${asSentence(mistake)}
  </p>`;
}

const marks = (page, field) =>
  page.mistakes[field]
    ? html`aria-invalid="true" aria-describedby="${problemId(field)}"`
    : "";

export const locked = (page) => (page.isOpen ? "" : html`disabled`);

export const box = (page, field, label = "") =>
  html`<input
    type="text"
    inputmode="decimal"
    autocomplete="off"
    maxlength="${page.limits.longest_box}"
    id="${field}"
    data-field="${field}"
    value="${page.values[field]}"
    ${label && html`aria-label="${label}"`}
    ${marks(page, field)}
    ${locked(page)}
  />`;

export const amountRow = (page, field, label, hint) =>
  html`<div class="num">
    <label for="${field}">${label}</label
    >${box(page, field)}<small>${hint}</small>${problemWith(page, field)}
  </div>`;

export function slider(page, { field, label, most, step, hint, look = "" }) {
  const value = page.values[field];
  const share = Math.max(0, Math.min(1, Number(value) / most || 0)) * 100;
  return html`<div class="slide ${look}">
    <div><label for="${field}">${label}</label>${box(page, field)}</div>
    <input
      type="range"
      aria-label="${say("{label}, slider", { label })}"
      min="0"
      max="${most}"
      step="${step}"
      value="${value}"
      data-slider="${field}"
      style="--share: ${share}%"
      ${locked(page)}
    /><small>${hint}</small>${problemWith(page, field)}
  </div>`;
}
