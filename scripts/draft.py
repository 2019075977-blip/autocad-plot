"""Convert dimensioned model-space geometry to native AutoCAD entities (mm)."""
from collections import Counter
import math
import re
import unicodedata

PAPERS = {"A0": (841, 1189), "A1": (594, 841), "A2": (420, 594),
          "A3": (297, 420), "A4": (210, 297)}
PROFILES = {"mechanical": "M", "architecture": "A", "structure": "S",
            "electrical": "E", "plumbing": "P", "hvac": "H", "civil": "C",
            "process": "PI", "general": "G", "custom": "X"}
# Each preset can be overridden per project. Values are hundredths of a mm.
LAYERS = {"object": (7, 50, "Continuous"), "thin": (7, 25, "Continuous"),
          "hidden": (3, 25, "AP_HIDDEN"), "axis": (1, 25, "AP_CENTER"),
          "dim": (2, 25, "Continuous"), "text": (7, 25, "Continuous"),
          "hatch": (4, 25, "Continuous"), "frame": (7, 70, "Continuous"),
          "table": (7, 25, "Continuous"), "cut": (7, 50, "Continuous")}
WEIGHTS = {0,5,9,13,15,18,20,25,30,35,40,50,53,60,70,80,90,100,106,120,140,158,200,211}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def real(v, positive=False):
    require(type(v) in (int, float) and math.isfinite(v) and abs(v) < 1e12
            and (not positive or v > 0), f"数值无效或超范围 {v!r}")
    return float(v)


def number(v):
    s = f"{real(v):.10f}".rstrip("0").rstrip(".")
    return s if "." in s else s+".0"


def xy(p):
    require(isinstance(p, (tuple, list)) and len(p) == 2, f"需二维坐标 {p!r}")
    return real(p[0]), real(p[1])


def verify_circles(actual,expected):
    """Match once per required center, in model mm. Do not infer holes from blocks."""
    used=set()
    for layer,x,y,diameter in expected:
        matches=[i for i,(name,cx,cy,d) in enumerate(actual)
                 if i not in used and (not layer or name==layer)
                 and max(abs(x-cx),abs(y-cy),abs(diameter-d))<=1e-6]
        require(matches,f"缺少指定圆或孔径不符，图层 {layer or '任意'}，圆心 ({x:g},{y:g})，直径 {diameter:g}")
        used.add(matches[0])


def requested_holes(job):
    required=[]
    groups=job.get("rules",{}).get("holes",[])
    require(isinstance(groups,list),"rules.holes 须为数组")
    for group in groups:
        require(isinstance(group,dict) and set(group)<={"layer","diameter","centers"}
                and isinstance(group.get("centers"),list) and group["centers"],"请提供孔径和孔中心列表")
        d=real(group["diameter"],True)
        for center in group["centers"]:
            required.append((group.get("layer"),*xy(center),d))
    return required


def pt(p):
    return "'(" + " ".join(map(number, xy(p))) + ")"


def q(s):
    require(isinstance(s, str) and len(s) <= 220 and all(ord(c) >= 32 for c in s),
            f"文字过长、非字符串或含控制字符 {s!r}")
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def ratio(s):
    require(isinstance(s, str) and re.fullmatch(r"\d+(?:\.\d+)?:\d+(?:\.\d+)?", s), f"比例应为 1:2 等形式 {s!r}")
    a, b = map(float, s.split(":"))
    require(0 < a < 1e8 and 0 < b < 1e8, "纸面和模型比例必须为正")
    return b/a


def paper(job):
    name = job.get("paper", "A3")
    require(name in PAPERS, f"图幅须为 A0 到 A4，收到 {name!r}")
    direction = job.get("orientation", "portrait" if name == "A4" else "landscape")
    require(direction in ("portrait", "landscape"), "方向须为 portrait 或 landscape")
    w, h = PAPERS[name]
    return (w,h) if direction == "portrait" else (h,w)


def text_width(s, height):
    s = re.sub(r"%%[cCdDpP]", "圆", s)
    return sum(1.45 if unicodedata.east_asian_width(c) in "WF" else .74 for c in s)*height


def flange(job):
    """Face and a full section through opposing holes of a flat flange."""
    spec = job["flange"]
    fields = ("outer_d", "bore_d", "pitch_d", "hole_d", "count", "thickness")
    require(isinstance(spec, dict) and set(spec) == set(fields), f"法兰参数须为 {fields}")
    D, bore, pitch, hole, n, t = [real(spec[k], True) for k in fields]
    require(4 <= n <= 100 and n % 2 == 0, "本剖视模板要求偶数孔，4 至 100 个")
    require(bore+hole < pitch < D-hole and hole < pitch*math.sin(math.pi/n),
            "孔与内孔、外圆或相邻孔相交或相切")
    require(job.get("profile","mechanical") == "mechanical", "法兰模板适用于机械专业")
    w,h = paper(job)
    k = ratio(job.get("scale","1:1"))
    r,b,p,u = D/2,bore/2,pitch/2,hole/2
    require(D/k >= 60 and D/k < h-125 and D/k+t/k+190 < w and t/k >= 7,
            "法兰模板版面不足或视图过小，请调整图幅或比例，或改用独立实体排版")
    cx = (25+(w-30)*.303)*k
    cy = (h/2+17)*k
    x1 = (w*.743)*k - t/2
    x2 = x1+t
    require(cx-r >= 36*k and x1-cx-r > 45*k and x2+62*k < (w-6)*k, "法兰视图间距不足，请调整比例")
    e = [["circle","object",[cx,cy],r], ["circle","object",[cx,cy],b],
         ["circle","axis",[cx,cy],p],
         ["line","axis",[cx-r-5*k,cy],[cx+r+5*k,cy]],
         ["line","axis",[cx,cy-r-5*k],[cx,cy+r+5*k]]]
    for i in range(int(n)):
        angle = math.pi/2 - 2*math.pi*i/n
        dx,dy = math.cos(angle), math.sin(angle)
        x,y = cx+p*dx, cy+p*dy
        e.append(["circle","object",[x,y],u])
        if i == 1:
            leader=angle+math.radians(29) if angle<math.radians(42) else angle-math.radians(29)
            e.append(["diameter",[x+45*k*math.cos(leader),y+45*k*math.sin(leader)], f"{int(n)}-<> 通孔"])
        if min(abs(dx),abs(dy)) > 1e-6:
            a = u+3*k
            e.append(["line","axis",[x-a*dx,y-a*dy],[x+a*dx,y+a*dy]])
    for sign in (-1,1):
        y = cy+sign*(r+11*k)
        e += [["line","cut",[cx, y-4*k],[cx,y+4*k]],
              ["line","thin",[cx-14*k,y],[cx,y]],
              ["solid","cut",[cx,y],[cx-4*k,y+.8*k],[cx-4*k,y-.8*k]],
              ["text","text",[cx-19*k,y],5,"A"]]
    for lo,hi in ((-r,-p-u),(-p+u,-b),(b,p-u),(p+u,r)):
        e.append(["section","object",[[x1,cy+lo],[x2,cy+lo],[x2,cy+hi],[x1,cy+hi]]])
    for yy in (cy,cy+p,cy-p):
        e.append(["line","axis",[x1-5*k,yy],[x2+5*k,yy]])
    e += [["text","text",[(x1+x2)/2,cy+r+28*k],5,"A-A"],
          ["dim","h",[x1,cy+r],[x2,cy+r],[x1,cy+r+13*k]],
          ["dim","v",[x2,cy-b],[x2,cy+b],[x2+16*k,cy],"%%c<>"],
          ["dim","v",[x2,cy-p],[x2,cy+p],[x2+33*k,cy],"%%c<>"],
          ["dim","v",[x2,cy-r],[x2,cy+r],[x2+50*k,cy],"%%c<>"]]
    return e


def border(job):
    """Unapproved starter block. Dimensions of the border and labels are paper mm."""
    w,h = paper(job)
    pad = 5 if max(w,h) <= 594 else 10
    left,bottom,right,top = 25,pad,w-pad,h-pad
    x,y = right-180,bottom
    k = ratio(job.get("scale","1:1"))
    def loc(a,b):
        return [a*k,b*k]
    e = [["rect","frame",loc(left,bottom),loc(right,top)]]
    def line(a,b,c,d,layer="table"):
        e.append(["line", layer, loc(x+a,y+b),loc(x+c,y+d)])
    def label(a,b,c,d,s,size=3.0):
        if not s:
            return
        require(text_width(s,size) <= c-a-1, f"标题栏文字过长 {s}，请缩写或用项目模板")
        e.append(["text","text",loc(x+(a+c)/2,y+(b+d)/2),size,s])
    line(0,0,0,44,"object")
    line(0,44,180,44,"object")
    line(65,0,65,44,"object")
    line(110,0,110,44,"object")
    line(0,11,110,11)
    line(0,22,180,22,"object")
    line(0,33,65,33)
    line(18,0,18,44)
    line(44,0,44,44)
    line(86,0,86,22)
    line(110,10,180,10)
    line(145,0,145,10)
    for row,(caption,field) in enumerate((("批准","approved"),("校核","checked"),("制图","drawn"),("设计","designed"))):
        a=row*11
        label(0,a,18,a+11,caption)
        label(18,a,44,a+11,job.get(field,""))
        if field == "drawn":
            label(44,a,65,a+11,job.get("date",""),2.4)
    label(65,23,110,43,job.get("material") or job.get("discipline") or "—",3.5)
    label(65,11,86,22,"比例")
    label(86,11,110,22,"图幅")
    label(65,0,86,11,job.get("scale","1:1"))
    label(86,0,110,11,job.get("paper","A3"))
    label(110,22,180,44,job["title"],5)
    label(110,10,180,22,job["id"],3.5)
    label(110,0,145,10,"版本 "+job.get("revision","—"),2.8)
    label(145,0,180,10,job.get("sheet_no","第1张 共1张"),2.8)
    notes=job.get("notes",[])
    if notes:
        require(isinstance(notes,list) and len(notes)<=4 and x-left>70, "说明放在左下角，限四行，窄图幅请自行布置")
        e.append(["text","text",loc(left+11,y+44),4,job.get("note_heading","技术要求"),"left"])
        for i,s in enumerate(notes):
            text=f"{i+1}. {s}"
            require(text_width(text,3.2) <= x-left-19, "说明过长，请拆行")
            e.append(["text","text",loc(left+11,y+34-i*8.5),3.2,text,"left"])
    return e


def layer_specs(job):
    prefix = PROFILES[job.get("profile","mechanical")]
    custom = job.get("layers",{})
    require(isinstance(custom,dict), "layers 须为对象")
    specs = {}
    for role in dict.fromkeys([*LAYERS,*custom]):
        color,weight,style = LAYERS.get(role,(7,25,"Continuous"))
        cfg=custom.get(role,{})
        require(isinstance(cfg,dict) and set(cfg) <= {"name","color","weight","style"}, f"未知图层参数 {role}")
        spec=(cfg.get("name",prefix+"-"+role.upper()),cfg.get("color",color),
              cfg.get("weight",weight),cfg.get("style",style))
        name,aci,lw,lt=spec
        require(re.fullmatch(r"[\w\-.$ ]{1,80}",name) and name==name.strip() and name!="0", f"图层名无效 {name}")
        require(type(aci) is int and 1<=aci<=255 and type(lw) is int and lw in WEIGHTS, f"颜色或线宽无效 {spec}")
        require(lt in ("Continuous","AP_HIDDEN","AP_CENTER"), f"不支持的线型 {lt}")
        specs[role]=spec
    require(len({x[0].upper() for x in specs.values()})==len(specs), "图层名称重复")
    return specs


class Drawing:
    def __init__(self, job):
        self.job = job
        self.w,self.h = paper(job)
        self.k = ratio(job.get("scale","1:1"))
        self.specs = layer_specs(job)
        self.lines = []
        self.counts = Counter()
        self.measures = []
        self.circles = []
        self.diameter_groups = []
        self.last_curve = None
        self.font = job.get("font","simfang.ttf")
        require(re.fullmatch(r"[\w .-]+\.ttf",self.font,re.I), "需已安装的 TTF 字体文件名")
        self.init()
        model = job.get("entities",[])
        require(isinstance(model,list), "entities 应为数组")
        if "flange" in job:
            model = flange(job)+model
        require(model, "新图缺少实体或法兰参数")
        frame = job.get("frame",True)
        require(type(frame) is bool and (frame or not job.get("notes")), "关闭内置图框时请在实体中安排说明")
        for i,entity in enumerate(model + (border(job) if frame else [])):
            try:
                self.entity(entity)
            except (ValueError,KeyError,TypeError,IndexError) as ex:
                raise ValueError(f"实体 {i+1} {entity!r} 无效，{ex}") from ex
        verify_circles(self.circles,requested_holes(job))
        for layer,d,n in self.diameter_groups:
            total=sum(name==layer and abs(d-size)<1e-6 for name,x,y,size in self.circles)
            require(total>=n,f"成组标注为 {n} 个直径 {d:g} 的孔，图层 {layer} 仅找到 {total} 个同径圆")
        self.lines += ['(setvar "CLAYER" "0")','(command "_.REGEN")']

    def init(self):
        put=self.lines.append
        k=self.k
        put('(setvar "TILEMODE" 1)')
        put('(command "_.UCS" "_W")')
        put('(command "_.PLAN" "_W")')
        put(r'(defun ap-e (d) (if (not (entmake d)) (princ "\nAP_FAILED_ENTITY\n")) (princ))')
        put(f'(ap-e \'((0 . "STYLE")(100 . "AcDbSymbolTableRecord")(100 . "AcDbTextStyleTableRecord")(2 . "AP_CN")(70 . 0)(40 . 0.0)(41 . 1.0)(50 . 0.0)(71 . 0)(42 . 3.5)(3 . {q(self.font)})(4 . "")))')
        for name,pattern in (("AP_CENTER",[12,-2,1,-2]),("AP_HIDDEN",[4,-1.5])):
            values="".join(f"(49 . {number(x)})(74 . 0)" for x in pattern)
            put(f'(ap-e \'((0 . "LTYPE")(100 . "AcDbSymbolTableRecord")(100 . "AcDbLinetypeTableRecord")(2 . "{name}")(70 . 0)(3 . "{name}")(72 . 65)(73 . {len(pattern)})(40 . {number(sum(map(abs,pattern)))}){values}))')
        for name,color,weight,style in self.specs.values():
            put(f'(ap-e \'((0 . "LAYER")(100 . "AcDbSymbolTableRecord")(100 . "AcDbLayerTableRecord")(2 . {q(name)})(70 . 0)(62 . {color})(6 . {q(style)})(370 . {weight})))')
        digits=self.job.get("precision",2)
        require(type(digits) is int and 0<=digits<=8, "precision 需为 0 至 8 的整数")
        values={"INSUNITS":4,"MEASUREMENT":1,"LTSCALE":number(k),"CELTSCALE":"1.0",
                "CECOLOR":'"BYLAYER"',"CELTYPE":'"BYLAYER"',"CELWEIGHT":-1,
                "DIMTXSTY":'"AP_CN"',"DIMTXT":number(real(self.job.get("dim_height",3.5),True)),
                "DIMASZ":"3.5","DIMEXE":"2.0","DIMEXO":"1.0","DIMGAP":"0.8",
                "DIMTAD":1,"DIMZIN":8,"DIMDEC":digits,"DIMDSEP":'"."',
                "DIMSCALE":number(k),"DIMLFAC":"1.0","DIMCEN":"0.0","DIMLUNIT":2,
                "DIMTIH":0,"DIMTOH":0,"DIMALT":0,"DIMRND":"0.0","DIMPOST":'""'}
        if self.job.get("profile") in ("architecture","structure"):
            values.update(DIMTSZ="1.3",DIMDLE="2.0",DIMEXE="2.5")
        else:
            values.update(DIMTSZ="0.0",DIMDLE="0.0")
        for name,value in values.items():
            put(f'(setvar "{name}" {value})')
        put('(command "_.-DIMSTYLE" "_S" "AP_MM")')
        put(f'(command "_.ZOOM" "_W" \'(0 0) {pt([self.w*k,self.h*k])})')

    def check(self, p):
        x,y=xy(p)
        require(0<=x<=self.w*self.k and 0<=y<=self.h*self.k, f"超出纸面 {p}")
        return x,y

    def entity(self, e):
        require(isinstance(e,list) and len(e)>1,"须使用实体数组")
        kind,*a=e
        last,self.last_curve = self.last_curve,None
        put=self.lines.append
        k=self.k
        def select(layer):
            put(f'(setvar "CLAYER" {q(self.specs[layer][0])})')
        def tag(code,p):
            x,y=self.check(p)
            return f"({code} {number(x)} {number(y)})"
        def make(typ,data):
            self.counts[typ]+=1
            put(f'(ap-e \'((0 . "{typ}")(8 . {q(self.specs[role][0])}){data}))')
        def dimtext(val):
            require(isinstance(val,str) and re.fullmatch(r"(?i)(?:[1-9]\d*[-×])?(?:%%c|R)?<>(?: (?:通孔|均布|[A-Za-z]\d{1,2}))?",val),
                    "标注仅允许含 <> 的受控样式，禁止固定或替代尺寸值")
            if val!="<>":
                if kind=="diameter":
                    val=val.replace("<>","%%c<>")
                put(f'(setvar "DIMPOST" {q(val)})')
            return ""
        if kind in ("dim","diameter","radius"):
            select("dim")
            if kind=="dim":
                require(len(a) in (4,5), "dim 需方向、两个点、标注位置和可选格式")
                direct,p,r,at=a[:4]
                x1,y1=self.check(p)
                x2,y2=self.check(r)
                self.check(at)
                d={"h":abs(x2-x1),"v":abs(y2-y1),"a":math.dist(p,r)}[direct]
                require(d>1e-9, "零长度标注")
                mode="" if direct=="a" else f' "_{direct.upper()}"'
                cmd="DIMALIGNED" if direct=="a" else "DIMLINEAR"
                put(f'(command "_.{cmd}" {pt(p)} {pt(r)}{dimtext(a[4] if len(a)>4 else "<>")}{mode} {pt(at)})')
            else:
                require(last and len(a) in (1,2), "直径/半径标注需紧跟圆或圆弧")
                center,rad,ang=last
                at=self.check(a[0])
                alpha=ang if ang is not None else math.atan2(at[1]-center[1],at[0]-center[0])
                pick=[center[0]+rad*math.cos(alpha),center[1]+rad*math.sin(alpha)]
                d=rad*(2 if kind=="diameter" else 1)
                val=a[1] if len(a)==2 else "<>"
                require("%%c" not in val.lower(), "原生直径标注会自行添加直径符号")
                group=re.match(r"^\s*(\d+)\s*[-×xX]\s*<>",val)
                if kind=="diameter" and ang is None and group:
                    self.diameter_groups.append((self.circles[-1][0],d,int(group[1])))
                put(f'(command "_.DIM{kind.upper()}" (list (entlast) {pt(pick)}){dimtext(val)} {pt(at)})')
            self.counts["DIMENSION"]+=1
            self.measures.append(d)
            put('(setvar "DIMPOST" "")')
            return
        role,*a=a
        require(role in self.specs, f"未定义图层 {role}")
        if kind=="line":
            p,r=a
            require(math.dist(xy(p),xy(r))>0, "零长度线段")
            make("LINE",tag(10,p)+tag(11,r))
        elif kind=="ellipse":
            center,major,rminor,t0,t1=a
            cx,cy=self.check(center)
            ux,uy=xy(major)
            length=math.hypot(ux,uy)
            rate=real(rminor,True)
            require(length>1e-6 and 0<rate<1.0 and 0<real(t1)-real(t0)<=math.tau+1e-7,"椭圆参数错误")
            make("ELLIPSE",'(100 . "AcDbEntity")(100 . "AcDbEllipse")'+tag(10,center)+
                 f'(11 {number(ux)} {number(uy)} 0.0)(210 0.0 0.0 1.0)(40 . {number(rate)})(41 . {number(t0)})(42 . {number(t1)})')
        elif kind in ("circle","arc"):
            require(len(a)==(2 if kind=="circle" else 4),"圆或圆弧参数数量有误")
            center=self.check(a[0])
            rad=real(a[1],True)
            data=tag(10,center)+f"(40 . {number(rad)})"
            ang=None
            angles=[0,90,180,270]
            if kind=="arc":
                start,end=real(a[2]),real(a[3])
                span=(end-start)%360
                require(span>0,"圆弧起止角重合")
                ang=math.radians(start+span/2)
                angles=[a for a in angles if (a-start)%360<span]+[start,end]
                data+=f"(50 . {number(math.radians(start))})(51 . {number(math.radians(end))})"
            for t in angles:
                self.check([center[0]+rad*math.cos(math.radians(t)),center[1]+rad*math.sin(math.radians(t))])
            make(kind.upper(),data)
            if kind=="circle":
                self.circles.append((self.specs[role][0],*center,2*rad))
            self.last_curve=(center,rad,ang)
        elif kind in ("poly","closed","rect","section"):
            if kind=="rect":
                (x,y),(X,Y)=map(xy,a)
                require(x!=X and y!=Y, "矩形边长为零")
                vertices=[[x,y],[X,y],[X,Y],[x,Y]]
            else:
                vertices,=a
            closed=int(kind!="poly")
            require(isinstance(vertices,list) and len(vertices)>=2+closed,"多段线顶点不足")
            require(all(xy(v)!=xy(vertices[i-1]) for i,v in enumerate(vertices) if closed or i), "相邻顶点重复，闭合时无需重复首点")
            make("LWPOLYLINE",'(100 . "AcDbEntity")(100 . "AcDbPolyline")'+f"(90 . {len(vertices)})(70 . {closed})"+"".join(tag(10,v) for v in vertices))
            if kind=="section":
                select("hatch")
                put(f'(command "_.-HATCH" "_P" "ANSI31" {number(k)} 0.0 "_S" (entlast) "" "")')
                self.counts["HATCH"]+=1
        elif kind=="solid":
            p,r,s=a
            make("SOLID",tag(10,p)+tag(11,r)+tag(12,s)+tag(13,s))
        elif kind=="text":
            require(3<=len(a)<=5,"文字需要锚点、纸面字高、字符串，可选对齐与旋转角")
            p,h,s=a[:3]
            size=real(h,True)*k
            alignment={"left":0,"center":1,"right":2}[a[3] if len(a)>3 else "center"]
            angle=math.radians(real(a[4])) if len(a)>4 else 0
            require(s and "%<" not in s, "不支持空文字和自动求值字段")
            make("TEXT",tag(10,p)+f'(40 . {number(size)})(1 . {q(s)})(7 . "AP_CN")(50 . {number(angle)})(72 . {alignment})'+tag(11,p)+"(73 . 2)")
        else:
            raise ValueError(f"未知实体类型 {kind}")
