import { alsoKeep, saveBeforeLeaving } from "./plan-keeper.js";
import { notSaved, offerBothViews } from "./both-views.js";
import {
  askInHandAgain,
  noteForecast,
  noteTrial,
  rememberHires,
  useTrials,
} from "./carrying.js";
import {
  change,
  draw,
  facts,
  floor,
  look,
  note,
  openFloor,
} from "./floor-page.js";
import { filesOnSheet } from "./files-on-sheet.js";
import { whyFileWaits } from "./files-waiting.js";
import { listen } from "./floor-hands.js";
import { followForecast, tryPlans } from "./forecasts.js";
import { useHands } from "./hands.js";
import { beforeReopening } from "./reopening.js";
import { announce } from "./saying.js";
import { readSheet } from "./sheet.js";
import { keepWorkerFiles } from "./worker-files.js";

const LONG_ENOUGH_TO_READ = 9000;
const sheet = document.getElementById("plan");
const { homePage } = sheet.dataset;

function showForecast({ forecast, mistakes = {}, problem = "", isWaiting }) {
  if (isWaiting) change({ isWaiting: true });
  else {
    change({
      isWaiting: false,
      isBehind: !forecast,
      mistakes,
      checked: readSheet(),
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

const onSheet = filesOnSheet(sheet);
export const files = keepWorkerFiles({
  address: `${homePage}/workers`,
  workers: onSheet.addTo(floor.workers),
  sendAlong: onSheet.sendAlong,
  savedWords: sheet.dataset.fileWords,
  onSaved(answer) {
    onSheet.keep(answer);
    refresh();
    askInHandAgain();
  },
  onNews: draw,
});

openFloor({ isOpen: true, fileOf: files.read });
rememberHires();
const main = document.querySelector("main");
listen(main, files);
useHands(main, sheet);
if (floor.shows_forecasts) {
  useTrials(tryPlans({ address, onAnswer: noteTrial }));
}
sheet.addEventListener("input", refresh);
if (!facts.forecast) refresh();

async function whyFilesWait(whatWaits) {
  const worker = await files.saveBeforeLeaving();
  if (!worker) return "";
  look({ worker });
  const { name } = floor.workers[worker];
  return whyFileWaits(whatWaits, name, files.read(worker));
}

alsoKeep({
  isUnsaved: () => files.stuck() > 0,
  async isReadyToSend() {
    const problem = await whyFilesWait("sending");
    if (problem) announce(problem, LONG_ENOUGH_TO_READ);
    return !problem;
  },
});
offerBothViews(async (what) => {
  const problem = await whyFilesWait(what);
  if (problem) return problem;
  return (await saveBeforeLeaving()) ? "" : notSaved(what);
});
beforeReopening(
  async () => !(await files.saveBeforeLeaving()) && saveBeforeLeaving(),
);
document.documentElement.classList.add("listening");
