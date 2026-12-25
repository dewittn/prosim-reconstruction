const LONGEST_WAIT_TO_LEAVE = 2000;

const pause = (milliseconds) =>
  new Promise((resolve) => {
    setTimeout(resolve, milliseconds);
  });

export function saveBeforeLeaving(forms, save) {
  let isSaved = false;
  forms.addEventListener("submit", async (event) => {
    if (isSaved) return;
    event.preventDefault();
    const { target, submitter } = event;
    await Promise.race([save(), pause(LONGEST_WAIT_TO_LEAVE)]);
    await pause(0);
    isSaved = true;
    target.requestSubmit(submitter);
  });
}
