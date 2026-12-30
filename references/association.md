# 外来 DXF 尺寸关联复核

从技能根目录运行。$py 指向已经安装运行依赖的 Python 3.12。先复制需要检查的文件，再由 Agent 运行命令、阅读报告和解释剩余问题。检查程序仅从磁盘读取 DXF 和意图 JSON，输出报告必须使用新路径。

```powershell
& $py -B scripts/dim_association.py part.dxf -o audit.json
& $py -B scripts/dim_association.py part.dxf --intent part-intent.json -o intent-audit.json
& $py -B scripts/dim_association.py part.dxf --require-persistent -o native-audit.json
```

直接盘点时用第一条。第二条按项目给定的尺寸和几何目标消除歧义。要求原生关联时加上第三条的选项，也可与第二条同时使用。无 DXF 时先用 AutoCAD 在源 DWG 的副本上导出 DXF，并保留原始 DWG 的独立回读记录。

| 退出码 | 结果 | 如何处理 |
|---|---|---|
| 0 | PASS | 报告限定范围内的检查通过。逐项查看 evidence 判定依据。 |
| 1 | FAIL | 悬空、展示伪造、目标不符、持久引用链破损或读取异常。阻止出图放行并检查现状。 |
| 2 | REVIEW | 存在歧义、缺少目标关联、没有尺寸或超出解析范围。提供意图、补宿主测试或人工核定。 |

## 三种证据

1. **GEOMETRY** 说明直接测量值、展示块和见证端点与当前几何相符。两条同层、不共线、同一块实例内的直线共用一个顶点时，按一个几何角点计，仍保留两个候选句柄。
2. **INTENT** 还核对独立设计要求的标注句柄、实测数值、见证对象，以及可选的基准坐标。显式要求与已有持久关联冲突会失败。不能由待审图直接复制错误读数作为设计真值。
3. **PERSISTENT** 表明文件中存在并可交叉验证原生关联记录。查扩展字典 ACAD_DIMASSOC、对象和源图元反应器、AcDbDimAssoc 子类内的 330 反指、90 位掩码、331 轮廓句柄、72 捕捉模式和见证几何。仅有文件头 $DIMASSOC=2 时，不能证明任一已有尺寸会跟随更新。要确认实体修改后自动更新，仍需在授权宿主的工作副本上做受控几何修改、重建、保存及再次量测。

UNRESOLVED 记录候选冲突或验证未通过的原因。所有报告都保留每个见证点和候选句柄。使用 --require-persistent 时，仅靠几何或意图通过的标注记为 REVIEW。

## 设计意图 JSON

此示例针对联合包 examples/C06/C06.dxf 的 110 mm 螺纹孔中心距。先读报告确认实际文件和句柄。不同转存过程可能重分配句柄。此例只限定一个标注，其余尺寸仍会接受自动检查。

```json
{
  "complete": false,
  "allowed_layers": ["OUT", "THREAD"],
  "dimensions": {
    "F1": {
      "value": 110,
      "witnesses": ["AE", "B0"],
      "points": [[102, 301], [212, 301]]
    }
  }
}
```

- complete 为 true 时，清单与文件中的尺寸标识必须逐一相等。allowed_layers 为允许的见证几何图层。项目可借此排除图框、文字引线或其他辅助线。核对单位与图层用途后再传入。
- 线性与对齐尺寸按 defpoint2、defpoint3 的顺序提供两个句柄，允许两端位于同一轮廓。半径、直径标注要求一个真实圆或圆弧，points 提供 defpoint4。支持两或三维坐标，缺省 Z 为 0，几何容差 0.00001 图形单位。
- 外部标注见证嵌套几何时，句柄形如 2A/39/4D。前两段为实际块参照，末段为轮廓。块内的尺寸也用相同路径规则。一个块被插入多次时分别报告。块定义内部的坐标使用该块局部坐标，外部标注的候选轮廓随插入矩阵变换。
- 对于 C06 全部八项判据，可在联合包根目录调用下面的命令。数值和坐标来自 C06 设计公称值及独立视图布置，先确认当前样图版本再使用。重复实验请换输出名。

```powershell
$script = '.\skills\autocad-skill\scripts\dim_association.py'
$evidence = Get-Content '.\evidence\dim-association.json' -Raw -Encoding UTF8 | ConvertFrom-Json
$evidence.c06_intent | ConvertTo-Json -Depth 12 | Out-File '.\c06-intent.json' -Encoding utf8 -NoClobber
& $py -B $script '.\examples\C06\C06.dxf' --intent '.\c06-intent.json' -o '.\c06-check.json'
```

## 检查范围与实测

联网或商业主程序均非离线解析所需。支持模型空间、各纸空间、嵌套 INSERT 内的线性、对齐、直径及半径标注。见证集合含直线、点、圆、弧和二维多段线分解后的线段与圆弧。多段线圆弧分解仅用于定位见证点，精确曲线交付仍执行原生 CIRCLE、ARC 的专业验收。检查只遍历实际插入的块，未引用的块定义另查。对多重插入、缩放后的块内标注、未解析外参、跨空间关联、角度和坐标尺寸、复合捕捉及不支持的对象，应由专业流程复核。图层可见性、视口裁剪、复杂约束和语义仍须结合最终图样检查。

实测 48 个 DXF，其中 166 个标注有 7 个原生记录链吻合、125 个几何见证吻合、34 个候选有歧义。C06 的独立意图表进一步验证 8 个标注，未重复累计。C01 原生圆的反应器在内存副本中移除后，返回 missing_geometry_reactor。负例还含现存错误对象、错掩码、错捕捉、跨空间误配、同 XY 不同 Z、伪造展示文字、同数值点位偏移。运行单测可重现模拟记录与负例。

```powershell
& $py -B -m unittest discover -s tests -p test_association.py -v
```

组码释义参考 Autodesk [DIMASSOC 对象](https://help.autodesk.com/cloudhelp/2024/ENU/AutoCAD-DXF/files/GUID-C0B96256-A911-4B4D-85E6-EB4AF2C91E27.htm)及 [DXF 文件头变量](https://help.autodesk.com/cloudhelp/2023/ENU/AutoCAD-DXF/files/GUID-A85E8E67-27CD-4C59-BE61-4DC9FADBE74A.htm)。

## DXF association audit

Use the commands above with your configured Python interpreter. The report covers direct dimensions in model and paper space and dimensions in inserted block definitions. Occurrence paths use insert handles followed by the entity handle. Geometry alone can confirm a matching witness. The optional intent file binds the measurement and control points to specified entities. Use --require-persistent to require a validated native object chain. A PASS proves only the reported checks. A REVIEW calls for a project-specific check, a controlled CAD edit or independent sign-off. A FAIL blocks the affected output. Inspect actual update behavior on a separate copy in the authorized CAD host.

## 受控变更实测 / Live host check

运行联合包的 tests/association_cases.py 可复核 34 个额外的设计意图见证及 68 个失败用例。归档样图的句柄与判据已绑定。新画的图需按图号和实际句柄重新确认。

用 AutoCAD 2019 中文版从 C01 练习副本运行下列固定测试。6 个 Ø14 孔调整为 Ø16，执行 REGEN 后回读；打开另存的 DWG 再回读。相同句柄的直径标注应从 14 自动变为 16，另外四项数值不变。该副本仅验证孔与标注的关系，剖视图未联动改版，禁止交付加工。

~~~powershell
& $py -B scripts/association_probe.py path/to/M-001.dxf out/live-dim
~~~

For a controlled C01 fixture only, the probe edits the six holes on a disposable copy, regenerates the drawing and reopens its DWG. It expects the same linked diameter to update from 14 to 16. This test file excludes section-view revisions and must stay in the test folder.
