import assert from 'node:assert';
import { shape, tier, destination, IMAGE } from './docs/sort.js';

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
