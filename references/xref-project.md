# 嵌套 DWG 外参项目复核 / Nested DWG attachment review

## 复现推料机工作副本实测

从 autocad-skill 根目录打开 PowerShell。$py 为已装本技能依赖的 Python 3.12。$project 指向一次由同一版本生成的 P-100 完整工程目录。若使用公开包，先在安装 AutoCAD 2019 简体中文版的已授权主机上运行配套 solidworks-skill 的 pusher 示例，并选择 --drawings cad。公开包已移除带工作站信息的 DWG 样本。

~~~powershell
& $py -B scripts/xref_project.py demo "$project\二维工程图" .\xref-p100
& $py -B scripts/xref_project.py verify .\xref-p100\project\project.json .\xref-review
& $py -B tests/test_xref_project.py -v
~~~

第一条建立两个评审用 DWG 宿主。总图附着 P-100 装配图和 DETAILS 子图，子图附着 P-004 台板图与 P-005 图。每幅零件图保持原始几何。第二条可在其他新的目录独立复查整个依赖树。每次复查均按相对目录建立 backup 和 work，单独启动五次 Core Console，核验所有节点。源工程、清单、备份和工作副本的 SHA-256 须完全匹配。核对 DXFOUT 中直接插入点、单位比例、零旋转和各布局的直接尺寸。核查宿主块表和控制台实际加载的绝对地址，要求均指向批准的工作副本。导出的中间 DXF 可能缺外参块定义，禁止把它当成绑定好的独立成品图。

本机实测 5 个 DWG，主图加载 4 个外参，含 2 个嵌套外参。三张来源图的直接尺寸分别为 3、8、7 个。另建一个缺少 P-005 的临时副本，宿主返回标志 20，核对器拦截。完整示例标志为 52。验收以外参附着、已解析、路径和数值同时满足为准。证据在联合包 evidence/xref-project.json。

## 使用已有授权清单

从可信项目明细取得文件范围与摘要，使用相对清单所在目录的正斜杠路径。将下面的示意字段换为项目真实数据。每个文件均需注明所有布局的直接尺寸，含重复值。附着名称在整棵树中唯一。坐标以当前父图坐标系的毫米计。

~~~json
{
  "main": "MAIN.dwg",
  "files": {
    "MAIN.dwg": {
      "sha256": "替换为受控文件的 64 位小写十六进制摘要",
      "dimensions": [],
      "attachments": {"PLATE": {"file": "parts/PLATE.dwg", "xyz": [600, 0, 0]}}
    },
    "parts/PLATE.dwg": {
      "sha256": "替换为受控文件的 64 位小写十六进制摘要",
      "dimensions": [12, 90, 160],
      "attachments": {}
    }
  }
}
~~~

脚本只接受受信任的本地 DWG、相对路径、毫米、单次模型空间附着、同一方向与 1:1 插入。清单最多 100 个文件。不同目录同名、引用循环、文件缺失、路径越界、符号链接重定向、摘要变化、未解析或覆盖型外参均须停下检查。其他图像、字体、PDF 底图、布局嵌套和高度定制的文字样式另作专门核对。AutoCAD 打开 DWG 时可能先自行解析外部资源，故此流程只用于已经授权并核实来源的工程，不能作为打开未知文件的隔离环境。

只有 report.json 中 CHECKED_ATTACHMENTS_ONLY 对应上述已核项目。snapshot.json 是工作区状态快照。失败后先查快照与 readback 中的日志，再依据现状另建目录。原始日志可能带有本机目录、外参和项目名称，外发前需审查脱敏。该推料机实测来自自建工程，真实客户工程仍须按其文件清单单独复测。

## English

From the AutoCAD skill folder, run the demo command above against the drawing directory of a generated P-100 project. A licensed Simplified Chinese AutoCAD 2019 workstation is required for this host test. For a fresh public install, first run the companion pusher workflow with --drawings cad. The second command independently validates the five-file manifest from a new location. The third runs seven offline regressions.

The checker compares declared SHA-256 values with originals, independent backups and relocated working copies. It verifies actual resolved host paths, relative DWG attachments and direct model-space insertion transforms. Model and paper-space dimension labels and measurements are checked for all five drawings. The manifest uses forward paths relative to its own directory, one unique attachment alias per definition and millimetre coordinates. Duplicate basenames, cycles, path escapes, missing inputs, overlays and stale content stop verification. The P-100 exercise includes two nesting levels with four loaded references and 18 direct dimensions. A live missing-sheet test was rejected.

Use only authorized, trusted files. AutoCAD can resolve references while opening a drawing, before the checker reads its log. It provides no isolation from untrusted projects. Inspection covers unit scale, zero rotation and one insert per direct reference. Fonts, underlays, layouts with nested content and actual project sign-off require separate review. A CHECKED_ATTACHMENTS_ONLY result in report.json refers to this scope. Preserve local logs for diagnosis and redact them before sharing.
