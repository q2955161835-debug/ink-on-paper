"""Run with python -m unittest discover -s tests after --prefetch."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pypdfium2 as pdf
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = Path(os.environ.get("HANDWRITE_SCRIPT", ROOT / "scripts" / "handwrite.py"))


class Example(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "note.pdf"

    def run_note(self, text, *args, ok=True):
        p = subprocess.run(
            [sys.executable, str(SCRIPT), "-", "--offline", "-o", str(self.out), *args],
            cwd=self.root,
            check=False,
            input=text.encode("utf-8"),
            capture_output=True,
        )
        self.assertEqual(p.returncode == 0, ok, p.stderr.decode())
        return p

    def test_seed(self):
        text = "雨停之后，风又吹了起来。"
        self.run_note(text)
        first = self.out.read_bytes()
        self.run_note(text)
        self.assertEqual(first, self.out.read_bytes())
        self.run_note(text, "--seed", "18")
        self.assertNotEqual(first, self.out.read_bytes())

    def test_mixed(self):
        self.run_note("① 测量值  2.5 m²  21 ℃\nA5 + BOD₅", "--one-page")
        with pdf.PdfDocument(self.out) as doc:
            self.assertEqual(len(doc), 1)
            self.assertAlmostEqual(doc[0].get_width(), 595.28, delta=0.5)
            page = doc[0]
            textpage = page.get_textpage()
            chars = textpage.get_text_bounded()
            for c in "①测量值2.5m²℃A5+BOD₅":
                self.assertIn(c, chars)

    def test_overflow(self):
        text = "第一行\n" + "中间的内容。\n" * 80 + "末行"
        self.run_note(text, "--paper", "plain")
        with pdf.PdfDocument(self.out) as doc:
            self.assertGreater(len(doc), 1)
            last = doc[len(doc) - 1]
            self.assertIn("末", last.get_textpage().get_text_bounded())
        original = self.out.read_bytes()
        res = self.run_note(text, "--one-page", ok=False)
        self.assertIn(b"pages", res.stderr)
        self.assertEqual(original, self.out.read_bytes())

    def test_shrinking(self):
        self.run_note("有风的下午\n" * 37, "--one-page")
        with pdf.PdfDocument(self.out) as doc:
            self.assertEqual(len(doc), 1)

    def test_glyph_error(self):
        p = self.run_note("甲\U0010fffd乙", ok=False)
        self.assertIn(b"U+10FFFD", p.stderr)
        self.assertFalse(self.out.exists())

    def test_limits(self):
        self.run_note("  ", ok=False)
        self.run_note("文字", "--mess", "101", ok=False)
        self.run_note("文字", "--margin", "nan", ok=False)
        self.run_note("文字", "--cache", str(self.root / "missing"), ok=False)

    def test_finishes(self):
        for style, mode, paper in [
            ("neat", "laser", "grid"),
            ("casual", "inkjet", "dots"),
            ("cursive", "copy", "plain"),
            ("running", "clean", "ruled"),
        ]:
            with self.subTest(mode=mode):
                self.run_note(
                    "河边的半小时。\nThe sky turned blue.",
                    "--page",
                    "A5",
                    "--style",
                    style,
                    "--finish",
                    mode,
                    "--paper",
                    paper,
                    "--dpi",
                    "96",
                    "--preview",
                    "previews",
                    "--mess",
                    "76",
                )
                with Image.open(self.root / "previews" / "note-001.png") as image:
                    self.assertGreater(image.height, 700)
                    self.assertLess(image.convert("L").getextrema()[0], 130)
                with pdf.PdfDocument(self.out) as doc:
                    self.assertEqual(len(doc), 1)
                    self.assertAlmostEqual(doc[0].get_width(), 419.53, delta=0.5)


if __name__ == "__main__":
    unittest.main()
