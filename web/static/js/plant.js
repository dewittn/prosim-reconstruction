import "./charts.js";
import { keepCurrent } from "./live.js";

const { dataset } = document.querySelector("main");

keepCurrent({
  address: dataset.news,
  isNew: (text) => JSON.parse(text).plant !== dataset.mark,
});

function openChosenWeek(form) {
  if (form && form.elements.week.value !== dataset.shown) form.requestSubmit();
}

document.addEventListener("change", ({ target }) => {
  openChosenWeek(target.closest("[data-look-back]"));
});
openChosenWeek(document.querySelector("[data-look-back]"));
document.documentElement.classList.add("listening");
