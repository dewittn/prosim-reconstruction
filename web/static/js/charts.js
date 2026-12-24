import { drawChart } from "./chart.js";
import { afterEachChange } from "./live.js";

function drawCharts(isAnew = false) {
  for (const figure of document.querySelectorAll("[data-chart]")) {
    drawChart(figure, isAnew);
  }
}

drawCharts();
document.fonts.ready.then(() => drawCharts(true));
addEventListener("resize", () => drawCharts());
afterEachChange(() => drawCharts());
