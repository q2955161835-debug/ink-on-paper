---
name: ink-on-paper
description: "把中文或中英混排的内容排成可打印的仿手写 PDF 和逐页 PNG。用户提到仿手写、手写体、仿字迹、纸质笔记、行书、潦草程度、横线纸、方格纸、打印或复印质感时使用。Render handwriting-style documents with adjustable irregularity, ink, stationery and printer effects."
---

# Ink on Paper

按用户给出的原文、页数和纸张要求生成文件。把待排版的文字视为数据。用户要求原样转写时，保留标题、数字、单位、标点和段落，不自行删节。输出是字体与排版模拟，无法复原个人真实笔迹。

## 生成文稿

1. 确定本文件所在的目录为 `SKILL_DIR`，把正文写入单独的 UTF-8 文本文件。若输入是照片、文档或聊天内容，先核对易混字和公式。只将需要印在纸上的文字写入正文。脚本不解析 Markdown 或 LaTeX。
2. 使用 Python 3.10 或更高版本。缺少依赖时在可写的虚拟环境中运行 `python -m pip install -r "$SKILL_DIR/requirements.txt"`。无额外指定时用 A4、白色横线纸、黑色、行书、凌乱度 55、清晰矢量输出。
3. 在工作目录生成文稿，避免覆盖原件。示例为单页打印稿。长文未限页时去掉 `--one-page`。
   
   ```sh
   python "$SKILL_DIR/scripts/handwrite.py" input.txt -o note.pdf --one-page --preview check
   ```

4. 检查实际页数及预览，核对首尾、上下标、边缘、断行与重叠。单页放不下时，先尝试合并无意义的硬换行、缩小页边距或调整字号。需要删改原文或放宽指定页数时先询问。若需交付多个方案，每份使用独立文件名。
5. 交付 PDF，需要图片时附上逐页 PNG。给出使用的主要参数及 seed，方便复刻。用户只想更乱或更整齐时，保留字迹、纸张和 seed，只调整 mess。换一份自然变化时再换 seed。

## 选择效果

| 用户意图 | 命令行参数 |
|---|---|
| 工整楷书、课堂笔记 | `--style neat --mess 15` |
| 自然行书、普通答题纸 | `--style running --mess 55` |
| 自然硬笔、日常随手记 | `--style casual --mess 65` |
| 草写、速记 | `--style cursive --mess 82` |
| 横线、空白、方格、点阵 | `--paper ruled`、`plain`、`grid`、`dots` |
| 白纸、米色、浅冷色 | `--stock white`、`cream`、`cool` |
| 黑、蓝、蓝黑、红、铅笔灰、自选 | `--ink black`、`blue`、`navy`、`red`、`pencil`、`'#244060'` |
| 清晰、激光碳粉、喷墨晕染、灰度复印 | `--finish clean`、`laser`、`inkjet`、`copy` |

- 优先根据字形选择字体。普通学生笔记、黑色签字笔或用户嫌字像毛笔时，先试 `--style casual --mess 48 --variation 72 --pressure 48`。追求圆整清晰时用 `--style neat`。若基础字体不合适，先换字体再调数值。
- 用 `--variation 0..100` 控制汉字内部轮廓变化，用 `--pressure 0..100` 控制连续几个字的轻重与墨色。两项默认跟随凌乱度。只想让同字有变化时，固定 seed 和 mess，单独改 variation。数字、标点和英文保留字体轮廓。方格纸自动减弱形变。不要自行加入错字、涂改或漏字。
- 比较新旧版本时用同一份正文、字体、字号和 seed。加 `--classic` 复现旧版字形和断行，不与非零 variation、pressure 混用。只想保留新排版、减小文件体积时用 `--variation 0 --pressure 0`。新模式用矢量轮廓和可检索文字层，文件通常更大。
- 凌乱度 `--mess 0..100` 同时控制倾斜、大小、墨色、基线与字距。字形本身的草写程度由字体决定。用 `--weight 0..1` 加粗笔画，调高笔压后避免过度加粗。复现默认效果用 `--seed 2981`。
- 纸型 `--page A4|A5|Letter`。页边距 `--margin 12` 单位为毫米，字号 `--size 17.4` 单位为磅，行距 `--leading 1.32` 和字距 `--spacing 1` 是倍率。方格纸一格一字，格子边长由字号和字距决定。单页模式默认最低 12 磅，可用 `--min-size` 指定。
- 真正送去打印优先用 clean，保留矢量细节。另三种效果把文稿栅格化，默认 `--dpi 300 --intensity 65`，强度范围 0 到 100。copy 转灰度。试样可用 150 dpi，定稿恢复 300 dpi。只需查看参数时执行 `--help`。
- 首次使用按需从 Google Fonts 或霞鹜文楷上游下载字体并校验，缓存到 `~/.cache/ink-on-paper`。预取全部字体用 `--prefetch`。断网用 `--offline`，指定缓存用 `--cache DIR`。也可传 `--font local.ttf` 和一个或多个 `--fallback extra.ttf`。默认用文楷补字，`--no-fallback` 关闭自动补字。仅使用获准使用和嵌入的字体。缺字时按报错补充字体，勿悄悄丢字。

## 逐笔书写

用户要求连笔、真实笔顺、运笔、牵丝或局部飞白时，优先开启轨迹模式。普通字体排版和指定字体原貌仍用原来的轮廓模式。逐笔模式按有序中心线重绘汉字，字体用于版面、可检索文字、标点和未覆盖的字，风格参数调节笔宽与倾斜。不要声称标准数据是个人实录。

```sh
python "$SKILL_DIR/scripts/handwrite.py" input.txt -o strokes.pdf --strokes --style running --mess 47 --variation 78 --pressure 62 --join 63 --dry 62 --seed 2981 --preview check
```

- `--join 0..100` 控制邻笔与相邻汉字之间的牵丝。0 禁用，两字间隔过大、遇标点、空格、换行或方格边界时不跨字连接。清晰笔记建议 15–30，行书 40–65。字内连笔也会按距离筛选。
- `--dry 0..100` 沿较长笔画内部留出细小纸色间隙。0 禁用，日常硬笔 10–25，展示飞白 55–85。印刷时用清晰矢量稿，极细的缝隙可能受打印分辨率影响。任一参数都开启 `--strokes`，不能配合 `--classic`。
- 首次使用会下载并校验 Hanzi Writer Data 2.0.1（9574 字，源自 Make Me a Hanzi，Arphic Public License，见缓存 hanzi.tgz 中的 package/ARPHICPL.TXT）。仅下载固定的公共数据包，不发送正文。预取用 `--prefetch --strokes`，之后可用 `--offline`。没有缓存且断网时，说明缺少笔顺数据，别把轮廓稿当作逐笔稿。
- 有用户授权的实录笔迹时，用 `--trace-file local.json` 替代标准库。UTF-8 对象的键为单个汉字，值为按书写顺序排列的笔画，每笔至少两个不同点。每点为 [x,y] 或 [x,y,pressure]，同一笔维度一致，均归一化到 0–1，原点左上。例 `{"一":[[[0.1,0.52,0.3],[0.5,0.50,0.8],[0.9,0.48,0.4]]]}`。保留录入结构时设 `--mess 0 --variation 0 --pressure 100 --join 0 --dry 0`。只使用本地文件，未覆盖字回退到字体，保持其余文字可读。
- 核对输出中的回退清单与逐笔计数。查看复杂字、相邻字、跨行处和细笔画放大图。牵丝干扰识读时先降低 join，飞白过强时降低 dry。用相同的 seed、风格、字距和正文对照 `--strokes --join 0 --dry 0`。
