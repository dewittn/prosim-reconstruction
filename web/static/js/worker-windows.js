import {
  chip,
  crate,
  face,
  icon,
  locked,
  note,
  problemWith,
  slider,
  windowOf,
} from "./floor-parts.js";
import { nobodyThere } from "./floor-rooms.js";
import { say, sayCount, sayIn, toSay } from "./language.js";
import { PRODUCTS } from "./pixels.js";
import {
  RAW_MATERIALS,
  fieldOf,
  isNew,
  placeName,
  rowFor,
  whatItMakes,
} from "./plan-view.js";
import { html } from "./tags.js";
import {
  capitalised,
  count,
  inARow,
  inSentences,
  listed,
  money,
} from "./wording.js";

const HOURS_STEP = 5;
const TIME_AND_A_HALF = 1.5;
const EMPTY = {
  nobody: toSay("Nobody is on this machine."),
  "no such worker": toSay(
    "There is no such worker, so this machine stands empty.",
  ),
  left: toSay("This worker has left for good, so this machine stands empty."),
  "on two machines": toSay(
    "This worker is on two machines, so both stand empty.",
  ),
};
const inHundredths = (hours) => Math.round(hours * 100) / 100;

const fileLocked = (page) => (page.keepsFiles ? "" : html`disabled`);
const nameOf = (page, number) => page.floor.workers[number]?.name;

function whatTheOtherSays({ estimate, note: words }) {
  if (estimate && words) {
    return say('The other window has {estimate}%, "{note}".', {
      estimate,
      note: words,
    });
  }
  if (estimate) {
    return say("The other window has {estimate}% and no note.", { estimate });
  }
  return words
    ? say('The other window has no estimate, "{note}".', { note: words })
    : say("The other window has no estimate and no note.");
}

function estimateBox(page, number) {
  const file = page.fileOf(number);
  return html`<div class="who" data-key="who-${number}">
      ${face(number, 5)}
      <div>
        <label class="guess"
          ><span>${say("Your estimate")}</span
          ><b
            ><input
              type="text"
              inputmode="numeric"
              autocomplete="off"
              maxlength="3"
              value="${file.estimate}"
              placeholder="${page.floor.starting_guess}"
              data-file="estimate"
              data-worker-file="${number}"
              id="estimate-${number}"
              ${fileLocked(page)}
            />%</b
          ></label
        >
        <p class="quiet">
          ${file.estimate ? say("of standard pace") : say("Just a starting guess")}
        </p>
      </div>
    </div>
    ${
      file.says &&
      html`<div class="file-news" data-key="news-${number}">
        <p
          class="${file.newer || file.isBad ? "problem" : "quiet"}"
          role="status"
        >
          ${file.says}
        </p>
        ${
          file.newer &&
          html`<p>${whatTheOtherSays(file.newer)}</p>
            <button
              class="key"
              type="button"
              data-act="keep mine"
              data-number="${number}"
            >
              ${say("Keep mine")}</button
            ><button
              class="key"
              type="button"
              data-act="use newer"
              data-number="${number}"
            >
              ${say("Use the other")}
            </button>`
        }
      </div>`
    }`;
}

function record(page, number) {
  const { name, last_weeks: weeks } = page.floor.workers[number];
  if (!weeks.length) {
    return html`<p class="well" data-key="record-${number}">
      ${say("Nobody has seen {name} work yet. Their first week goes on file here.", { name })}
    </p>`;
  }
  const rows = weeks.toReversed().map(
    (week) =>
      html`<tr>
        <td>${week.week}</td>
        <td>${chip(week.makes)}</td>
        <td>${week.hours_worked.toFixed(1)}</td>
        <td>${count(week.good)}</td>
        <td>${count(week.rejects)}</td>
      </tr>`,
  );
  return html`<table class="mini record" data-key="record-${number}">
    <thead>
      <tr>
        <th scope="col">${say("Week")}</th>
        <th scope="col">${sayIn("what a worker made", "Made")}</th>
        <th scope="col">${say("Hours")}</th>
        <th scope="col">${sayIn("pieces", "Good")}</th>
        <th scope="col">${say("Rejects")}</th>
      </tr>
    </thead>
    <tbody>
      ${rows}
    </tbody>
  </table>`;
}

function workedOut({ worked_out: pace }) {
  if (!pace) return "";
  return html`<p class="well">
    ${say("Worked out from week {week}: {pace}", { week: pace.week, pace: html`<b>${pace.percent}%</b>` })}
  </p>`;
}

function aboutThem(page, number) {
  const worker = page.floor.workers[number];
  return html`${estimateBox(page, number)}${record(page, number)}${workedOut(worker)}`;
}

function notes(page, number) {
  const file = page.fileOf(number);
  return html`<details class="how">
      <summary>${say("How to work out a worker's pace")}</summary>
      <p>
        ${say("Count good pieces and rejects. Say that's 1,400 in 38 hours, on a job with a standard of 50 an hour. 1,400 ÷ (38 × 50) = 74%.")}
      </p>
    </details>
    <label class="memo" data-key="memo-${number}"
      ><span>${say("Notes")}</span
      ><input
        type="text"
        autocomplete="off"
        maxlength="${page.limits.longest_note}"
        value="${file.note}"
        placeholder="${say("What have you noticed?")}"
        data-file="note"
        data-worker-file="${number}"
        id="note-${number}"
        ${fileLocked(page)}
    /></label>`;
}

function liftButton(page, number) {
  if (!page.isOpen) return "";
  const held = page.hand?.mode === "button" && page.hand.worker;
  const name = nameOf(page, held || number);
  return html`<button
    class="key lift"
    type="button"
    data-key="lift"
    data-act="lift"
    data-number="${held || number}"
  >
    ${icon("hand")}${held ? say("Put {name} back", { name }) : say("Pick up {name}", { name })}
  </button>`;
}

function hiredThisWeek(page, { machine }) {
  const words = page.showsForecasts
    ? say("Hired this week, {cost}", { cost: money(page.rules.hiring_cost) })
    : say("Hired this week");
  return html`<div class="fresh" data-key="fresh">
    <p>${words}</p>
    ${
      page.isOpen &&
      !page.hand &&
      html`<button
        class="key"
        type="button"
        data-act="undo hire"
        data-machine="${machine}"
      >
        ${say("Undo")}
      </button>`
    }
  </div>`;
}

function whatTheyMake(page, station) {
  const { machine } = station;
  const field = fieldOf(machine, "part_type");
  return html`<div
      class="pick-product"
      role="group"
      aria-label="${say("Makes")}"
    >
      ${PRODUCTS.map((product, index) => {
        const makes = whatItMakes(machine, product);
        return html`<button
          type="button"
          class="key"
          data-act="make"
          data-set="${field}"
          data-value="${index + 1}"
          aria-pressed="${station.product === product ? "true" : "false"}"
          ${locked(page)}
        >
          ${crate(product)}<b>${makes}</b
          ><small
            >${sayCount("{count} an hour", "{count} an hour", page.rules.rates[makes])}</small
          >
        </button>`;
      })}
    </div>
    ${problemWith(page, field)}`;
}

function whyItIsOff(page, { number }) {
  const away = page.crew.leftOff.find((each) => each.number === number);
  if (!away) return say("Machine off");
  const name = nameOf(page, number);
  return away.leaves && page.showsForecasts
    ? say("Machine off. {name} leaves for good this week", { name })
    : say("Machine off. {name} waits at the gate", { name });
}

function overtimeAt(times, hours) {
  if (hours <= 0) return say("No overtime");
  return times === TIME_AND_A_HALF
    ? sayCount(
        "{count} hour at time and a half",
        "{count} hours at time and a half",
        hours,
      )
    : sayCount(
        "{count} hour at {times} times the pay",
        "{count} hours at {times} times the pay",
        hours,
        { times },
      );
}

function hoursHint(page, station) {
  const { regular_hours: regular, overtime_multiplier: times } = page.rules;
  const { hours } = station;
  if (!hours) return whyItIsOff(page, station);
  const overtime = overtimeAt(times, inHundredths(hours - regular));
  const setup = rowFor(page, station)?.setup_hours;
  if (!setup) return overtime;
  const lost = sayCount(
    "{count} lost changing over",
    "{count} lost changing over",
    setup,
  );
  return inARow([overtime, lost]);
}

function training(page, station) {
  const field = fieldOf(station.machine, "training");
  const worker = page.floor.workers[station.number];
  const [trained, worked] = [worker?.weeks_in_training, worker?.weeks_worked];
  const past = trained
    ? sayCount(
        "Trained {trained} of {count} week so far",
        "Trained {trained} of {count} weeks so far",
        worked,
        { trained },
      )
    : say("Never trained so far");
  return html`<label class="check"
    ><input
      type="checkbox"
      data-check="${field}"
      ${station.trains && html`checked`}
      ${locked(page)}
    /><span
      >${say("Train while working, {cost}", { cost: money(page.rules.training_cost) })}${worked > 0 && html`<small>${past}</small>`}</span
    ></label
  >`;
}

const runsOutOf = (what) =>
  what === RAW_MATERIALS
    ? say("Runs out of raw materials")
    : say("Runs out of {part}", { part: what });

function expected(page, station) {
  const { makes, isOn } = station;
  if (!page.forecast || !isOn || !makes) return "";
  const row = rowFor(page, station);
  const good = row?.good ?? 0;
  const words = sayCount(
    "At your estimate, {count} good {product}",
    "At your estimate, {count} good {product}",
    good,
    { count: html`<b>${row ? count(good) : "?"}</b>`, product: makes },
  );
  const what = row?.runs_out_of;
  if (!what) return html`<p class="well out">${words}</p>`;
  const short = html`<b class="bad">${runsOutOf(what)}</b>`;
  return html`<p class="well out">${inSentences([words, short])}</p>`;
}

function whyItIsEmpty(page, { machine, why }) {
  const field = fieldOf(machine, "operator");
  const canClear = page.isOpen && !page.hand && page.values[field] !== "0";
  return html`<p class="well" data-key="why">
      ${EMPTY[why].said()} ${page.isOpen && say("Put someone else on it.")}
    </p>
    ${
      canClear &&
      html`<button
        class="key"
        type="button"
        data-key="clear"
        data-act="leave empty"
        data-set="${field}"
      >
        ${say("Leave it empty")}
      </button>`
    }`;
}

export function stationWindow(page, station) {
  const { machine, number, why } = station;
  const worker = page.floor.workers[number];
  const isKnown = worker && why !== "left";
  const usual = {
    field: fieldOf(machine, "hours"),
    label: say("Hours"),
    most: page.rules.most_hours,
    step: HOURS_STEP,
    hint: hoursHint(page, station),
    look: "hours",
  };
  const whereabouts = isKnown
    ? say("No. {number}, {place}", { number, place: placeName(machine) })
    : capitalised(placeName(machine));
  return windowOf(
    `station-${machine}`,
    isKnown ? worker.name : say("Empty machine"),
    note(whereabouts),
    html`${isKnown && aboutThem(page, number)}
    ${why && whyItIsEmpty(page, station)}
    ${isNew(worker) && station.isOn && hiredThisWeek(page, station)}
    ${isKnown && notes(page, number)}
    ${problemWith(page, fieldOf(machine, "operator"))}
    ${whatTheyMake(page, station)} ${slider(page, usual)}
    ${training(page, station)} ${expected(page, station)}
    ${((isKnown && why !== "on two machines") || page.hand) && liftButton(page, number)}`,
  );
}

function costOfTime(page, { leaves }) {
  const { rules, showsForecasts } = page;
  if (!showsForecasts) return say("Left off this week");
  return leaves
    ? say("Leaves for good this week, {cost}", {
        cost: money(rules.leaving_cost),
      })
    : say("Left off this week, {cost}", {
        cost: money(rules.week_off_cost),
      });
}

function whereabouts(number, away, canCome) {
  if (!canCome) return say("No. {number}, left for good", { number });
  return away
    ? say("No. {number}, at the gate", { number })
    : say("No. {number}, looking for work", { number });
}

export function freeWorkerWindow(page, number) {
  const worker = page.floor.workers[number];
  const away = page.crew.leftOff.find((each) => each.number === number);
  const canCome = worker.standing !== "left for good";
  return windowOf(
    `worker-${number}`,
    worker.name,
    note(whereabouts(number, away, canCome)),
    html`${aboutThem(page, number)}
      ${away && html`<p class="well">${costOfTime(page, away)}</p>`}
      ${notes(page, number)}
      ${
        page.isOpen &&
        canCome &&
        html`<p class="quiet">
            ${say("Put them on a machine, and they take the place of whoever is there.")}
          </p>
          ${liftButton(page, number)}`
      }
      <button class="key" type="button" data-act="look" data-room="gate">
        ${say("Back to the gate")}
      </button>`,
  );
}

function flip(page) {
  const key = (value, words) =>
    html`<button
      class="key"
      type="button"
      data-act="gate shows"
      data-value="${value}"
      aria-pressed="${page.gateShows === value ? "true" : "false"}"
    >
      ${words}
    </button>`;
  return html`<div class="flip" role="group" aria-label="${say("Show")}">
    ${key("gate", say("At the gate"))}${key("crew", say("Your crew"))}
  </div>`;
}

function crewList(page) {
  const { stations, rules, showsForecasts } = page;
  const training = stations.filter(({ trains, isOn }) => trains && isOn).length;
  const cards = stations.map(({ machine, number, why }) => {
    const name = why ? nobodyThere() : nameOf(page, number);
    const estimate = why ? "" : page.fileOf(number).estimate;
    return html`<li>
      <button
        class="key"
        type="button"
        data-act="look"
        data-machine="${machine}"
      >
        ${why ? html`<span class="no-face"></span>` : face(number, 3)}<span
          >${name}</span
        ><em>${estimate ? `${estimate}%` : "?"}</em>
      </button>
    </li>`;
  });
  const inTraining = showsForecasts
    ? sayCount(
        "{count} in training this week, {cost}.",
        "{count} in training this week, {cost}.",
        training,
        { cost: money(training * rules.training_cost) },
      )
    : sayCount(
        "{count} in training this week.",
        "{count} in training this week.",
        training,
      );
  return html`<ul class="crew">
      ${cards}
    </ul>
    <p class="quiet">
      ${say("The figure is your own estimate of their pace.")} ${inTraining}
    </p>`;
}

function whoIsFree(page) {
  const { crew, rules, floor } = page;
  const off = crew.leftOff.map((each) => {
    const { estimate } = page.fileOf(each.number);
    const looks = each.leaves && page.showsForecasts ? "last" : "";
    return html`<li>
      <button
        class="key"
        type="button"
        data-act="look"
        data-number="${each.number}"
        ${page.isOpen && html`data-lift="${each.number}"`}
      >
        ${face(each.number, 3)}<span
          ><b>${each.number} ${nameOf(page, each.number)}</b
          >${estimate && html`<em>${say("{estimate}% by your estimate", { estimate })}</em>`}<em
            class="${looks}"
            >${costOfTime(page, each)}</em
          ></span
        >
      </button>
    </li>`;
  });
  const free = crew.toHire.map(
    (number) =>
      html`<li>
        <button
          class="key"
          type="button"
          data-act="look"
          data-number="${number}"
          ${page.isOpen && html`data-lift="${number}"`}
        >
          ${face(number, 3)}<span>${number} ${floor.workers[number].name}</span>
        </button>
      </li>`,
  );
  const gone = crew.gone.map((number) => floor.workers[number].name);
  return html`${
      off.length > 0 &&
      html`<h3>${say("Off the plan")}</h3>
        <ul class="wait">
          ${off}
        </ul>`
    }
    <h3>
      ${say("Looking for work, {cost} each", { cost: money(rules.hiring_cost) })}
    </h3>
    <ul class="pool">
      ${free}
    </ul>
    <p class="quiet">
      ${say("Drag someone onto a machine with a mouse, or open their file and pick them up. You'll see how fast they are once they've worked a week.")}
    </p>
    <p class="quiet">
      ${say("A worker who is left off costs {cost} for the week.", { cost: money(rules.week_off_cost) })}
      ${sayCount("After {count} week off in a row they leave for good, and that costs {cost}.", "After {count} weeks off in a row they leave for good, and that costs {cost}.", rules.weeks_off_before_leaving, { cost: money(rules.leaving_cost) })}
    </p>
    ${gone.length > 0 && html`<p class="quiet">${say("Left for good: {names}.", { names: listed(gone) })}</p>`}`;
}

export const gateWindow = (page) =>
  windowOf(
    "gate",
    say("Gate"),
    flip(page),
    html`${page.hand?.mode === "button" && liftButton(page, page.hand.worker)}
    ${page.gateShows === "crew" ? crewList(page) : whoIsFree(page)}`,
  );
