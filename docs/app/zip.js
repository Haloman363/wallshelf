// Minimal ZIP writer, stored without compression (images are already compressed).
// ponytail: no ZIP64, so under 4 GB and 65535 files; the folder picker has no such limit.
const TABLE = Uint32Array.from({ length: 256 }, (_, n) => {
  for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1;
  return n >>> 0;
});

export function crc32(bytes, crc = 0) {
  crc = ~crc;
  for (const byte of bytes) crc = TABLE[(crc ^ byte) & 255] ^ (crc >>> 8);
  return ~crc >>> 0;
}

function record(size, fields) {
  const view = new DataView(new ArrayBuffer(size));
  for (const [offset, bytes, value] of fields) {
    if (bytes === 2) view.setUint16(offset, value, true);
    else view.setUint32(offset, value, true);
  }
  return new Uint8Array(view.buffer);
}

// entries: [{ path, file: Blob }]
export async function zip(entries, progress = () => {}) {
  if (entries.length > 65535) throw new Error('Too many files for one ZIP (65535 at most).');
  const parts = [], directory = [];
  let offset = 0;
  for (const [index, { path, file }] of entries.entries()) {
    let crc = 0;
    for await (const chunk of file.stream()) crc = crc32(chunk, crc);
    const name = new TextEncoder().encode(path);
    // version 2.0, UTF-8 names, 1980-01-01, sizes
    const common = at => [[at, 2, 20], [at + 2, 2, 0x800], [at + 8, 2, 0x21], [at + 10, 4, crc],
      [at + 14, 4, file.size], [at + 18, 4, file.size], [at + 22, 2, name.length]];
    parts.push(record(30, [[0, 4, 0x04034b50], ...common(4)]), name, file);
    directory.push(record(46, [[0, 4, 0x02014b50], [4, 2, 20], ...common(6), [42, 4, offset]]), name);
    offset += 30 + name.length + file.size;
    if (offset > 0xffff0000) throw new Error('Over 4 GB, too large for one ZIP. Sort a smaller folder.');
    progress(index + 1);
  }
  const length = directory.reduce((sum, part) => sum + part.length, 0);
  const end = record(22, [[0, 4, 0x06054b50], [8, 2, entries.length], [10, 2, entries.length],
    [12, 4, length], [16, 4, offset]]);
  return new Blob([...parts, ...directory, end], { type: 'application/zip' });
}
