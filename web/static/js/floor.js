import { saveBeforeLeaving } from "./plan-keeper.js";
import { offerBothViews } from "./both-views.js";
import { noteForecast, noteTrial, useTrials } from "./carrying.js";
import { change, draw, facts, floor, note, openFloor } from "./floor-page.js";
import { listen } from "./floor-hands.js";
import { followForecast, tryPlans } from "./forecasts.js";
import { useHands } from "./hands.js";
import { readSheet } from "./sheet.js";
import { keepWorkerFiles } from "./worker-files.js";

const sheet = document.getElementById("plan");
const { homePage } = sheet.dataset;

function showForecast({ forecast, mistakes = {}, problem = "", isWaiting }) {
  if (isWaiting) change({ isWaiting: true });
  else {
    change({
      isWaiting: false,
      isBehind: false,
      mistakes,
      forecastProblem: problem,
      ...(forecast && { forecast }),
      ...(problem && { forecast: null }),
    });
  }
  noteForecast();
}

const address = `${homePage}/forecast`;
const askAgain = followForecast({
  address,
  readPlan: readSheet,
  onNews: showForecast,
});

function refresh() {
  if (!floor.shows_forecasts) return;
  note({ isBehind: true });
  askAgain();
}

const files = keepWorkerFiles({
  address: `${homePage}/workers`,
  workers: floor.workers,
  onSaved: refresh,
  onNews: draw,
});

openFloor({ isOpen: true, fileOf: files.read });
const main = document.querySelector("main");
listen(main, files);
useHands(main, sheet);
if (floor.shows_forecasts) {
  useTrials(tryPlans({ address, onAnswer: noteTrial }));
}
sheet.addEventListener("input", refresh);
if (!facts.forecast) refresh();
offerBothViews(async () => {
  await files.saveAll();
  return saveBeforeLeaving();
});
document.documentElement.classList.add("listening");
