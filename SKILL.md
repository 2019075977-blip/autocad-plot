---
name: autocad-skill
description: AutoCAD 机械出图、第一角剖视、原生尺寸与公差、DWG 改图、DXF 激光排版、钣金展开、Excel BOM 和批量打印 PDF。Use for AutoCAD drafting, DXF sheet cutting, BOM and verified DWG/PDF plotting. Windows 完整版 2019 实测，2025 需验证。
metadata:
  version: "2.1.1"
---

# AutoCAD 机械出图

[English workflow guide](references/guide.en.md) · [English matrix](references/functions.en.md)

## 2.1 项目复核

收到含参照的工程，先用 [外参项目](references/xref-project.md) 核对副本和全部嵌套路径，再安排出图。已有图先运行 [标注关联](references/association.md) 的 dim_association.py。含 REVIEW 的条目按图号列出候选，取得设计意图后再核。不把邻近几何当成真实 DIMASSOC。检查 [受控图框与实际宿主](references/recheck.md) 的模板摘要与对应年版。

## 入口选择

先看 [快速卡](references/quickstart.md)和 [工程交付说明](references/engineering.md)。从用户语句提取尺寸、单位、图号和交付格式。四孔板、平法兰、定位板优先使用 `scripts/quick.py`，只换参数，避免临时拼写程序。切割与展开用 `scripts/laser.py`，改图用 `scripts/retrofit.py` 的匹配模板，BOM 用 `scripts/cad_bom.py --excel`。完成后打开报告和实物文件。实际任务偏离模板就转到下列路径。

按用户目标交付可编辑图和证据。让 Agent 读取尺寸、编任务、执行、复查和整理结果。用户只需确认影响范围和高风险操作。开始前读 [安全规则](references/safety.md)，选择 [功能清单](references/functions.md) 中的实际子项。

1. **识别资料。** 从项目已有图、草图和说明确定单位、基准、视向、孔位、标准版本、样板、打印样式及交付版本。未说明时按毫米、模型 1:1、第一角法、A3 横向拟稿。未给的参数不可冒充真实设计值。已有源文件只读，记录哈希和依赖。
2. **先用固定流程。** 读取 [API 路由](references/api-routing.md)。机械法兰、通用图元、批量图纸和视口用 [任务格式](references/jobs.md)。无 CAD 的新图、编辑和原生图元走 `dxf_ops.py`。定位板高难度样题用 `gb_plate.py`。检查 [GB 规则](references/gb.md) 和 [专业依据](references/standards.md)。按安装情况降级，不承诺全命令覆盖。
3. **扩展有门槛。** 先找 [模板](references/api-routing.md#模板选择)。需要现场代码时先说明作用、备份与预期变化，用 `api_runner.py plan`，由人审阅和批准。不得自行点击同意、替用户签审或直接执行现场生成的代码。没有回读器时先补验证程序。
4. **完成条件。** 按 [验收清单](references/acceptance.md) 独立重开，比较几何、数量、尺寸、变更外对象与源图摘要，渲染关键 PDF。只报告实际成功的格式。失败先保存现状、隔离结果、调查错误，再制定新计划。

## 命令

需要 BOM 时读 [BOM 说明](references/bom.md)。用 `cad_bom.py` 从顶层属性块提取或核对配套图明细，与设计 BOM 对比。冲突时停止合并，缺失信息列入待核。

`$a` 是本技能根目录，`$py` 是已安装依赖的 Python 解释器。使用本机受信任路径。先确保输出文件的父目录存在，使用新的输出文件名。

```powershell
& $py -B "$a\scripts\cad.py" check "$a\assets\flange.json"
& $py -B "$a\scripts\cad.py" run "$a\assets\flange.json" -o '.\法兰成图'
& $py -B "$a\scripts\dxf_ops.py" make "$a\assets\ops.json" '.\编辑练习.dxf'
& $py -B "$a\scripts\gb_plate.py" make '.\C06.dxf'
& $py -B "$a\scripts\gb_plate.py" verify '.\C06.dxf'
& $py -B "$a\scripts\cad.py" inspect '.\零件.dwg' -o '.\盘点'
& $py -B "$a\scripts\cad.py" batch '.\原图' -o '.\批量结果'
```

`batch` 是只读批量转换。真实批量修改、覆盖、删除、清理、绑定、外发必须另行明确批准。固定流程不覆盖源图，也不调用实体打印机。未安装 CAD 时不得用改后缀方式产生 DWG。
