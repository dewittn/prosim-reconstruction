function* boxes(form) {
  for (const box of form.elements) {
    if (box.name && !box.matches("button, fieldset")) yield box;
  }
}

function sentValue(box) {
  if (box.matches("select")) {
    const usual = [...box.options].find((option) => option.defaultSelected);
    return (usual ?? box.options[0]).value;
  }
  if (!["checkbox", "radio"].includes(box.type)) return box.defaultValue;
  return box.defaultChecked ? box.value : null;
}

const joined = (fields, ignored) =>
  new URLSearchParams(
    [...fields].filter(([name]) => !ignored.includes(name)),
  ).toString();

export const typedIn = (form, ...ignored) =>
  joined(new FormData(form), ignored);

export const sentIn = (form, ...ignored) =>
  joined(
    [...boxes(form)]
      .map((box) => [box.name, sentValue(box)])
      .filter(([, value]) => value !== null),
    ignored,
  );
