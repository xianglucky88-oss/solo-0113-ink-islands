export function showStatus(node, text, error = false) {
  node.textContent = text;
  node.dataset.error = String(error);
}
