import {
  chip,
  crate,
  face,
  locked,
  note,
  problemWith,
  slider,
  windowOf,
} from "./floor-parts.js";
import { PRODUCTS } from "./pixels.js";
import {
  MACHINES,
  fieldOf,
  isNew,
  placeName,
  whatItMakes,
} from "./plan-view.js";
import { html } from "./tags.js";
import { count, listed, money, plural } from "./wording.js";

const HOURS_STEP = 5;
const TIME_AND_A_HALF = 1.5;
const EMPTY = {
  nobody: "Nobody is on this machine.",
  "no such worker": "There is no such worker, so this machine stands empty.",
  left: "This worker has left for good, so this machine stands empty.",
  "on two machines":
    "This worker is on two machines, so both stand empty. Pick someone else for one of them.",
};
const capital = (words) => `${words[0].toUpperCase()}${words.slice(1)}`;

const nameOf = (page, number) => page.floor.workers[number]?.name;

function estimateBox(page, number) {
  const file = page.fileOf(number);
  return html`<div class="who" data-key="who-${number}">
      ${face(number, 5)}
      <div>
        <label class="guess"
          ><span>Your estimate</span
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
              ${locked(page)}
            />%</b
          ></label
        >
        <p class="quiet">
          ${file.estimate ? "of standard pace" : "Just a starting guess"}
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
          html`<p>
              The other window has
              ${file.newer.estimate ? `${file.newer.estimate}%` : "no estimate"}${file.newer.note ? `, "${file.newer.note}"` : " and no note"}.
            </p>
            <button
              class="key"
              type="button"
              data-act="keep mine"
              data-number="${number}"
            >
              Keep mine</button
            ><button
              class="key"
              type="button"
              data-act="use newer"
              data-number="${number}"
            >
              Use the other
            </button>`
        }
      </div>`
    }`;
}

function record(page, number) {
  const { name, last_weeks: weeks } = page.floor.workers[number];
  if (!weeks.length) {
    return html`<p class="well" data-key="record-${number}">
      Nobody has seen ${name} work yet. Their first week goes on file here.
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
        <th scope="col">Week</th>
        <th scope="col">Made</th>
        <th scope="col">Hours</th>
        <th scope="col">Good</th>
        <th scope="col">Rejects</th>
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
    Worked out from week ${pace.week}: <b>${pace.percent}%</b>
  </p>`;
}

function aboutThem(page, number) {
  const worker = page.floor.workers[number];
  return html`${estimateBox(page, number)}${record(page, number)}${workedOut(worker)}`;
}

function notes(page, number) {
  const file = page.fileOf(number);
  return html`<details class="how">
      <summary>How to work out a worker's pace</summary>
      <p>
        Count good pieces and rejects. Say that's 1,400 in 38 hours, on a job
        with a standard of 50 an hour. 1,400 ÷ (38 × 50) = 74%.
      </p>
    </details>
    <label class="memo" data-key="memo-${number}"
      ><span>Notes</span
      ><input
        type="text"
        autocomplete="off"
        maxlength="${page.limits.longest_note}"
        value="${file.note}"
        placeholder="What have you noticed?"
        data-file="note"
        data-worker-file="${number}"
        id="note-${number}"
        ${locked(page)}
    /></label>`;
}

function choices(page, station) {
  const { floor, stations } = page;
  const whereIs = new Map(
    stations.map(({ number, machine }) => [number, machine]),
  );
  const option = (number) => {
    const at = whereIs.get(number);
    const where = at ? `, ${placeName(at)}` : "";
    return html`<option
      value="${number}"
      ${number === station.number && html`selected`}
    >
      ${number} ${nameOf(page, number)}${where}
    </option>`;
  };
  const numbers = Object.keys(floor.workers).map(Number);
  const having = (standing) =>
    numbers.filter((number) => floor.workers[number].standing === standing);
  const isListed = [0, ...having("on the payroll"), ...having("to hire")];
  return html`${!isListed.includes(station.number) && html`<option value="${station.number}" selected>${station.number}, nobody will come</option>`}
    <option value="0" ${station.number === 0 && html`selected`}>Nobody</option>
    <optgroup label="Your workers">
      ${having("on the payroll").map(option)}
    </optgroup>
    <optgroup label="Looking for work, ${money(page.rules.hiring_cost)} each">
      ${having("to hire").map(option)}
    </optgroup>`;
}

function whoWorksHere(page, station) {
  return html`<div class="pick-worker" data-key="pick-worker">
      <label for="pick-worker">Worker</label
      ><select id="pick-worker" ${locked(page)}>
        ${choices(page, station)}</select
      >${page.isOpen && html`<button class="key" type="button" data-act="put here" data-machine="${station.machine}">Change</button>`}
    </div>
    ${problemWith(page, fieldOf(station.machine, "operator"))}`;
}

function whatTheyMake(page, station) {
  const { machine } = station;
  const field = fieldOf(machine, "part_type");
  return html`<div class="pick-product" role="group" aria-label="Makes">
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
          ><small>${page.rules.rates[makes]} an hour</small>
        </button>`;
      })}
    </div>
    ${problemWith(page, field)}`;
}

function hoursHint(page, station) {
  const { rules, forecast } = page;
  const { hours, machine } = station;
  if (!hours) {
    return nameOf(page, station.number)
      ? `Machine off. ${nameOf(page, station.number)} waits at the gate`
      : "Machine off";
  }
  const more = hours - rules.regular_hours;
  const pay =
    rules.overtime_multiplier === TIME_AND_A_HALF
      ? "time and a half"
      : `${rules.overtime_multiplier} times the pay`;
  const overtime =
    more > 0 ? `${plural(more, "hour")} at ${pay}` : "No overtime";
  const setup = forecast?.machines[machine - 1].setup_hours;
  return setup ? `${overtime}, ${setup} lost changing over` : overtime;
}

function training(page, station) {
  const field = fieldOf(station.machine, "training");
  const worker = page.floor.workers[station.number];
  const [trained, worked] = [worker?.weeks_in_training, worker?.weeks_worked];
  const past = trained
    ? `Trained ${trained} of ${plural(worked, "week")} so far`
    : "Never trained so far";
  return html`<label class="check"
    ><input
      type="checkbox"
      data-check="${field}"
      ${station.trains && html`checked`}
      ${locked(page)}
    /><span
      >Train while working,
      ${money(page.rules.training_cost)}${worked > 0 && html`<small>${past}</small>`}</span
    ></label
  >`;
}

function expected(page, { machine, makes, isOn }) {
  if (!page.forecast || !isOn) return "";
  const row = page.forecast.machines[machine - 1];
  const short =
    row.runs_out_of &&
    html`. <b class="bad">Runs out of ${row.runs_out_of}</b>`;
  return html`<p class="well out">
    At your estimate, <b>${count(row.good)}</b> good ${makes}${short}
  </p>`;
}

export function stationWindow(page, station) {
  const { machine, number, why } = station;
  const worker = page.floor.workers[number];
  const isKnown = worker && why !== "left";
  const usual = {
    field: fieldOf(machine, "hours"),
    label: "Hours",
    most: page.rules.most_hours,
    step: HOURS_STEP,
    hint: hoursHint(page, station),
    look: "hours",
  };
  const place = placeName(machine);
  return windowOf(
    `station-${machine}`,
    isKnown ? worker.name : "Empty machine",
    note(isKnown ? `No. ${number}, ${place}` : capital(place)),
    html`${isKnown && aboutThem(page, number)}
    ${why && html`<p class="well" data-key="why">${EMPTY[why]}</p>`}
    ${isNew(worker) && station.isOn && html`<p class="fresh" data-key="fresh">Hired this week${page.showsForecasts && `, ${money(page.rules.hiring_cost)}`}</p>`}
    ${isKnown && notes(page, number)} ${whoWorksHere(page, station)}
    ${whatTheyMake(page, station)} ${slider(page, usual)}
    ${training(page, station)} ${expected(page, station)}`,
  );
}

function costOfTime(page, { leaves }) {
  const { rules, showsForecasts } = page;
  if (!showsForecasts) return "Left off this week";
  return leaves
    ? `Leaves for good this week, ${money(rules.leaving_cost)}`
    : `Left off this week, ${money(rules.week_off_cost)}`;
}

export function freeWorkerWindow(page, number) {
  const worker = page.floor.workers[number];
  const away = page.crew.leftOff.find((each) => each.number === number);
  const where = away ? "at the gate" : "looking for work";
  const canCome = worker.standing !== "left for good";
  const machines = MACHINES.map((machine) => {
    const now = nameOf(page, page.stations[machine - 1].number) ?? "nobody";
    return html`<option value="${machine}">
      ${capital(placeName(machine))}, ${now}
    </option>`;
  });
  const verb = isNew(worker) ? "Hire" : "Put to work";
  return windowOf(
    `worker-${number}`,
    worker.name,
    note(`No. ${number}, ${canCome ? where : "left for good"}`),
    html`${aboutThem(page, number)}
      ${away && html`<p class="well">${costOfTime(page, away)}</p>`}
      ${notes(page, number)}
      ${
        page.isOpen &&
        canCome &&
        html`<div class="pick-worker" data-key="pick-machine">
            <label for="pick-machine">Machine</label
            ><select id="pick-machine">
              ${machines}</select
            ><button
              class="key"
              type="button"
              data-act="put to work"
              data-number="${number}"
            >
              ${verb}
            </button>
          </div>
          <p class="quiet">They take the place of whoever is there.</p>`
      }
      <button class="key" type="button" data-act="look" data-room="gate">
        Back to the gate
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
  return html`<div class="flip" role="group" aria-label="Show">
    ${key("gate", "At the gate")}${key("crew", "Your crew")}
  </div>`;
}

function crewList(page) {
  const { stations, rules, showsForecasts } = page;
  const training = stations.filter(({ trains, isOn }) => trains && isOn).length;
  const cards = stations.map(({ machine, number, why }) => {
    const name = why ? "Empty" : nameOf(page, number);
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
  const cost = showsForecasts
    ? `, ${money(training * rules.training_cost)}`
    : "";
  return html`<ul class="crew">
      ${cards}
    </ul>
    <p class="quiet">
      The figure is your own estimate of their pace. ${training} in training
      this week${cost}.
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
      >
        ${face(each.number, 3)}<span
          ><b>${each.number} ${nameOf(page, each.number)}</b
          >${estimate && html`<em>${estimate}% by your estimate</em>`}<em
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
        >
          ${face(number, 3)}<span>${number} ${floor.workers[number].name}</span>
        </button>
      </li>`,
  );
  const gone = crew.gone.map((number) => floor.workers[number].name);
  return html`${
      off.length > 0 &&
      html`<h3>Off the plan</h3>
        <ul class="wait">
          ${off}
        </ul>`
    }
    <h3>Looking for work, ${money(rules.hiring_cost)} each</h3>
    <ul class="pool">
      ${free}
    </ul>
    <p class="quiet">
      Click someone to open their file and put them on a machine. You'll see how
      fast they are once they've worked a week.
    </p>
    <p class="quiet">
      A worker who is left off costs ${money(rules.week_off_cost)} for the week.
      After ${plural(rules.weeks_off_before_leaving, "week")} off in a row they
      leave for good, and that costs ${money(rules.leaving_cost)}.
    </p>
    ${gone.length > 0 && html`<p class="quiet">Left for good: ${listed(gone)}.</p>`}`;
}

export const gateWindow = (page) =>
  windowOf(
    "gate",
    "Gate",
    flip(page),
    page.gateShows === "crew" ? crewList(page) : whoIsFree(page),
  );
