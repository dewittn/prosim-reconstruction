import { isOtherLanguage } from "./language.js";
import { keepCurrent } from "./live.js";

export function keepCurrentWith(dataset) {
  keepCurrent({
    address: dataset.news,
    isNew(text) {
      const { plant, language } = JSON.parse(text);
      return plant !== dataset.mark || isOtherLanguage(language);
    },
  });
}
