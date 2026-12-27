import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wallshelf as ws


class Rules(unittest.TestCase):
    def test_shape_and_tier(self):
        for w, h, shape, tier in ((1920, 1080, "landscape", "1080p"), (1920, 1200, "landscape", "1080p"),
                                  (2560, 1080, "ultrawide", "1080p"), (3440, 1440, "ultrawide", "1440p"),
                                  (5120, 1440, "superwide", "1440p"), (1080, 1920, "portrait", "1080p"),
                                  (3840, 2160, "landscape", "4K"), (5120, 2880, "landscape", "5K"),
                                  (800, 600, "landscape", "small")):
            self.assertEqual((ws.shape(w, h), ws.tier(w, h)), (shape, tier), f"{w}x{h}")

    def test_plan(self):
        images = [ws.Image("", ("a",), "big.png", (3840, 2160)), ws.Image("", (), "dup.png", (3840, 2160), duplicate=True),
                  ws.Image("", (), "small.png", (1280, 720)), ws.Image("", ("a",), "bad.heic")]
        self.assertEqual(len(ws.plan(images)), 3)
        self.assertEqual(len(ws.plan(images, skip_duplicates=False)), 4)
        self.assertEqual([i.name for i, _ in ws.plan(images, screen=(1920, 1080))], ["big.png"])
        self.assertEqual(ws.destination(images[0], keep_folders=False), ("landscape", "4K"))
        self.assertEqual(ws.destination(images[3]), ("_unreadable", "a"))

    def test_lookalikes(self):
        ramp = [100 - i % 9 for i in range(72)]
        self.assertEqual(ws.dhash(ramp), 2 ** 64 - 1)
        self.assertEqual(ws.dhash([5] * 72), 0)
        full = 2 ** 64 - 1
        images = [ws.Image("", (), n, size, h) for n, size, h in (
            ("a", (1920, 1080), full), ("b", (1280, 720), full - 1), ("c", (1920, 1080), 2 ** 32),
            ("flat", (1920, 1080), 0), ("flat2", (1920, 1080), 0), ("tall", (1080, 1920), full))]
        self.assertEqual([[i.name for i in g] for g in ws.lookalikes(images)], [["a", "b"]])


class Files(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.src = os.path.join(self.tmp.name, "walls")
        self.dst = os.path.join(self.tmp.name, "out")
        self.write("a.png", b"one")
        self.write("sub/b.png", b"one")
        self.write("sub/c.jpg", b"three")
        self.write("sub/notes.txt", b"no")

    def write(self, name, data):
        path = os.path.join(self.src, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)

    def images(self):
        images = ws.find(self.src)
        ws.mark_duplicates(images)
        for i in images:
            i.size = (1920, 1080)
        return images

    def test_find_and_duplicates(self):
        self.assertEqual([(i.label, i.duplicate) for i in self.images()],
                         [("a.png", False), ("sub/b.png", True), ("sub/c.jpg", False)])

    def test_copy_never_overwrites(self):
        out = ws.output_folder(self.src, self.dst)
        jobs = ws.plan(self.images())
        self.assertEqual(ws.transfer(jobs, out)[:2], (2, 0))
        self.assertEqual(ws.transfer(jobs, out)[:2], (0, 2))
        self.write("a.png", b"changed")
        self.assertEqual(ws.transfer(ws.plan(self.images()), out)[:2], (2, 1))  # b is no longer a duplicate
        self.assertTrue(os.path.exists(os.path.join(out, "landscape/1080p/a (2).png")))

    def test_move_keeps_duplicates_and_unreadable(self):
        images = self.images()
        next(i for i in images if i.name == "c.jpg").size = None
        written, _, moved, failed = ws.transfer(ws.plan(images), ws.output_folder(self.src, self.dst), move=True)
        self.assertEqual((written, [i.label for i in moved], failed), (2, ["a.png"], []))
        self.assertFalse(os.path.exists(os.path.join(self.src, "a.png")))
        self.assertTrue(os.path.exists(os.path.join(self.src, "sub/b.png")))
        self.assertTrue(os.path.exists(os.path.join(self.src, "sub/c.jpg")))

    def test_overlapping_destination_refused(self):
        inside = os.path.join(self.tmp.name, "Wallshelf", "walls")
        os.makedirs(inside)
        for source, target in ((self.src, self.src), (self.src, os.path.join(self.src, "sub")), (inside, self.tmp.name)):
            with self.assertRaises(ValueError):
                ws.output_folder(source, target)


if __name__ == "__main__":
    unittest.main()
