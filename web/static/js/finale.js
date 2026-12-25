import { showPodium } from "./podium-room.js";

const GROUND_FROM_THE_BOTTOM = 20;
const room = document.querySelector("[data-podium]");

showPodium(room, {
  pace: { wait: 300, gap: 1100 },
  groundFrom: (scale) =>
    Math.floor(room.clientHeight / scale) - GROUND_FROM_THE_BOTTOM,
  onFailure: () => {
    room.hidden = true;
  },
});
