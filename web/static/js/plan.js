import { saveBeforeLeaving } from "./plan-keeper.js";
import { offerBothViews } from "./both-views.js";

offerBothViews(saveBeforeLeaving);
document.documentElement.classList.add("listening");
