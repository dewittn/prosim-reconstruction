import { saveBeforeLeaving } from "./plan-keeper.js";
import { NOT_SAVED, offerBothViews } from "./both-views.js";

offerBothViews(async () => ((await saveBeforeLeaving()) ? "" : NOT_SAVED));
document.documentElement.classList.add("listening");
