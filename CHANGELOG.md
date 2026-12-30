# 更新日志 / Changelog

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
