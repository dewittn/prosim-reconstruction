export function sendAlong(waysOut, files) {
  waysOut.addEventListener("submit", files.letGo);
  waysOut.addEventListener("click", ({ target }) => {
    if (target.closest("a")) files.letGo();
  });
  waysOut.addEventListener("formdata", ({ formData }) => {
    formData.set("files", JSON.stringify(files.unsaved()));
  });
}
