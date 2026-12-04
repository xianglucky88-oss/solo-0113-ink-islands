import {field, fieldValue} from './field.js';

export function createForm(root, data, labels) {
  root.replaceChildren();
  for (const [name, value] of Object.entries(data)) {
    root.append(field(name, value, labels[name] || name));
  }
}

export function readForm(root, template) {
  const result = {};
  for (const [name, value] of Object.entries(template)) {
    const input = root.querySelector(`[name="${CSS.escape(name)}"]`);
    result[name] = fieldValue(input, value);
  }
  return result;
}
