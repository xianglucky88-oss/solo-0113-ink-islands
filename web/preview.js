let previousURL;

export function showPreview(root, svg) {
  const url = URL.createObjectURL(new Blob([svg], {type: 'image/svg+xml'}));
  const image = document.createElement('img');
  image.alt = '计算结果预览';
  image.src = url;
  root.replaceChildren(image);
  if (previousURL) URL.revokeObjectURL(previousURL);
  previousURL = url;
}
