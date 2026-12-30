"""Reviewed API payload example. Uses the output folder allocated by api_runner."""
from pathlib import Path
import os,ezdxf
dest=Path(os.environ["CAD_OUT"])/"circle.dxf"
doc=ezdxf.new("R2018",units=4)
doc.modelspace().add_circle((80,60),20)
with dest.open("x",encoding="utf-8") as file:
    doc.write(file)
check=ezdxf.readfile(dest).modelspace().query("CIRCLE")
if len(check)!=1 or abs(check[0].dxf.radius-20)>1e-7:
    raise ValueError("Wrong exported radius")
