import { IMAGE, destination } from './sort.js';

const $ = id => document.getElementById(id);
let source, images = [];

if (!window.showDirectoryPicker) {
  $('unsupported').hidden = false;
  $('pick').disabled = true;
}

const say = text => { $('status').textContent = text; };

async function* walk(dir, dirs = []) {
  for await (const [name, handle] of dir.entries()) {
    if (handle.kind === 'directory') yield* walk(handle, [...dirs, name]);
    else if (IMAGE.test(name)) yield { dirs, name, handle };
  }
}

async function measure(file) {
  try {
    const bitmap = await createImageBitmap(file);
    const size = [bitmap.width, bitmap.height];
    bitmap.close();
    return size;
  } catch {
    return null;
  }
}

function showPlan() {
  const counts = new Map();
  for (const image of images) {
    const path = destination(image.dirs, image.size, $('keep').checked).join(' / ');
    counts.set(path, (counts.get(path) || 0) + 1);
  }
  $('plan').tBodies[0].replaceChildren(...[...counts].sort().map(([path, n]) => {
    const row = document.createElement('tr');
    row.insertCell().textContent = path;
    row.insertCell().textContent = n;
    return row;
  }));
  $('plan').hidden = !images.length;
}

async function scan() {
  source = await showDirectoryPicker({ id: 'source' });
  images = [];
  showPlan();
  // ponytail: one image at a time; use a small worker pool if big libraries feel slow.
  for await (const image of walk(source)) {
    image.size = await measure(await image.handle.getFile());
    images.push(image);
    say(`Reading… ${images.length} images`);
  }
  showPlan();
  const bad = images.filter(i => !i.size).length;
  say(images.length ? `${images.length} images found, ${bad} unreadable.` : 'No images in that folder.');
}

async function existing(dir, name) {
  try {
    return await (await dir.getFileHandle(name)).getFile();
  } catch (error) {
    if (error.name === 'NotFoundError') return null;
    throw error;
  }
}

async function same(a, b) {
  if (a.size !== b.size) return false;
  const [x, y] = await Promise.all([a, b].map(async f => new Uint8Array(await f.arrayBuffer())));
  return x.every((byte, i) => byte === y[i]);
}

// Never overwrites: an identical file is skipped, a different one gets a numbered name.
async function copy(file, dir, name) {
  const dot = name.lastIndexOf('.');
  for (let n = 1; ; n++) {
    const candidate = n === 1 ? name : `${name.slice(0, dot)} (${n})${name.slice(dot)}`;
    const old = await existing(dir, candidate);
    if (old && await same(old, file)) return false;
    if (old) continue;
    const handle = await dir.getFileHandle(candidate, { create: true });
    await file.stream().pipeTo(await handle.createWritable());
    return true;
  }
}

async function sort() {
  const target = await showDirectoryPicker({ id: 'target', mode: 'readwrite' });
  if (await source.resolve(target)) {
    say('Choose a destination outside your wallpaper folder.');
    return;
  }
  const root = await target.getDirectoryHandle('Wallshelf', { create: true });
  const keep = $('keep').checked;
  let copied = 0, skipped = 0;
  const failed = [];
  for (const image of images) {
    try {
      let dir = root;
      for (const part of destination(image.dirs, image.size, keep)) {
        dir = await dir.getDirectoryHandle(part, { create: true });
      }
      if (await copy(await image.handle.getFile(), dir, image.name)) copied++;
      else skipped++;
    } catch (error) {
      console.error(image.name, error);
      failed.push(image.name);
    }
    say(`Copying… ${copied + skipped + failed.length} / ${images.length}`);
  }
  say(`Done: ${copied} copied, ${skipped} already there, ${failed.length} failed.`
    + (failed.length ? ` Failed: ${failed.slice(0, 10).join(', ')}` : ''));
}

// Both buttons stay disabled while a job runs.
async function run(job) {
  $('pick').disabled = $('copy').disabled = true;
  try {
    await job();
  } catch (error) {
    if (error.name !== 'AbortError') say(`Something went wrong: ${error.message}`);
  }
  $('pick').disabled = false;
  $('copy').disabled = !images.length;
}

$('pick').onclick = () => run(scan);
$('copy').onclick = () => run(sort);
$('keep').onchange = showPlan;
