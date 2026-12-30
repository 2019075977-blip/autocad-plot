# 一句话出图 / One-request drafting

Agent 先取本文件夹上一层的根目录为 $a。解释器 $py 取已配置的项目 .solidworks-runtime\Scripts\python.exe 或含 ezdxf 的可信 Python 3.12。先核对版本和图纸单位。按下表直接调用，尺寸为毫米。脚本会自动创建新目录。代码示例使用 PowerShell。

| 输入/Intent | 入口 / Route | 成功证据 / Evidence |
|---|---|---|
| 四孔板 / Four-hole plate | quick.py plate | 4 个圆、两视图、8 个尺寸。长宽厚和孔距都要复核 |
| 偶数孔法兰 / Flange | quick.py flange | 孔数加 3 个圆、5 个原生尺寸、4 区剖面 |
| 复杂定位板 / C06 reference | quick.py c06 | 8 尺寸，1 公差框，2 螺纹弧，4 个剖面 |
| 按已知模板改图 / Controlled DWG revision | retrofit.py | 原始摘要一致，保留几何，属性和双向公差回读 |
| 激光排版 / Laser nesting | laser.py nest | CUT.dxf 内只保留名义切割线和真圆 |
| 外罩展开 / U-cover blank | laser.py unfold | 2 个折弯位置，切割 DXF 与折弯 DXF 分开 |
| 物料清单 / Bill of materials | cad_bom.py --block ITEM --excel | CAD-BOM.xlsx、CSV 和字段冲突记录 |

```powershell
$env:PYTHONUTF8='1'
& $py -B "$a\scripts\quick.py" plate '.\plate' --id PL-150 --width 150 --height 90 --thickness 12 --hole 10 --edge 15 --material 铝
& $py -B "$a\scripts\quick.py" flange '.\flange' --id FL-160 --outer 160 --bore 60 --thickness 20 --pcd 120 --hole 14 --count 6
& $py -B "$a\scripts\quick.py" c06 '.\advanced'
& $py -B "$a\scripts\retrofit.py" '.\advanced\drawings\C06\C06.dwg' "$a\assets\revise.json" '.\change'
& $py -B "$a\scripts\laser.py" nest "$a\assets\laser.json" '.\nest'
& $py -B "$a\scripts\laser.py" unfold "$a\assets\cover.json" '.\blank'
& $py -B "$a\scripts\dxf_ops.py" make "$a\assets\bom-blocks.json" '.\items.dxf'
& $py -B "$a\scripts\cad_bom.py" '.\items.dxf' '.\bom' --block ITEM --excel
```

**输入映射**　width 长，height 宽，thickness 厚，hole 孔直径，edge 孔中心至相邻边，pcd 分度圆直径，count 孔数。题目中的“孔距边 15”若指孔边净距，需加半径再作为 edge。--heat 和 --finish 只填用户或工艺文件提供的内容。模型比例由程序选择或用 --scale 指定法兰比例。输入条件不足时标明待定，勿把未给的热处理写成“不热处理”。

**失败判断**　用 --check 可先只建任务。输出路径以命令实际返回为准。查看 drawings/report.json 的 error、dwg_reopened、source_unchanged、cad.measurements 和 pages；每个图号应有 DWG、DXF、PDF。无 CAD 时转 dxf_ops.py 或 gb_plate.py。自动审批窗口只由人操作。

**English.** Map the request to an existing command. Use the full path to a trusted Python interpreter. The plate assumes four symmetric through holes. The edge value is center-to-edge distance. Inspect the output JSON and reopen the drawing before reporting a measured result. The laser files contain nominal geometry and require CAM review.
