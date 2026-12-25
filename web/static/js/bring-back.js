import { keepInTab, recallReading } from "./practice.js";

const sheet = document.getElementById("plan");

if ("keptInTab" in sheet.dataset) {
  const reading = recallReading();
  if (reading) {
    const page = reading.place === "file" ? "file" : "report";
    location.replace(`${sheet.dataset.homePage}/${page}`);
  } else {
    keepInTab(sheet);
  }
}
