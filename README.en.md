# AutoCAD drafting and drawing verification

[中文](README.md) · [English](README.en.md) · [v2.1.1](CHANGELOG.md) · [ZIP](https://github.com/2019075977-blip/autocad-plot/releases/download/v2.1.1/autocad-skill.zip) · [完整双技能包 / Both skills](https://github.com/2019075977-blip/autocad-plot/releases/download/v2.1.1/CAD-SW-Skills-v2.1.1.zip)

**Version 2.1.1 scored 90/100**, up from 86 on the same rubric. GPT-6-Luna independently tested the release. No veto condition was triggered. [Assessment](docs/validation.en.md) · [Independent JSON](docs/evidence/luna-final-211.json) · [Scorecard](docs/scorecard.xlsx)

[Nested Xrefs](references/xref-project.md) · [Dimension links](references/association.md) · [Frame and host](references/recheck.md) · [LP-21 drawing](examples/LP-21-01.pdf)

Create editable drawings from dimensions, inspect existing CAD files and plot by layout or model window. The quick plate example produces four native circles and eight measured dimensions.

![定位板三视图、螺纹与 A-A 全剖 / Datum plate views and section](docs/c06.png)

## Quick start

Download the skill ZIP or clone the repository to the directory named `autocad-skill`. Use Windows and Python 3.12 x64. Place both skills in sibling folders when using the integrated workflow. In a fresh PowerShell session run the following.

```powershell
$folder = Join-Path $HOME '.agents\skills\autocad-skill'
git clone https://github.com/2019075977-blip/autocad-plot.git $folder
Set-Location $folder
python -m venv .venv
$py = (Resolve-Path '.\.venv\Scripts\python.exe').Path
& $py -m pip install --only-binary=:all: -r requirements.txt
& $py -B scripts/cad.py check assets/flange.json
```

For a ZIP install, change to the extracted skill folder and start with the `python -m venv .venv` line. Run the next commands in that PowerShell session. If you open a new one, restore `$py` with the Resolve-Path line above. For the joint package, use the interpreter shown by doctor.

Ask your agent in a new session.

> Use $autocad-skill to draw a 150 × 90 × 12 mm aluminum plate. Put four Ø10 holes 15 mm from adjacent edges. Deliver A3 landscape DWG, DXF, PDF and read-back measurements.

Or run this from the cloned folder.

```powershell
& $py -B scripts/quick.py plate out/plate --id PL-150 --width 150 --height 90 --thickness 12 --hole 10 --edge 15 --material Aluminum
```

- Use `cad.py inspect`, `run` or `batch` to convert drawings, verify model-space dimensions and plot PDF sheets. DWG and PDF output require full desktop AutoCAD with Core Console, metric templates, plot styles and Poppler.
- Use `dxf_ops.py` for offline geometry, `gb_plate.py` for the full-section reference part and `retrofit.py` for a recognized copy of that template.
- Use `cad_bom.py` to extract attributed blocks and `laser.py` for rectangular nesting and two-bend U covers. Review the nominal geometry in CAM before processing.

[Reference drawing](examples/C06.pdf) · [Nominal cut layout](examples/laser-CUT.dxf) · [BOM workbook](examples/CAD-BOM.xlsx)

Excel export requires the Node runtime bundled with Codex and @oai/artifact-tool. Technical examples use Chinese annotations. Verify fonts, view direction, allowable tolerances, approved materials and drawings before release.

## What has been tested

Simplified Chinese AutoCAD 2019 Core Console was used for real plots. The AutoCAD 2025 extension compiled against .NET 8 references. Host validation for 2025 remains pending. The joint test suite recorded 13 passes and 1 skip. Four of five industry scenarios met their stated review criteria. The native cross-application scenario is partial. These examples are for engineering review. Unconfirmed inputs keep production release on hold.

Approval is required before running any newly generated API code. The review dialog is single-use and runs with the operator's permissions. Read back the actual state before any retry.

[Full English tutorial](docs/tutorial.en.md) · [Coverage and verification](references/functions.en.md) · [Bilingual release notes](CHANGELOG.md) · [Companion skill](https://github.com/2019075977-blip/solidworks-cad)

## Verify this release

Read the [project frame check](docs/evidence/c06-accepted.json) and [operator trial record](docs/evidence/operator-trial.json). The accepted frame applies only to the C06-160 teaching sheet. Each new API job requires a separate review.

The final run passed 62 unit tests. Strict readback checked 166 dimensions across 48 bundled DXF files. Six equipment templates produced 43 drawing sheets and two flat-pattern files. [Detailed results](docs/final-review.json)

[Rubric and 14 measured tasks](docs/validation.en.md) · [Paired run evidence](docs/verification.json) · [Chinese scoring sheet](docs/rubric.zh.md)

The joint public archive includes source, DXF, STEP, STL, PDF, Excel and audit records. The last-saved-by field was cleared or replaced in DXF files. Original DWG and IGES samples containing workstation metadata stay local. In the combined public archive, use `& $py -B tests/industry.py --exchange-only` for a limited replay. Cases requiring the omitted DWG files are marked partial. On a licensed AutoCAD workstation run `& $py -B tests/run_acceptance.py fresh-test --autocad` to rebuild and read back the outputs.

[Advanced plate DXF](examples/C06.dxf) · [Luna input](examples/LUNA-PLATE-001.json) · [Four-hole plate DXF](examples/LUNA-PLATE-001.dxf) · [PDF](examples/LUNA-PLATE-001.pdf)
