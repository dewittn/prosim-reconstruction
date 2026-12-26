import { say } from "./language.js";
import { showPodium } from "./podium-room.js";

const GROUND_ABOVE_THE_PLATES = 9;
const SAID_FOR = 6000;
const page = document.documentElement;
const room = document.querySelector("[data-podium]");
const list = document.querySelector("[data-plates]");
const said = document.querySelector("[data-said-aloud]");
const wholeScreen = document.querySelector("[data-whole-screen]");
const plates = [...list.querySelectorAll("[data-plate]")];
const stillness = matchMedia("(prefers-reduced-motion: reduce)");
const wasStill = stillness.matches;

function showPlates(places, isLast) {
  const news = plates.filter((plate) =>
    places.includes(Number(plate.dataset.plate)),
  );
  for (const plate of news) plate.classList.remove("wait");
  if (wasStill) return;
  said.textContent = news.map((plate) => plate.dataset.said).join(" ");
  if (isLast) setTimeout(() => said.replaceChildren(), SAID_FOR);
}

function nameTheKey() {
  wholeScreen.textContent = document.fullscreenElement
    ? say("Leave full screen")
    : say("Full screen");
}

function showEveryPlate() {
  for (const plate of plates) plate.classList.remove("wait");
}

const isOn = showPodium(room, {
  pace: { wait: 0, gap: 1900 },
  groundFrom: (scale) => {
    const down =
      list.getBoundingClientRect().top - room.getBoundingClientRect().top;
    return Math.floor(down / scale) - GROUND_ABOVE_THE_PLATES;
  },
  onLanding: showPlates,
  onFailure: showEveryPlate,
});
if (isOn && !wasStill) {
  for (const plate of plates) plate.classList.add("wait");
}

wholeScreen.hidden = !document.fullscreenEnabled;
wholeScreen.addEventListener("click", async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await page.requestFullscreen();
  } catch (problem) {
    console.debug("The browser kept its own size.", problem);
  }
});
document.addEventListener("fullscreenchange", nameTheKey);
addEventListener("pageshow", ({ persisted }) => {
  if (persisted) location.reload();
});
page.classList.add("listening");
