export function renderMetrics(root, metrics) {
  root.replaceChildren();
  for (const metric of metrics) {
    const card = document.createElement('article');
    const label = document.createElement('span');
    const value = document.createElement('strong');
    label.textContent = metric.label;
    value.textContent = metric.value;
    card.append(label, value);
    root.append(card);
  }
}
