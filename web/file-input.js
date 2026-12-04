export function bindImport(input, read, apply, showMessage) {
  let revision = 0;
  input.addEventListener('change', async () => {
    const current = ++revision;
    const file = input.files[0];
    if (!file) return;
    try {
      const data = await read(file);
      if (current !== revision) return;
      apply(data);
      showMessage('已读取文件，点击计算校样处理。');
    } catch (error) {
      if (current !== revision) return;
      input.value = '';
      showMessage(error.message, true);
    }
  });
  return () => {
    revision += 1;
    input.value = '';
  };
}
