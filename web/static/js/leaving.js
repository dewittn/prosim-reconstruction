const staysOpen = ({ altKey, ctrlKey, metaKey, shiftKey }) =>
  altKey || ctrlKey || metaKey || shiftKey;

export function whenLeavingByLink(place, act) {
  place.addEventListener("click", (event) => {
    if (event.target.closest("a") && !staysOpen(event)) act();
  });
}

export function sendAlong(waysOut, files) {
  waysOut.addEventListener("submit", files.letGo);
  whenLeavingByLink(waysOut, files.letGo);
  waysOut.addEventListener("formdata", ({ formData }) => {
    formData.set("files", JSON.stringify(files.unsaved()));
  });
}
