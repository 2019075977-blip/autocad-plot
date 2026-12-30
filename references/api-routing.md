# AutoCAD API 路由和脚本索引

[功能矩阵](functions.md) · [版本](versions.md) · [任务格式](jobs.md) · [安全](safety.md)

## 选路

1. 找到已有图先执行 `cad.py inspect`，保存源图摘要、布局、单位、依赖、模型和空间分布。DXF 可只用 `dxf_ops.py inspect`。客户原件不写回。
2. 工程图交付 DWG / DXF / PDF，选 `cad.py run`。只要 DXF 或本机没有可用 AutoCAD 时，选 `dxf_ops.py make` 或 `gb_plate.py make`。需要多页或按窗口打印时使用 `jobs[].sheets`，不要把图幅适配当作真实比例。
3. 复杂事务、动态块、三维实体和数据库级读取，选受信任的 .NET 插件。Windows 桌面会话适合 COM。原生命令可用 LISP 或 SCR，但必须核对提示版本及语言。专用对象、云和垂直模块需要实际宿主和授权。只有走不通固定分支时才编写扩展代码。

## 脚本清单

| 文件 | 入口和输出 |
|---|---|
| `scripts/cad.py` | `check / inspect / run / batch`。调用控制台，先保存、再重开 DWG 作 DXF 对照，生成校核报告 |
| `scripts/engine.py` | `autocad / seed / copy_input / run / save / inspect / plan`，定位程序、复制输入、对话式打印、状态快照 |
| `scripts/draft.py` | `Drawing / flange / border / layer_specs`，将受限几何声明转换为原生命令。含 ELLIPSE、真实剖面填充与尺寸样式 |
| `scripts/checks.py` | `scan / check_cad / pdf`，组码、实体、视口、尺寸、图幅和 PDF 墨迹检查 |
| `scripts/verify_dxf.py` | `verify_dxf.py 图.dxf [验收条件.json]`，逐个读取测量值、展示块和定义点，按条件复核圆弧、层、数量 |
| `scripts/dxf_ops.py` | `make 输入.json 新文件.dxf`、`inspect 图.dxf`、`extract 图.dxf 新文件.csv`，使用 ezdxf，不启动 CAD |
| `scripts/gb_plate.py` | `make 新文件.dxf` 或 `verify 文件.dxf`。C06 第一角法标准化训练题，按独立坐标表及几何关联验收 |
| `scripts/api_runner.py` | `plan / review / status`。审批与读回扩展代码，不参与日常尺寸任务 |

## 两套 JSON 不要混用

`assets/flange.json`、`plate.json`、`grid.json` 是控制台任务，以 `jobs` 开头。`assets/ops.json` 是离线编辑任务，包含 `layers / blocks / entities / edit / viewports / expect`。离线脚本只写全新的 DXF。`source` 可指已知 DXF，用 `bindings` 将本地 ID 绑定到盘点所得十六进制句柄。含原生标注的源图不能直接按几何编辑，需先处理关联与重建。

`entities` 的每一项以 `[ID,图层,操作,参数...]` 开头。命名唯一。关键参数如下。

| 操作 | 参数与约束 |
|---|---|
| line、point、xline、ray | 两点或点与方向。point 仅一个点 |
| circle、arc | 圆心、半径。弧再加起止角，单位度 |
| ellipse | 中心、长轴向量、短长轴比，可加起止参数，单位弧度 |
| poly、spline | 真实多边形顶点和闭合布尔值，或单个拟合点数组。不得用于拟合设计圆弧 |
| text、mtext | 插入点、纸面字高、文字。不得替代尺寸 |
| solid、hatch | 三角或四角顶点数组。填充另给比例、旋转角 |
| linear、aligned | 两个定义点、尺寸线位置、角度。aligned 改为两点加偏移距离 |
| diameter、radius | 圆心、曲线上的测量点、文字位置，测量点需按目标半径复算 |
| insert | 块名、插入点、属性字典。块定义与示例一致 |

`edit` 在构造尺寸前执行。`trim / extend` 为直线指定 start 或 end 和一条边界直线的两点。`offset` 给定有符号距离。`mirror` 为竖直轴的 X 值。`move / copy` 给位移向量。`polar` 给总数和中心，`linear_array` 给总数和步进。复制阵列不创建关联阵列对象。动态块和关联约束需原生接口。`expect` 的圆半径以 `[x,y,r]` 表示，弧再给起止角；控制台 `rules.holes` 用直径。

## 模板选择

- [ez_circle.py](../templates/ez_circle.py) 和 [request.json](../templates/request.json) 是离线审批例，写出一个 CIRCLE。先 plan，由人批准后才 review 执行。
- [com_circle.py](../templates/com_circle.py) 用 DispatchEx、ModelSpace.AddCircle、SaveAs。`ACAD_PROGID` 指定已注册版本。仅空白独立会话，失败不接管用户文档。把审批请求的 code 改成此文件前要重做计划。
- [native_circle.scr](../templates/native_circle.scr) 用 Core Console 的原生命令与 LISP 表达式，审批引擎为 acad-script，需要一份空白毫米 DWG 工作副本。仅接受可显示的源码。若宿主限制 SCR，停止并选 DXF 路线。
- [audit.lsp](../templates/audit.lsp) 是只读选集盘点。先审阅完整代码，由用户在允许的受信任位置 APPLOAD，执行 CADSKILLREPORT。数字来自 entget 的组码，不能替代全量几何验收。
- [AcadExtension.cs](../templates/AcadExtension.cs) 跟 [2019 项目](../templates/Acad2019.csproj) 或 [2025 项目](../templates/Acad2025.csproj) 编译。将 AcadDir 指向相应安装目录。2019 用桌面开发工具的 MSBuild，2025 用 dotnet build。禁止复制厂商 API 到插件目录。`CADSKILLINSPECT` 输出实体分类和动态块属性。`CADSKILLBOX` 要求在启动宿主前指定全新的 `CAD_OUT`，保存并重读 120×70×20 的箱体，体积应为 168000 mm³。NETLOAD 需宿主允许并由人审批。外部 C# 执行器不能直接运行加载型 DLL。

### 运行时

Python 3.12 x64 已测试，依赖见 [requirements.txt](../requirements.txt)。实际 DWG/PDF 还需要 AutoCAD、样板、DWG To PDF.pc3、可用打印样式和 Poppler。基础 JSON 检查可以独立运行。遇到环境缺失，报告实际少了什么，保留输入和可回读的 DXF。
