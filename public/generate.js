// Shows progress and stops double clicks. The form also works without JavaScript.
const form = document.getElementById("note-form");
const button = document.getElementById("generate");
const progress = document.getElementById("progress");
const text = document.getElementById("text");
const count = document.getElementById("count");
const label = button.textContent;
let timer;

function showCount() {
  const used = text.value.length;
  count.textContent = used ? `You have used ${used.toLocaleString("en")}.` : "";
  count.classList.toggle("too-long", used > Number(text.dataset.max));
}
text.addEventListener("input", showCount);
showCount();

// Vercel refuses big uploads before our app sees them, so check the size here first.
const pdf = document.getElementById("pdf");
function checkSize() {
  const tooBig = pdf.files.length > 0 && pdf.files[0].size > Number(pdf.dataset.max);
  pdf.setCustomValidity(tooBig ? "This PDF is over 4 MB. Compress it or split it." : "");
}
pdf.addEventListener("change", () => { checkSize(); pdf.reportValidity(); });
checkSize();

form.addEventListener("submit", () => {
  button.disabled = true;
  progress.hidden = false;
  progress.textContent = "Writing your note. This often takes 20 to 60 seconds, and sometimes a few minutes. Please keep this page open.";
  const started = Date.now();
  timer = setInterval(() => {
    button.textContent = `Working: ${Math.round((Date.now() - started) / 1000)} seconds`;
  }, 1000);
});

// The Back button can bring this page back exactly as it was, so make it usable again.
window.addEventListener("pageshow", () => {
  clearInterval(timer);
  button.disabled = false;
  button.textContent = label;
  progress.hidden = true;
});
