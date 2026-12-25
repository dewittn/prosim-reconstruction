import "./charts.js";
import { offerBothViews } from "./both-views.js";
import { keepCurrentWith } from "./news.js";

const { dataset } = document.querySelector("main");

keepCurrentWith(dataset);
offerBothViews();

function openChosenWeek(form) {
  if (form && form.elements.week.value !== dataset.shown) form.requestSubmit();
}

document.addEventListener("change", ({ target }) => {
  openChosenWeek(target.closest("[data-look-back]"));
});
openChosenWeek(document.querySelector("[data-look-back]"));
document.documentElement.classList.add("listening");
