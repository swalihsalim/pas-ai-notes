// Shows a "Clear choice" button under each question. It unselects that question's answer.
for (const button of document.querySelectorAll(".clear-choice")) {
  button.hidden = false;
  button.addEventListener("click", () => {
    const chosen = button.closest("fieldset").querySelector("input:checked");
    if (chosen) chosen.checked = false;
  });
}
