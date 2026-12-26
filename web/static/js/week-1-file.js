import { offerBothViews } from "./both-views.js";
import { filesOnSheet } from "./files-on-sheet.js";
import { whyFileWaits } from "./files-waiting.js";
import { listen } from "./floor-hands.js";
import {
  afterEachDraw,
  draw,
  facts,
  floor,
  look,
  openFloor,
  viewPage,
} from "./floor-page.js";
import {
  afterEachPress,
  backKey,
  bringLouIntoView,
  firstInSight,
  goodbye,
  isBeingPressed,
  key,
  listenToKeys,
  ringAround,
  sayGoodbye,
  show,
  speak,
  waysOut,
} from "./lou-window.js";
import { sendAlong } from "./leaving.js";
import { whatLouReads } from "./lou-words.js";
import { keepCurrentWith } from "./news.js";
import {
  forgetWhenLeaving,
  recallFiles,
  recallReading,
  rememberFiles,
  rememberReading,
} from "./practice.js";
import { beforeReopening } from "./reopening.js";
import { html } from "./tags.js";
import { afterWriting, isWrittenIn } from "./week-1-reading.js";
import { keepWorkerFiles } from "./worker-files.js";

const main = document.querySelector("main");
const sheet = document.getElementById("plan");
const { home, worker, is_practice: isPractice } = facts.week_1;
let now = { place: facts.week_1.place, answer: facts.week_1.answer };
let isLookingBack = false;

if (isPractice) {
  sheet.elements.files.value = recallFiles();
  now = { ...now, ...recallReading() };
  forgetWhenLeaving(goodbye);
}
const onSheet = filesOnSheet(sheet);
const workers = onSheet.addTo(floor.workers);

const files = keepWorkerFiles({
  address: sheet.dataset.filesAt,
  workers,
  sendAlong: onSheet.sendAlong,
  savedWords: sheet.dataset.fileWords,
  onSaved(saved, typed) {
    onSheet.keep(saved);
    now = afterWriting(now, worker, saved.file, typed);
    if (!isPractice) return;
    rememberFiles(saved.files);
    rememberReading(now);
  },
  onNews: draw,
});
const isDone = () => {
  const { estimate, isSaved } = files.read(worker.number);
  return isSaved && isWrittenIn(now, estimate);
};

const isAtTheEnd = () => isDone() && !isLookingBack;

const find = () =>
  isAtTheEnd()
    ? ""
    : firstInSight([
        `#estimate-${worker.number}`,
        `.station[data-machine="${worker.machine}"]`,
      ]);

function follow() {
  if (!isBeingPressed()) {
    if (!isDone()) isLookingBack = false;
    const isOver = isAtTheEnd();
    const { says } = whatLouReads(isOver ? "goodbye" : "write", {
      worker,
      answer: now.answer,
      is_practice: isPractice,
      has_files: true,
    });
    speak(
      html`<p data-key="says">${says}</p>`,
      html`${backKey(true)} ${isLookingBack && key("next", "Next", "go")}
      ${!isOver && key("show me", "Show me")}`,
    );
    sayGoodbye(isOver);
  }
  ringAround(find());
}

function lookBack(isBack) {
  isLookingBack = isBack;
  follow();
}

async function goBack() {
  if (isAtTheEnd()) {
    lookBack(true);
    return;
  }
  await files.saveBeforeLeaving();
  location.assign(`${home}/report#back`);
}

sendAlong(waysOut, files);
openFloor({ isOpen: false, keepsFiles: true, fileOf: files.read });
if (viewPage().selection.isUnchosen) look({ worker: worker.number });
bringLouIntoView();
listen(main, files);
listenToKeys({
  back: goBack,
  next: () => lookBack(false),
  "show me": () => show(document.querySelector(find())),
});
afterEachPress(follow);
afterEachDraw(follow);
follow();
offerBothViews(async (what) => {
  const stuck = await files.saveBeforeLeaving();
  if (!stuck) return "";
  return whyFileWaits(what, floor.workers[stuck].name, files.read(stuck));
});
beforeReopening(async () => !(await files.saveBeforeLeaving()));
keepCurrentWith(main.dataset);
document.documentElement.classList.add("listening");
