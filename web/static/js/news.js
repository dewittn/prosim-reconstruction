import { keepCurrent } from "./live.js";

export function keepCurrentWith(dataset) {
  keepCurrent({
    address: dataset.news,
    isNew: (text) => JSON.parse(text).plant !== dataset.mark,
  });
}
