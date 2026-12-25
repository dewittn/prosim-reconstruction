import "./bring-back.js";
import "./floor.js";
import "./lou.js";

const sheet = document.getElementById("plan");

if ("keptInTab" in sheet.dataset) sheet.dispatchEvent(new Event("input"));
