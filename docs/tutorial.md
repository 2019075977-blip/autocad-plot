[English tutorial](tutorial.en.md) · [新版命令](../references/quickstart.md) · [BOM 与工程交付](../references/engineering.md)

# AutoCAD 出图实操

[回到首页](../README.md) · [任务字段与图元](../references/jobs.md) · [标准核对表](../references/standards.md)

以下命令从 **仓库根目录** 执行。仅运行受信任的脚本、样板及图纸。输出建议放在单独的项目目录中。

## 第一次使用

首次使用先按[首页的安装步骤](../README.md)配置 Python 3.12 和依赖。下文的 `$py` 默认指向仓库内已创建的 `.venv`。使用联合包或已有项目环境时，将它改为“检查环境”显示的解释器绝对路径。命令都从当前技能根目录运行，以下路径要求使用全新的输出目录。重名时以命令实际打印的目录为准，后续读取也要跟着切换。

```powershell
$env:PYTHONUTF8 = '1'
$py = (Resolve-Path '.\.venv\Scripts\python.exe').Path
$cad = (Resolve-Path '.\scripts\cad.py').Path
& $py -B --version
& $py -B $cad --help
& $py -B $cad check '.\assets\flange.json'
```

检查结果中应看到 `420 × 297` 的纸面范围、5 个尺寸标注，标注值为 14、20、60、120、160。此时没有启动 AutoCAD。真正出图用以下命令。

```powershell
& $py -B $cad run '.\assets\flange.json' -o '.\out\flange-tutorial'
```

打开新目录里的 `校核记录.md`，检查每个图号的状态。需要程序读取的结果在 `report.json`。打开 PDF，检查中文、剖切方向、尺寸引线和图框是否完整。纸质打印时选择“实际大小”或 100%。

## 换一组尺寸

想把法兰改为外径 150、内孔 50、厚 16、分度圆 112、8 个 Ø12 通孔，可在 PowerShell 中复制并修改示例数据。下面先写新任务，保留内置模板不变。

```powershell
$spec = Get-Content '.\assets\flange.json' -Encoding UTF8 -Raw | ConvertFrom-Json
$part = $spec.jobs[0]
$part.id = 'M-002'
$part.title = '八孔法兰'
$part.flange.outer_d = 150
$part.flange.bore_d = 50
$part.flange.thickness = 16
$part.flange.pitch_d = 112
$part.flange.hole_d = 12
$part.flange.count = 8
$part.notes = @('八个安装孔均布。', '教学示例，材料与技术要求待定。')
$part.material = '待定'
$spec | ConvertTo-Json -Depth 18 | Set-Content '.\M-002.json' -Encoding UTF8
& $py -B $cad check '.\M-002.json'
& $py -B $cad run '.\M-002.json' -o '.\out\M-002'
```

核对成品应出现的五个尺寸读数为 12、16、50、112、150 mm。示例保留的必填字段规则只检查文本是否存在，不代表“待定”能用于制造。如果只改了孔径且新孔碰到外圆，`check` 应在制图前报错。

## 按真实尺寸绘制其他形状

[四孔安装板](../assets/plate.json)使用通用 `entities`。板长 180、宽 100，左下角放在 `[125,115]`，最靠左下的孔中心为 `[145,135]`。将左下角基准分别加 20 就能独立复算。

| 要表达的几何 | 对应任务写法 |
|---|---|
| 轮廓矩形 | `["rect","object",[125,115],[305,215]]` |
| Ø12 通孔 | `["circle","object",[145,135],6]`。圆图元取半径 |
| 直径标注 | `["diameter",[175,155],"4-<> 通孔"]`，紧跟所标圆。四孔应有实际几何 |
| 最小尺寸标注数量 | `"min_dimensions":7`，放在 `rules` 下 |
| 复核各孔位置 | `rules.holes` 中的 `diameter` 取直径，`centers` 取绝对坐标 |

实体坐标保持真实毫米。若打印比例是 1:2，A3 横向对应的模型窗口是 840 × 594 mm，不要把零件尺寸再乘二。完整图元列表见[参数说明](../references/jobs.md)。

## 一张模型分两张出图

假设 `原图\拼图.dwg` 里有左右相邻的两张 A3 图，图框基点分别为 `[0,0]` 和 `[840,0]`，出图比例均为 1:2。在当前目录保存下面的 UTF-8 文件 `分窗.json`。

```json
{
  "jobs": [{
    "id": "A-01",
    "source": "原图/拼图.dwg",
    "paper": "A3",
    "orientation": "landscape",
    "sheets": [
      {"layout":"Model", "scale":"1:2", "window":[0,0,840,594]},
      {"layout":"Model", "scale":"1:2", "window":[840,0,1680,594]}
    ]
  }]
}
```

```powershell
& $py -B $cad inspect '.\原图\拼图.dwg' -o '.\out\inspect'
& $py -B $cad check '.\分窗.json'
& $py -B $cad run '.\分窗.json' -o '.\out\分窗'
```

输出是一对 CAD 文件和两张按顺序编号的 PDF。坐标必须取自实际源图。指定图纸空间布局时可写 `{"layout":"明细","paper":"A4","orientation":"portrait"}`，布局按纸面 1:1 输出，模型比例由视口控制。不要把视口比例填入布局打印比例。

## 整个目录批量转换

```powershell
& $py -B $cad batch '.\原图' -o '.\out\正式'
& $py -B $cad batch '.\原图' --model-fit --paper A3 -o '.\out\仅预览'
```

第一条依赖准确的页面设置。第二条将模型全图适配到纸面，只能快速预览。遇到 DWG 与 DXF 同名时，输出目录按原扩展名区分。批次只要有一项失败就会返回非零退出码，其他已通过的图纸仍在。根据 `report.json` 修正失败项后单独重跑。

## 项目标准怎么落地

1. 确认学校或企业的标准清单、图层、线型、文字、图框、CTB/STB、签审要求和交付版本。`standards` 记录标准号，程序没有逐条解析标准全文。
2. 用 `layers` 设置图层，用 `required_layers` 校核回读结果。线宽代码 50 表示 0.50 mm，25 表示 0.25 mm。按项目调整允许的纸张、比例、必填项和标注要求。
3. 使用现有图框可指定 `template`。若样板自带图框，先确认它位于模型空间且原点和比例匹配，再设 `frame:false` 并自行定位标题文字。保留含属性块的正式布局时，更适合走已有图流程。
4. 复查 PDF 字形和粗细线实际效果。分发已有图的副本时，核对相对路径的外部参照是否仍能加载。程序不会自动绑定外参、打包字体或替你签字。

## 常见问题

| 现象 | 处理方式 |
|---|---|
| 找不到 AutoCAD 或模板 | 在本机先验证正常启动，设置 `$env:ACCORECONSOLE` 指向安装目录内的 `accoreconsole.exe`，`$env:ACADISO_DWT` 指向公制模板 |
| `Problem with setting up current profile` | 确认运行账户能正常加载 AutoCAD 用户配置，必要时在授权的本机会话执行 |
| 找不到 `pdfinfo` 或 `pdftoppm` | 安装 Poppler 并将其程序目录加入 PATH，重新打开终端。确认两个命令都能运行 |
| 打印失败、线宽不对 | 检查 `DWG To PDF.pc3`、ISO full bleed 介质和样式名。CTB 图与 STB 图需要相应样式 |
| 中文显示异常 | 检查字体是否安装、模板文字样式和脚本编码。简体中文环境以外的安装可测试 `--language en-US` |
| 想先测试，不想动原图 | `& $py -B -m unittest discover -s tests -v` 运行离线测试，无须 CAD、许可或联网 |

参考 [Autodesk 命令行打印选项](https://help.autodesk.com/cloudhelp/2024/CHS/AutoCAD-Core/files/GUID-625E395D-143A-494F-A1EA-1BF119B927DC.htm) 和 [Codex 技能说明](https://developers.openai.com/codex/skills/)。

## 无 CAD 练习与严格尺寸复查

下列第一组命令使用 ezdxf，可直接生成三视图和全剖定位板，并从磁盘再审一次。验收值应有 3 个圆、2 个弧、8 个原生尺寸、4 个填充和 1 个形位公差框。把源文件名换成你的全新练习名，避免与上次输出同名。

```powershell
& $py -B scripts/gb_plate.py make review-plate.dxf
& $py -B scripts/gb_plate.py verify review-plate.dxf
& $py -B scripts/dxf_ops.py make assets/bom-blocks.json review-items.dxf
& $py -B scripts/cad_bom.py review-items.dxf out/bom-tutorial --block ITEM --excel
```

清单应为 2 种 7 件。`--excel` 需要 Codex 电子表格运行环境，缺少时去掉该选项并核对 CSV 和 JSON。装有 AutoCAD 时可严格盘点模型空间与各布局的直接尺寸。

```powershell
& $py -B scripts/cad.py inspect review-plate.dxf --strict-dimensions -o out/dimensions-tutorial
```

检查 `inspect.json` 的 `verified_layout_dimensions`。原始 DXF 的展示文字和定义点会在宿主重生成前核对一次，转换后再查一次。核对包括孔数、直径符号、螺纹前后缀、主尺寸和等值双向公差。多段文字、上下偏差不等或极限尺寸需专门复核。嵌套图块与客户专用标注应单独核验。


## 2.1 版新增复核

- 在 [嵌套外参教程](../references/xref-project.md) 中，用 project.json 确认工作副本的路径、插入点、比例、原件和备份摘要。
- 对有多条候选轮廓的图，先查 [尺寸关联](../references/association.md)。若显示 REVIEW，按归档图号和设计意图核对句柄与定义点。普通几何见证不代表修改几何后会自动更新。
- 用 [图框与宿主复查](../references/recheck.md) 复现 C06。启动中心可以直接选择 DXF 尺寸关联、外参清单和真人审批练习。演练需要本人核对，关闭窗口或超时表示未授权。

~~~powershell
& $py -B scripts/dim_association.py examples/LP-21-01.dxf --intent examples/LP-21-intent.json -o lp-audit.json
& $py -B scripts/frame_audit.py examples/C06.dxf assets/c06-frame.json C06-160
~~~

第一项应有 8 个尺寸，1 个原生关联、3 个几何见证、4 个设计意图见证。第二项应有 18 条框线和 12 个标题字段。


## v2.1.1

用 [复核表](scorecard.xlsx) 对照[本次实测](review.zh.md)。G06 的认可范围仅为 C06-160 教学图框。复核 G13 时先查看[历史试验记录](evidence/operator-trial.json)。主动重测请用联合包的“真人审批练习”，第一轮本人点拒绝，第二轮审阅后自行决定。关闭窗口与超时均不算明确批准。
