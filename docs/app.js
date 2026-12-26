import { IMAGE, plan, numbered, dhash, lookalikes } from './sort.js';
import { zip } from './zip.js';

const $ = id => document.getElementById(id);
const canWrite = !!window.showDirectoryPicker; // false in Firefox and Safari: read a folder, download a ZIP
let source = null, images = [], similar = [];

const say = text => { $('status').textContent = text; };
const label = i => [...i.dirs, i.name].join('/');

if (!canWrite) {
  $('fallback').hidden = false;
  $('move-label').hidden = true;
  $('copy').textContent = '2. Download sorted ZIP';
}
if (navigator.userAgent.includes('Electron')) $('download').hidden = true;

async function* walk(dir, dirs = []) {
  for await (const [name, handle] of dir.entries()) {
    if (handle.kind === 'directory') yield* walk(handle, [...dirs, name]);
    else if (IMAGE.test(name)) yield { dirs, name, handle, parent: dir, getFile: () => handle.getFile() };
  }
}

// Runs job over items, a few at a time.
async function pool(items, job) {
  let next = 0;
  const worker = async () => { while (next < items.length) await job(items[next++]); };
  await Promise.all(Array.from({ length: Math.min(8, navigator.hardwareConcurrency || 4) }, worker));
}

async function inspect(image) {
  try {
    const file = await image.getFile();
    image.bytes = file.size;
    const bitmap = await createImageBitmap(file);
    image.size = [bitmap.width, bitmap.height];
    const context = new OffscreenCanvas(9, 8).getContext('2d', { willReadFrequently: true });
    context.drawImage(bitmap, 0, 0, 9, 8);
    bitmap.close();
    const { data } = context.getImageData(0, 0, 9, 8);
    image.hash = dhash(Array.from({ length: 72 },
      (_, i) => 0.299 * data[i * 4] + 0.587 * data[i * 4 + 1] + 0.114 * data[i * 4 + 2]));
  } catch {
    image.size = null;
  }
}

// Exact duplicates: only files of equal size are worth hashing.
async function markDuplicates() {
  const bySize = Map.groupBy(images.filter(i => i.bytes !== undefined), i => i.bytes);
  for (const group of bySize.values()) {
    if (group.length < 2) continue;
    const seen = new Map();
    for (const image of group) {
      try {
        const digest = await crypto.subtle.digest('SHA-256', await (await image.getFile()).arrayBuffer());
        const key = new Uint8Array(digest).join();
        if (seen.has(key)) image.duplicate = seen.get(key);
        else seen.set(key, image);
      } catch (error) {
        console.error(label(image), error);
      }
    }
  }
}

function options() {
  const screen = [Number($('width').value), Number($('height').value)];
  return {
    keepFolders: $('keep').checked,
    skipDuplicates: $('dedupe').checked,
    screen: $('fit').checked && screen[0] > 0 && screen[1] > 0 ? screen : null,
  };
}

// A collapsed row whose thumbnails only exist while it is open.
function group(title, members) {
  const details = document.createElement('details');
  const summary = document.createElement('summary');
  summary.textContent = `${title} (${members.length})`;
  const grid = document.createElement('div');
  grid.className = 'grid';
  details.append(summary, grid);
  let urls = [];
  details.ontoggle = async () => {
    urls.forEach(URL.revokeObjectURL);
    urls = [];
    grid.replaceChildren();
    if (!details.open) return;
    for (const image of members) {
      const figure = document.createElement('figure');
      const img = document.createElement('img');
      const caption = document.createElement('figcaption');
      caption.textContent = `${label(image)}${image.size ? ` ${image.size.join('×')}` : ''}`;
      figure.append(img, caption);
      grid.append(figure);
      const url = URL.createObjectURL(await image.getFile());
      urls.push(url);
      img.loading = 'lazy';
      img.alt = image.name;
      img.src = url;
    }
  };
  return details;
}

function render() {
  const folders = new Map();
  for (const { image, path } of plan(images, options())) {
    const key = path.join(' / ');
    if (!folders.has(key)) folders.set(key, []);
    folders.get(key).push(image);
  }
  const rows = [...folders].sort(([a], [b]) => a.localeCompare(b)).map(([path, members]) => group(path, members));
  const duplicates = images.filter(i => i.duplicate);
  if (duplicates.length) rows.push(group('Exact duplicates', duplicates));
  similar.forEach((members, n) => rows.push(group(`Look-alikes ${n + 1}, check by eye`, members)));
  $('plan').replaceChildren(...rows);
  $('copy').disabled = !folders.size;
}

async function load(found) {
  images = [];
  similar = [];
  render();
  for await (const image of found) images.push(image);
  images.sort((a, b) => a.dirs.length - b.dirs.length || label(a).localeCompare(label(b)));
  let done = 0;
  await pool(images, async image => {
    await inspect(image);
    say(`Reading… ${++done} / ${images.length}`);
  });
  say('Looking for duplicates…');
  await markDuplicates();
  similar = lookalikes(images);
  const unreadable = images.filter(i => !i.size).length;
  const duplicates = images.filter(i => i.duplicate).length;
  say(images.length
    ? `${images.length} images found, ${unreadable} unreadable, ${duplicates} exact duplicates.`
    : 'No images in that folder.');
}

async function scan() {
  const picked = await showDirectoryPicker({ id: 'source' });
  source = picked;
  $('move').checked = false;
  await load(walk(source));
}

async function existing(dir, name) {
  try {
    return await dir.getFileHandle(name);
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

// Never overwrites: an identical file is reused, a different one gets a numbered name.
async function place(file, dir, name) {
  for (let n = 1; ; n++) {
    const candidate = numbered(name, n);
    let handle = await existing(dir, candidate);
    if (handle) {
      if (await same(await handle.getFile(), file)) return { handle, written: false };
      continue;
    }
    handle = await dir.getFileHandle(candidate, { create: true });
    await file.stream().pipeTo(await handle.createWritable());
    return { handle, written: true };
  }
}

async function sort() {
  const move = $('move').checked;
  const jobs = plan(images, options());
  if (move && !confirm(`Move ${jobs.length} images? Each original is deleted once its copy is verified.`)) return;
  const target = await showDirectoryPicker({ id: 'target', mode: 'readwrite' });
  if (await source.resolve(target)) {
    say('Choose a destination outside your wallpaper folder.');
    return;
  }
  const root = await target.getDirectoryHandle('Wallshelf', { create: true });
  if (await root.resolve(source)) {
    say('Your wallpaper folder is inside that output folder. Choose another destination.');
    return;
  }
  let written = 0, skipped = 0;
  const failed = [], moved = new Set();
  for (const { image, path } of jobs) {
    try {
      let dir = root;
      for (const part of path) dir = await dir.getDirectoryHandle(part, { create: true });
      const file = await image.getFile();
      const result = await place(file, dir, image.name);
      if (result.written) written++;
      else skipped++;
      // Unreadable files stay put. Delete only after reading the copy back.
      if (move && image.size && !await result.handle.isSameEntry(image.handle)) {
        if (!await same(await result.handle.getFile(), file)) throw new Error('copy does not match');
        await image.parent.removeEntry(image.name);
        moved.add(image);
      }
    } catch (error) {
      console.error(label(image), error);
      failed.push(image.name);
    }
    say(`Working… ${written + skipped} / ${jobs.length}`);
  }
  if (move) {
    images = images.filter(i => !moved.has(i));
    similar = lookalikes(images);
  }
  say(`Done: ${written} copied, ${skipped} already there, ${move ? `${moved.size} originals removed, ` : ''}`
    + `${failed.length} failed.` + (failed.length ? ` Failed: ${failed.slice(0, 10).join(', ')}` : ''));
}

async function download() {
  const jobs = plan(images, options());
  const used = new Set(), entries = [];
  for (const { image, path } of jobs) {
    let n = 1, full;
    do full = ['Wallshelf', ...path, numbered(image.name, n++)].join('/');
    while (used.has(full));
    used.add(full);
    entries.push({ path: full, file: await image.getFile() });
  }
  const blob = await zip(entries, n => say(`Packing… ${n} / ${entries.length}`));
  const link = document.createElement('a');
  link.href = URL.createObjectURL(blob);
  link.download = 'Wallshelf.zip';
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
  say(`ZIP ready: ${entries.length} images.`);
}

// Controls stay disabled while a job runs.
async function run(job) {
  const controls = [...document.querySelectorAll('button, input')];
  controls.forEach(c => { c.disabled = true; });
  try {
    await job();
  } catch (error) {
    if (error.name !== 'AbortError') say(`Something went wrong: ${error.message}`);
  }
  controls.forEach(c => { c.disabled = false; });
  render();
}

$('pick').onclick = () => (canWrite ? run(scan) : $('folder').click());
$('folder').onchange = () => {
  const found = [...$('folder').files].filter(f => IMAGE.test(f.name)).map(file => ({
    dirs: file.webkitRelativePath.split('/').slice(1, -1), name: file.name, getFile: async () => file,
  }));
  $('folder').value = '';
  run(() => load(found));
};
$('copy').onclick = () => run(canWrite ? sort : download);
// Asking here, on the click, is what lets the browser show its permission prompt.
$('move').onchange = async () => {
  if ($('move').checked && (!source || await source.requestPermission({ mode: 'readwrite' }) !== 'granted')) {
    $('move').checked = false;
    say(source ? 'Moving needs permission to edit your wallpaper folder.' : 'Choose a wallpaper folder first.');
  }
};
$('mine').onclick = () => {
  $('width').value = Math.round(screen.width * devicePixelRatio);
  $('height').value = Math.round(screen.height * devicePixelRatio);
  $('fit').checked = true;
  render();
};
for (const id of ['keep', 'dedupe', 'fit', 'width', 'height']) $(id).onchange = render;
