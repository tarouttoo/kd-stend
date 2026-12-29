# -*- coding: utf-8 -*-
"""Аудит ГОСТ 32569-2013: расстояния между трубопроводами и до стен/препятствий.

Проверки (пороги по решениям сессии 29.12 - R1-R5):
  1. Труба<->труба, параллельные смежные (табл. Е.1, рекомендуемая): межосевое >= Б = b_A + b_B,
     где b - по колонке класса каждой трубы (неизолир.: с фланцами в одной плоскости -
     по PN (до 1,6 МПа -> b5, 6,3 МПа -> b7), без фланцев -> b4 "без фланцев"). (R1)
  2. Труба<->труба, непараллельные (скрещивание, подходы к аппаратам): в свету >= 50. (R5)
  3. Труба<->стены помещения: ось-стена >= А(класс) по табл. Е.1 (10.1.9). Потолок - тоже А.
  4. Труба<->пол: нижняя образующая >= 100 мм (прим. 2 к Е.1 / 10.1.9).
     Открытые сливы-границы СЕ (перелив, дренаж Б1) исключены. (R4)
  5. Труба<->препятствия (рама, оборудование, чужие опоры, шланги): в свету >= 50 -
     внутренний минимум модели; по тексту ГОСТ "в свету 50" - только при спутниках,
     принят консервативно для всего. (R2) Проектные контакты (зазор < 1 мм) - не нарушение (Q7).
  6. Фланцы на трубопроводах <-> стены/пол/отверстия входа (11.4.4): >= 300 мм (DN<=65),
     >= 600 мм (DN>65). Стройконструкции = только стены и пол помещения; рама стенда,
     опоры и оборудование - изделия, не стройконструкции. (R3) Склад/стеллаж кассет
     исключён (несмонтированные кассеты). (Q8) Открытые сливы исключены. (R4)

Не проверяется здесь (известно, см. Izmeneniya): 10.4.3 опоры >= 100 мм от сварных швов
(FT2 - 80 мм, зафиксированное отступление), чеком опор не ловится.

Запуск: python3 check_gost_spacing.py [H] [DNs] [DNn]   (по умолчанию 3300 100 100).
Строит обе сборки (v - вертикальный, k - консольный испытуемый насос).
"""
import sys, os, math, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stend_v12 as S

# ---- табл. Е.1 (неизолированные). Колонки: 4-"без фланцев", 5-"до 1,6(16)",
# 6-"2,5(25) и 4(40)", 7-"6,3(63)", 8-"10(100)". А - ось до стены, b - межосевой вклад.
E1 = {
    20:  {'A': {4: 70, 5: 110, 6: 110, 7: 120, 8: 120}, 'b': {4: 40, 5: 80, 6: 80, 7: 90, 8: 90}},
    25:  {'A': {4: 70, 5: 110, 6: 110, 7: 120, 8: 120}, 'b': {4: 40, 5: 90, 6: 90, 7: 100, 8: 100}},
    32:  {'A': {4: 70, 5: 120, 6: 120, 7: 130, 8: 130}, 'b': {4: 40, 5: 100, 6: 100, 7: 100, 8: 100}},
    50:  {'A': {4: 80, 5: 130, 6: 130, 7: 140, 8: 150}, 'b': {4: 50, 5: 110, 6: 110, 7: 120, 8: 130}},
    80:  {'A': {4: 100, 5: 150, 6: 150, 7: 160, 8: 170}, 'b': {4: 70, 5: 130, 6: 130, 7: 140, 8: 140}},
    100: {'A': {4: 110, 5: 160, 6: 170, 7: 180, 8: 190}, 'b': {4: 80, 5: 140, 6: 140, 7: 150, 8: 160}},
    150: {'A': {4: 130, 5: 190, 6: 200, 7: 220, 8: 230}, 'b': {4: 110, 5: 170, 6: 180, 7: 200, 8: 200}},
}
R2DN = {79.5: 150, 57: 100, 44: 80, 30: 50, 24: 40, 21: 32, 16: 25, 11: 20}
CLR_MIN = 50          # в свету - внутренний минимум модели (R2)
FLOOR_MIN = 100       # прим. 2 к табл. Е.1: нижняя образующая - пол
FL_MIN_SMALL = 300    # 11.4.4, DN <= 65
FL_MIN_BIG = 600      # 11.4.4, DN > 65
OPEN_DRAIN = ('Pereliv', 'Drenazh B1')          # открытые сливы-границы СЕ (R4)
WALL_ENTRY = {'Holodonositel podvod', 'Holodonositel otvod', 'Podpitka'}  # вход через стену x=0 (Q9)
SKIP_PARTS = ('Sklad', 'Stellazh')              # склад/стеллаж кассет вне аудита (Q8)
PN_COL = {16: 5, 25: 6, 40: 6, 63: 7, 100: 8}

def log(*a): print(*a, flush=True)

# ---- захват трасс, созданных через pipe()/tube() (не Line) ----
_orig_pipe = S.pipe
PIPE_PARTS = []   # (name, mode, pts, r, ends, pn)
def pipe_patched(n, pts, r=S.R, c=S.STEEL, ends=(True, True), m='all', pn=16):
    PIPE_PARTS.append((n, m, [tuple(map(float, p)) for p in pts], r, ends, pn))
    return _orig_pipe(n, pts, r, c, ends, m, pn)
S.pipe = pipe_patched

from OCP.BRepExtrema import BRepExtrema_DistShapeShape
def sdist(s1, s2):
    try:
        ex = BRepExtrema_DistShapeShape(s1.wrapped, s2.wrapped); ex.Perform()
        if ex.NbSolution() > 0:
            p1 = ex.PointOnShape1(1); p2 = ex.PointOnShape2(1)
            return ex.Value(), (p1.X(), p1.Y(), p1.Z()), (p2.X(), p2.Y(), p2.Z())
        return ex.Value(), None, None
    except Exception as e:
        log('sdist fail: %s' % e); return None, None, None

def bbox(s):
    b = s.BoundingBox(); return (b.xmin, b.ymin, b.zmin, b.xmax, b.ymax, b.zmax)

def bb_gap(a, b):
    dx = max(a[0]-b[3], b[0]-a[3], 0); dy = max(a[1]-b[4], b[1]-a[4], 0); dz = max(a[2]-b[5], b[2]-a[5], 0)
    return math.sqrt(dx*dx + dy*dy + dz*dz)

def seg_seg(p1, q1, p2, q2):
    """(мин расстояние, P, Q, s, t, cos_угла) между отрезками; s/t - доли вдоль отрезков."""
    d1 = [q1[i]-p1[i] for i in range(3)]; d2 = [q2[i]-p2[i] for i in range(3)]
    r = [p1[i]-p2[i] for i in range(3)]
    a = sum(x*x for x in d1); e = sum(x*x for x in d2); f = sum(r[i]*d2[i] for i in range(3))
    cosang = abs(sum(d1[i]*d2[i] for i in range(3)))/math.sqrt(a*e) if a > 1e-12 and e > 1e-12 else 1.0
    def fin(s_, t_):
        P = [p1[i]+d1[i]*s_ for i in range(3)]; Q = [p2[i]+d2[i]*t_ for i in range(3)]
        return math.sqrt(sum((P[i]-Q[i])**2 for i in range(3))), P, Q, s_, t_, cosang
    if a < 1e-12 and e < 1e-12: return fin(0., 0.)
    if a < 1e-12: return fin(0., max(0., min(1., f/e)))
    c = sum(r[i]*d1[i] for i in range(3))
    if e < 1e-12: return fin(max(0., min(1., -c/a)), 0.)
    b = sum(d1[i]*d2[i] for i in range(3)); den = a*e - b*b
    if den < 1e-12:
        s_ = max(0., min(1., -c/a)); t_ = max(0., min(1., f/e)); return fin(s_, t_)
    s_ = max(0., min(1., (b*f - c*e)/den)); t_ = (b*s_ + f)/e
    if t_ < 0.: return fin(max(0., min(1., -c/a)), 0.)
    if t_ > 1.: return fin(max(0., min(1., (b*f - c*e)/den)), 1.)
    return fin(s_, t_)

def axis_min(A, B):
    """Мин межосевое и лучшая параллельная конфигурация. Контакт-врезка:
    осевые сошлись внутрь тел (d < rA+rB-1) - пары отрезков пропускаются (Q7).
    parallel - внутренние точки обоих отрезков и направления сонаправлены
    (cos>cos10°): "смежные параллельные" по табл. Е.1; скрещивания - только
    в свету (R5). Е.1-порог - против лучшей параллельной конфигурации,
    в свету - против глобального min.
    (dist, P, Q, dist_par, P_par, has_contact)"""
    coslim = math.cos(math.radians(10))
    best = (1e9, None, None); bestp = (1e9, None)
    contact = False
    for i in range(len(A.pts)-1):
        for j in range(len(B.pts)-1):
            d, P, Q, s, t, ca = seg_seg(A.pts[i], A.pts[i+1], B.pts[j], B.pts[j+1])
            if d < A.r + B.r - 1: contact = True; continue
            if d < best[0]: best = (d, P, Q)
            if ca > coslim and 1e-3 < s < 1-1e-3 and 1e-3 < t < 1-1e-3 and d < bestp[0]:
                bestp = (d, P)
    return best + bestp + (contact,)

def axis_min_wall(pts):
    """Мин ось-до-плоскости по всем точкам: dict x0/xW/y0/yD/z0/zH."""
    out = {}
    for x, y, z in pts:
        for k, v in (('x0', x), ('xW', None), ('y0', y), ('yD', None), ('z0', z), ('zH', None)):
            v = v if v is not None else (W - x if k == 'xW' else (D - y if k == 'yD' else H - z))
            out[k] = min(out.get(k, 1e9), v)
    return out

def on_line(pts, p, tol=2.0):
    for a, b in zip(pts, pts[1:]):
        d = [b[i]-a[i] for i in range(3)]; L2 = sum(x*x for x in d)
        if L2 < 1e-9: continue
        t = sum((p[i]-a[i])*d[i] for i in range(3))/L2
        if -0.001 <= t <= 1.001:
            q = [a[i]+d[i]*t for i in range(3)]
            if math.dist(q, p) <= tol: return True
    return False

def e1_class(r, pn, flanged):
    dn = R2DN.get(r)
    if dn is None: return None, None
    return dn, (PN_COL[pn] if flanged else 4)

H = W = D = None

def main():
    global H, W, D
    H = int(sys.argv[1]) if len(sys.argv) > 1 else 3300
    DNs = int(sys.argv[2]) if len(sys.argv) > 2 else 100
    DNn = int(sys.argv[3]) if len(sys.argv) > 3 else DNs
    W, D = S.W, S.D
    log('BUILD start H=%s DN%s/DN%s' % (H, DNs, DNn))
    stand = S.build(DNs, DNn, H)
    log('BUILD done: lines=%d parts=%d flanges=%d' % (len(stand.lines), len(stand.parts), len(stand.flanges)))

    bad = []; seen = set()
    def fail(sec, msg):
        if (sec, msg) in seen: return
        seen.add((sec, msg)); bad.append((sec, msg)); log('FAIL [%s] %s' % (sec, msg))
    def info(sec, msg): log('info [%s] %s' % (sec, msg))

    # ---- единый список трубопроводов: Line + pipe()/tube()-детали ----
    class Pipe: pass
    pipes = []
    for ln in stand.lines:
        p = Pipe(); p.name, p.m, p.r, p.pts = ln.name, ln.m, ln.r, [tuple(map(float, x)) for x in ln.pts]
        p.solid, p.ends, p.pn = ln.solid, ln.ends, ln.pn; p.flanges = []
        pipes.append(p)
    pipe_names = set(p.name for p in pipes)
    for (n, m, pts, r, ends, pn) in PIPE_PARTS:
        if n in pipe_names: continue
        try: sol = stand.solid(n, m if m != 'all' else 'all')
        except KeyError: continue
        p = Pipe(); p.name, p.m, p.r, p.pts = n, m, r, pts
        p.solid, p.ends, p.pn = sol, ends, pn; p.flanges = []
        pipes.append(p)

    # привязка фланцев к трубопроводам (фланцы не на трассе - склад/кассеты/патрубки - вне 11.4.4)
    loose = 0
    for (fp, ax, sg, Df) in stand.flanges:
        host = [p for p in pipes if on_line(p.pts, fp)]
        if host: host[0].flanges.append((fp, ax, sg, Df))
        else: loose += 1
    info('фланцы', 'на трассах %d, вне трасс (склад/кассеты/патрубки) %d' %
         (sum(len(p.flanges) for p in pipes), loose))

    names = set(p.name for p in pipes)
    parts = [q for q in stand.parts if q.name not in names and not q.name.startswith(SKIP_PARTS)]

    for mode in ('v', 'k'):
        log('---- сборка %s ----' % mode)
        mpipes = [p for p in pipes if p.m in ('all', mode)]
        mparts = [q for q in parts if q.mode in ('all', mode)]
        cls = {}
        for p in mpipes:
            cls[p.name] = e1_class(p.r, p.pn, any(p.ends) or bool(p.flanges))

        # ---- 1/2. труба <-> труба ----
        npar = 0
        for A, B in itertools.combinations(mpipes, 2):
            d, P, Q, dpar, Ppar, contact = axis_min(A, B)
            clr = d - A.r - B.r
            da, ca = cls[A.name]; db, cb = cls[B.name]
            if da and db and dpar < 1e8:
                npar += 1
                need = E1[da]['b'][ca] + E1[db]['b'][cb]
                if dpar < need - 0.5:
                    # уточнение по solid: хорда полилинии режет угол отвода, реальная ось дальше
                    sd, _, _ = sdist(A.solid, B.solid)
                    axis_est = (sd + A.r + B.r) if sd is not None else dpar
                    if axis_est < need - 0.5:
                        fail('Е.1 межосевое', '%s(DN%d b%s=%d) <-> %s(DN%d b%s=%d) [%s]: %.0f < %d (в свету %.0f) @ %s' %
                             (A.name, da, ca, E1[da]['b'][ca], B.name, db, cb, E1[db]['b'][cb], mode, dpar, need,
                              dpar - A.r - B.r, tuple(round(x) for x in Ppar)))
                    else:
                        info('Е.1 межосевое', '%s <-> %s [%s]: по хорде %.0f < %d, по solid %.0f - OK' %
                             (A.name, B.name, mode, dpar, need, axis_est))
            if d < 1e8 and clr < CLR_MIN:
                fail('в свету (скрещивание)', '%s <-> %s [%s]: %.0f @ %s' % (A.name, B.name, mode, clr, tuple(round(x) for x in P)))
        info('труба<->труба', 'параллельных смежных пар по Е.1: %d' % npar)

        # ---- 3. труба <-> стены (ось-стена >= A) ----
        for p in mpipes:
            dn, c = cls[p.name]
            if dn is None: continue
            Aneed = E1[dn]['A'][c]
            walls = axis_min_wall(p.pts)
            for k, label in (('x0', 'стена x=0'), ('xW', 'стена x=W'), ('y0', 'стена y=0'),
                             ('yD', 'стена y=D'), ('zH', 'потолок')):
                if k == 'x0' and p.name in WALL_ENTRY: continue    # вход через стену (Q9)
                if walls[k] < Aneed - 0.5:
                    fail('Е.1 до стен', '%s [%s] <-> %s: ось %.0f < A=%d (DN%d, кол. %s)' %
                         (p.name, mode, label, walls[k], Aneed, dn, c))

        # ---- 4. труба <-> пол (прим. 2: образующая >= 100) ----
        for p in mpipes:
            if p.name in OPEN_DRAIN: continue                 # открытый слив (R4)
            zmin = min(x[2] for x in p.pts) - p.r
            if zmin < FLOOR_MIN - 0.5:
                fail('прим.2 пол', '%s [%s]: нижняя образующая %.0f < %d' % (p.name, mode, zmin, FLOOR_MIN))

        # ---- 5. труба <-> препятствия (в свету >= 50, точные solid) ----
        pb = [(q, bbox(q.solid)) for q in mparts]
        nb = 0
        for p in mpipes:
            lb = bbox(p.solid)
            for q, b in pb:
                if bb_gap(lb, b) > 250: continue
                d, P, Q = sdist(p.solid, q.solid)
                if d is None or d < 1.0: continue             # проектный контакт (опора/патрубок) (Q7)
                nb += 1
                if d < CLR_MIN:
                    kind = 'констр' if q.name.startswith(('Kolonna', 'Opory', 'Opora', 'Ekran', 'Ekrany', 'Rama', 'Stol', 'Anker', 'Karetka', 'Smennaya')) else 'оборуд'
                    fail('в свету препятствие', '%s <-> %s [%s] (%s): %.0f @ %s' %
                         (p.name, q.name, kind, mode, d, tuple(round(x) for x in P)))
        info('в свету', 'проверено пар труба<->деталь ближе 250 мм: %d' % nb)

        # ---- 6. фланцы <-> стены/пол/отверстия (11.4.4) ----
        fln = 0
        for p in mpipes:
            if p.name in OPEN_DRAIN: continue                 # (R4)
            dn, c = cls[p.name]
            need = FL_MIN_BIG if (dn or 0) > 65 else FL_MIN_SMALL
            holes = [q.pts[0] for q in mpipes if q.name in WALL_ENTRY and q is not p]
            for (fp, ax, sg, Df) in p.flanges:
                fln += 1
                off = {'x': (24*sg, 0, 0), 'y': (0, 24*sg, 0), 'z': (0, 0, 24*sg)}[ax]
                disc = S.cyl(fp, [fp[i]+off[i] for i in range(3)], Df/2)
                plates = {'стена x=0': (-20, -100, -100, 20, D+200, H+200),
                          'стена x=W': (W, -100, -100, 20, D+200, H+200),
                          'стена y=0': (-100, -20, -100, W+200, 20, H+200),
                          'стена y=D': (-100, D, -100, W+200, 20, H+200)}
                for label, bb in plates.items():
                    if label == 'стена x=0' and p.name in WALL_ENTRY: continue
                    d, P, Q = sdist(disc, S.box(*bb))
                    if d is not None and d < need - 0.5:
                        fail('11.4.4', 'фланец D%d %s @(%s) <-> %s: %.0f < %d [%s]' %
                             (Df, p.name, ', '.join(str(round(x)) for x in fp), label, d, need, mode))
                zmin = fp[2] if ax == 'z' else fp[2] - Df/2
                if zmin < need - 0.5:
                    fail('11.4.4', 'фланец D%d %s @(%s) <-> пол: %.0f < %d [%s]' %
                         (Df, p.name, ', '.join(str(round(x)) for x in fp), zmin, need, mode))
                for h in holes:
                    d, P, Q = sdist(disc, S.cyl(h, (h[0]+20, h[1], h[2]), 30))
                    if d is not None and d < need - 0.5:
                        fail('11.4.4 отверстие', 'фланец D%d %s <-> отверстие входа %s: %.0f < %d [%s]' %
                             (Df, p.name, tuple(round(x) for x in h), d, need, mode))
        info('11.4.4', 'проверено фланцев на трассах: %d (порог %d/%d)' % (fln, FL_MIN_SMALL, FL_MIN_BIG))

    log('==== ИТОГ: нарушений %d ====' % len(bad))
    for sec, m in bad: print('  [%s] %s' % (sec, m))
    return 1 if bad else 0

if __name__ == '__main__':
    sys.exit(main())
