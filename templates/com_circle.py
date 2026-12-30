"""Approved payload for the AutoCAD COM adapter. Only an isolated empty instance is used."""
from pathlib import Path
import os
import pythoncom
from win32com.client import DispatchEx,VARIANT
import ezdxf

target=Path(os.environ["CAD_OUT"])/"circle.dxf"
if target.exists():
    raise FileExistsError(target)
prog=os.getenv("ACAD_PROGID","AutoCAD.Application.23")
pythoncom.CoInitialize()
app=None
doc=None
try:
    app=DispatchEx(prog)
    if app.Documents.Count:
        raise RuntimeError("Cannot establish an isolated empty instance")
    doc=app.Documents.Add()
    doc.SetVariable("INSUNITS",4)
    xyz=VARIANT(pythoncom.VT_ARRAY|pythoncom.VT_R8,[80.,60.,0.])
    doc.ModelSpace.AddCircle(xyz,20.)
    doc.SaveAs(str(target),65)
    doc.Close(False)
    doc=None
    entities=ezdxf.readfile(target).modelspace().query("CIRCLE")
    if len(entities)!=1 or abs(entities[0].dxf.radius-20)>1e-7:
        raise ValueError("Wrong exported radius")
finally:
    if doc is not None:
        doc.Close(False)
    if app is not None and not app.Visible and app.Documents.Count==0:
        app.Quit()
    pythoncom.CoUninitialize()
