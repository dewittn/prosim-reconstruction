import { saveBeforeLeaving } from "./plan-keeper.js";
import { offerBothViews } from "./both-views.js";
import { change, draw, facts, floor, openFloor } from "./floor-page.js";
import { listen } from "./floor-hands.js";
import { followForecast } from "./forecasts.js";
import { readSheet } from "./sheet.js";
import { keepWorkerFiles } from "./worker-files.js";

const sheet = document.getElementById("plan");
const { homePage } = sheet.dataset;

function noteForecast({ forecast, mistakes = {}, problem = "", isWaiting }) {
  if (isWaiting) change({ isWaiting: true });
  else {
    change({
      isWaiting: false,
      mistakes,
      forecastProblem: problem,
      ...(forecast && { forecast }),
      ...(problem && { forecast: null }),
    });
  }
}

const refresh = floor.shows_forecasts
  ? followForecast({
      address: `${homePage}/forecast`,
      readPlan: readSheet,
      onNews: noteForecast,
    })
  : () => {};

const files = keepWorkerFiles({
  address: `${homePage}/workers`,
  workers: floor.workers,
  onSaved: refresh,
  onNews: draw,
});

openFloor({ isOpen: true, fileOf: files.read });
listen(document.querySelector("main"), files);
sheet.addEventListener("input", refresh);
if (!facts.forecast) refresh();
offerBothViews(async () => {
  await files.saveAll();
  return saveBeforeLeaving();
});
document.documentElement.classList.add("listening");
