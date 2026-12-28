#!/usr/bin/env python3
# ПРОТОТИП к issue #3 (kd-stend) — выбросить после приёмки заказчиком. Не production.
#
# Вопрос пилота: как должен выглядеть лист, сгенерированный из модели, и где
# генерация окупается. Цепочка: stend_v11 (CadQuery) -> HLR-виды -> DXF
# (рамка из шаблоны/шаблоны_листов.py) -> размеры -> PDF А3 1:1.
#
# Запуск:  python3 лист_кассеты.py
# Выдача:  кассета_всаса_DN100_СБ.dxf / .pdf / .png, изометрия.svg
"""Пилот #3: узел «кассета всаса DN100» от модели до листа PDF А3."""
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "stend_v11_handoff"))
sys.path.insert(0, str(ROOT))

import cadquery as cq
import ezdxf
import stend_v11 as S
from ezdxf.enums import TextEntityAlignment
from шаблоны.шаблоны_листов import new_sheet_doc

OUT = HERE
K = 0.4                       # масштаб 1:2,5
OBOZN = "СТД.110001.000 СБ"   # УСЛОВНОЕ обозначение (кассеты = СЕ 11+, ADR-0004)
NAIM = "Кассета всаса DN100"

# ---------- 1. узел из модели v11 ----------
st = S.build(100, 100, 3300)
solids = {p.name: p.solid for p in st.parts}
NODE = cq.Compound.makeCompound(
    [solids["Kasseta vsasa"], solids["PI1"], solids["KR3"]])
X_FL0, X_FL1 = 1100.0, 1600.0      # плоскости фланцев — границы СЕ
X_PI1, X_KR3 = 1270.0, 1420.0      # оси отборов (сняты с модели)
bb = NODE.BoundingBox()

# ---------- 2. HLR-проекция (видимые/скрытые рёбра -> 2D-примитивы) ----------
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GeomAbs import GeomAbs_Line, GeomAbs_Circle
from OCP.GCPnts import GCPnts_QuasiUniformDeflection
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.HLRAlgo import HLRAlgo_Projector
from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS


def hlr_2d(shape, n, vx, tol=0.05):
    """HLR: (видимые, скрытые) примитивы в мм модели, плоскость X/Y листа.

    n — направление на зрителя, vx — ось X листа.
    Примитивы: ("line",p1,p2) | ("arc",c,r,a0,a1) | ("circle",c,r) | ("pl",pts)
    """
    algo = HLRBRep_Algo()
    algo.Add(shape.wrapped)
    algo.Projector(HLRAlgo_Projector(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(*n), gp_Dir(*vx))))
    algo.Update()
    algo.Hide()
    h = HLRBRep_HLRToShape(algo)

    def edges(comp):
        out = []
        if comp is not None and not comp.IsNull():
            ex = TopExp_Explorer(comp, TopAbs_EDGE)
            while ex.More():
                out.append(TopoDS.Edge_s(ex.Current()))
                ex.Next()
        return out

    def prim(e):
        c = BRepAdaptor_Curve(e)
        t = c.GetType()
        if t == GeomAbs_Line:
            a, b = c.Value(c.FirstParameter()), c.Value(c.LastParameter())
            return ("line", (a.X(), a.Y()), (b.X(), b.Y()))
        if t == GeomAbs_Circle:
            circ = c.Circle()
            ctr, r = circ.Location(), circ.Radius()
            a, b = c.Value(c.FirstParameter()), c.Value(c.LastParameter())
            ang = lambda p: math.degrees(math.atan2(p.Y() - ctr.Y(), p.X() - ctr.X()))
            if c.LastParameter() - c.FirstParameter() >= 2 * math.pi - 1e-6:
                return ("circle", (ctr.X(), ctr.Y()), r)
            a0, a1 = ang(a), ang(b)
            if a1 <= a0:
                a1 += 360.0
            return ("arc", (ctr.X(), ctr.Y()), r, a0, a1)
        d = GCPnts_QuasiUniformDeflection(c, tol)
        return ("pl", [(c.Value(d.Parameter(i)).X(), c.Value(d.Parameter(i)).Y())
                       for i in range(1, d.NbPoints() + 1)])

    vis = [prim(e) for e in edges(h.VCompound()) + edges(h.OutLineVCompound())]
    hid = [prim(e) for e in edges(h.HCompound()) + edges(h.OutLineHCompound())]
    return vis, hid


def _norm(prims, sx, sy):
    """Перевести проекцию HLR обратно в координаты модели.

    Проектор с Vx=(-1,0,0) сам возвращает зеркальный x. sx/sy снимают
    это отражение (и соответствующий поворот дуг), чтобы весь остальной
    код работал в модельных координатах.
    """
    out = []
    for p in prims:
        if p[0] == "line":
            _, (x1, y1), (x2, y2) = p
            out.append(("line", (sx * x1, sy * y1), (sx * x2, sy * y2)))
        elif p[0] == "circle":
            _, (cx, cy), r = p
            out.append(("circle", (sx * cx, sy * cy), r))
        elif p[0] == "arc":
            _, (cx, cy), r, a0, a1 = p
            if sy == 1:                      # отражение по x: 0 -> 180-0, обход реверс
                na0, na1 = 180.0 - a1, 180.0 - a0
            else:                            # поворот на 180: 0 -> 0+180, обход сохранён
                na0, na1 = a0 + 180.0, a1 + 180.0
            while na1 <= na0:
                na1 += 360.0
            out.append(("arc", (sx * cx, sy * cy), r, na0, na1))
        else:
            out.append(("pl", [(sx * x, sy * y) for x, y in p[1]]))
    return out


VIS_FRONT, HID_FRONT = ( _norm(v, -1, 1)
                         for v in hlr_2d(NODE, (0, 1, 0), (-1, 0, 0)))   # главный вид (со стороны КР3)
VIS_TOP, HID_TOP = ( _norm(v, -1, -1)
                     for v in hlr_2d(NODE, (0, 0, 1), (-1, 0, 0)))       # вид сверху (в проекц. связи)

# ---------- 3. компоновка листа (мм бумаги) ----------
ZMIN, ZMAX = bb.zmin, bb.zmax          # главный вид: вертикаль = Z
YMIN, YMAX = bb.ymin, bb.ymax          # вид сверху: вертикаль = Y
OX = 25.0                              # левый край видов
G_TOP = 288.0                          # верх главного вида (под ним размеры)
G_BOT = G_TOP - (ZMAX - ZMIN) * K      # низ главного вида
T_TOP = G_BOT - 16.0                   # верх вида сверху: зона цепочки 16 мм
T_BOT = T_TOP - (YMAX - YMIN) * K
assert T_BOT > 6.0, f"вид сверху не помещается: низ {T_BOT:.1f}"

# главный вид — со стороны +Y: справа на листе оказывается модельный X=1100,
# поэтому циферблат ПИ1 (x≈1270) уходит вправо и не задевает графу 26 (x ≤ 90)
fx = lambda x: OX + (X_FL1 - x) * K    # модель X -> лист (зеркально)
gy = lambda z: G_BOT + (z - ZMIN) * K  # главный вид: модель Z -> лист
ty = lambda y: T_TOP - (y - YMIN) * K  # вид сверху: модель Y -> лист (низ = +Y)
AXIS_G, AXIS_T = gy(600.0), ty(1500.0) # ось трубы на видах

# ---------- 4. документ: рамка + слои + размерный стиль ----------
doc = new_sheet_doc("A3_FORM1", {"obozn": OBOZN, "naim": NAIM,
                                "masht": "1:2,5", "list": "1", "listov": "1"})
msp = doc.modelspace()
STYLE = doc.styles.get("ГОСТ_А_75").dxf.name
if "HIDDEN" not in doc.linetypes:      # new_sheet_doc создаёт документ без setup
    doc.linetypes.add("HIDDEN", pattern=[3.0, 2.0, -1.0], description="штриховая")
    doc.linetypes.add("CENTER", pattern=[19.5, 12.0, -3.0, 1.5, -3.0],
                      description="штрихпунктирная")
for name, lw, lt in (("Вид", 70, None), ("Вид штрих", 35, "HIDDEN"),
                     ("Осевые", 25, "CENTER"), ("Размеры", 25, None),
                     ("Полки", 25, None), ("Текст", 25, None)):
    doc.layers.add(name, color=7, lineweight=lw,
                   **({} if lt is None else {"linetype": lt}))

ds = doc.dimstyles.add("ГОСТ_1_2_5")
d = ds.dxf
d.dimtxsty, d.dimtxt, d.dimasz = STYLE, 3.5, 3.0
d.dimexo, d.dimexe, d.dimgap = 0.8, 2.0, 0.8
d.dimtad, d.dimjust, d.dimdec, d.dimzin = 1, 0, 0, 8
d.dimlfac = 2.5                        # 1:2,5 -> текст показывает мм модели
d.dimclrd = d.dimclre = d.dimclrt = 7
d.dimlwd = d.dimlwe = 25


def add_view(prims, layer, fx_, fy_):
    seen = set()                       # HLR отдаёт часть рёбер в двух компаундах
    for p in prims:
        key = repr(p)
        if key in seen:
            continue
        seen.add(key)
        if p[0] == "line":
            _, a, b = p
            msp.add_line((fx_(a[0]), fy_(a[1])), (fx_(b[0]), fy_(b[1])),
                         dxfattribs={"layer": layer})
        elif p[0] in ("circle", "arc"):
            c = (fx_(p[1][0]), fy_(p[1][1]))
            r = p[2] * K
            if p[0] == "circle":
                msp.add_circle(c, r, dxfattribs={"layer": layer})
            else:
                msp.add_arc(c, r, p[3], p[4], dxfattribs={"layer": layer})
        else:
            pts = [(fx_(x), fy_(y)) for x, y in p[1]]
            msp.add_lwpolyline(pts, dxfattribs={"layer": layer})


add_view(VIS_FRONT, "Вид", fx, gy)
add_view(HID_FRONT, "Вид штрих", fx, gy)
add_view(VIS_TOP, "Вид", fx, ty)
add_view(HID_TOP, "Вид штрих", fx, ty)

# ---------- 5. осевые линии ----------
L = "Осевые"
msp.add_line((21, AXIS_G), (229, AXIS_G), dxfattribs={"layer": L})
msp.add_line((21, AXIS_T), (229, AXIS_T), dxfattribs={"layer": L})
msp.add_line((fx(X_PI1), ty(1443) - 3), (fx(X_PI1), ty(YMIN) + 2),
             dxfattribs={"layer": L})                   # отбор ПИ1 (низ вида)
msp.add_line((fx(X_KR3), ty(YMAX) - 2), (fx(X_KR3), ty(1555) + 3),
             dxfattribs={"layer": L})                   # отбор КР3 (верх вида)
cx = fx(X_PI1)                                          # циферблат ПИ1
msp.add_line((cx, gy(735) - 24), (cx, gy(785) + 2), dxfattribs={"layer": L})
msp.add_line((cx - 24, gy(735)), (cx + 24, gy(735)), dxfattribs={"layer": L})
kx = fx(X_KR3)                                          # торец штуцера КР3
msp.add_line((kx, AXIS_G - 8), (kx, AXIS_G + 8), dxfattribs={"layer": L})
msp.add_line((kx - 8, AXIS_G), (kx + 8, AXIS_G), dxfattribs={"layer": L})

# ---------- 6. размеры: цепочка 170-150-180 (модельные мм) ----------
base = (G_BOT + T_TOP) / 2
xs = sorted(fx(x) for x in (X_FL0, X_PI1, X_KR3, X_FL1))
ys = G_BOT
for a, b in zip(xs, xs[1:]):
    msp.add_linear_dim(base=(a, base), p1=(a, ys), p2=(b, ys),
                       angle=0, dimstyle="ГОСТ_1_2_5").render()

# ---------- 7. позиции и выноска ----------
def polka(pt, elbow, shelf_x1, shelf_x2, num, h=7.0):
    y = elbow[1]
    msp.add_lwpolyline([pt, elbow, (shelf_x1, y), (shelf_x2, y)],
                       dxfattribs={"layer": "Полки"})
    t = msp.add_text(num, dxfattribs={"layer": "Полки", "style": STYLE,
                                      "height": h, "color": 7})
    t.set_placement(((shelf_x1 + shelf_x2) / 2, y + 0.5),
                    align=TextEntityAlignment.BOTTOM_CENTER)

polka((fx(1100) - 2, gy(615)), (240, 232), 240, 258, "1")   # фланец (к стенду)
polka((fx(1450) + 1, gy(600)), (130, 240), 130, 148, "2")   # кран КР3
polka((fx(1270) + 14, gy(735) - 14), (185, 240), 185, 203, "3")  # манометр ПИ1

# выноска: линия + точка на изображении (SOLID вместо стрелки)
p_lead = (fx(1596), gy(710))
msp.add_lwpolyline([p_lead, (30, 270), (95, 270)],
                   dxfattribs={"layer": "Полки"})
msp.add_solid([(p_lead[0] - 0.7, p_lead[1] - 0.7), (p_lead[0] + 0.7, p_lead[1] - 0.7),
               (p_lead[0] + 0.7, p_lead[1] + 0.7), (p_lead[0] - 0.7, p_lead[1] + 0.7)],
              dxfattribs={"layer": "Полки"})
t = msp.add_text("Фланцы DN100 PN16 ГОСТ 33259",
                 dxfattribs={"layer": "Текст", "style": STYLE, "height": 3.5})
t.set_placement((31, 271.5), align=TextEntityAlignment.MIDDLE_LEFT)

# ---------- 8. технические требования (УСЛОВНЫЕ — демонстрация листа) ----------
tt = ["Технические требования (условные):",
      "1. Фланцы приварить к трубе сплошным швом; катет 4 мм.",
      "2. Между швами и ответными фланцами - не менее 100 мм.",
      "3. Отборы поз. 2, 3 приварить до окраски.",
      "4. Испытание гидравлическое - по программе монтажа."]
y = 283.0
for line in tt:
    t = msp.add_text(line, dxfattribs={"layer": "Текст", "style": STYLE,
                                       "height": 3.5})
    t.set_placement((238, y), align=TextEntityAlignment.MIDDLE_LEFT)
    y -= 6.0

# ---------- 9. водяной знак ПРОТОТИП ----------
t = msp.add_text("ПРОТОТИП #3",
                 dxfattribs={"layer": "Текст", "style": STYLE, "height": 10,
                             "color": 8, "rotation": 30})
t.set_placement((295, 170))

# ---------- 10. выдача ----------
dxf = OUT / "кассета_всаса_DN100_СБ.dxf"
doc.saveas(dxf)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from ezdxf.addons.drawing import Frontend, RenderContext, config
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend

fig = plt.figure()
ax = fig.add_axes([0, 0, 1, 1])
cfg = config.Configuration(
    background_policy=config.BackgroundPolicy.WHITE,
    color_policy=config.ColorPolicy.COLOR,
    lineweight_scaling=72.0 / 25.4)
Frontend(RenderContext(doc), MatplotlibBackend(ax, adjust_figure=False),
         config=cfg).draw_layout(doc.modelspace(), finalize=True)
fig.set_size_inches(420 / 25.4, 297 / 25.4)
ax.set_aspect("auto")
ax.set_xlim(0, 420)
ax.set_ylim(0, 297)
fig.savefig(OUT / "кассета_всаса_DN100_СБ.pdf")
fig.savefig(OUT / "кассета_всаса_DN100_СБ.png", dpi=150)

cq.exporters.export(NODE, str(OUT / "изометрия.svg"),
                    opt={"projectionDir": (1, -1, 0.55), "showHidden": False,
                         "width": 900, "height": 700, "strokeWidth": 0.25,
                         "marginLeft": 20, "marginTop": 20})
print("OK:", *(p.name for p in sorted(OUT.glob("*")) if p.suffix != ".py"),
      sep="\n  ")
