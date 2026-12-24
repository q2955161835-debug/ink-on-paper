# Ink on Paper · 纸上行书

[![License: MIT](https://img.shields.io/badge/License-MIT-28785c.svg)](LICENSE)

把一段中文或中英混排的文字排成可打印的手写风格 PDF。可以交给支持 `SKILL.md` 的 AI 助手调用，也可以直接用 Python 运行。排版在本地完成，无需模型密钥。

> 用自然行书把这段文字写在一张 A4 横线纸上。黑色墨水，凌乱度 55，清晰打印。保留所有数字和单位，再给我一张预览图。

![四种字迹、三档凌乱度与四种打印质感对照](examples/specimen.jpg)

## 快速开始

准备 Python 3.10 或更新版本，在项目目录运行以下命令。建议使用虚拟环境。

```sh
python -m pip install -r requirements.txt
python scripts/handwrite.py examples/note.txt -o note.pdf --one-page --preview preview
```

打开 `note.pdf` 或 `preview/note-001.png`。换成自己的 UTF-8 文本即可。输入保留硬换行，长段落会自动折行。用 `-` 代替输入文件名可以从标准输入读取。

在兼容的 AI 客户端中，将本项目放入技能目录下的 `ink-on-paper/`，确保 [SKILL.md](SKILL.md)、`agents/`、`scripts/` 和 `requirements.txt` 在同一层。也可以让能运行 Python 的助手直接阅读 [SKILL.md](SKILL.md) 并运行脚本。

## 挑一支笔

| 想要的效果 | 参数 |
| --- | --- |
| 工整的方格笔记 | `--style neat --mess 12 --paper grid --ink navy` |
| 自然行书 | `--style running --mess 55 --paper ruled --ink black` |
| 米色点阵随手记 | `--style casual --mess 65 --paper dots --stock cream --ink blue` |
| 草写速记 | `--style cursive --mess 82 --paper plain --ink pencil` |

`--mess` 取 0 到 100，联动字形大小、倾斜、字距、墨色与基线。相同输入、字体、环境及参数下，固定 `--seed 2981` 可复现排版。更换种子生成另一版。字形来自字体，重复的字有相同的基础轮廓。方格纸每个字符占一格，英文较多建议用横线纸。

## 纸张与打印

- A4、A5 和美式信纸可用 `--page A4|A5|Letter` 选择。纸色支持 `white`、`cream`、`cool`。笔色还支持 `red` 或 `--ink '#203060'`。
- 默认输出矢量文字。激光碳粉、喷墨晕染、灰度复印分别用 `--finish laser`、`--finish inkjet`、`--finish copy`，这三种模式按页栅格化。用 `--intensity 65` 控制强度，用 `--dpi 300` 控制分辨率。质感为视觉模拟，实际打印效果受纸张和设备影响。
- 长文自动分页。指定 `--one-page` 时每次缩小 0.25 磅，默认最低 12 磅。仍放不下时提示错误并保留旧 PDF。通过 `--size`、`--min-size`、`--margin`、`--leading`、`--spacing`、`--weight` 调整字号、最小字号、页边距、行距、字距和笔画加粗。
- 只处理纯文本。公式请传入可显示的字符，如 `m²` 和 `BOD₅`。复杂数学排版、签名复刻及从照片学习个人笔迹均不在功能范围内。

```sh
python scripts/handwrite.py examples/note.txt -o journal.pdf --page A5 --style casual --paper dots --stock cream --ink navy --finish inkjet --mess 65 --seed 42
python scripts/handwrite.py --help
```

## 字体与离线使用

首次按需下载并校验字体，缓存到 `~/.cache/ink-on-paper`，不上传正文。可用 `--cache DIR` 或环境变量 `INK_ON_PAPER_CACHE` 更改目录。字体源文件未打包进仓库。字体来源与许可见 [志莽行书](https://github.com/google/fonts/tree/main/ofl/zhimangxing)、[龙藏](https://github.com/google/fonts/tree/main/ofl/longcang)、[刘建毛草](https://github.com/google/fonts/tree/main/ofl/liujianmaocao) 和 [霞鹜文楷](https://github.com/lxgw/LxgwWenKai)。

```sh
python scripts/handwrite.py --prefetch
python scripts/handwrite.py examples/note.txt --offline -o offline.pdf
python -m unittest discover -s tests -v
```

无法联网或上游文件更新导致校验失败时，使用自己的可嵌入 TrueType 字体并传入 `--offline --font my.ttf --fallback extra.ttf --no-fallback`。可重复指定补字字体。默认优先使用选定字迹，遇到缺字时自动尝试文楷，仍缺字则报告对应字符和码位。

## 开源许可

本项目的原创代码、技能指令、文档、测试和示例采用 [MIT 许可证](LICENSE)。你可以自由使用、修改、分发、商用或集成到闭源产品中。分发本项目的副本或实质性部分时，请保留原版权声明和许可声明。

四款预设字体均采用 SIL 开放字体许可证 1.1，详见 [志莽行书](https://github.com/google/fonts/blob/main/ofl/zhimangxing/OFL.txt)、[龙藏](https://github.com/google/fonts/blob/main/ofl/longcang/OFL.txt)、[刘建毛草](https://github.com/google/fonts/blob/main/ofl/liujianmaocao/OFL.txt) 和 [霞鹜文楷](https://github.com/lxgw/LxgwWenKai/blob/main/OFL.txt) 的授权文件。第三方依赖和自备字体各自遵循其原有许可。
