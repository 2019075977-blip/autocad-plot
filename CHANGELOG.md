# 更新日志 / Changelog

## v2.1.1

### 中文

- 原表独立复核从 86 分提高到 90 分，7 条否决项均未触发。AutoCAD 2019 联合实测 13 项通过，S07 因缺 SOLIDWORKS 主程序跳过。
- C06-160 教学项目 A2 横向图框获得项目委托人认可。校核了 18 条线、12 个字段及配置摘要。范围限该图号和 1:1 模板。
- 审批练习的第一份计划由本人拒绝，输出为空。第二份计划单独批准，重开 DXF 后核实有一个 R20 圆。两份一次性计划均拦截重放。
- 仍需 SOLIDWORKS 原生文档、配合和 BOM 的工作站验证，以及 AutoCAD 2025 实测。样件维持待审状态，后续扩展代码需分别审批。

### English

- The independent result rose from 86 to 90 on the original rubric. All seven veto checks were clear. The AutoCAD 2019 run passed 13 cases. S07 requires a licensed SOLIDWORKS host.
- The project owner accepted the A2 landscape title frame for the C06-160 teaching exercise at 1:1. We checked 18 segments, 12 cells and the profile digest.
- The operator rejected the first exercise and approved a second request. The first produced no files. The second yielded one verified R20 circle. Both consumed plans rejected replay.
- SOLIDWORKS native documents, solved mates, drawing BOM and AutoCAD 2025 host operation remain pending. Engineering release is on hold. Each new extension requires its own decision.

[中文教程](https://github.com/2019075977-blip/autocad-plot/blob/v2.1.1/docs/tutorial.md) · [English guide](https://github.com/2019075977-blip/autocad-plot/blob/v2.1.1/docs/tutorial.en.md) · [Luna 独立复核](https://github.com/2019075977-blip/autocad-plot/blob/v2.1.1/docs/evidence/luna-final-211.md) · [Review](https://github.com/2019075977-blip/autocad-plot/blob/v2.1.1/docs/validation.en.md)

## v2.1.0　2026-12-30

### 中文

- 新增嵌套 DWG 外参的重定位与摘要复查。P-100 项目用 5 张 DWG 验证 4 个外参，缺件时拦截。
- 对 166 个尺寸分别核对原生关联记录、几何见证和设计意图，拦截 68 个错引或错位负例。C01 副本孔径从 Ø14 调整到 Ø16，标注在重开后保留新读数。
- 新增 A2 标题栏和宿主版本核对、真人审批练习及 LP-21 四孔板实测。
- 原表独立实测从 80 分提高至 86 分。62 项单元测试全部通过，联合验收 13 项通过、1 项待 SOLIDWORKS 实机。当前保留 9 分原生 SW、2 分项目批准模板、2 分真人审批操作及 1 分 AutoCAD 2025 实机的缺口。
- 独立安装请选择对应的 skill.zip。联合包包含两套源码、复评表、验收脚本和脱敏样图。公开样本省略带工作站信息的 DWG、IGES。旧目录存在时先备份并核对个人修改。

### English

- Relocate and check a five-DWG project with four attached references. The missing-reference case was rejected.
- Verify persistent links, geometric witnesses and explicit design intent across 166 dimensions. Rejected 68 negative samples. A linked diameter changed from 14 to 16 mm and persisted after DWG reopen.
- Added an A2 frame checker, host probes, a human approval exercise and the LP-21 plate sample.
- GPT-6-Luna independently awarded 86/100, up from 80. All 62 unit tests passed. The joint run passed 13 checks and skipped one native SOLIDWORKS test. Outstanding evidence covers native SOLIDWORKS operation (9 points), project template approval (2), human approval and rejection (2), and AutoCAD 2025 host operation (1).
- Use the individual skill ZIP for one installation. The joint ZIP includes both source trees, the scorecard, tests and sanitized samples. Original DWG and IGES containing workstation metadata stay local. Back up custom changes before updating.

[中文教程](https://github.com/2019075977-blip/autocad-plot/blob/v2.1.0/docs/tutorial.md) · [English tutorial](https://github.com/2019075977-blip/autocad-plot/blob/v2.1.0/docs/tutorial.en.md) · [逐项复查](https://github.com/2019075977-blip/autocad-plot/blob/v2.1.0/docs/review.zh.md) · [Independent results](https://github.com/2019075977-blip/autocad-plot/blob/v2.1.0/docs/validation.en.md)

## v2.0.0　2026-12-30

### 中文

- 36 项单元测试通过。联合实测 13 项通过，1 项等待 SOLIDWORKS 桌面许可环境。六种非标模板离线生成 43 张配套图。
- 加严直径、孔数、螺纹和公差的完整显示文字校验，拦截附加数字、负号和虚假公差。新增按布局严格盘点和回归测试。
- 新增参数化四孔板、平法兰和 C06 快捷入口。尺寸校核包含定义点、圆半径、显示块和 DWG 重开后的对照。
- 新增离线编辑、镜像、阵列、属性块 BOM 和 Excel 导出。增加已知模板改图、范围受限的公差表、U 形罩展开和矩形排版。
- 修复直径重复前缀、悬空尺寸放过、组码 42 的 -1 缓存读数、BOM 单位和版次冲突。添加失败隔离和反例测试。
- 目录安装名为 `autocad-skill`，原仓库地址继续有效。旧版工作目录保留时请用显式技能名，避免路由歧义。
- 增加 L1 固定流程、L2 调用模板、L3 真人批准执行器，以及 46 项本产品业务矩阵。联合包提供 100 分复查表、14 道基础题、5 道岗位题及逐文件源码。
- GPT-6-luna 独立试用单项自评为四孔铝板 96、六销装配 99、气缸推料 84。整包独立评分 80/100，限已验证范围。AutoCAD 2019 简体中文版 Core Console 已实测，2025 的 .NET 8 引用编译通过，宿主加载待验。
- 公开包去除了 DXF 工作站身份信息，DWG 与 IGES 样本留在本地。公开包在解压目录将 `$py` 设为检查环境显示的 Python 路径，运行 `& $py -B tests/industry.py --exchange-only` 明确标记部分复查。

### English

- All 36 unit tests passed. The joint run passed 13 checks and skipped the licensed SOLIDWORKS desktop test. Six equipment templates produced 43 drawing sheets offline.
- Validate complete dimension labels in addition to measurements, including diameters, hole counts, threads and symmetric tolerances. Added tests for extra numbers, signs, altered tolerances and paper-space labels.
- Added short plate, flange and C06 commands. The verifier checks witness points, native curves, dimension display and the reopened DWG.
- Added offline geometric edits, attribute BOM, Excel output, controlled drawing revisions, limited fit checks, U-cover development and rectangular laser nesting.
- Fixed duplicate diameter symbols, detached dimension points, the DXF group 42 sentinel and conflicting BOM metadata. Added rejected samples and batch isolation checks.
- Install this version under `autocad-skill`. The GitHub repository URL is unchanged. Invoke the new name explicitly if an earlier version is installed.
- Added fixed workflows, adaptation templates, a human-approved execution path and 46 domain entries for this product. The joint toolkit includes a 100-point rubric, 14 baseline tests, 5 industrial scenarios and a source compendium.
- GPT-6-luna task self-ratings were 96 for the four-hole plate, 99 for the six-pin flange and 84 for the pusher. The separate full-package assessment was 80/100, limited to verified workflows. Simplified Chinese AutoCAD 2019 Core Console was used for real plots. The AutoCAD 2025 extension compiled against .NET 8 references. Host validation for 2025 remains pending.
- The public edition removes workstation metadata from DXF and omits original DWG and IGES samples. Set `$py` to the Python path shown by doctor. Use `& $py -B tests/industry.py --exchange-only` in the extracted joint archive for a partial replay.

[中文首页](https://github.com/2019075977-blip/autocad-plot/blob/v2.0.0/README.md) · [English overview](https://github.com/2019075977-blip/autocad-plot/blob/v2.0.0/README.en.md) · [完整版本 / Release](https://github.com/2019075977-blip/autocad-plot/releases/tag/v2.0.0)
