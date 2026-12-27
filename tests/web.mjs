import assert from 'node:assert';
import { shape, tier, destination, IMAGE } from '../docs/app/sort.js';

const cases = [
  [1920, 1080, 'landscape', '1080p'],
  [1920, 1200, 'landscape', '1080p'],
  [2560, 1080, 'ultrawide', '1080p'],
  [3440, 1440, 'ultrawide', '1440p'],
  [5120, 1440, 'superwide', '1440p'],
  [1080, 1920, 'portrait', '1080p'],
  [3840, 2160, 'landscape', '4K'],
  [5120, 2880, 'landscape', '5K'],
  [800, 600, 'landscape', 'small'],
];
for (const [w, h, s, t] of cases) assert.deepEqual([shape(w, h), tier(w, h)], [s, t], `${w}x${h}`);

assert.deepEqual(destination(['games'], [1920, 1080], true), ['games', 'landscape', '1080p']);
assert.deepEqual(destination(['games'], [1920, 1080], false), ['landscape', '1080p']);
assert.deepEqual(destination(['games'], null, false), ['_unreadable', 'games']);
assert(IMAGE.test('a.JPG') && IMAGE.test('a.heic') && !IMAGE.test('notes.txt'));
console.log('ok');

const { plan, numbered, dhash, lookalikes } = await import('../docs/app/sort.js');
const { zip, crc32 } = await import('../docs/app/zip.js');

const images = [
  { dirs: ['a'], name: 'big.png', size: [3840, 2160] },
  { dirs: [], name: 'copy.png', size: [3840, 2160], duplicate: true },
  { dirs: [], name: 'small.png', size: [1280, 720] },
  { dirs: [], name: 'bad.heic', size: null },
];
assert.equal(plan(images).length, 3);
assert.equal(plan(images, { skipDuplicates: false }).length, 4);
assert.deepEqual(plan(images, { screen: [1920, 1080] }).map(j => j.image.name), ['big.png']);

assert.equal(numbered('a.png', 1), 'a.png');
assert.equal(numbered('a.png', 2), 'a (2).png');

const ramp = Array.from({ length: 72 }, (_, i) => 100 - (i % 9));
assert.deepEqual(dhash(ramp), [-1, -1]);
assert.deepEqual(dhash(Array(72).fill(5)), [0, 0]);
const look = (name, hash, size = [1920, 1080]) => ({ name, hash, size });
assert.deepEqual(
  lookalikes([look('a', [-1, -1]), look('b', [-2, -1], [1280, 720]), look('c', [0, 1]),
    look('flat', [0, 0]), look('flat2', [0, 0]), look('tall', [-1, -1], [1080, 1920])]).map(g => g.map(i => i.name)),
  [['a', 'b']]);

assert.equal(crc32(new TextEncoder().encode('123456789')), 0xcbf43926);
const { writeFileSync, rmSync } = await import('node:fs');
const { execFileSync } = await import('node:child_process');
const blob = await zip([{ path: 'Wallshelf/é/a.txt', file: new Blob(['hello']) }]);
writeFileSync('test.zip', Buffer.from(await blob.arrayBuffer()));
const read = 'import zipfile;z=zipfile.ZipFile("test.zip");assert z.testzip() is None;print(z.read("Wallshelf/é/a.txt").decode())';
assert.equal(execFileSync('python3', ['-c', read]).toString().trim(), 'hello');
rmSync('test.zip');
console.log('ok: features');
