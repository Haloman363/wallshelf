// Pure sorting rules, shared by the page and the test.
export const IMAGE = /\.(jpe?g|png|webp|avif|gif|bmp|tiff?|heic|jxl)$/i;

export function shape(w, h) {
  const r = w / h;
  return r >= 3 ? 'superwide' : r >= 2 ? 'ultrawide' : r >= 1 ? 'landscape' : 'portrait';
}

// Tier = the largest screen class the image fully covers, judged on its short side
// so portrait and ultrawide images rank correctly.
export function tier(w, h) {
  const s = Math.min(w, h);
  return s >= 2880 ? '5K' : s >= 2160 ? '4K' : s >= 1440 ? '1440p'
    : s >= 1080 ? '1080p' : s >= 720 ? '720p' : 'small';
}

// dirs: source subfolders of the file; size: [w, h], or null if it could not be decoded.
export function destination(dirs, size, keepFolders) {
  if (!size) return ['_unreadable', ...dirs];
  return [...(keepFolders ? dirs : []), shape(...size), tier(...size)];
}
