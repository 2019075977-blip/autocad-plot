# AutoCAD 自动制图与批量出图

输入一组尺寸，得到可编辑的 **DWG、DXF**、按指定比例打印的 **PDF** 和校核记录。也可以把一批已有图纸按布局或模型窗口分别出图。

这是一个可直接安装的 Codex 技能。你可以在对话里描述图纸，也可以用 Python 命令重复运行同一份任务。制图和打印在本机 AutoCAD 中完成。

[安装和首次出图](#快速开始) · [完整教程](docs/tutorial.md) · [任务参数](references/jobs.md) · [标准与复核](references/standards.md) · [下载 ZIP](https://github.com/2019075977-blip/autocad-plot/archive/refs/heads/main.zip)

![由法兰参数生成的 A3 图纸，含主视、剖视、尺寸和标题栏](docs/flange.png)

图中法兰外径 160 mm、中心孔 Ø60、厚 20 mm，6 个 Ø14 通孔均布于 Ø120 分度圆。使用[这份任务](assets/flange.json)即可复现。

## 适合做什么

| 你的任务 | 技能做的事 | 需要提供 |
|---|---|---|
| 画机械零件 | 生成轮廓、孔、中心线、剖面填充和原生尺寸标注 | 草图或明确的尺寸、基准、视图 |
| 把一个型号改成系列件 | 复用 JSON，变更尺寸、图号和版本，按任务分别出图 | 各型号参数 |
| 已有图批量转 PDF | 读取 DWG / DXF 的布局和打印设置，也能对模型空间分窗出图 | 源图、参照和打印样式 |
| 转换 CAD 版本 | 另存 DWG 和 ASCII DXF，支持目标版本 2018、2013、2010、2007 | 目标版本 |
| 出图前校核 | 检查图幅、纸张方向、比例、图层、线宽、孔位、尺寸实测值和空白页 | 项目的检查规则 |
| 多专业配图 | 可配置建筑、结构、电气、给排水、暖通等图层和代号 | 对应专业的图例、样板和要求 |

内置法兰模板处理等厚、偶数均布通孔的平法兰。其他形状按实际几何生成。专业预设提供制图起点，不能自动完成专业设计、全条文审查或签审。

## 快速开始

### 1. 准备环境

- 已验证的组合为 Windows、Python 3.12、简体中文 AutoCAD 2019 和 Poppler。脚本需要 Python 3.10 或更高版本。
- 实际出图需要可正常运行的 `accoreconsole.exe`、公制样板 `acadiso.dwt`、`DWG To PDF.pc3` 和匹配的 CTB/STB。中文示例使用仿宋 `simfang.ttf`。
- PDF 检查使用 `pdfinfo`、`pdftoppm`。脚本会查找系统 PATH 和 Codex 随附的 Poppler。只做输入检查时无须启动 CAD。

### 2. 安装到 Codex

在 PowerShell 中执行。命令将仓库放入用户级技能目录，保留已有同名目录。

```powershell
$skills = Join-Path $HOME '.agents\skills'
New-Item -ItemType Directory -Force -Path $skills | Out-Null
$root = Join-Path $skills 'autocad-plot'
git clone https://github.com/2019075977-blip/autocad-plot.git $root
```

也可以[下载 ZIP](https://github.com/2019075977-blip/autocad-plot/archive/refs/heads/main.zip)，解压后将目录名改为 `autocad-plot`，确认 `autocad-plot\SKILL.md` 直接可见。若客户端使用 `$HOME\.codex\skills`，将上方 `$skills` 改为相应目录即可。只选一处安装。打开新会话后输入 `$autocad-plot`。

### 3. 复制这段话试一次

> 使用 $autocad-plot 画一张连接法兰盘零件图。外径 160，内孔 60，厚度 20，6 个 Ø14 通孔均布在 Ø120 分度圆上，单位 mm。A3 横向，比例 1:1，包含主视图和 A-A 全剖。输出 DWG、DXF、PDF 和校核记录。未提供的技术条件留空。

想先看参数检查结果，也可以在上面的 PowerShell 窗口中继续运行。

```powershell
$env:PYTHONUTF8 = '1'
$cad = Join-Path $root 'scripts\cad.py'
$job = Join-Path $root 'assets\flange.json'
python $cad check $job
python $cad run $job -o '.\法兰成图'
```

首次运行应得到 `法兰成图\M-001\M-001.dwg`、同名 DXF 和 PDF。打开 `法兰成图\校核记录.md` 查看检查结果。再次运行会创建带编号的新目录。

## 用现有图纸批量出图

```powershell
python $cad inspect '.\原图\装配图.dwg' -o '.\布局检查'
python $cad batch '.\原图' -o '.\批量出图'
```

`batch` 只读取指定目录第一层。自动模式优先处理已配置的 ISO 毫米布局，找不到合适布局时尝试已保存的定比模型窗口。没有明确比例时按[教程里的窗口示例](docs/tutorial.md#一张模型分两张出图)指定。`--model-fit` 仅适合查看全图，不能据此宣称成品有固定比例。

## 再试两张图

| 四孔板，A3 横向 1:1 | 柱网，A4 竖向 1:100 |
|---|---|
| [![四孔安装板](docs/plate.png)](assets/plate.json) | [![结构柱网](docs/grid.png)](assets/grid.json) |
| [查看四孔板参数](assets/plate.json) | [查看柱网参数](assets/grid.json) |

**能力边界**　示例图框和参数用于演示。原生标注在编辑几何后未必保持关联。正式发放前要复核投影、尺寸链、公差配合、项目专用标准、外部参照和签审。仓库不包含 AutoCAD、字体文件、商业模板或许可证。

如果需要三维 STEP、STL 和装配检查，可搭配 [SOLIDWORKS 机械建模技能](https://github.com/2019075977-blip/solidworks-cad)。
