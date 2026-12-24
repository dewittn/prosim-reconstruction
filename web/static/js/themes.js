const SECONDS_IN_A_YEAR = 31536000;
const picker = document.getElementById("theme-select");

function wear() {
  const theme = picker.value;
  document.body.className = `theme-${theme}`;
  document.getElementById("theme-css").href = `/static/css/theme-${theme}.css`;
  document.cookie = `prosim_theme=${theme};path=/;max-age=${SECONDS_IN_A_YEAR};samesite=lax`;
}

picker.addEventListener("change", wear);
if (!picker.selectedOptions[0].defaultSelected) wear();
