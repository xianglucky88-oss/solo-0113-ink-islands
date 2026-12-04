const minSide = 3;
const maxSide = 160;

export async function readMedia(file) {
if (file.size > 2 * 1024 * 1024) throw new Error('图像文件不能超过 2 MiB。');
const image = await createImageBitmap(file);
try {
  const {width, height} = image;
  if ([width, height].some(side => side < minSide || side > maxSide)) {
    throw new Error(`图像宽高须在 ${minSide} 至 ${maxSide} 像素之间。`);
  }
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext('2d');
  context.fillStyle = 'white';
  context.fillRect(0, 0, width, height);
  context.drawImage(image, 0, 0);
  const {data} = context.getImageData(0, 0, width, height);
  return Array.from({length: height}, (_, y) =>
    Array.from({length: width}, (_, x) => {
      const index = (y * width + x) * 4;
      return Math.round(0.2126 * data[index] + 0.7152 * data[index + 1] + 0.0722 * data[index + 2]);
    }),
  );
} finally {
  image.close();
}
}

export function applyMedia(fields, data) {
fields.querySelector('[name="pixels"]').value = JSON.stringify(data, null, 2);

}
