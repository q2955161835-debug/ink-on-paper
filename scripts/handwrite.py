"""Render UTF-8 text on printable stationery. Python 3.10+."""

from __future__ import annotations

import argparse
import hashlib
import io
import math
import os
import random
import re
import sys
import tempfile
import urllib.request
from pathlib import Path

from reportlab.lib import colors, pagesizes
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

FONTS = {
    "running": ("ZhiMangXing", "644e0cae9b40f0b10ab729a01bd32032e3973bac22be3dccae01bf6ae7fde969"),
    "neat": ("LXGWWenKai", "2d73eea94ad808999d90c0000c239a84a33b09d4bc6ab6c5b8bbf1eda8a7fc8b"),
    "casual": ("LongCang", "e5bf2c3f24ef2327c6f136d8f73e2f9dfdf44896fdbeb35a9515f44777bb91bc"),
    "cursive": (
        "LiuJianMaoCao",
        "cab396b91a5b7c0b4005a35891180d06e6751f5ac261fe680aec65c1ae209033",
    ),
}
INK = {
    "black": "#19191c",
    "blue": "#21468f",
    "navy": "#162d56",
    "red": "#ac2f33",
    "pencil": "#606064",
}
PAGES = {"A4": pagesizes.A4, "A5": pagesizes.A5, "Letter": pagesizes.LETTER}
END = "，。！？；：、）》」』】”’…,.!?:;%)]}"
OPEN = "（《「『【“‘([{"
TOKEN = re.compile(r"[A-Za-z0-9]+(?:[./_'-][A-Za-z0-9]+)*[²³₀-₉]*|.")
DEFAULT_CACHE = Path(os.getenv("INK_ON_PAPER_CACHE", "~/.cache/ink-on-paper")).expanduser()


def font_path(style, cache, offline):
    family, digest = FONTS[style]
    name = family + "-Regular.ttf"
    dst = cache / name
    if dst.is_file() and hashlib.sha256(dst.read_bytes()).hexdigest() == digest:
        return dst
    if offline:
        raise ValueError(f"Missing or invalid cached {name}. Supply --font or prefetch online.")
    repo = (
        "lxgw/LxgwWenKai/main/fonts/TTF"
        if style == "neat"
        else "google/fonts/main/ofl/" + family.lower()
    )
    url = f"https://raw.githubusercontent.com/{repo}/{name}"
    print(f"Fetching {name}", file=sys.stderr)
    with urllib.request.urlopen(url, timeout=45) as response:
        data = response.read(32 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Font checksum changed: {url}. Use a trusted local --font.")
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as stream:
        stream.write(data)
    os.replace(stream.name, dst)
    return dst


def fonts_for(text, args):
    """Resolve coverage before drawing. Never silently print a missing-glyph box."""
    mapping = {}
    missing = set(text) - {"\n"}
    choices = [args.font or args.style, *args.fallback]
    if not args.no_fallback and (args.font or args.style != "neat"):
        choices.append("neat")
    for n, choice in enumerate(choices):
        if not missing:
            break
        path = choice if isinstance(choice, Path) else font_path(choice, args.cache, args.offline)
        if not path.is_file():
            raise ValueError(f"Font file not found: {path}")
        key = f"Hand{n}"
        font = TTFont(key, str(path.resolve()))
        pdfmetrics.registerFont(font)
        covered = {ch for ch in missing if font.face.charToGlyph.get(ord(ch))}
        mapping.update(dict.fromkeys(covered, key))
        missing -= covered
    if missing:
        chars = " ".join(f"{c!r} U+{ord(c):04X}" for c in sorted(missing)[:15])
        raise ValueError(f"Missing glyphs: {chars}. Add --fallback path/to/font.ttf.")
    return mapping


def width(ch, face, square):
    if square:
        return 1
    if ch == " ":
        return 0.37
    if ch in "，。、；：！？":
        return 0.64
    advance = pdfmetrics.stringWidth(ch, face, 1)
    return max(0.24, advance * 1.07 + 0.045) if ch.isascii() else max(0.45, advance, 0.97)


def wrap(text, faces, size, limit, args):
    """Keep hard line breaks, Western tokens and attached punctuation together."""
    rng = random.Random(args.seed)
    square = args.paper == "grid"

    def glyph(ch):
        variation = 0 if square else rng.uniform(-0.15, 0.15) * args.mess / 100
        advance = width(ch, faces[ch], square)
        if not square and not args.classic and ch in "“”‘’":
            advance = max(.42, pdfmetrics.stringWidth(ch, faces[ch], 1) + .12)
        return ch, size * args.spacing * advance * (1 + variation)

    for para in text.split("\n"):
        tokens = []
        for token in TOKEN.findall(para):
            chunk = [glyph(c) for c in token]
            if tokens and (token[0] in END or tokens[-1][-1][0] in OPEN):
                tokens[-1].extend(chunk)
            else:
                tokens.append(chunk)
        # Keep units intact even when rebalancing a short paragraph ending.
        row, used = [], 0
        previous = None
        for chunk in tokens:
            total = sum(a for _, a in chunk)
            for unit in [chunk] if total <= limit else [[item] for item in chunk]:
                span = sum(a for _, a in unit)
                if used + span > limit + 0.0001 and row:
                    if previous:
                        yield [g for group in previous for g in group]
                    previous, row, used = row, [], 0
                    if unit[0][0] == " ":
                        continue
                row.append(unit)
                used += span
        if previous:
            if row and not square and not args.classic:
                while len(previous) > 4 and used < 3.2 * size:
                    width_last = sum(a for _, a in previous[-1])
                    if used + width_last > limit or previous[-1][0][0].isspace():
                        break
                    row.insert(0, previous.pop())
                    used += width_last
            yield [g for group in previous for g in group]
        if row or not tokens:
            yield [g for group in row for g in group]


def layout(text, faces, args):
    w, h = PAGES[args.page]
    m = args.margin * mm
    usable = w - 2 * m
    minimum = min(args.size, args.min_size)
    size = args.size
    while True:
        pitch = size * args.leading if args.paper != "grid" else size * args.spacing
        if usable < 4 * size or h - 2 * m < pitch:
            raise ValueError("Margins or font size leave too little writing area.")
        count = int((h - 2 * m) / pitch)
        rows = list(
            wrap(text, faces, size, usable - (0 if args.paper == "grid" else size * 0.48), args)
        )
        pages = [rows[j : j + count] for j in range(0, len(rows), count)]
        if not args.one_page or len(pages) == 1:
            return (w, h, m, size, pitch, count), pages
        if size <= minimum:
            raise ValueError(
                f"Text needs {len(pages)} pages at {size:g} pt. "
                "Allow pagination or adjust --min-size, --margin or --leading."
            )
        size = max(minimum, size - 0.25)


def stationery(c, params, args):
    w, h, m, _size, pitch, count = params
    if args.stock != "white":
        c.setFillColor(colors.HexColor({"cream": "#fff9e9", "cool": "#f3f8fb"}[args.stock]))
        c.rect(0, 0, w, h, fill=1, stroke=0)
    if args.paper == "plain":
        return
    c.setLineWidth(0.36)
    c.setStrokeColor(colors.HexColor("#9099a5" if args.paper == "ruled" else "#abc2cb"))
    c.setFillColor(colors.HexColor("#b0bdc9"))
    cols = int((w - 2 * m) / pitch)
    if args.paper == "dots":
        for i in range(count + 1):
            for k in range(cols + 1):
                c.circle(m + k * pitch, h - m - i * pitch, 0.62, fill=1, stroke=0)
        return
    if args.paper == "grid":
        for k in range(cols + 1):
            c.line(m + k * pitch, h - m, m + k * pitch, h - m - count * pitch)
    for i in range(0 if args.paper == "grid" else 1, count + 1):
        y = h - m - i * pitch
        c.line(m, y, m + cols * pitch if args.paper == "grid" else w - m, y)


def punctuation_center(face, ch):
    from fontTools.pens.boundsPen import ControlBoundsPen
    from fontTools.ttLib import TTFont as SourceFont

    source = pdfmetrics.getFont(face).face
    if not hasattr(source, "ink_centers"):
        source.ink_centers = {}
        with SourceFont(source.filename, lazy=True) as font:
            glyphs = font.getGlyphSet()
            for mark in "，。、；：！？":
                gid = source.charToGlyph.get(ord(mark))
                if gid:
                    bounds = ControlBoundsPen(glyphs)
                    glyphs[font.getGlyphName(gid)].draw(bounds)
                    if bounds.bounds:
                        x0, _, x1, _ = bounds.bounds
                        source.ink_centers[mark] = (x0 + x1) / (2 * font["head"].unitsPerEm)
    return source.ink_centers.get(ch, .25)


def vector_doc(params, pages, faces, args):
    if not (args.variation or args.pressure or args.strokes):
        return draw_pages(params, pages, faces, args, None)
    from pen import Pen

    pen = Pen(args, faces)
    try:
        return draw_pages(params, pages, faces, args, pen)
    finally:
        pen.close()


def draw_pages(params, pages, faces, args, pen):
    w, h, m, size, pitch, _ = params
    buf = io.BytesIO()
    c = Canvas(buf, pagesize=(w, h), invariant=1, pageCompression=1)
    c.setTitle("Ink on Paper")
    rng = random.Random(args.seed + 907)
    u = rng.uniform
    base = colors.HexColor(INK.get(args.ink, args.ink)).rgb()
    grid = args.paper == "grid"
    t = args.mess / 100
    for rows in pages:
        stationery(c, params, args)
        for i, row in enumerate(rows):
            line = h - m - (i + 1) * pitch
            x = m if grid else m + size * (0.2 + t * u(-0.13, 0.13))
            phase, slope = u(0, math.tau), u(-0.075, 0.075)
            if pen and pen.traces:
                pen.traces.previous = None
            for j, (ch, step) in enumerate(row):
                if pen and pen.traces and ch not in pen.traces.data:
                    pen.traces.previous = None
                if ch == " ":
                    x += step
                    continue
                face = faces[ch]
                a = t * (0.42 if ch.isascii() else 1) * (0.68 if grid else 1)
                drift = 0.085 * math.sin(0.52 * j + phase) + slope * (j / len(row) - 0.5)
                y = line + pitch * 0.24 + size * a * (drift + u(-0.092, 0.092))
                mag = size * (0.80 if grid else 0.945) * (1 + a * u(-0.155, 0.125))
                angle = a * u(-9.8, 9.1)
                stretch = (1 + a * u(-0.135, 0.095)) * (1.10 if ch.isascii() else 1)
                delta = t * u(-0.05, 0.095)
                rgb = [min(1, max(0, v + delta)) for v in base]
                c.saveState()
                c.translate(x + step / 2, y)
                c.rotate(angle)
                c.scale(stretch, 1)
                c.setFillColorRGB(*rgb)
                c.setStrokeColorRGB(*rgb)
                weight = args.weight * size * 0.018 * (1 + a * u(-0.42, 0.42))
                c.setLineWidth(max(0.01, weight))
                c.setLineJoin(1)
                if args.strokes and ch in "，。；：！？、":
                    mag *= .72
                c.setFont(face, mag)
                left = -pdfmetrics.stringWidth(ch, face, mag) / 2
                if not grid and ch in "，。、；：！？":
                    if args.classic:
                        if ch not in "！？":
                            left = -0.24 * mag
                    else:
                        # Some faces use centered glyphs and others use a left bearing.
                        left = -punctuation_center(face, ch) * mag
                if not pen or not pen.draw(c, face, ch, left, mag, rgb, weight, phase, j, grid):
                    c.drawString(left, 0, ch, mode=2 if args.weight else 0)
                c.restoreState()
                x += step
        c.showPage()
    c.save()
    return buf.getvalue()


def print_pass(page, dpi, args, index):
    """Simulate toner, ink spread or a second-generation photocopy at output DPI."""
    import numpy as np
    from PIL import Image, ImageFilter

    bitmap = page.render(scale=dpi / 72)
    image = bitmap.to_pil().convert("RGB")
    bitmap.close()
    if args.finish == "clean":
        return image
    rng = np.random.default_rng((args.seed + index) % 2**64)
    amount = args.intensity / 100
    if args.finish == "inkjet":
        expanded = image.filter(ImageFilter.MinFilter(3))
        image = Image.blend(image, expanded, 0.34 * amount)
        image = image.filter(ImageFilter.GaussianBlur(0.56 * dpi / 300 * amount))
    elif args.finish == "copy":
        image = image.convert("L").filter(ImageFilter.GaussianBlur(0.71 * dpi / 300 * amount))
    # Work in strips to bound the noise buffers on high-resolution pages.
    for y in range(0, image.height, 128):
        tile = image.crop((0, y, image.width, min(y + 128, image.height)))
        pixels = np.asarray(tile, dtype=np.float32)
        shape = pixels.shape[:2] + ((1,) if pixels.ndim == 3 else ())
        grain = rng.standard_normal(shape, dtype=np.float32)
        if args.finish == "laser":
            pixels += amount * (255 - pixels) * (0.047 * grain + 0.48 * (grain > 2.22))
        elif args.finish == "inkjet":
            pixels += amount * (255 - pixels) * (0.05 * grain + 0.032)
        else:
            shade = 3 + 1.6 * np.sin(np.arange(y, y + tile.height)[:, None] * 0.037 * 300 / dpi)
            pixels += amount * ((pixels - 140) * 0.095 - 14 - shade + grain * 6.8)
        image.paste(Image.fromarray(np.clip(pixels, 0, 255).astype("uint8")), (0, y))
    return image


def render(data, params, args, out):
    if args.finish == "clean" and not args.preview:
        out.write_bytes(data)
        return
    import pypdfium2 as pdfium

    w, h = params[:2]
    with pdfium.PdfDocument(data) as doc:
        if args.finish == "clean":
            out.write_bytes(data)
        else:
            c = Canvas(str(out), pagesize=(w, h), invariant=1, pageCompression=1)
            c.setTitle("Ink on Paper")
        for i in range(len(doc)):
            page = doc[i]
            img = print_pass(page, args.dpi, args, i)
            page.close()
            if args.finish != "clean":
                c.drawImage(ImageReader(img), 0, 0, width=w, height=h)
                c.showPage()
            if args.preview:
                args.preview.mkdir(parents=True, exist_ok=True)
                png = args.preview / f"{args.output.stem}-{i + 1:03d}.png"
                img.save(png, dpi=(args.dpi, args.dpi))
        if args.finish != "clean":
            c.save()


def parse(argv=None):
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter
    )
    p.add_argument("input", nargs="?", type=Path, help="UTF-8 text file, or - for stdin")
    p.add_argument("-o", "--output", type=Path, default=Path("handwriting.pdf"))
    p.add_argument("--style", choices=FONTS, default="running")
    p.add_argument("--font", type=Path, help="Override style with a local TrueType font")
    p.add_argument(
        "--fallback",
        type=Path,
        action="append",
        default=[],
        help="Additional TrueType font, repeatable",
    )
    p.add_argument("--no-fallback", action="store_true", help="Disable automatic WenKai fallback")
    p.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    p.add_argument("--offline", action="store_true", help="Forbid all font downloads")
    p.add_argument("--prefetch", action="store_true", help="Cache all four fonts and exit")
    p.add_argument("--mess", type=float, default=55, help="Handwriting irregularity, 0 to 100")
    p.add_argument("--strokes", action="store_true", help="Draw ordered Hanzi pen trajectories")
    p.add_argument("--join", type=float, help="Link nearby strokes 0..100 (implies --strokes)")
    p.add_argument("--dry", type=float, help="Directional dry brush 0..100 (implies --strokes)")
    p.add_argument("--trace-file", type=Path, help="Local JSON traces instead of standard data")
    p.add_argument("--classic", action="store_true", help="Use original outlines and line breaks")
    p.add_argument("--variation", type=float, help="Hanzi contour variation 0..100 (default: mess)")
    p.add_argument("--pressure", type=float, help="Pen weight and tone changes 0..100 (default: mess)")
    p.add_argument("--seed", type=int, default=2981)
    p.add_argument("--page", choices=PAGES, default="A4")
    p.add_argument("--paper", choices=["plain", "ruled", "grid", "dots"], default="ruled")
    p.add_argument("--stock", choices=["white", "cream", "cool"], default="white")
    p.add_argument("--ink", default="black", help="black, blue, navy, red, pencil or #RRGGBB")
    p.add_argument("--weight", type=float, default=0, help="Added pen weight, 0 to 1")
    p.add_argument("--size", type=float, default=17.4, help="Nominal size in points")
    p.add_argument("--min-size", type=float, default=12, help="Lower limit for shrinking")
    p.add_argument("--leading", type=float, default=1.32, help="Line pitch in em, except grid")
    p.add_argument("--spacing", type=float, default=1, help="Character advance multiplier")
    p.add_argument("--margin", type=float, default=12, help="Margin in millimeters")
    p.add_argument("--one-page", action="store_true", help="Shrink to fit or fail, never truncate")
    p.add_argument("--finish", choices=["clean", "laser", "inkjet", "copy"], default="clean")
    p.add_argument("--intensity", type=float, default=65, help="Print texture strength, 0 to 100")
    p.add_argument("--dpi", type=int, default=300, help="Print pass and preview resolution")
    p.add_argument("--preview", type=Path, help="Directory for one PNG per page")
    a = p.parse_args(argv)
    if a.trace_file or a.join is not None or a.dry is not None:
        a.strokes = True
    if a.strokes and a.classic:
        p.error("--classic conflicts with stroke options")
    if a.join is None:
        a.join = dict(neat=0, casual=28, running=45, cursive=70)[a.style] if a.strokes else 0
    if a.dry is None:
        a.dry = 24 if a.strokes else 0
    if a.classic and (a.variation or a.pressure):
        p.error("--classic conflicts with nonzero --variation or --pressure")
    if a.classic:
        a.variation = a.pressure = 0
    if a.variation is None:
        a.variation = a.mess
    if a.pressure is None:
        a.pressure = a.mess
    for k, lo, hi in [
        ("mess", 0, 100),
        ("variation", 0, 100),
        ("pressure", 0, 100),
        ("dry", 0, 100),
        ("join", 0, 100),
        ("weight", 0, 1),
        ("intensity", 0, 100),
        ("size", 8, 48),
        ("min_size", 8, 48),
        ("spacing", 0.9, 1.8),
        ("leading", 1.16, 2.6),
        ("margin", 5, 55),
        ("dpi", 96, 450),
    ]:
        if not lo <= getattr(a, k) <= hi:
            p.error(f"--{k.replace('_', '-')} must be between {lo} and {hi}")
    if a.ink not in INK and not re.fullmatch(r"#[0-9a-fA-F]{6}", a.ink):
        p.error("Use an ink preset or a quoted '#RRGGBB' color.")
    if not a.prefetch and not a.input:
        p.error("Pass a text file, - for stdin or --prefetch.")
    if a.output.suffix.lower() != ".pdf":
        p.error("Output must end in .pdf")
    if a.input and a.input.resolve() == a.output.resolve():
        p.error("Input and output must differ.")
    return a


def main(argv=None):
    args = parse(argv)
    if args.prefetch:
        if args.strokes and not args.trace_file:
            from trajectory import archive
            print(archive(args.cache, args.offline))
        for style in FONTS:
            print(font_path(style, args.cache, args.offline))
        return
    raw = sys.stdin.buffer.read() if str(args.input) == "-" else args.input.read_bytes()
    text = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n").expandtabs(4)
    if not text.strip():
        raise ValueError("Empty input")
    text = text.removesuffix("\n")
    faces = fonts_for(text, args)
    params, pages = layout(text, faces, args)
    data = vector_doc(params, pages, faces, args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        out = Path(tmp) / "document.pdf"
        render(data, params, args, out)
        os.replace(out, args.output)
    print(
        f"{args.output}: {len(pages)} page(s), {params[3]:g} pt, "
        f"{args.style if not args.font else args.font.name}, mess={args.mess:g}, "
        f"variation={args.variation:g}, pressure={args.pressure:g}, seed={args.seed}"
    )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, ImportError) as exc:
        sys.exit(f"ink-on-paper: {exc}")
