function cell(tag, value) {
  const element = document.createElement(tag);
  element.textContent = value;
  return element;
}

export function renderTable(root, columns, rows) {
  const table = document.createElement('table');
  const head = table.createTHead();
  const heading = head.insertRow();
  for (const column of columns) {
    const header = cell('th', column);
    header.scope = 'col';
    heading.append(header);
  }
  const body = table.createTBody();
  for (const values of rows) {
    const row = body.insertRow();
    for (const value of values) row.append(cell('td', value));
  }
  root.replaceChildren(table);
}
