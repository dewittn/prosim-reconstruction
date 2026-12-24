const { timeZone } = new Intl.DateTimeFormat().resolvedOptions();

export function fillTimeZone() {
  for (const field of document.querySelectorAll("[data-browser-zone]")) {
    const zoneBefore = field.value;
    field.value = timeZone;
    if (field.value !== timeZone) field.value = zoneBefore;
  }
}

fillTimeZone();
