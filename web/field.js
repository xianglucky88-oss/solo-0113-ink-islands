export function field(name, value, label) {
  const wrapper = document.createElement('label');
  const caption = document.createElement('span');
  caption.textContent = label;
  let input;
  if (typeof value === 'object') {
    input = document.createElement('textarea');
    input.value = JSON.stringify(value, null, 2);
    input.rows = Array.isArray(value) ? Math.min(10, Math.max(3, value.length + 1)) : 5;
  } else {
    input = document.createElement('input');
    input.type = {number: 'number', boolean: 'checkbox'}[typeof value] ?? 'text';
    if (input.type === 'number') input.step = 'any';
    if (input.type === 'checkbox') input.checked = value;
    else input.value = value;
  }
  input.name = name;
  wrapper.append(caption, input);
  return wrapper;
}

export function fieldValue(input, original) {
  const label = input.previousElementSibling.textContent;
  switch (typeof original) {
    case 'object':
      try {
        return JSON.parse(input.value);
      } catch {
        throw new Error(`${label}：JSON 格式不正确`);
      }
    case 'number':
      if (!Number.isFinite(input.valueAsNumber)) throw new Error(`${label}需要数字`);
      return input.valueAsNumber;
    case 'boolean':
      return input.checked;
    default:
      return input.value;
  }
}
