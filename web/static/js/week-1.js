import "./bring-back.js";
import { files } from "./floor.js";
import "./lou.js";
import { sendAlong } from "./leaving.js";
import { waysOut } from "./lou-window.js";

sendAlong(waysOut, files);

const sheet = document.getElementById("plan");

if ("keptInTab" in sheet.dataset) sheet.dispatchEvent(new Event("input"));
