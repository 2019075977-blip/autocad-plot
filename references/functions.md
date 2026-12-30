# AutoCAD 功能清单与实施矩阵

P0 必须、P1 重要、P2 长尾。L1 为现成流程，L2 是可审阅模板，L3 需按具体任务新写代码并经本人批准。组合行的状态仅指明确列出的子集。模板或命令存在不等于已执行。命令入口放在 `scripts/`，模板在 `templates/`。扩展任务遵守 [API 路由](api-routing.md) 及 [安全规则](safety.md)。没有独立验收器或许可时只交付待验证实现。

| ID | 功能域 | 代表命令 / API | 实现层 | 脚本或模板入口 | 怎么验收 | 优先级 | 证据和边界 |
|---|---|---|---|---|---|---|---|
| A01 | 文件打开与只读盘点 | OPEN / DocumentCollection.Open / Database.ReadDwgFile | L1 | host_probe.py、cad.py inspect → engine.inspect | DWG、DXF 重开，INSUNITS、空间和图层数对照，原件 SHA-256 不变 | P0 | 2019 实机两次识别，2025 缺宿主 |
| A02 | 另存与版本互转 | SAVEAS / DXFOUT / Database.SaveAs | L1 | cad.py run → engine.save | 2007/2010/2013/2018 文件头与 $ACADVER 一致，DWG 二次回读 | P0 | 2013 / 2018 实测 |
| A03 | 批量与多图号 | accoreconsole /i /s、-PLOT | L1 | cad.py batch 或 run | n 个任务应有 n 条记录，错项退出非零，输出不重名 | P0 | 实测 |
| A04 | 图层与特性 | LAYER / LayerTableRecord / LayerTable | L1 | draft.py layer_specs、dxf_ops.py make | 核对层名、ACI、组码 370、290 和 BYLAYER | P0 | 实测 |
| A05 | 线型与显示比例 | LINETYPE / LTSCALE / CELTSCALE / PSLTSCALE | L1 | draft.py Drawing.init、checks.py scan | 对比 LTYPE 段长、线型名、打印比例及实线/虚线 PDF | P0 | 实测 |
| A06 | 字体和文字样式 | STYLE / TextStyleTableRecord.FileName | L1 | dxf_ops.py inspect、draft.py Drawing.init | 枚举 STYLE、字体文件名，检查替换日志与中文渲染 | P0 | 实测 |
| A07 | 标注样式 | DIMSTYLE / DIMPOST / DIMLFAC | L1 | draft.py Drawing.entity、verify_dxf.py number | 测量因子为 1，禁固定数值，展示与原生值相符 | P0 | 实测 |
| A08 | 点、线、构造线、射线 | POINT / LINE / XLINE / RAY | L1 | dxf_ops.py put | 按类型、起点、终点、方向逐一查验 | P0 | 部分实测 |
| A09 | 矩形、正多边形、多段线 | RECTANG / POLYGON / LWPOLYLINE | L1 | draft.py entity、dxf_ops.py put | 复查顶点顺序、闭合和面积，圆形拟合拦截 | P0 | 部分实测 |
| A10 | 圆、弧、圆环 | CIRCLE / ARC / add_circle / add_arc | L1 | dxf_ops.py put、verify_dxf.py check | 圆心、R、起止角，圆环两界必须为原生曲线 | P0 | 实测 |
| A11 | 椭圆与椭圆弧 | ELLIPSE / AcDbEllipse | L1 | draft.py ellipse、dxf_ops.py put | 主轴向量、短长轴比与起终参数和投影一致 | P0 | 实测 |
| A12 | 样条与拟合点 | SPLINE / add_spline / Spline.GetFitPointAt | L1 | dxf_ops.py put | 读取次数、控制点和拟合点，禁止用样条代圆 | P1 | 部分实测 |
| A13 | 多线、宽线与复合线 | MLINE / MLINESTYLE / add_mline / TRACE | L3 | api_runner.py + ez_circle.py 扩展 | 逐条核对段数、样式、线宽和接缝 | P1 | 待实现任务代码 |
| A14 | 二维实体与面域 | SOLID / REGION / BOUNDARY / Region.CreateFromCurves | L2/L3 | dxf_ops.py solid、AcadExtension.cs 扩展 | 核对边界数量、面积、质心及孔洞方向 | P1 | 仅 SOLID 实测 |
| A15 | 文字、多行文字、字段 | TEXT / MTEXT / FIELD / DBText / MText | L1/L3 | dxf_ops.py put、api_runner.py | 核对样式、内容、字高、旋转，字段单独审核求值 | P0 | 部分实测 |
| A16 | 引线与多重引线 | LEADER / MLEADER / add_leader / MLeader | L3 | api_runner.py + ez_circle.py 扩展 | 箭头锚点、内容、样式、关联数与指向 | P1 | 待实现任务代码 |
| A17 | 修剪与延伸 | TRIM / EXTEND / IntersectWith | L1 | dxf_ops.py edit 的 trim、extend | 直线交点及指定端点坐标，平行和逆向拒绝 | P0 | 实测直线 |
| A18 | 偏移与平移复制 | OFFSET / MOVE / COPY / GetOffsetCurves | L1 | dxf_ops.py edit | 实测有向距离、端点增量、偏移半径，拒绝非正 R | P0 | 部分实测 |
| A19 | 旋转与缩放 | ROTATE / SCALE / TransformBy / Matrix3d.Rotation | L3 | api_runner.py + AcadExtension.cs 扩展 | 基点不动，长度比和旋转角正确，检查标注重建 | P1 | 待实现任务代码 |
| A20 | 阵列、镜像 | ARRAYRECT / ARRAYPOLAR / MIRROR | L1 | dxf_ops.py polar、linear_array、mirror | 计原件，核实数量、步距、角度、镜像弧端点 | P0 | 实测几何副本 |
| A21 | 倒角、圆角、打断、合并 | CHAMFER / FILLET / BREAK / JOIN / PEDIT | L3 | api_runner.py 的 acad-script + native_circle.scr 扩展 | 核对切点、弧半径、段数、连通与闭合 | P1 | 待实现任务代码 |
| A22 | 拉伸、对齐、分解、夹点 | STRETCH / ALIGN / EXPLODE / Entity.Explode | L3 | api_runner.py + AcadExtension.cs 扩展 | 对比基点、目标长度、实体类型增减和属性损失 | P1 | 待实现任务代码 |
| A23 | 选择集、过滤、坐标系 | ssget / Editor.GetSelection / UCS / TRANS | L2 | audit.lsp、AcadExtension.cs | 命中句柄集合、WCS 还原误差、非选中对象不变 | P0 | 模板 |
| A24 | 普通块与属性 | BLOCK / INSERT / ATTDEF / ATTRIB | L1 | dxf_ops.py put、inventory | 块名、插入点、属性标签与数量回读 | P0 | 实测 |
| A25 | 动态块与可见性 | BEDIT / DynamicBlockReferencePropertyCollection | L2/L3 | AcadExtension.cs CADSKILLINSPECT、api_runner.py | 读实际属性、允许值、匿名块与生效几何，改写需另审 | P1 | 读取模板编译 |
| A26 | 外部参照管理 | XREF / AttachXref / ResolveXrefs / BindXrefs | L1/L3 | xref_project.py、checks.py scan、api_runner.py + AcadExtension.cs | 清点路径、加载状态、嵌套和绑定前后对象差异 | P0 | 五图四参照项目重定位实测，绑定另审 |
| A27 | 图像、底图与裁切 | IMAGEATTACH / PDFATTACH / XCLIP / PDFIMPORT | L3 | api_runner.py + native_circle.scr 扩展 | 页码、参照路径、插入点、旋转比例与裁切范围 | P1 | 待实现任务代码 |
| A28 | 长度、对齐、半径、直径 | DIMLINEAR / DIMALIGNED / DIMRADIUS / DIMDIAMETER | L1 | dim_association.py、cad.py run、verify_dxf.py number | 原生 DIMENSION、定义点、实测、展示和基准轮廓对照 | P0 | 实测声明范围，歧义转 REVIEW |
| A29 | 角度、弧长、坐标及尺寸链 | DIMANGULAR / DIMARC / DIMORDINATE / DIMCONTINUE / DIMBASELINE | L3 | api_runner.py + ez_circle.py 扩展 | 角度单位、弧长 Rθ、坐标基准与闭合差，需扩充验证器 | P1 | 受验收器限制 |
| A30 | 线性公差与配合 | DIMTOL / DIMTP / DIMTM / DIMPOST | L1/L3 | gb_plate.py FIT、fit.py、retrofit.py | H7 后缀和 Ø32 真值，极限偏差另核标准表 | P0 | H7 和双向公差实测 |
| A31 | 几何公差与基准 | TOLERANCE / FeatureControlFrame / DXF 1 | L1 | gb_plate.py generate、oracle | 原生框 1 个，圆柱公差区 Ø0.05、A 基准、指向 | P0 | 实测 |
| A32 | 粗糙度、螺纹、焊接符号 | INSERT / ARC / DIMPOST / MLEADER | L1/L3 | gb_plate.py、api_runner.py | Ra 3.2 属性与指向、螺纹两圆弧、焊缝尺寸按任务单 | P0 | 前两类实测 |
| A33 | 填充、剖面及渐变 | HATCH / HATCHEDIT / Hatch.EvaluateHatch / GRADIENT | L1/L3 | gb_plate.py hatch、dxf_ops.py put | 闭合边界、图案方向、面积、岛孔，渐变另审 | P0 | ANSI31 实测 |
| A34 | 三视图与剖切 | 投影对正 / SECTIONPLANE / VIEWBASE / VIEWSECTION | L1/L3 | frame_audit.py、gb_plate.py、api_runner.py | 第一角俯下左在右，A-A 过中心并扣孔，面积 2496 | P0 | A2 教学样板、18 条框线与 12 个字段 |
| A35 | 布局与视口 | LAYOUT / MVIEW / Viewport.CustomScale / Locked | L1 | dxf_ops.py viewports、cad.py inspect | 纸幅、视口中心、高度比、组码 90 锁定标志 | P0 | 实测 |
| A36 | 打印与页面设置 | PLOT / -PLOT / PUBLISH / CTB / STB | L1 | engine.py plan、checks.py pdf | PDF 页数、纸面、墨迹及内框边距，CTB/STB 匹配 | P0 | CTB 实测 |
| A37 | 属性块 BOM、表格与链接 | DATAEXTRACTION / TABLE / DATALINK / Table.SetTextString | L1/L3 | cad_bom.py、bom_excel.py、dxf_ops.py | 同号冲突拦截、明细数量与模型一致，核 CSV 行数 | P1 | Excel 和属性块对账实测 |
| A38 | 审计、清理、恢复 | AUDIT / -PURGE / RECOVER / OVERKILL | L1/L3 | verify_dxf.py read、api_runner.py + native_circle.scr | 只读列出问题，修复前后需对照对象、句柄、面积和字体 | P0 | 审计实测，修复待审 |
| A39 | 实体建模与布尔 | BOX / CYLINDER / EXTRUDE / REVOLVE / SWEEP / LOFT / UNION / SUBTRACT / INTERSECT | L2/L3 | AcadExtension.cs CADSKILLBOX、api_runner.py | 3DSOLID 数、MassProperties.Volume、截面与非流形检查 | P1 | 箱体编译 |
| A40 | 曲面、网格与截取 | SURFNETWORK / SURFTRIM / SURFOFFSET / MESH / SLICE / THICKEN | L3 | api_runner.py + AcadExtension.cs 扩展 | 面积、面数、裸边、曲率、厚度及剖面 | P2 | 待实现任务代码 |
| A41 | 参数化与约束 | GEOMCONSTRAINT / DIMCONSTRAINT / PARAMETERS / AUTOCONSTRAIN | L3 | api_runner.py + native_circle.scr 扩展 | 过约束、自由度和两组参数重生成，核对关联 | P1 | 待实现任务代码 |
| A42 | 视图、视觉样式与渲染 | VIEW / VPOINT / 3DORBIT / VISUALSTYLES / RENDER | L3 | api_runner.py + AcadExtension.cs 扩展 | 相机方向、范围和渲染图尺寸，需图形会话 | P2 | 环境受限 |
| A43 | 比较、传递和图纸集 | COMPARE / ETRANSMIT / SHEETSET / Sheet Set Object API | L3 | api_runner.py + com_circle.py 扩展 | 清单、引用完整性、变更数量和内容复审，不自动外发 | P2 | 需主程序 |
| A44 | DGN、SAT、STEP、交换与专用对象 | IMPORT / EXPORT / ACISOUT / DGNIMPORT / Object Enabler | L3 | api_runner.py + native_circle.scr 扩展 | 单位、代理对象计数、几何类型及精度变化 | P2 | 安装组件相关 |
| A45 | 脚本和开发接口 | NETLOAD / APPLOAD / SCR / COM / AutoLISP / ezdxf | L1/L2/L3 | engine.py、api_runner.py、audit.lsp / com_circle.py / AcadExtension.cs / ez_circle.py | 版本探测、编译、人工审批、重开目标与日志 | P0 | 固定流程实测，任意代码未放行 |
| A46 | 垂直产品与云服务 | Civil 3D AeccDbMgd / AutoCAD Mechanical / ACC API | L3 | api_runner.py + AcadExtension.cs 扩展 | 核对产品、对象启用器、账号、服务器回执与权限 | P2 | 另需授权，不自动上传 |
