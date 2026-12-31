# 外来图与图框复核 / Drawing review

## 先看本机运行的是哪个版本

在安装有相应许可的 Windows 机器上运行，$py 为包含 ezdxf、pypdf 的 Python 3.12。输出目录需全新。按指定年份定位 Core Console，通过两次 ACADVER 读数识别宿主。2019 对应 23.0，2025 对应 25.0。报告包含第一角法 C06 的 8 个尺寸、原件摘要复核结论和重开结论。缺主程序则输出 SKIP_HOST_NOT_FOUND，退出码 2。

```powershell
& $py -B scripts/host_probe.py 2019 out/acad19
& $py -B scripts/host_probe.py 2025 out/acad25
& $py -B scripts/gb_plate.py make review-plate.dxf
& $py -B scripts/frame_audit.py review-plate.dxf assets/c06-frame.json C06-160
```

## 项目模板

C06 以 A2 横向、模型 1:1、毫米为基准。矩形边框和标题栏共有 18 条线、12 处文字。核对图名、图号、材料、比例、图幅、张次、文字位置、字高、方向及可见性。标题栏的签审栏必须按提供的项目要求留空或由授权人填写。内置教学模板保留空白签审区。EC04 检查 B 版材料和变更后的图号。字段或分格不符时会中断。

其他项目先从获批 DXF 建立与 [示例配置](../assets/c06-frame.json) 同结构的独立 JSON。仅适用直线框及直接 TEXT 字段。每条 segments 记录图层、图层线宽（百分之一毫米）和按坐标排序的两个端点。cells 中固定文字用 label，业务字段用 field。用 --fields 指向含全部业务字段的独立 JSON，drawing 与命令行图号一致。标题栏是属性块时，应另建属性映射，禁止按最近距离自动猜签审内容。

使用 --authorization 时，引用由项目负责人提供的授权记录。必填 template、profile_sha256、scope、approver、record、drawings。核对独立模板摘要、项目使用范围和图号清单，签字真伪由项目方核验。缺依据保留 PENDING，登记成功仅表示引用匹配，交付仍为 HOLD。禁止 Agent 填写虚假签名。

## English

Run the commands above from the skill root. Each probe checks the host version before and after DWG readback. A missing installation returns a skip. The C06 training profile checks 18 segments and 12 title cells in a flat, millimetre DXF. For a controlled project, map the approved drawing to a separate profile and provide --fields and --authorization. Reference matching covers the supplied profile digest, scope and drawing list. Signature review and issue remain with the project owner. Block attributes and custom sheets require their own mappings.

## C06-160 教学项目认可记录

项目委托人已认可 C06 定位板这一张 A2 横图的 1:1 模板。核对模板、图号与摘要时使用这份限定记录。即使引用匹配，图纸仍需材料、技术和签发复核。请勿将此记录用于其他项目或 B 版。

~~~powershell
& $py -B scripts/frame_audit.py review-plate.dxf assets/c06-frame.json C06-160 --authorization assets/c06-authority.json
~~~

The project owner accepted this A2 sheet template for the C06-160 teaching exercise only. The checked reference is limited to this profile, drawing number and scale. Manufacturing release remains on hold.
