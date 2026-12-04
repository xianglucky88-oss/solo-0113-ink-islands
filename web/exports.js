function artifactURL(artifact) {
  const bytes = Uint8Array.from(atob(artifact.data), char => char.charCodeAt(0));
  return URL.createObjectURL(new Blob([bytes], {type: artifact.mime}));
}

function download(artifact) {
  const url = artifactURL(artifact);
  const link = document.createElement('a');
  link.href = url;
  link.download = artifact.name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

export function renderArtifacts(root, artifacts) {
  root.replaceChildren();
  for (const artifact of artifacts) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = `下载 ${artifact.name}`;
    button.addEventListener('click', () => download(artifact));
    root.append(button);
  }
}
