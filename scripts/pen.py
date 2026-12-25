"""Deterministic TrueType contour variation in em space, independent of layout."""
from functools import lru_cache
import math
import random

from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
import numpy as np
from reportlab.pdfbase import pdfmetrics


class Outline(BasePen):
    """Collect unhinted paths, including composites and implied quadratic points."""

    def __init__(self, glyphs, units):
        super().__init__(glyphs)
        self.units = units
        self.points = []
        self.commands = []

    def _moveTo(self, p):
        self.points.append(p)
        self.commands.append("M")

    def _lineTo(self, p):
        # Long straight stems also need interior control points to bend.
        start = self.points[-1]
        n = max(1, math.ceil(math.dist(start, p) / (0.115 * self.units)))
        for j in range(1, n + 1):
            self.points.append(tuple(a + (b - a) * j / n for a, b in zip(start, p)))
            self.commands.append("L")

    def _curveToOne(self, p1, p2, p3):
        self.points.extend([p1, p2, p3])
        self.commands.append("C")

    def _closePath(self):
        self.commands.append("Z")


class Pen:
    def __init__(self, args, chars):
        self.traces = None
        if args.strokes:
            from trajectory import Trajectories
            self.traces = Trajectories(args, chars)
        self.rng = random.Random(args.seed + 17011)
        self.variation = args.variation / 100
        self.pressure = args.pressure / 100
        self.fonts = {}
        self.outline = lru_cache(maxsize=768)(self._outline)

    def _outline(self, face, char):
        if face not in self.fonts:
            self.fonts[face] = TTFont(pdfmetrics.getFont(face).face.filename, lazy=True)
        font = self.fonts[face]
        glyphs = font.getGlyphSet()
        gid = pdfmetrics.getFont(face).face.charToGlyph[ord(char)]
        pen = Outline(glyphs, font["head"].unitsPerEm)
        glyphs[font.getGlyphName(gid)].draw(pen)
        return pen.commands, np.array(pen.points, dtype=float).reshape(-1, 2) / pen.units

    def close(self):
        if self.traces:
            print("Trajectories:", self.traces.stats)
        self.outline.cache_clear()
        for font in self.fonts.values():
            font.close()

    def warp(self, points, strength, lean):
        # A single smooth field acts on all contours, including enclosed counters.
        # Coarse terms shift radicals. Smaller terms deform individual turns.
        x, y = points.T
        a, b, c, d, e, f = [self.rng.random() * math.tau for _ in range(6)]
        dx = (lean * (y - .38) + .032 * np.sin(6*x + a) + .021 * np.sin(8*y + b)
              + .008 * np.sin(14*x + 9*y + e))
        dy = (.031 * np.sin(6*y + c) + .025 * np.sin(7*x + d)
              + .008 * np.sin(13*y - 10*x + f))
        return points + strength * np.column_stack((dx, dy))

    def draw(self, canvas, face, char, left, mag, rgb, weight, phase, index, grid):
        # Keep punctuation, measurements and Latin text as native PDF text.
        if not ('㐀' <= char <= '鿿' or '豈' <= char <= '﫿' or 0x20000 <= ord(char) <= 0x323AF):
            return False
        beat = math.sin(phase + index * .79)
        lean = .065 * math.cos(phase + index * .53) + self.rng.uniform(-.054, .054)
        force = .5 + .28 * beat + self.rng.uniform(-.22, .22)
        thickness = weight + mag * self.pressure * (.001 + .014 * force)
        tone = [max(0, min(1, v + (.070 - .114 * force) * self.pressure)) for v in rgb]
        strength = self.variation * (.72 if grid else 1)
        if self.traces and char in self.traces.data:
            self.traces.draw(canvas, char, mag, tone, weight, force, strength, self.pressure, lean, grid)
            canvas.drawString(left, 0, char, mode=3)
            return True
        commands, points = self.outline(face, char)
        if not commands or not len(points):
            return False
        coords = self.warp(points, strength, lean) * mag
        coords[:, 0] += left
        it = iter(coords.tolist())
        path = canvas.beginPath()
        for cmd in commands:
            if cmd == "M":
                path.moveTo(*next(it))
            elif cmd == "L":
                path.lineTo(*next(it))
            elif cmd == "C":
                path.curveTo(*next(it), *next(it), *next(it))
            else:
                path.close()
        canvas.setFillColorRGB(*tone)
        canvas.setStrokeColorRGB(*tone)
        canvas.setLineWidth(thickness)
        canvas.drawPath(path, fill=1, stroke=int(thickness > 0), fillMode=1)
        # Preserve original searchable Unicode at the same position.
        canvas.drawString(left, 0, char, mode=3)
        return True
