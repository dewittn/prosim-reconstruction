import { ask } from "./asking.js";
import { say, toSay } from "./language.js";

const LONGEST_WAIT = 15000;
const PAUSE_WHILE_TYPING = 1000;
const MILLISECONDS_BEFORE_TRYING_AGAIN = 4000;
const SITE_TROUBLE = 500;
const CHANGED_ELSEWHERE = 409;
const NOT_YET = toSay(
  "Not saved yet. The site can't be reached, so keep this page open. It tries again by itself.",
);

function tell(file, says, isOutOfReach = false) {
  file.says = says;
  file.isOutOfReach = isOutOfReach;
}

const asTyped = ({ estimate, note, mark }) => ({
  estimate: estimate === null ? "" : String(estimate),
  note,
  mark,
});

const openFiles = (workers) =>
  new Map(
    Object.entries(workers).map(([number, worker]) => [
      Number(number),
      {
        saved: asTyped(worker),
        typed: {},
        says: "",
        newer: null,
        isBad: false,
        isOutOfReach: false,
      },
    ]),
  );

export function keepWorkerFiles({
  address,
  workers,
  sendAlong = () => ({}),
  savedWords = say("Saved."),
  onSaved,
  onNews,
}) {
  let files = openFiles(workers);
  let line = Promise.resolve();
  let timer;
  let isLetGo = false;
  let control = new AbortController();

  const canSave = (file) =>
    Object.keys(file.typed).length > 0 && !file.newer && !file.isBad;

  function noteSaved(file, work, answer) {
    file.saved = asTyped(answer.file);
    for (const [what, value] of Object.entries(work)) {
      if (file.typed[what] === value) delete file.typed[what];
    }
    tell(file, savedWords);
    onSaved(answer, work);
  }

  async function save(worker) {
    const file = files.get(worker);
    if (isLetGo || !canSave(file)) return;
    const work = { ...file.typed };
    const body = new URLSearchParams({
      worker,
      ...work,
      based_on: file.saved.mark,
      ...sendAlong(),
    });
    try {
      const { signal } = control;
      const options = { method: "POST", body, keepalive: true, signal };
      const { status, text } = await ask(address, LONGEST_WAIT, options);
      if (status >= SITE_TROUBLE) throw new Error("No answer");
      const answer = JSON.parse(text);
      if (status < 400) noteSaved(file, work, answer);
      else {
        tell(file, Object.values(answer.mistakes ?? {})[0] ?? answer.problem);
        if (status === CHANGED_ELSEWHERE && answer.file) {
          file.newer = asTyped(answer.file);
        } else {
          file.isBad = true;
        }
      }
    } catch {
      if (isLetGo) return;
      tell(file, NOT_YET.said(), true);
      clearTimeout(timer);
      timer = setTimeout(saveAll, MILLISECONDS_BEFORE_TRYING_AGAIN);
    }
    onNews();
  }

  function saveAll() {
    clearTimeout(timer);
    for (const [worker, file] of files) {
      if (canSave(file)) line = line.then(() => save(worker));
    }
    return line;
  }

  function read(worker) {
    const { saved, typed, says, newer, isBad } = files.get(worker);
    const isSaved = Object.keys(typed).length === 0;
    return { ...saved, ...typed, says, newer, isBad, isSaved };
  }

  function type(worker, what, text, isDone) {
    const file = files.get(worker);
    if (!(what in file.typed) && text === file.saved[what]) return;
    file.typed[what] = text;
    file.isBad = false;
    if (!file.newer) tell(file, "");
    clearTimeout(timer);
    if (isDone) saveAll();
    else timer = setTimeout(saveAll, PAUSE_WHILE_TYPING);
  }

  function settle(worker, isMine) {
    const file = files.get(worker);
    file.saved = file.newer;
    file.newer = null;
    tell(file, "");
    if (!isMine) {
      file.typed = {};
      onSaved();
    }
    saveAll();
  }

  function stuck() {
    const isStuck = ([, file]) => Object.keys(file.typed).length > 0;
    return [...files].find(isStuck)?.[0] ?? 0;
  }

  const unsaved = () =>
    Object.fromEntries(
      [...files]
        .filter(([, { typed }]) => Object.keys(typed).length > 0)
        .map(([worker, { typed }]) => [worker, typed]),
    );

  function letGo() {
    isLetGo = true;
    control.abort();
  }

  async function saveBeforeLeaving() {
    await saveAll();
    return stuck();
  }

  function takeNew(newWorkers) {
    files = openFiles(newWorkers);
  }

  addEventListener("pagehide", saveAll);
  addEventListener("pageshow", ({ persisted }) => {
    if (!persisted || !isLetGo) return;
    isLetGo = false;
    control = new AbortController();
  });
  addEventListener("beforeunload", (event) => {
    if (isLetGo) return;
    const { newer, isBad, isOutOfReach } = files.get(stuck()) ?? {};
    if (newer || isBad || isOutOfReach) event.preventDefault();
  });
  return {
    read,
    type,
    settle,
    stuck,
    saveBeforeLeaving,
    takeNew,
    unsaved,
    letGo,
  };
}
