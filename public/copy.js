// Copies the Markdown. If the browser refuses, the text is shown and selected instead.
const copyButton = document.getElementById("copy");
const copyStatus = document.getElementById("copy-status");
const markdown = document.getElementById("markdown");

copyButton.hidden = false;
copyButton.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(markdown.value);
    copyStatus.textContent = "Copied.";
  } catch {
    document.getElementById("markdown-box").open = true;
    markdown.focus();
    markdown.select();
    copyStatus.textContent = "Press Ctrl+C to copy the selected text.";
  }
});
