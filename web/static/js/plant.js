import "./charts.js";
import { keepCurrent } from "./live.js";

const { dataset } = document.querySelector("main");

keepCurrent({
  address: dataset.news,
  isNew: (text) => JSON.parse(text).plant !== dataset.mark,
});
