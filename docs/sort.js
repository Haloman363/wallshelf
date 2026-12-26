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

export const covers = (size, screen) => !screen || (!!size && size[0] >= screen[0] && size[1] >= screen[1]);

// Which images go where. Skipped duplicates and too-small images are left out.
export function plan(images, { keepFolders = true, skipDuplicates = true, screen = null } = {}) {
  return images
    .filter(i => !(skipDuplicates && i.duplicate) && covers(i.size, screen))
    .map(image => ({ image, path: destination(image.dirs, image.size, keepFolders) }));
}

// "a.png", 2 -> "a (2).png"
export function numbered(name, n) {
  if (n === 1) return name;
  const dot = name.lastIndexOf('.');
  return dot < 0 ? `${name} (${n})` : `${name.slice(0, dot)} (${n})${name.slice(dot)}`;
}

// Difference hash of a 9x8 grayscale image: one bit per left/right neighbour pair.
export function dhash(gray) {
  const bits = [0, 0];
  for (let y = 0; y < 8; y++) {
    for (let x = 0; x < 8; x++) {
      if (gray[y * 9 + x] > gray[y * 9 + x + 1]) bits[y >> 2] |= 1 << ((y % 4) * 8 + x);
    }
  }
  return bits;
}

function popcount(n) {
  n -= (n >>> 1) & 0x55555555;
  n = (n & 0x33333333) + ((n >>> 2) & 0x33333333);
  return Math.imul((n + (n >>> 4)) & 0x0f0f0f0f, 0x01010101) >>> 24;
}

// Groups of images that look alike (resized or re-encoded copies). Featureless images
// hash to zero and are ignored, otherwise every plain gradient would match.
// ponytail: compares every pair; bucket the hashes if libraries reach tens of thousands.
export function lookalikes(images, maxBits = 4) {
  const list = images.filter(i => i.hash && (i.hash[0] || i.hash[1]) && !i.duplicate);
  const grouped = new Set();
  const groups = [];
  for (let a = 0; a < list.length; a++) {
    if (grouped.has(a)) continue;
    const group = [list[a]];
    for (let b = a + 1; b < list.length; b++) {
      const [x, y] = [list[a], list[b]];
      if (grouped.has(b)
        || popcount(x.hash[0] ^ y.hash[0]) + popcount(x.hash[1] ^ y.hash[1]) > maxBits
        || Math.abs(x.size[0] / x.size[1] - y.size[0] / y.size[1]) > 0.02) continue;
      grouped.add(b);
      group.push(y);
    }
    if (group.length > 1) groups.push(group);
  }
  return groups;
}
