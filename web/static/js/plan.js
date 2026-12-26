import { saveBeforeLeaving } from "./plan-keeper.js";
import { notSaved, offerBothViews } from "./both-views.js";
import { beforeReopening } from "./reopening.js";

offerBothViews(async (what) =>
  (await saveBeforeLeaving()) ? "" : notSaved(what),
);
beforeReopening(saveBeforeLeaving);
document.documentElement.classList.add("listening");
