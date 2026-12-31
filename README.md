# AutoCAD 自动制图与校核

[中文](README.md) · [English](README.en.md) · [v2.1.1](CHANGELOG.md) · [ZIP](https://github.com/2019075977-blip/autocad-plot/releases/download/v2.1.1/autocad-skill.zip) · [完整双技能包 / Both skills](https://github.com/2019075977-blip/autocad-plot/releases/download/v2.1.1/CAD-SW-Skills-v2.1.1.zip)

**v2.1.1 实测 90/100**，上版 86 分。GPT‑6‑Luna 按原表独立复测，7 条否决项均未触发。[逐项复核](docs/review.zh.md) · [独立实测](docs/evidence/luna-final-211.md) · [Excel 复评分表](docs/scorecard.xlsx)

[嵌套外参](references/xref-project.md) · [尺寸关联](references/association.md) · [图框与宿主](references/recheck.md) · [新题图纸](examples/LP-21-01.pdf)

四孔板命令会生成 4 个原生圆和 8 个原生尺寸。C06 的 8 个尺寸、3 个圆、2 段螺纹弧、4 个填充和 1 个公差框均已回读。 AutoCAD 2019 简体中文版 Core Console 已实测，2025 的 .NET 8 引用编译通过，宿主加载待验。

![定位板三视图、螺纹与 A-A 全剖 / Datum plate views and section](docs/c06.png)

## 可以做什么

| 任务 | 调用入口 | 回读 |
|---|---|---|
| 四孔板、平法兰、定位板 | `quick.py`、`gb_plate.py` | 真实尺寸、圆弧、剖面、公差框、孔位 |
| 修改已有图 | `dxf_ops.py`、`retrofit.py` | 修剪、延伸、阵列、镜像及指定 C06 模板的变更条件 |
| 批量打印、降版、多窗 | `cad.py inspect / batch / run` | DWG 独立进程复开，核对文件版本、比例与 PDF 纸面 |
| 属性块清单 | `cad_bom.py --excel` | 同图号冲突、规格、数量、来源及待核字段 |
| 展开与激光排版 | `laser.py unfold / nest` | U 形罩、矩形板、圆孔、孔边距、闭合和利用率 |
| 配合初查 | `fit.py 32 H7/g6` | 内置 (30,50] mm 限定表，超范围拒绝 |

[定位板 PDF](examples/C06.pdf) · [名义排版 DXF](examples/laser-CUT.dxf) · [Excel 明细示例](examples/CAD-BOM.xlsx)

## 安装和首次出图

下载上面的 ZIP，在本地解压后将含 SKILL.md 的文件夹放入用户技能目录，名称为 `autocad-skill`。需要联合出图时，解压完整包并使用其中的启动中心。命令行安装可在新的目录执行下列 PowerShell 命令。使用已有客户端的 `.codex\skills` 目录时替换路径，避免同名重复安装。

```powershell
$folder = Join-Path $HOME '.agents\skills\autocad-skill'
git clone https://github.com/2019075977-blip/autocad-plot.git $folder
Set-Location $folder
python -m venv .venv
$py = (Resolve-Path '.\.venv\Scripts\python.exe').Path
& $py -m pip install --only-binary=:all: -r requirements.txt
& $py -B scripts/cad.py check assets/flange.json
```

如果使用 ZIP，进入解压后的技能根目录，从 `python -m venv .venv` 一行开始。后续命令使用同一个 PowerShell 窗口。重新打开窗口时用上面的 Resolve-Path 行恢复 `$py`。使用联合包时改用“检查环境”显示的解释器。

新开 Agent 会话，发一句话即可开始。

> 用 $autocad-skill 画一张 150×90×12 mm 四孔铝板，四孔 Ø10，孔中心到相邻边各 15 mm。A3 横向，给 DWG、DXF、PDF 和校核记录。

也可在安装目录直接运行。

```powershell
& $py -B scripts/quick.py plate out/plate --id PL-150 --width 150 --height 90 --thickness 12 --hole 10 --edge 15 --material Aluminum
```

实际输出 DWG 和 PDF 需要本机 AutoCAD、毫米模板、PDF 打印配置、适用样式和 Poppler。纯 DXF 功能可用 ezdxf。 Excel 自动导出需要 Codex 随附的 Node 和电子表格组件。缺失时保留 CSV 和 JSON 并提示依赖。

## 工程复核

本次两技能联合验收 14 题，13 项通过，1 项因缺少 SOLIDWORKS 主程序跳过。5 道岗位题中，4 项完成规定评审范围，原生双软件链仍需实机验证。样例按中国机械制图习惯使用毫米与第一角法。客户模板、材料、公差、工艺、安全、签审及商业软件授权按项目确认。所有示例均供设计复核。

Agent 生成的扩展代码先建立备份和工作副本，由本人审阅批准后执行。失败时先核对当前结果，禁止盲重放。

[中文教程](docs/tutorial.md) · [English tutorial](docs/tutorial.en.md) · [固定命令](references/quickstart.md) · [功能矩阵](references/functions.md) · [工程任务](references/engineering.md) · [BOM](references/bom.md) · [版本](references/versions.md) · [配套技能](https://github.com/2019075977-blip/solidworks-cad)

## 如何复核这一版

新增 [C06 教学图框核验](docs/evidence/c06-accepted.json) 和 [两轮人工决定记录](docs/evidence/operator-trial.json)。教学样图仍待工程签审。审批只对本次样例有效。

两套技能的 62 项单元测试均通过。48 份样图共核对 166 个直接尺寸。六类非标模板共出 43 张配套图，另有两份展开文件。[逐项复测记录](docs/final-review.json)

[100 分复查表](docs/rubric.zh.md) · [14 道带数字判据的题](docs/acceptance.zh.md) · [联合验证记录](docs/verification.json) · [English rubric and tests](docs/validation.en.md)

公开联合包保留脚本、示例 DXF、STEP、STL、PDF、Excel 和校核记录。为保护工作站信息，公开 DXF 已清除最后保存者，原始 DWG 和 IGES 样本仅保留在本地。公开包中用 `& $py -B tests/industry.py --exchange-only` 复测，缺 DWG 的项目会标为部分验证。在授权主机上运行 `& $py -B tests/run_acceptance.py fresh-test --autocad` 可重新生成工作文件并回读。

[高难度定位板原始几何 DXF](examples/C06.dxf) · [Luna 四孔板任务](examples/LUNA-PLATE-001.json) · [四孔板 DXF](examples/LUNA-PLATE-001.dxf) · [PDF](examples/LUNA-PLATE-001.pdf)
