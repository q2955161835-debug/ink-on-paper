"""Render the essay and its print samples with the same engine as the CLI."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import os
import subprocess
import sys

import pypdfium2 as pdfium
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent / "scripts" / "handwrite.py"
PEN = """--style cursive --strokes --mess 96 --variation 91 --pressure 89
--join 68 --dry 48 --weight 0.18 --ink black --page A4 --paper ruled
--size 18.7 --leading 1.38 --spacing 0.94 --margin 16 --seed 927""".split()


def render(out, opts, offline, text=None):
    source = str(HERE / "bicycle.txt") if text is None else "-"
    command = [sys.executable, str(ENGINE), source, "-o", str(out), *opts]
    if offline:
        command.append("--offline")
    subprocess.run(command, check=True, input=None if text is None else text.encode("utf-8"))


def essay(folder, offline):
    main = folder / "bicycle.pdf"
    render(main, PEN, offline)
    with pdfium.PdfDocument(main) as doc:
        for n in range(len(doc)):
            page = doc[n]
            bitmap = page.render(scale=2.5)
            bitmap.to_pil().convert("RGB").save(folder / f"bicycle-{n+1}.jpg",
                                                quality=90, subsampling=0)
            bitmap.close()
            page.close()



def samples(folder, offline):
    # Each strip is rendered by the CLI in its own process with the same sentence.
    cases = [
        ("逐笔草写", "横线纸  /  黑色  /  清晰矢量",
         "--style cursive --strokes --mess 96 --variation 91 --pressure 89 --join 68 --dry 48 --weight 0.18"),
        ("逐笔楷书", "方格纸  /  蓝黑  /  激光碳粉",
         "--style neat --strokes --mess 15 --join 15 --dry 12 --paper grid --ink navy --finish laser"),
        ("字体轮廓", "米色点阵纸  /  蓝色  /  喷墨晕染",
         "--style casual --mess 66 --pressure 64 --variation 76 --paper dots --stock cream --ink blue --finish inkjet"),
        ("旧版行书", "白纸  /  黑色  /  灰度复印",
         "--style running --classic --mess 55 --paper plain --finish copy"),
        ("本地轨迹", "浅冷色纸  /  朱红  /  自定义「一」",
         "--style neat --paper plain --stock cool --ink red --mess 0 --pressure 100 --dry 0 --join 0"),
    ]
    target = folder / "bicycle-samples.pdf"
    cache = Path(os.getenv("INK_ON_PAPER_CACHE", "~/.cache/ink-on-paper")).expanduser()
    pdfmetrics.registerFont(TTFont("Note", str(cache / "LXGWWenKai-Regular.ttf")))
    c = Canvas(str(target), pagesize=A4, invariant=1, pageCompression=1)
    c.setTitle("同一句话的五种写法")
    c.setFillColor(HexColor("#1a303d"))
    c.setFont("Note", 26)
    c.drawString(38, 788, "同一句话的五种写法")
    c.setFont("Note", 12)
    c.drawRightString(557, 788, "纸上行书    /    随笔试样")
    c.setStrokeColor(HexColor("#8da7ab"))
    c.line(38, 772, 557, 772)
    with TemporaryDirectory() as temp:
        trace = Path(temp) / "demo.json"
        # Synthetic pressure points for the horizontal stroke, no personal data.
        trace.write_text('{"一":[[[0.08,0.54,0.6],[0.27,0.56,0.18],[0.65,0.47,0.37],'
                         '[0.85,0.44,0.95],[0.91,0.46,0.35]]]}', encoding="utf-8")
        for i, (title, desc, options) in enumerate(cases):
            strip = Path(temp) / f"strip-{i}.pdf"
            opts = options.split() + ["--page", "A5", "--size", "33", "--margin", "12",
                                      "--seed", "927", "--dpi", "216", "--one-page"]
            if title == "本地轨迹":
                opts += ["--trace-file", str(trace)]
            render(strip, opts, offline, "一根黑的，一根白的。")
            top = 738 - 140*i
            c.setFillColor(HexColor("#14665e"))
            c.setFont("Note", 16)
            c.drawString(38, top, f"0{i+1}   {title}")
            c.setFillColor(HexColor("#425561"))
            c.setFont("Note", 12)
            c.drawRightString(557, top, desc)
            with pdfium.PdfDocument(strip) as doc:
                page = doc[0]
                bitmap = page.render(scale=3, crop=(12, page.get_height()-91, 12, 20))
                img = bitmap.to_pil().convert("RGB")
                c.drawImage(ImageReader(img), 38, top-102, 519, 93)
                bitmap.close()
                page.close()
            c.setStrokeColor(HexColor("#cad6d7"))
            c.setLineWidth(.5)
            c.rect(38, top-102, 519, 93, fill=0, stroke=1)
    c.setFont("Note", 11)
    c.drawString(38, 43, "第五行的「一」由示例坐标生成，其余字由字体补齐。所有样本均取自同一篇随笔。")
    c.save()
    with pdfium.PdfDocument(target) as doc:
        page = doc[0]
        bitmap = page.render(scale=2.2)
        bitmap.to_pil().convert("RGB").save(folder / "bicycle-samples.jpg", quality=90, subsampling=0)
        bitmap.close()
        page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--out", type=Path, default=Path("preview"))
    parser.add_argument("--all", action="store_true", help="Also render a photocopy and style comparison")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    essay(args.out, args.offline)
    if args.all:
        render(args.out / "bicycle-copy.pdf",
               PEN + ["--finish", "copy", "--intensity", "43", "--dpi", "300"], args.offline)
        samples(args.out, args.offline)
