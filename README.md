# Ink on Paper · 纸上行书

[![License: MIT](https://img.shields.io/badge/License-MIT-28785c.svg)](LICENSE)

把一段中文或中英混排的文字排成可打印的手写风格 PDF。可以交给支持 `SKILL.md` 的 AI 助手调用，也可以直接用 Python 运行。排版在本地完成，无需模型密钥。

> 用自然行书把这段文字写在一张 A4 横线纸上。黑色墨水，凌乱度 55，清晰打印。保留所有数字和单位，再给我一张预览图。

![柳宗元《江雪》逐笔书写示例，米色横线纸与蓝黑墨水](examples/jiangxue.png)

上图截自逐笔模式生成的 A5 文稿。[查看原始文字](examples/jiangxue.txt) · [查看字体和打印质感对照](examples/specimen.jpg)

**想看长文效果？** [翻阅两页草写随笔](#草写随笔那辆自行车还要不要了) · [比较五种写法](examples/bicycle-samples.jpg)

## 快速开始

准备 Python 3.10 或更新版本，在项目目录运行以下命令。建议使用虚拟环境。

```sh
python -m pip install -r requirements.txt
python scripts/handwrite.py examples/note.txt -o note.pdf --one-page --preview preview
```

打开 `note.pdf` 或 `preview/note-001.png`。换成自己的 UTF-8 文本即可。输入保留硬换行，长段落会自动折行。用 `-` 代替输入文件名可以从标准输入读取。

在兼容的 AI 客户端中，将本项目放入技能目录下的 `ink-on-paper/`，确保 [SKILL.md](SKILL.md)、`agents/`、`scripts/` 和 `requirements.txt` 在同一层。也可以让能运行 Python 的助手直接阅读 [SKILL.md](SKILL.md) 并运行脚本。

## 草写随笔《那辆自行车还要不要了》

> 我说要啊，怎么会不要。他在那头停了一下，说，那你倒是来骑呀。

这篇校园随笔用了两页 A4 横线纸。把凌乱度调到 96，收紧字距，再用 68 的连笔和 48 的飞白模拟赶着写时的笔迹。点击图片可放大看笔画细节。

| 第一页 | 第二页 |
| :---: | :---: |
| [![第一页，修车师傅打来的电话](examples/bicycle-1.jpg)](examples/bicycle-1.jpg) | [![第二页，西门外的修车摊](examples/bicycle-2.jpg)](examples/bicycle-2.jpg) |

[随笔全文](examples/bicycle.txt) · [生成脚本](examples/bicycle.py) · [同一句话的五种写法](examples/bicycle-samples.jpg)

安装依赖后，在仓库根目录运行以下命令。

```sh
python scripts/handwrite.py --prefetch --strokes
python examples/bicycle.py --all --offline
```

在 `preview/` 下打开 `bicycle.pdf` 查看可检索的矢量稿，`bicycle-copy.pdf` 查看 300 dpi 灰度复印稿。两份稿件共用随机种子 927，断行和运笔相同。去掉 `--all` 则只生成矢量稿和逐页预览。

`bicycle-samples.pdf` 把文中同一句话分别排成草写、楷书、字体轮廓、旧版行书和本地轨迹五行，展示横线、方格、点阵、白纸及不同打印质感。本地轨迹的「一」用脚本内的示例坐标绘制。要把同样的草写设置用到自己的文章上，替换下面的输入文件名即可。

```sh
python scripts/handwrite.py examples/bicycle.txt -o essay.pdf --strokes --style cursive --mess 96 --variation 91 --pressure 89 --join 68 --dry 48 --weight 0.18 --ink black --page A4 --paper ruled --size 18.7 --leading 1.38 --spacing 0.94 --margin 16 --seed 927
```

## 逐笔写一首诗

以下命令生成上方的《江雪》样张。首次使用需要联网下载字体和笔顺数据，之后可加 `--offline`。

```sh
python scripts/handwrite.py examples/jiangxue.txt -o jiangxue.pdf --page A5 --strokes --style running --mess 45 --pressure 68 --variation 60 --join 53 --dry 57 --size 30 --leading 1.48 --stock cream --ink navy --seed 2981 --preview preview
```

| 模式 | 选择方法 | 适用场景 |
| --- | --- | --- |
| 字体轮廓 | 默认 | 保留所选字体的字形，调整同一个字的内部比例与笔画轻重 |
| 逐笔书写 | `--strokes` | 按有序中心线绘制汉字，模拟起收笔、牵丝和局部飞白 |
| 本地轨迹 | `--trace-file traces.json` | 使用自己有权使用的笔迹采样，格式见 [SKILL.md](SKILL.md#逐笔书写) |
| 旧版 | `--classic` | 沿用原始字体轮廓和旧版断行规则 |

逐笔模式使用标准笔顺数据，不能还原某位书写者的速度或压力。此时 `--style` 调整笔宽和倾斜，字体负责排版、标点和未覆盖的字。程序会报告回退字符和本次绘制统计。传入本地轨迹会替换标准库，未录入的字也会回退到字体。

### 调整笔迹

四项强度均为 0 到 100。

- `--variation` 控制同字内部形变，`--pressure` 控制笔画轻重。两项默认跟随 `--mess`。想单独观察重复字的差异，试试 `--mess 0 --variation 70 --pressure 50`。
- `--join` 控制字内及相邻汉字之间的连笔。遇到空格、换行或标点时断开，方格纸上不跨格连笔。
- `--dry` 在较长的笔画上沿运笔方向留出窄缝。硬笔笔记建议 10–25，想看清飞白可试 55–85。
- 指定 `--join` 或 `--dry` 会开启逐笔模式。用 `--strokes --join 0 --dry 0` 查看无牵丝和飞白的基准效果。

## 挑一支笔

| 想要的效果 | 参数 |
| --- | --- |
| 工整的方格笔记 | `--style neat --mess 12 --paper grid --ink navy` |
| 自然行书 | `--style running --mess 55 --paper ruled --ink black` |
| 米色点阵随手记 | `--style casual --mess 65 --paper dots --stock cream --ink blue` |
| 草写速记 | `--style cursive --mess 82 --paper plain --ink pencil` |

`--mess` 取 0 到 100，联动字形大小、倾斜、字距、墨色与基线。相同输入、字体、环境及参数下，固定 `--seed 2981` 可复现排版。更换种子生成另一版。方格纸每个字符占一格，英文较多建议用横线纸。

## 纸张与打印

- A4、A5 和美式信纸可用 `--page A4|A5|Letter` 选择。纸色支持 `white`、`cream`、`cool`。笔色还支持 `red` 或 `--ink '#203060'`。
- 默认输出矢量 PDF，并保留可检索的文字层。激光碳粉、喷墨晕染、灰度复印分别用 `--finish laser`、`--finish inkjet`、`--finish copy`，这三种模式按页栅格化。用 `--intensity 65` 控制强度，用 `--dpi 300` 控制分辨率。质感为视觉模拟，实际打印效果受纸张和设备影响。
- 长文自动分页。指定 `--one-page` 时每次缩小 0.25 磅，默认最低 12 磅。仍放不下时提示错误并保留旧 PDF。通过 `--size`、`--min-size`、`--margin`、`--leading`、`--spacing`、`--weight` 调整字号、最小字号、页边距、行距、字距和笔画加粗。
- 只处理纯文本。公式请传入可显示的字符，如 `m²` 和 `BOD₅`。复杂数学排版、签名复刻及从照片学习个人笔迹均不在功能范围内。

```sh
python scripts/handwrite.py examples/note.txt -o journal.pdf --page A5 --style casual --paper dots --stock cream --ink navy --finish inkjet --mess 65 --seed 42
python scripts/handwrite.py --help
```

## 字体与离线使用

首次按需下载并校验字体，缓存到 `~/.cache/ink-on-paper`，不上传正文。可用 `--cache DIR` 或环境变量 `INK_ON_PAPER_CACHE` 更改目录。字体源文件未打包进仓库。字体来源与许可见 [志莽行书](https://github.com/google/fonts/tree/main/ofl/zhimangxing)、[龙藏](https://github.com/google/fonts/tree/main/ofl/longcang)、[刘建毛草](https://github.com/google/fonts/tree/main/ofl/liujianmaocao) 和 [霞鹜文楷](https://github.com/lxgw/LxgwWenKai)。

```sh
python scripts/handwrite.py --prefetch --strokes
python scripts/handwrite.py examples/note.txt --offline -o offline.pdf
python -m unittest discover -s tests -v
```

无法联网或上游文件更新导致校验失败时，使用自己的可嵌入 TrueType 字体并传入 `--offline --font my.ttf --fallback extra.ttf --no-fallback`。可重复指定补字字体。默认优先使用选定字迹，遇到缺字时自动尝试文楷，仍缺字则报告对应字符和码位。

## 笔顺数据与许可

逐笔模式首次使用时自动获取 [Hanzi Writer Data 2.0.1](https://www.npmjs.com/package/hanzi-writer-data/v/2.0.1) 的原始数据包，约 13 MB，包含 9,574 个汉字。数据源自 [Make Me a Hanzi](https://github.com/skishore/makemeahanzi)，按 [Arphic Public License](https://github.com/chanind/hanzi-writer-data/blob/master/ARPHICPL.TXT) 单独授权。完整许可也随原始缓存包 `hanzi.tgz` 提供，位于 `package/ARPHICPL.TXT`。仓库不包含第三方字库、数据包或私人手写记录。

渲染时仅按需下载固定资源，正文和本地轨迹留在设备上。要在离线环境完整运行测试，先用上面的预取命令缓存全部字体与笔顺包。

## 开源许可

本项目的原创代码、技能指令、文档、测试和原创示例采用 [MIT 许可证](LICENSE)。你可以自由使用、修改、分发、商用或集成到闭源产品中。分发本项目的副本或实质性部分时，请保留原版权声明和许可声明。

四款预设字体均采用 SIL 开放字体许可证 1.1，详见 [志莽行书](https://github.com/google/fonts/blob/main/ofl/zhimangxing/OFL.txt)、[龙藏](https://github.com/google/fonts/blob/main/ofl/longcang/OFL.txt)、[刘建毛草](https://github.com/google/fonts/blob/main/ofl/liujianmaocao/OFL.txt) 和 [霞鹜文楷](https://github.com/lxgw/LxgwWenKai/blob/main/OFL.txt) 的授权文件。第三方依赖和自备字体各自遵循其原有许可。
