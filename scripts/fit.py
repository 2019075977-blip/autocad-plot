"""Small explicit fit lookup. Refuse unlisted sizes and classes."""
import argparse,json
from pathlib import Path
from decimal import Decimal

def limits(diameter,combination,table):
    d=Decimal(str(diameter))
    matches=[row for row in table if Decimal(str(row["above"]))<d<=Decimal(str(row["through"]))
             and row["pair"]==combination]
    if len(matches)!=1:
        raise ValueError("该尺寸段或配合未纳入核对表，请查项目批准版本")
    row=matches[0]
    el,eu,sl,su=map(lambda n:Decimal(str(n))/1000,row["um"])
    if not el<=eu or not sl<=su or not row["source"]:
        raise ValueError("上下偏差或数据来源无效")
    return dict(nominal_mm=float(d),pair=combination,hole_mm=[float(d+el),float(d+eu)],
                shaft_mm=[float(d+sl),float(d+su)],gap_mm=[float(el-su),float(eu-sl)],
                basis=row["source"],status="校核示例，需项目复核")


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("size")
    cli.add_argument("pair")
    cli.add_argument("--table",type=Path,default=Path(__file__).resolve().parents[1]/"assets/fit-table.json")
    args=cli.parse_args()
    print(json.dumps(limits(args.size,args.pair,json.loads(args.table.read_text(encoding="utf-8-sig"))),ensure_ascii=False,indent=2))
