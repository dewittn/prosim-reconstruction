import "./bring-back.js";
import { saveEverything } from "./floor.js";
import "./lou.js";
import { saveBeforeLeaving } from "./leaving.js";
import { waysOut } from "./lou-window.js";

saveBeforeLeaving(waysOut, saveEverything);

const sheet = document.getElementById("plan");

if ("keptInTab" in sheet.dataset) sheet.dispatchEvent(new Event("input"));
