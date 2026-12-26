// Makes a phone's photo small enough to send. Drawing it again also drops what phones hide in photos, such as where it was taken.

const LONGEST = 2000; // enough to read small print

export function fit(width, height, longest = LONGEST) {
  const scale = Math.min(1, longest / Math.max(width, height));
  return [Math.round(width * scale), Math.round(height * scale)];
}

/** Throws {code: 'unreadable'} for a file that isn't a picture. */
export async function smaller(file) {
  try {
    const picture = await createImageBitmap(file);
    const canvas = document.createElement('canvas');
    [canvas.width, canvas.height] = fit(picture.width, picture.height);
    const brush = canvas.getContext('2d');
    brush.fillStyle = '#fff'; // or see-through parts would turn black
    brush.fillRect(0, 0, canvas.width, canvas.height);
    brush.drawImage(picture, 0, 0, canvas.width, canvas.height);
    picture.close();
    const blob = await new Promise((done) => canvas.toBlob(done, 'image/jpeg', 0.85));
    if (blob) return blob;
  } catch { /* said below */ }
  throw { code: 'unreadable' };
}
