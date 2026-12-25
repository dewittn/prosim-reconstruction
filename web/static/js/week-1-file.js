import { filesOnSheet } from "./files-on-sheet.js";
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
import { saveBeforeLeaving } from "./leaving.js";
import { whatLouReads } from "./lou-words.js";
import { keepCurrentWith } from "./news.js";
import {
  forgetWhenLeaving,
  recallFiles,
  recallReading,
  rememberFiles,
  rememberReading,
} from "./practice.js";
import { html } from "./tags.js";
import { isWrittenIn } from "./week-1-reading.js";
import { keepWorkerFiles } from "./worker-files.js";

const main = document.querySelector("main");
const sheet = document.getElementById("plan");
const { worker, is_practice: isPractice } = facts.week_1;
let now = { place: facts.week_1.place, answer: facts.week_1.answer };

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
  onSaved(saved, { estimate }) {
    onSheet.keep(saved);
    if (saved.file.worker === worker.number && estimate) {
      now = { ...now, place: "goodbye" };
    }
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

const find = () =>
  isDone()
    ? ""
    : firstInSight([
        `#estimate-${worker.number}`,
        `.station[data-machine="${worker.machine}"]`,
      ]);

function follow() {
  if (!isBeingPressed()) {
    const hasEstimate = isDone();
    const { says } = whatLouReads(hasEstimate ? "goodbye" : "write", {
      worker,
      answer: now.answer,
      is_practice: isPractice,
      has_files: true,
    });
    speak(
      html`<p data-key="says">${says}</p>`,
      html`${!hasEstimate && key("show me", "Show me")}`,
    );
    sayGoodbye(hasEstimate);
  }
  ringAround(find());
}

saveBeforeLeaving(waysOut, files.saveBeforeLeaving);
openFloor({ isOpen: false, keepsFiles: true, fileOf: files.read });
if (viewPage().selection.isUnchosen) look({ worker: worker.number });
listen(main, files);
listenToKeys({ "show me": () => show(document.querySelector(find())) });
afterEachPress(follow);
afterEachDraw(follow);
follow();
keepCurrentWith(main.dataset);
document.documentElement.classList.add("listening");
