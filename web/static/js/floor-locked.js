import { offerBothViews } from "./both-views.js";
import { draw, floor, openFloor, readFacts } from "./floor-page.js";
import { listen } from "./floor-hands.js";
import { afterEachChange } from "./live.js";
import { keepCurrentWith } from "./news.js";
import { keepWorkerFiles } from "./worker-files.js";

const main = document.querySelector("main");
const files = keepWorkerFiles({
  address: "",
  workers: floor.workers,
  onSaved: draw,
  onNews: draw,
});

openFloor({ isOpen: false, fileOf: files.read });
listen(main, files);
document.querySelector(".just-sent")?.scrollIntoView({ block: "center" });
keepCurrentWith(main.dataset);
afterEachChange(() => {
  readFacts();
  files.takeNew(floor.workers);
  draw();
});
offerBothViews();
document.documentElement.classList.add("listening");
