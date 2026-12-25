import { keepInTab } from "./practice.js";

const sheet = document.getElementById("plan");

if ("keptInTab" in sheet.dataset) keepInTab(sheet);
