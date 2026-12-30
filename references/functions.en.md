# AutoCAD coverage and verification

L1 is a built-in workflow for the specified subset. L2 points to an adaptation template. L3 requires reviewed task-specific code and an independent verifier. P0, P1 and P2 describe priority. Only the test reports establish execution. The SOLIDWORKS desktop path and AutoCAD 2025 require host validation.

| ID | Domain | API or command | Route | File | Verification | Priority |
|---|---|---|---|---|---|---|
| A01 | Read-only drawing inventory | OPEN / DocumentCollection.Open / Database.ReadDwgFile | L1 | host_probe.py, cad.py | Check units, spaces, layer counts and the unchanged input hash | P0 |
| A02 | DWG and DXF versions | SAVEAS / DXFOUT / Database.SaveAs | L1 | cad.py | Compare ACADVER and reopen DWG. 2013 and 2018 tested | P0 |
| A03 | Batches and identifiers | accoreconsole /i /s、-PLOT | L1 | cad.py | Check every row, output names, failed-item isolation and exit status | P0 |
| A04 | Layers and entity appearance | LAYER / LayerTableRecord / LayerTable | L1 | draft.py, dxf_ops.py | Read ACI, weight, plot flag and inherited properties | P0 |
| A05 | Linetypes and display scale | LINETYPE / LTSCALE / CELTSCALE / PSLTSCALE | L1 | draft.py, checks.py | Check actual dash pattern and the printed centerlines | P0 |
| A06 | Fonts and text styles | STYLE / TextStyleTableRecord.FileName | L1 | dxf_ops.py, draft.py | List style fonts and inspect substitution logs and rendered text | P0 |
| A07 | Dimension styles | DIMSTYLE / DIMPOST / DIMLFAC | L1 | draft.py, verify_dxf.py | Check actual value, scale factor and visible text | P0 |
| A08 | Points, lines, construction lines and rays | POINT / LINE / XLINE / RAY | L1 | dxf_ops.py | Compare start, end and direction | P0 |
| A09 | Rectangles, polygons and polylines | RECTANG / POLYGON / LWPOLYLINE | L1 | draft.py, dxf_ops.py | Check vertices and closure. Flag suspected round substitutes | P0 |
| A10 | Circles, arcs and annuli | CIRCLE / ARC / add_circle / add_arc | L1 | dxf_ops.py, verify_dxf.py | Compare native center, radii and arc endpoints | P0 |
| A11 | Ellipses and elliptical arcs | ELLIPSE / AcDbEllipse | L1 | draft.py, dxf_ops.py | Verify axis, ratio and endpoint parameters | P0 |
| A12 | Splines | SPLINE / add_spline / Spline.GetFitPointAt | L1 | dxf_ops.py | Verify degree, knots and fit points | P1 |
| A13 | Multilines and traces | MLINE / MLINESTYLE / add_mline / TRACE | L3 | api_runner.py, ez_circle.py | Compare segment count, joint and line style | P1 |
| A14 | Planar solids and regions | SOLID / REGION / BOUNDARY / Region.CreateFromCurves | L2/L3 | dxf_ops.py, AcadExtension.cs | Check loop count, net area and centroid | P1 |
| A15 | Single-line text, multiline text and fields | TEXT / MTEXT / FIELD / DBText / MText | L1/L3 | dxf_ops.py, api_runner.py | Verify style, content, height and rotation | P0 |
| A16 | Leaders and multileaders | LEADER / MLEADER / add_leader / MLeader | L3 | api_runner.py, ez_circle.py | Check anchors and associated objects | P1 |
| A17 | Trim and extend | TRIM / EXTEND / IntersectWith | L1 | dxf_ops.py | Intersect lines and verify the selected endpoint | P0 |
| A18 | Offset, move and copy | OFFSET / MOVE / COPY / GetOffsetCurves | L1 | dxf_ops.py | Check offsets, coordinates and radii | P0 |
| A19 | Rotate and scale | ROTATE / SCALE / TransformBy / Matrix3d.Rotation | L3 | api_runner.py, AcadExtension.cs | Test invariant pivot, angle and scale | P1 |
| A20 | Mirror and arrays | ARRAYRECT / ARRAYPOLAR / MIRROR | L1 | dxf_ops.py | Count instances and check mirrored endpoints | P0 |
| A21 | Chamfer, fillet, break and join | CHAMFER / FILLET / BREAK / JOIN / PEDIT | L3 | api_runner.py, native_circle.scr | Verify tangency, radius, segments and closure | P1 |
| A22 | Stretch, align, explode and grips | STRETCH / ALIGN / EXPLODE / Entity.Explode | L3 | api_runner.py, AcadExtension.cs | Compare reference points, counts and attributes | P1 |
| A23 | Selection and UCS | ssget / Editor.GetSelection / UCS / TRANS | L2 | audit.lsp, AcadExtension.cs | Match handles and WCS coordinates | P0 |
| A24 | Blocks and attributes | BLOCK / INSERT / ATTDEF / ATTRIB | L1 | dxf_ops.py | Verify insertion point, block name and tags | P0 |
| A25 | Dynamic blocks | BEDIT / DynamicBlockReferencePropertyCollection | L2/L3 | AcadExtension.cs, api_runner.py | Read properties and verify evaluated geometry in the host | P1 |
| A26 | External references | XREF / AttachXref / ResolveXrefs / BindXrefs | L1/L3 | xref_project.py, checks.py, api_runner.py, AcadExtension.cs | Check paths, nesting and loaded state before binding | P0 |
| A27 | Raster images and underlays | IMAGEATTACH / PDFATTACH / XCLIP / PDFIMPORT | L3 | api_runner.py, native_circle.scr | Check page, transform and clip | P1 |
| A28 | Length, aligned, radial and diametric dimensions | DIMLINEAR / DIMALIGNED / DIMRADIUS / DIMDIAMETER | L1 | dim_association.py, cad.py, verify_dxf.py | Compare definition points, displayed values and real features | P0 |
| A29 | Angular, arc, ordinate and chained dimensions | DIMANGULAR / DIMARC / DIMORDINATE / DIMCONTINUE / DIMBASELINE | L3 | api_runner.py, ez_circle.py | Check units, baseline and closure. Extend the verifier first | P1 |
| A30 | Linear tolerances and fits | DIMTOL / DIMTP / DIMTM / DIMPOST | L1/L3 | gb_plate.py, fit.py, retrofit.py | Check live measurement and controlled fit suffix | P0 |
| A31 | Geometric tolerances and datums | TOLERANCE / FeatureControlFrame / DXF 1 | L1 | gb_plate.py | Check the feature control frame and datum connection | P0 |
| A32 | Surface texture, thread and weld symbols | INSERT / ARC / DIMPOST / MLEADER | L1/L3 | gb_plate.py, api_runner.py | Inspect surface, thread arcs, weld leg and leader placement | P0 |
| A33 | Hatches and gradients | HATCH / HATCHEDIT / Hatch.EvaluateHatch / GRADIENT | L1/L3 | gb_plate.py, dxf_ops.py | Check closed boundaries, pattern and area | P0 |
| A34 | Orthographic and sectional views | 投影对正 / SECTIONPLANE / VIEWBASE / VIEWSECTION | L1/L3 | frame_audit.py, gb_plate.py, api_runner.py | Verify first angle, alignment and net cut area | P0 |
| A35 | Layouts and viewports | LAYOUT / MVIEW / Viewport.CustomScale / Locked | L1 | dxf_ops.py, cad.py | Check paper size, scale and viewport lock | P0 |
| A36 | Printing and publication | PLOT / -PLOT / PUBLISH / CTB / STB | L1 | engine.py, checks.py | Read PDF page count, size, margins and ink | P0 |
| A37 | BOM, tables and linked data | DATAEXTRACTION / TABLE / DATALINK / Table.SetTextString | L1/L3 | cad_bom.py, bom_excel.py, dxf_ops.py | Compare IDs, quantities, available metadata and saved spreadsheet | P1 |
| A38 | Audit, purge and recovery | AUDIT / -PURGE / RECOVER / OVERKILL | L1/L3 | verify_dxf.py, api_runner.py, native_circle.scr | Report errors and compare objects before and after an approved repair | P0 |
| A39 | Solid modeling and booleans | BOX / CYLINDER / EXTRUDE / REVOLVE / SWEEP / LOFT / UNION / SUBTRACT / INTERSECT | L2/L3 | AcadExtension.cs, api_runner.py | Check solid count and analytic volume. Box sample compiled | P1 |
| A40 | Surfaces and meshes | SURFNETWORK / SURFTRIM / SURFOFFSET / MESH / SLICE / THICKEN | L3 | api_runner.py, AcadExtension.cs | Check area, boundaries, curvature and thickness | P2 |
| A41 | Parametric constraints | GEOMCONSTRAINT / DIMCONSTRAINT / PARAMETERS / AUTOCONSTRAIN | L3 | api_runner.py, native_circle.scr | Check conflicts and regenerate at two parameter values | P1 |
| A42 | Display and rendering | VIEW / VPOINT / 3DORBIT / VISUALSTYLES / RENDER | L3 | api_runner.py, AcadExtension.cs | Check camera and rendered bounds | P2 |
| A43 | Drawing comparison, transmittal and sheet sets | COMPARE / ETRANSMIT / SHEETSET / Sheet Set Object API | L3 | api_runner.py, com_circle.py | Reconcile file manifest, dependencies and changed objects | P2 |
| A44 | DGN, SAT and model exchange | IMPORT / EXPORT / ACISOUT / DGNIMPORT / Object Enabler | L3 | api_runner.py, native_circle.scr | Check units and loss of specialized objects | P2 |
| A45 | Development interfaces | NETLOAD / APPLOAD / SCR / COM / AutoLISP / ezdxf | L1/L2/L3 | engine.py, api_runner.py, audit.lsp, com_circle.py, AcadExtension.cs, ez_circle.py | Verify host revision, approval, compilation and read-back | P0 |
| A46 | Vertical products and cloud services | Civil 3D AeccDbMgd / AutoCAD Mechanical / ACC API | L3 | api_runner.py, AcadExtension.cs | Confirm product-specific access and server receipt | P2 |
