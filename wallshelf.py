#!/usr/bin/env python3
"""Wallshelf: sort wallpapers by screen shape and resolution.

GUI: ./wallshelf.py [folder]     Headless plan: ./wallshelf.py --list <folder>     Try the UI: ./wallshelf.py --demo
"""
import filecmp
import hashlib
import math
import os
import shutil
import sys
import tempfile
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

VERSION = "2.1.0"
if "--version" in sys.argv:
    print(f"Wallshelf {VERSION}")
    sys.exit(0)

APP_ID = "io.github.haloman363.Wallshelf"
WEBSITE = "https://wallshelf.haloman.meme"
EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".avif", ".gif", ".bmp", ".tif", ".tiff", ".heic", ".jxl")
DEMO = "--demo" in sys.argv  # generated sample wallpapers in a temporary folder
ACCENT = "#ff6f86"  # the same coral as the website and icon
CSS = f"""
@define-color accent_bg_color {ACCENT};
@define-color accent_color #ff93a5;
@define-color accent_fg_color #22070d;
:root {{ --accent-bg-color: {ACCENT}; --accent-color: #ff93a5; --accent-fg-color: #22070d; }}
.shelf-thumb {{ border-radius: 6px; }}
"""


@dataclass(eq=False)
class Image:
    path: str
    dirs: tuple
    name: str
    size: tuple | None = None  # (width, height); None if it could not be decoded
    hash: int = 0
    duplicate: bool = False

    @property
    def label(self):
        return "/".join((*self.dirs, self.name))


# ---- rules (no GTK, unit tested) ----

def shape(w, h):
    r = w / h
    return "superwide" if r >= 3 else "ultrawide" if r >= 2 else "landscape" if r >= 1 else "portrait"


def tier(w, h):
    """The largest screen class the image fully covers, judged on its short side."""
    s = min(w, h)
    for least, label in ((2880, "5K"), (2160, "4K"), (1440, "1440p"), (1080, "1080p"), (720, "720p")):
        if s >= least:
            return label
    return "small"


def destination(image, keep_folders=True):
    if not image.size:
        return ("_unreadable", *image.dirs)
    return (*(image.dirs if keep_folders else ()), shape(*image.size), tier(*image.size))


def covers(size, screen):
    return not screen or bool(size) and size[0] >= screen[0] and size[1] >= screen[1]


def plan(images, keep_folders=True, skip_duplicates=True, screen=None):
    return [(i, destination(i, keep_folders)) for i in images
            if not (skip_duplicates and i.duplicate) and covers(i.size, screen)]


def numbered(name, n):
    if n == 1:
        return name
    stem, ext = os.path.splitext(name)
    return f"{stem} ({n}){ext}"


def dhash(gray):
    """Difference hash of a 9x8 grayscale image (72 values): one bit per neighbouring pair."""
    bits = 0
    for y in range(8):
        for x in range(8):
            bits = bits << 1 | (gray[y * 9 + x] > gray[y * 9 + x + 1])
    return bits


def lookalikes(images, max_bits=4):
    """Resized or re-encoded copies. Featureless images hash to 0 and are ignored."""
    # ponytail: compares every pair; bucket the hashes if libraries reach tens of thousands
    pool = [i for i in images if i.hash and not i.duplicate]
    grouped, groups = set(), []
    for a, x in enumerate(pool):
        if x in grouped:
            continue
        group = [x]
        for y in pool[a + 1:]:
            if (y not in grouped and (x.hash ^ y.hash).bit_count() <= max_bits
                    and abs(x.size[0] / x.size[1] - y.size[0] / y.size[1]) <= 0.02):
                grouped.add(y)
                group.append(y)
        if len(group) > 1:
            groups.append(group)
    return groups


def find(folder):
    images = []
    for base, dirs, files in os.walk(folder):
        dirs.sort()
        parts = () if base == folder else tuple(os.path.relpath(base, folder).split(os.sep))
        for name in files:
            path = os.path.join(base, name)
            if name.lower().endswith(EXTENSIONS) and not os.path.islink(path):
                images.append(Image(path, parts, name))
    return sorted(images, key=lambda i: (len(i.dirs), i.label))


def mark_duplicates(images):
    sizes = defaultdict(list)
    for image in images:
        image.duplicate = False
        sizes[os.path.getsize(image.path)].append(image)
    for group in sizes.values():
        if len(group) < 2:
            continue
        seen = set()
        for image in group:
            with open(image.path, "rb") as f:
                digest = hashlib.file_digest(f, "sha256").digest()
            image.duplicate = digest in seen
            seen.add(digest)


def within(path, folder):
    path, folder = (os.path.normcase(os.path.realpath(p)) for p in (path, folder))
    try:
        return os.path.commonpath([path, folder]) == folder
    except ValueError:  # different Windows drives
        return False


def output_folder(source, target):
    """<target>/Wallshelf, refused when it overlaps the wallpaper folder."""
    out = os.path.join(target, "Wallshelf")
    if within(target, source) or within(out, source):
        raise ValueError("Choose a destination outside your wallpaper folder.")
    if within(source, out):
        raise ValueError("Your wallpaper folder is inside that output folder. Choose another destination.")
    return out


def place(src, folder, name):
    """Copy without ever overwriting. Returns (path, written); an identical file is reused."""
    n = 1
    while True:
        path = os.path.join(folder, numbered(name, n))
        try:
            out = open(path, "xb")
        except FileExistsError:
            if os.path.isfile(path) and filecmp.cmp(src, path, shallow=False):
                return path, False
            n += 1
            continue
        try:
            with out, open(src, "rb") as f:
                shutil.copyfileobj(f, out)
            shutil.copystat(src, path)
        except BaseException:
            os.remove(path)
            raise
        return path, True


def transfer(jobs, out, move=False, progress=lambda done: None):
    written = skipped = 0
    moved, failed = [], []
    for done, (image, parts) in enumerate(jobs, 1):
        try:
            folder = os.path.join(out, *parts)
            os.makedirs(folder, exist_ok=True)
            path, new = place(image.path, folder, image.name)
            written += new
            skipped += not new
            # Unreadable files stay put. Delete only after reading the copy back.
            if move and image.size and not os.path.samefile(path, image.path):
                if not filecmp.cmp(image.path, path, shallow=False):
                    raise OSError("copy does not match")
                os.remove(image.path)
                moved.append(image)
        except OSError as e:
            print(f"wallshelf: {image.label}: {e}", file=sys.stderr)
            failed.append(image)
        progress(done)
    return written, skipped, moved, failed


# ---- reading images (GdkPixbuf) ----

def pixbuf_module():
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf
    return GdkPixbuf


def inspect(image):
    GdkPixbuf = pixbuf_module()
    try:
        picture = GdkPixbuf.Pixbuf.new_from_file(image.path).apply_embedded_orientation()
        image.size = (picture.get_width(), picture.get_height())
        small = picture.scale_simple(9, 8, GdkPixbuf.InterpType.BILINEAR)
        data, stride, channels = small.get_pixels(), small.get_rowstride(), small.get_n_channels()
        image.hash = dhash([0.299 * data[i] + 0.587 * data[i + 1] + 0.114 * data[i + 2]
                            for i in (y * stride + x * channels for y in range(8) for x in range(9))])
    except Exception:  # GLib.Error for unsupported or broken files
        image.size, image.hash = None, 0


def scan(folder, progress=lambda done, total: None):
    images = find(folder)
    with ThreadPoolExecutor(min(8, os.cpu_count() or 4)) as pool:
        for done, _ in enumerate(pool.map(inspect, images), 1):
            progress(done, len(images))
    mark_duplicates(images)
    return images


def demo_folder():
    """Sample wallpapers: smooth colour fields, one exact duplicate and one resized copy."""
    GdkPixbuf = pixbuf_module()
    from gi.repository import GLib
    root = tempfile.mkdtemp(prefix="wallshelf-demo-")

    skies = (((28, 24, 62), (246, 128, 104)), ((8, 14, 40), (40, 112, 150)), ((60, 20, 60), (255, 170, 96)),
             ((24, 52, 96), (190, 214, 220)))

    def make(path, w, h, seed):
        """A little landscape: sky gradient, a sun and two ridges, drawn small and scaled up."""
        sw, sh = 320, max(2, round(320 * h / w))
        top, low = skies[seed % len(skies)]
        data = bytearray()
        for y in range(sh):
            for x in range(sw):
                t = y / sh
                colour = [a + (b - a) * t for a, b in zip(top, low)]
                if math.hypot(x - sw * (0.25 + 0.07 * seed), y - sh * 0.42) < min(sw, sh) * 0.13:
                    colour = (255, 226, 176)
                for base, size, speed, shade in ((0.66, 0.16, 0.035, 0.55), (0.80, 0.11, 0.06, 0.28)):
                    ridge = base + size * math.sin(x * speed + seed * 2.1) * math.cos(x * speed * 0.43 + seed)
                    if t > ridge:
                        colour = [c * shade for c in top]
                        colour = [c + 14 * shade for c in colour]
                data.extend(int(c) for c in colour)
        small = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(data)), GdkPixbuf.Colorspace.RGB, False, 8,
                                                sw, sh, sw * 3)
        os.makedirs(os.path.dirname(os.path.join(root, path)), exist_ok=True)
        small.scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR).savev(os.path.join(root, path), "png", [], [])

    for seed, (path, w, h) in enumerate((("games/hollow-peak.png", 3840, 2160), ("games/night-drive.png", 3440, 1440),
                                        ("games/reactor.png", 2560, 1440), ("nature/dunes.png", 1920, 1080),
                                        ("nature/fjord.png", 5120, 1440), ("phone/aurora.png", 1440, 3200),
                                        ("sunset.png", 2560, 1600)), 1):
        make(path, w, h, seed)
    make("nature/fjord-small.png", 2560, 720, 5)
    shutil.copy(os.path.join(root, "sunset.png"), os.path.join(root, "sunset (copy).png"))
    return root


# ---- window ----

def run_gui(folder, shot):
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gdk, Gio, GLib, Gtk
    GdkPixbuf = pixbuf_module()

    def screen_size(window):
        display = window.get_display()
        monitor = display.get_monitors().get_item(0)
        if not monitor:
            return 1920, 1080
        g = monitor.get_geometry()
        scale = monitor.get_scale() if hasattr(monitor, "get_scale") else monitor.get_scale_factor()
        return round(g.width * scale), round(g.height * scale)

    class Window(Adw.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app, default_width=720, default_height=780, title="Wallshelf")
            self.source, self.images, self.similar, self.rows, self.busy = None, [], [], [], False
            self.thumbs = {}

            self.title = Adw.WindowTitle(title="Wallshelf", subtitle="")
            header = Adw.HeaderBar(title_widget=self.title)
            self.open_btn = Gtk.Button(icon_name="folder-open-symbolic", tooltip_text="Choose wallpaper folder")
            self.open_btn.connect("clicked", lambda _: self.choose_source())
            header.pack_start(self.open_btn)
            menu = Gio.Menu()
            menu.append("Website", "app.website")
            menu.append("About Wallshelf", "app.about")
            header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, primary=True))
            self.go = Gtk.Button(label="Copy to…", sensitive=False, css_classes=["suggested-action"])
            self.go.connect("clicked", lambda _: self.start())
            header.pack_end(self.go)

            choose = Gtk.Button(label="Choose wallpaper folder", halign=Gtk.Align.CENTER,
                                css_classes=["pill", "suggested-action"])
            choose.connect("clicked", lambda _: self.choose_source())
            empty = Adw.StatusPage(icon_name=APP_ID, title="Put every wallpaper on the right shelf",
                                   description="Sorted by screen shape and resolution. Nothing changes until you say so.",
                                   child=choose)

            options = Adw.PreferencesGroup(title="Options")
            self.keep = Adw.SwitchRow(title="Keep my subfolders", active=True)
            self.dedupe = Adw.SwitchRow(title="Skip exact duplicates", active=True)
            self.move = Adw.SwitchRow(title="Move instead of copy",
                                      subtitle="Each original is deleted once its copy is verified")
            self.fit = Adw.ExpanderRow(title="Only images that cover my screen", show_enable_switch=True,
                                       enable_expansion=False)
            width, height = screen_size(self)
            self.width = Adw.SpinRow.new_with_range(1, 20000, 1)
            self.height = Adw.SpinRow.new_with_range(1, 20000, 1)
            for row, title, value in ((self.width, "Width", width), (self.height, "Height", height)):
                row.set_title(title)
                row.set_value(value)
                row.connect("notify::value", lambda *_: self.render())
                self.fit.add_row(row)
            self.fit.connect("notify::enable-expansion", lambda *_: self.render())
            for row in (self.keep, self.dedupe):
                row.connect("notify::active", lambda *_: self.render())
            self.move.connect("notify::active", lambda *_: self.go.set_label("Move to…" if self.move.get_active() else "Copy to…"))
            for row in (self.keep, self.dedupe, self.move, self.fit):
                options.add(row)

            self.plan_group = Adw.PreferencesGroup(title="Plan")
            self.extra_group = Adw.PreferencesGroup(title="Check these")
            body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=18, margin_bottom=18,
                           margin_start=12, margin_end=12)
            for child in (options, self.plan_group, self.extra_group):
                body.append(child)

            self.stack = Gtk.Stack(vexpand=True)
            self.stack.add_named(empty, "empty")
            self.stack.add_named(Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,
                                                    child=Adw.Clamp(maximum_size=640, child=body)), "plan")
            self.progress = Gtk.ProgressBar(visible=False, css_classes=["osd"])
            view = Adw.ToolbarView(content=self.stack)
            view.add_top_bar(header)
            view.add_top_bar(self.progress)
            self.toasts = Adw.ToastOverlay(child=view)
            self.set_content(self.toasts)

        def toast(self, text):
            self.toasts.add_toast(Adw.Toast(title=text, use_markup=False, timeout=6))

        def set_busy(self, busy, text=""):
            self.busy = busy
            self.open_btn.set_sensitive(not busy)
            self.stack.set_sensitive(not busy)
            self.progress.set_visible(busy)
            if text:
                self.title.set_subtitle(text)
            self.go.set_sensitive(not busy and bool(self.jobs()))

        def tick(self, done, total, verb):
            self.progress.set_fraction(done / total)
            self.title.set_subtitle(f"{verb} {done} / {total}")

        def background(self, job, finish):
            def work():
                try:
                    result, error = job(), None
                except Exception as e:
                    result, error = None, e
                GLib.idle_add(finish, result, error)
            threading.Thread(target=work, daemon=True).start()

        def pick(self, title, then):
            def done(dialog, result):
                try:
                    folder = dialog.select_folder_finish(result)
                except GLib.Error:  # cancelled
                    return
                if folder.get_path():
                    then(folder.get_path())
            Gtk.FileDialog(title=title).select_folder(self, None, done)

        def choose_source(self):
            self.pick("Choose wallpaper folder", self.load)

        def load(self, folder):
            self.source, self.images, self.similar = folder, [], []
            self.thumbs.clear()
            self.move.set_active(False)
            self.render()
            self.set_busy(True, "Reading…")

            def job():
                images = scan(folder, lambda d, t: GLib.idle_add(self.tick, d, t, "Reading"))
                return images, lookalikes(images)

            def finish(result, error):
                if error:
                    self.toast(f"Could not read that folder: {error}")
                else:
                    self.images, self.similar = result
                    if not self.images:
                        self.toast("No images in that folder.")
                self.render()
                self.set_busy(False, self.summary())
                if shot:
                    GLib.timeout_add(800, self.shoot)
            self.background(job, finish)

        def summary(self):
            bad = sum(not i.size for i in self.images)
            dup = sum(i.duplicate for i in self.images)
            return (f"{len(self.images)} image{'s' * (len(self.images) != 1)}"
                    + (f" · {dup} duplicate{'s' * (dup != 1)}" if dup else "") + (f" · {bad} unreadable" if bad else ""))

        def jobs(self):
            screen = (self.width.get_value(), self.height.get_value()) if self.fit.get_enable_expansion() else None
            return plan(self.images, self.keep.get_active(), self.dedupe.get_active(), screen)

        def thumbnail(self, image):
            """A 16:9 cover crop for a plan row, decoded once, after the window has drawn."""
            picture = Gtk.Image(pixel_size=64, css_classes=["shelf-thumb"], overflow=Gtk.Overflow.HIDDEN,
                                valign=Gtk.Align.CENTER)

            def load():
                if image.path not in self.thumbs:
                    try:
                        big = GdkPixbuf.Pixbuf.new_from_file_at_scale(image.path, 320, 320, True)
                        big = big.apply_embedded_orientation()
                        scale = max(128 / big.get_width(), 72 / big.get_height())
                        w, h = max(128, round(big.get_width() * scale)), max(72, round(big.get_height() * scale))
                        cover = big.scale_simple(w, h, GdkPixbuf.InterpType.BILINEAR)
                        crop = cover.new_subpixbuf((w - 128) // 2, (h - 72) // 2, 128, 72)
                        self.thumbs[image.path] = Gdk.Texture.new_for_pixbuf(crop)
                    except GLib.Error:
                        self.thumbs[image.path] = None
                picture.set_from_paintable(self.thumbs[image.path])
                return False
            GLib.idle_add(load)
            return picture

        def group_row(self, title, members):
            """An expander whose thumbnails are only loaded once it is opened."""
            row = Adw.ExpanderRow(title=GLib.markup_escape_text(title))
            row.add_suffix(Gtk.Label(label=str(len(members)), css_classes=["dim-label", "numeric"]))
            row.add_prefix(self.thumbnail(members[0]))
            flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, max_children_per_line=4,
                               row_spacing=8, column_spacing=8, margin_top=8, margin_bottom=8,
                               margin_start=8, margin_end=8)
            row.add_row(Gtk.ListBoxRow(child=flow, activatable=False))

            def fill(*_):
                if not row.get_expanded() or flow.get_first_child():
                    return
                # ponytail: first 200 thumbnails, loaded on the main loop one per idle
                queue = iter(members[:200])

                def step():
                    image = next(queue, None)
                    if image is None:
                        return False
                    picture = Gtk.Picture(content_fit=Gtk.ContentFit.CONTAIN, height_request=90)
                    try:
                        thumb = GdkPixbuf.Pixbuf.new_from_file_at_scale(image.path, 280, 180, True)
                        picture.set_paintable(Gdk.Texture.new_for_pixbuf(thumb.apply_embedded_orientation()))
                    except GLib.Error:
                        pass
                    size = f" {image.size[0]}×{image.size[1]}" if image.size else ""
                    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, tooltip_text=image.label + size)
                    box.append(picture)
                    box.append(Gtk.Label(label=image.name, ellipsize=3, max_width_chars=14, css_classes=["caption"]))
                    flow.append(box)
                    return True
                GLib.idle_add(step)
            row.connect("notify::expanded", fill)
            return row

        def render(self):
            for group, row in self.rows:
                group.remove(row)
            self.rows = []
            folders = defaultdict(list)
            for image, parts in self.jobs():
                folders[" / ".join(parts)].append(image)
            entries = [(self.plan_group, title, members) for title, members in sorted(folders.items())]
            duplicates = [i for i in self.images if i.duplicate]
            if duplicates:
                entries.append((self.extra_group, "Exact duplicates", duplicates))
            entries += [(self.extra_group, f"Look-alikes {n}", g) for n, g in enumerate(self.similar, 1)]
            for group, title, members in entries:
                row = self.group_row(title, members)
                group.add(row)
                self.rows.append((group, row))
            self.plan_group.set_description("" if folders else "Nothing matches these options.")
            self.extra_group.set_visible(bool(duplicates or self.similar))
            self.stack.set_visible_child_name("plan" if self.images else "empty")
            self.go.set_sensitive(not self.busy and bool(folders))

        def start(self):
            jobs, move = self.jobs(), self.move.get_active()
            if not move:
                return self.pick("Copy into", lambda t: self.run(jobs, t, False))
            dialog = Adw.AlertDialog(heading=f"Move {len(jobs)} images?",
                                     body="Each original is deleted once its copy is verified.")
            dialog.add_response("cancel", "Cancel")
            dialog.add_response("move", "Choose destination")
            dialog.set_response_appearance("move", Adw.ResponseAppearance.DESTRUCTIVE)
            dialog.connect("response", lambda _, r: r == "move" and self.pick("Move into", lambda t: self.run(jobs, t, True)))
            dialog.present(self)

        def run(self, jobs, target, move):
            try:
                out = output_folder(self.source, target)
            except ValueError as e:
                return self.toast(str(e))
            self.set_busy(True, "Working…")

            def job():
                return transfer(jobs, out, move, lambda d: GLib.idle_add(self.tick, d, len(jobs), "Working"))

            def finish(result, error):
                if error:
                    self.toast(f"Something went wrong: {error}")
                else:
                    written, skipped, moved, failed = result
                    gone = set(moved)
                    self.images = [i for i in self.images if i not in gone]
                    self.similar = lookalikes(self.images)
                    self.toast(f"{written} copied, {skipped} already there"
                               + (f", {len(moved)} originals removed" if move else "")
                               + (f", {len(failed)} failed: {', '.join(i.name for i in failed[:3])}" if failed else ""))
                self.render()
                self.set_busy(False, self.summary())
            self.background(job, finish)

        def shoot(self):
            paintable = Gtk.WidgetPaintable.new(self)
            snap = Gtk.Snapshot()
            paintable.snapshot(snap, self.get_width(), self.get_height())
            self.get_native().get_renderer().render_texture(snap.to_node(), None).save_to_png(shot)
            self.get_application().quit()

    class App(Adw.Application):
        def __init__(self):
            super().__init__(application_id=APP_ID,
                             # no session bus on Windows to be unique on
                             flags=Gio.ApplicationFlags.NON_UNIQUE if shot or DEMO or os.name == "nt" else Gio.ApplicationFlags.DEFAULT_FLAGS)
            for name, run in (("website", lambda: Gio.AppInfo.launch_default_for_uri(WEBSITE, None)),
                              ("about", self.about)):
                action = Gio.SimpleAction(name=name)
                action.connect("activate", lambda *_, run=run: run())
                self.add_action(action)

        def about(self):
            Adw.AboutDialog(application_name="Wallshelf", application_icon=APP_ID, version=VERSION,
                            website=WEBSITE, issue_url="https://github.com/Haloman363/wallshelf/issues",
                            developer_name="Haloman363",
                            license_type=Gtk.License.MIT_X11).present(self.props.active_window)

        def do_activate(self):
            Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.PREFER_DARK)
            # the icon sits next to this file in the AppImage and in data/ in a checkout
            here = os.path.dirname(os.path.abspath(__file__))
            theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
            theme.add_search_path(here)
            theme.add_search_path(os.path.join(here, "data"))
            Gtk.Window.set_default_icon_name(APP_ID)
            css = Gtk.CssProvider()
            css.load_from_string(CSS)
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            window = self.props.active_window
            if not window:
                window = Window(self)
                if folder:
                    window.load(folder)
                elif shot:
                    GLib.timeout_add(1500, window.shoot)
            window.present()

    return App().run(sys.argv[:1])


def main():
    args = sys.argv[1:]
    shot = None
    if "--shot" in args:  # --shot out.png: save a window screenshot once loaded, then quit
        i = args.index("--shot")
        shot = os.path.abspath(args[i + 1])
        del args[i:i + 2]
    folders = [a for a in args if not a.startswith("--")]
    folder = os.path.abspath(folders[0]) if folders else None
    if folder and not os.path.isdir(folder):
        sys.exit(f"wallshelf: {folder} is not a folder")
    if "--list" in args:
        if not folder:
            sys.exit("usage: wallshelf.py --list <folder>")
        for image, parts in plan(scan(folder)):
            print(f"{'/'.join(parts)}\t{image.label}")
        return 0
    if DEMO and not folder:
        folder = demo_folder()
    return run_gui(folder, shot)


if __name__ == "__main__":
    sys.exit(main())
