# v12 - обновление модели под подобранное оборудование (#13). База - stend_v11.py (baseline 28.12 зелёный).
# Правки: линия Н4 вырезана (ADR-0002); точка опрессовки J12+КР8+УВ2 единым узлом на верхней отметке
# после КО1 (решение #23); продувные краны импульсных линий КР9-КР11 (ГОСТ 6134 8.4.1); второй отбор под PI1
# на кассетах (pi-ветка cassette()); РВ1 - седельный Ду150 L=380 (ADR-0007); контур охлаждения и линия
# холодоносителя Ду50 (решение #11), Н2 MAGNA3 50 F Ду50, VN6/VN7 муфтовые; Ф1 L=300 (каталог); РВ4 Ду50;
# КР2/КР3/КР4 - с ISO-площадкой и мини-приводом; КР5 - игольчатый РосМА; СППК1 - заглушка на сбросной
# трубе для Р10, уставка 55-58 бар. Размеры по ОЗ (ВН4/ВН10/ВН11/КО1, КР3/КР4) и по КП (РВ1/РВ2/РВ3/РВ4)
# условные - с пометами в комментариях. Проверки: WELD=100, 200 между гибами DN100 (решение заказчика).
# v12.5 - правки по аудиту ГОСТ 32569-2013 (чек check_gost_spacing.py): возврат охлаждения - зазор к
# колонкам опор 3->60 (колонки 2638->2695) и к корпусу Н2 10->60 (Н2 запад 950->900; сдвиг трассы югом
# неисполним - вставка между отводами 103 мм по 6.8.1); c1 уведён на x=700 (хвост 100 мм), западная опора
# бака к кромке (зазор 34->78); опоры ветки Ду32 прижаты к ветке (зазор к возврату 30->55); дренаж Б1
# 3870->3820 (ось-стена 130 >= А=120); холодоноситель z 460->420 (зазор к телу РВ1 18.8->58.8, зависит
# от КП ОЗ-8). Не правилось (вопросы заказчику в #13): всас-бак у патрубка 30 (предложение F2 - «свой»
# узел; геометрически неустранимо - 6.8.1 ровно 100), 8 фланцев всаса 157-568 мм до гильзы холодоносителя.
import cadquery as cq, math, itertools, sys, os
from collections import namedtuple
W,D=4430,3950        # помещение: ширина X, глубина Y (высота H - параметр build/main); вход по y=0
Y0,ZA=1500,600              # ось испытания
ZK=1500                     # ось верхнего порта (KMG)
# ---------- домен размеров: один interface по DN ----------
# Fl: D фланца, D болтов окр., число отв., D отв., высота фланца типа 11 (принята приближённо)
Fl=namedtuple('Fl','D K n d h')
# Dim: радиус трубы, длина перехода от DN100, фланец PN16, фланец PN63 (EN 1092-1)
Dim=namedtuple('Dim','r trans f16 f63')
DIMS={150:Dim(79.5,150,Fl(285,240,8,22,55),Fl(340,280,8,33,105)),100:Dim(57,0,Fl(220,180,8,18,52),Fl(250,200,8,26,80)),
      80:Dim(44,102,Fl(200,160,8,18,50),Fl(210,170,8,22,75)),65:Dim(38,102,Fl(185,145,8,18,48),Fl(200,160,8,22,70)),
      50:Dim(30,102,Fl(165,125,4,18,48),Fl(175,135,4,22,65)),40:Dim(24,170,Fl(150,110,4,18,45),Fl(165,125,4,22,62)),
      32:Dim(21,170,Fl(140,100,4,18,45),Fl(150,110,4,22,62)),25:Dim(16,0,Fl(115,85,4,14,40),Fl(135,100,4,18,58))}
def fl_dims(dn,pn): return DIMS[dn].f63 if pn==63 else DIMS[dn].f16
WELD=100                    # минимум между сварными швами, мм
R=DIMS[100].r                  # радиус трубы DN100 - базовый радиус модели
XR=3690                     # ось стояков (было 3500: отвод не помещался)
V=cq.Vector
def box(x,y,z,dx,dy,dz): return cq.Solid.makeBox(dx,dy,dz,V(x,y,z))
def cyl(p,q,r):
    p,q=V(*p),V(*q); d=q-p; return cq.Solid.makeCylinder(r,d.Length,p,d.normalized())
def comp(s): return cq.Compound.makeCompound(list(s))
STEEL='#9aa5ad';BLUE='#2f6f9f';RED='#b5483b';GRN='#3d7d5c';YEL='#d99a1e';DARK='#3b434a';FL='#c8d0d6'
AX={'x':(1,0,0),'y':(0,1,0),'z':(0,0,1)}
#    радиус трубы -> DN для фланцев (DN32 в модели радиусы 21 и 22, DN25 - 16 и 11)
DNR={79.5:150,57:100,44:80,38:65,30:50,24:40,22:32,21:32,16:25,11:25}
def disc(p,axis,sgn,D_,K,n,d):
    a=AX[axis]; q=[p[i]+a[i]*sgn*24 for i in range(3)]
    stand.flanges.append((tuple(p),axis,sgn,D_))
    s=cyl(p,q,D_/2); u,v=[i for i in range(3) if not a[i]]
    for j in range(n):
        t=math.radians(180/n+360/n*j); c=list(p); c[u]+=K/2*math.cos(t); c[v]+=K/2*math.sin(t)
        s=s.cut(cyl(c,[c[i]+a[i]*sgn*24 for i in range(3)],d/2))
    return s
def flange(p,axis,sgn,r=R,pn=16):
    """Фланец от плоскости стыка p в сторону sgn; pn - зона давления (16/63)"""
    D,K,n,d,_=fl_dims(DNR[r],pn); return disc(p,axis,sgn,D,K,n,d)
#    радиус отвода по оси, ГОСТ 17375-2001 (3D, исп.1); ключ - радиус трубы (DN25 - два радиуса: 16 и 11)
RB={79.5:225,57:152,44:114,38:95,30:76,24:57,21:48,16:38,11:28,6:40}
def run(pts,r=R,ends=(True,True),name='',pn=16):
    """Труба по осям с крутоизогнутыми отводами и фланцами на концах"""
    pts=[V(*map(float,p)) for p in pts]; s=[]; Rb=RB[r]; n=len(pts)
    d=[(b-a).normalized() for a,b in zip(pts,pts[1:])]
    for end,p,dr in((ends[0],pts[0],d[0]),(ends[1],pts[-1],d[-1]*-1)):
        if end:
            i=max(range(3),key=lambda i:abs(dr.toTuple()[i])); s.append(flange(p.toTuple(),'xyz'[i],1 if dr.toTuple()[i]>0 else -1,r,pn=pn))
    for k,(a,b) in enumerate(zip(pts,pts[1:])):
        t0=Rb if k>0 else (24 if ends[0] else 0); t1=Rb if k<n-2 else (24 if ends[1] else 0)
        L=(b-a).Length; st=L-t0-t1
        # 6.8.1: между двумя отводами - либо стык отвод в отвод, либо вставка не короче min(Dн,100)
        between=0<k<n-2
        if r>6 and (st<-.1 or (between and .5<st<min(2*r,100))): stand.pipe_violations.append((name,k,round(st)))
        if st>.5: s.append(cq.Solid.makeCylinder(r,st,a+d[k]*t0,d[k]))
    for k in range(1,n-1):
        t1=pts[k]-d[k-1]*Rb; t2=pts[k]+d[k]*Rb; C=t1+d[k]*Rb
        mid=C+((t1-C)+(t2-C)).normalized()*Rb
        path=cq.Wire.assembleEdges([cq.Edge.makeThreePointArc(t1,mid,t2)])
        s.append(cq.Solid.sweep(cq.Face.makeFromWires(cq.Wire.makeCircle(r,t1,d[k-1])),path))
        if r>6: stand.bends+=1
    return comp(s)
Part=namedtuple('Part','name color solid mode idx')
class Stand:
    """Реестр сборки: детали, теги, линии и счётчики диагностики. Режим: all / v / k.
    Один interface для проверок, экспорта и рендера; фильтр режимов живёт только здесь."""
    def __init__(s):
        s.parts=[]            # Part(name, color, solid, mode, idx)
        s.tags={}             # тег -> точка
        s.lines=[]            # объекты Line
        s.bends=0             # отводы ГОСТ 17375
        s.flanges=[]          # (плоскость стыка, ось, сторона, D) - для проверки ответных фланцев
        s.pipe_violations=[]  # нарушения прямых участков п.6.8.1: (имя, сегмент, зазор)
        s.cassette_taps=[]    # отборы кассет ((u1,u2),dn) - Line.check кассеты не охватывает, проверка ручная
    def add(s,n,c,solid,m='all'): s.parts.append(Part(n,c,solid,m,len(s.parts)))
    def tag(s,t,p): s.tags[t]=p
    def reset(s): s.__init__()
    def parts_in(s,m): return [p for p in s.parts if p.mode in('all',m)]
    def solid(s,n,m='all'):
        for p in s.parts:
            if p.name==n and p.mode in('all',m): return p.solid
        raise KeyError('нет детали %s (режим %s)'%(n,m))
stand=Stand()
def add(n,c,s,m='all'): stand.add(n,c,s,m)
def pipe(n,pts,r=R,c=STEEL,ends=(True,True),m='all',pn=16): add(n,c,run(pts,r,ends,n,pn),m)

def cassette(p,axis,L,dn,pump_at_end,tap=True,sdn=100,pn=16,pi=True):
    """Кассета от p по оси axis. Конец к стенду всегда DN100, конец к насосу DN насоса.
    Отборы давления - на трубе DN насоса: импульсный (КР+PT) на 2D от фланца насоса, сбоку (+Y),
    и второй под PI1 - pi=True, через 100 мм по 6.8.4/6.8.5, на противоположной стороне (-Y)
    (решение #13 по research #9; для малых DN - два отдельных штуцера)."""
    a=AX[axis]; at=lambda t:tuple(p[i]+a[i]*t for i in range(3))
    r=DIMS[dn].r; rs=DIMS[sdn].r; lr=0 if dn==sdn else (DIMS[dn].trans if sdn==100 else 150)
    # u - расстояние от стороны стенда
    pt=(lambda u:at(u)) if pump_at_end else (lambda u:at(L-u))
    sg=1 if pump_at_end else -1
    s=[flange(pt(0),axis,sg,DIMS[sdn].r,pn=pn),flange(pt(L),axis,-sg,DIMS[dn].r,pn=pn),cyl(pt(24+lr),pt(L-24),r)]
    if lr:
        d=V(*a)*sg
        s.append(cq.Solid.makeCone(rs,r,lr,V(*pt(24)),d))
    if tap:
        u1=L-2*dn-(0 if dn>=40 else 10)    # Ду32: +10 мм, чтобы от шва фланца до штуцера было 50 мм (6.8.4)
        x,y,z=pt(u1)
        s+=[cyl((x,y+r-3,z),(x,y+r+30,z),14),cyl((x,y+r+30,z),(x,y+r+60,z),9),box(x-6,y+r+32,z+10,12,40,8)]
        if pi:                              # второй отбор под PI1: по поверхности трубы до первого >=100 с учетом радиусов
            d2=max(100,math.ceil(math.sqrt(max(0,(WELD+28)**2-(math.pi*r)**2))))   # стороны противоположные: дуга pi*r
            u2=u1-d2 if u1-d2>=34+lr else u1+d2   # у Ду150 (конус 24+lr) второй отбор ближе к насосу - допустимо для кл.2
            x,y,z=pt(u2)
            s+=[cyl((x,y-r+3,z),(x,y-r-30,z),14),cyl((x,y-r-30,z),(x,y-r-60,z),9),box(x-6,y-r-72,z+10,12,40,8)]
            stand.cassette_taps.append(((u1,u2),dn,r,28))
    return comp(s)
# ================= обвязка по листу 4 АТХ изм.1 (раздел 3 описания для агента) =================
# Габариты арматуры, диаметры вне DN150/100/32, отметки и объём бака ПРИНЯТЫ УСЛОВНО - определить.
def U(v): 
    v=V(*map(float,v)); return v.normalized()
def cylv(p,d,L,r): return cq.Solid.makeCylinder(r,L,V(*p),V(*d))
class Line:
    def __init__(s,name,pts,r,c=STEEL,ends=(False,False),m='all',pn=16):
        s.name,s.pts,s.r,s.c,s.m,s.pn=name,pts,r,c,m,pn
        s.solid=run(pts,r,ends,name,pn); s.tags=[]; s.ends=ends
        s.comp=[]; s.stubs=[]; stand.lines.append(s)
    def seg(s,p):
        """отрезок трассы, на котором лежит точка p: (номер, направление, путь от начала)"""
        P0=V(*p); acc=0
        for k,(a,b) in enumerate(zip(s.pts,s.pts[1:])):
            a,b=V(*map(float,a)),V(*map(float,b)); d=(b-a).normalized(); L=(b-a).Length; t=(P0-a).dot(d)
            if -1<=t<=L+1 and ((a+d*t)-P0).Length<1: return k,d,acc+t
            acc+=L
        raise ValueError('%s: точка %s не на трассе'%(s.name,p))
    def at(s,tag,p):
        s.tags.append((tag,p)); stand.tag(tag,p); return s.seg(p)
    def tee(s,tag,p,C):
        """тройник по ГОСТ 17376: полудлина C"""
        _,_,t=s.at(tag,p); s.comp.append((t-C,t+C,tag))
    def pack(s,items,p,H=None):
        """сборка в разрыв трубы: items=[(тег,строит.длина,привод,высота привода от оси,цвет,br,фланец D)],
        стянуты болтами между собой; p - середина сборки. Ответные фланцы приварные, снаружи."""
        k,d,t=s.seg(p); r=s.r; H=H or fl_dims(DNR[r],s.pn).h
        tot=sum(i[1] for i in items); P0=V(*p); e=24  # items: (тег,F,привод,высота привода от оси,цвет,br,фланец D,env)
        a,b=P0-d*(tot/2+e),P0+d*(tot/2+e)
        s.solid=s.solid.cut(cylv(a.toTuple(),d.toTuple(),tot+2*e,max(r*2.3,r+60)))
        ax='xyz'[max(range(3),key=lambda i:abs(d.toTuple()[i]))]; sg=1 if sum(d.toTuple())>0 else -1
        side0=(0,0,1) if ax!='z' else (-1,0,0)
        w=H; s.comp.append((t-tot/2-w,t+tot/2+w,'+'.join(i[0] for i in items if i[0]!='proslavka')))
        u=-tot/2
        for n,(tag,F,drive,hd,c,br,DF,env) in enumerate(items):
            c0=P0+d*(u+F/2); x,y,z=c0.toTuple(); u+=F; q0=(c0-d*(F/2)).toTuple()
            # DF=-1 (муфтовое): корпус на всю вырезанную зону - касается торцов трубы (иначе деталь "без опоры")
            parts=[cylv(a.toTuple() if DF==-1 else q0,d.toTuple(),(tot+2*e if DF==-1 else F),r*br)]
            q1=(c0+d*(F/2)).toTuple()
            def fl(p,side_): return disc(p,ax,side_,DF,DF-60,8 if DF>180 else 4,18) if DF else flange(p,ax,side_,r,pn=s.pn)
            # DF=-1: муфтовая арматура (ВН6/ВН7 - резьба В/В) - без фланцев и ответных деталей
            if not tag.startswith('KO') and DF!=-1: parts+=[fl(q0,sg),fl(q1,-sg)]     # свои фланцы; КО - межфланцевый
            nf=len(stand.flanges)
            if n==0 and DF!=-1: parts.append(fl(q0,-sg))                   # ответные на трубе
            if n==len(items)-1 and DF!=-1: parts.append(fl(q1,sg))
            if tag.startswith('KO'): del stand.flanges[nf:]                # межфланцевый корпус зажат между ними
            side={'ex':(1,0,0),'ey':(0,-1,0)}.get(drive,side0)
            def off(h): return tuple((x,y,z)[i]+side[i]*h for i in range(3))
            if drive in('e','ex','ey'):
                # env=(поперечник, вдоль оси привода) - резерв четвертьоборотного привода (ГЗ-ОФ, сессия 29.12):
                # Ду100 - класс 300-600 Нм (корпус 245x245, до 330 вдоль вала); Ду32/50 - ГЗ-ОФ.45/11К (141x200).
                # env - габарит-конверт: (поперечник, вдоль оси привода). РВ1/РВ2/РВ3 - линейные приводы (поперечник
                # 280 условный до КП ОЗ-8); FT1/FT2 - корпус прибора без штока (габарит ANSI 600, допущение #24)
                bw,bh=env if env else (max(r*1.8,110),min(max(r*1.8,110)*1.2,hd-r*br))
                q=off(hd-bh/2)
                dims=[bh if side[i] else bw for i in range(3)]   # вдоль оси привода bh, поперёк bw
                if hd-bh>.5: parts.append(cylv(off(0),side,hd-bh,max(r*.3,9)))   # шток; при bh=hd (корпус FT) - без штока
                parts.append(box(q[0]-dims[0]/2,q[1]-dims[1]/2,q[2]-dims[2]/2,*dims))
            if drive=='f':
                parts+=[cylv((x,y,z),U((0,-.6,-1) if ax=='y' else (.6,0,-1)).toTuple(),r*3.0,r*.85)]
            if tag!='proslavka': s.at(tag,(x,y,z))
            add(tag if tag!='proslavka' else 'Prostavka DN150',c,comp(parts),s.m)
    def inline(s,tag,p,F,drive=None,hd=0,c=BLUE,br=1.45,DF=None,H=None,env=None):
        s.pack([(tag,F,drive,hd,c,br,DF,env)],p,H)
    def check(s):
        """Не менее WELD мм между сварными швами (решение заказчика + п.6.8 ГОСТ 32569).
        Интервал элемента = корпус + воротники ответных фланцев, т.е. от шва до шва.
        Без вставки допускается только стык отвод в отвод. Исключения: KO (межфланцевые,
        но их ответные фланцы проверяются), кассеты и телескопы (не входят в Line)."""
        Rb=RB[s.r]; acc=0; cum=[0]
        for a,b in zip(s.pts,s.pts[1:]):
            acc+=(V(*map(float,b))-V(*map(float,a))).Length; cum.append(acc)
        L=list(s.comp)+[(c-Rb,c+Rb,'otvod') for c in cum[1:-1]]
        H=fl_dims(DNR[s.r],s.pn).h
        if s.ends[0]: L.append((0,H,'flanec nachala'))
        if s.ends[1]: L.append((acc-H,acc,'flanec konca'))
        L.sort(); bad=[]
        for p_,q in zip(L,L[1:]):
            g=q[0]-p_[1]
            if p_[2]==q[2]=='otvod' and abs(g)<=.5: continue
            need=200 if (p_[2]==q[2]=='otvod' and s.r>=79) else WELD
            if g<need-.5: bad.append('%s | %s: %d мм между швами (нужно >=%d)'%(p_[2],q[2],round(g),need))
        for tag,t,r,d in s.stubs:
            for a,b,n in L:
                g=max(a-(t+r),(t-r)-b)
                if g<WELD-.5: bad.append('штуцер %s | %s: %d мм (нужно >=%d)'%(tag,n,round(g),WELD))
        for (t1,a,r1,d1),(t2,b,r2,d2) in itertools.combinations(s.stubs,2):
            ang=math.acos(max(-1,min(1,U(d1).dot(U(d2)))))
            g=math.hypot(a-b,s.r*ang)-r1-r2          # по поверхности трубы, с учетом угла
            if g<WELD-.5: bad.append('штуцер %s | штуцер %s: %d мм (нужно >=%d)'%(t1,t2,round(g),WELD))
        return bad
    def tap(s,tag,p,dr,L=60,rr=12,c=YEL,body=(55,55,70)):
        """боковой отвод: поток через него не проходит"""
        _,_,t_=s.at(tag,p); s.stubs.append((tag,t_,rr,dr)); d=U(dr).toTuple(); a=tuple(p[i]+d[i]*(s.r-2) for i in range(3)); e=tuple(a[i]+d[i]*L for i in range(3))
        bx,by,bz=body
        add(tag,c,comp([cylv(a,d,L,rr),box(e[0]+d[0]*bx/2-bx/2,e[1]+d[1]*by/2-by/2,e[2]+d[2]*bz/2-bz/2,bx,by,bz)]),s.m)
        return tuple(e[i]+d[i]*(bx,by,bz)[i] for i in range(3))
    def done(s): add(s.name,s.c,s.solid,s.m)
def vent(line,tag,p,dr):
    """Воздушник: патрубок в верхней точке -> отсечной кран -> электромагнитный клапан (катушка) -> слив.
    Корпус клапана ~63x63x117 (DN15) - принят условно, модель на PN63 подобрать."""
    _,_,t=line.at(tag,p); line.stubs.append((tag,t,11,dr))
    d=V(*dr); P=V(*p); up=V(0,0,1)
    a=P+d*(line.r-2); parts=[]
    if abs(d.z)<.5:                         # боковой отбор: выход вбок, затем вверх
        b=a+d*90; parts.append(cylv(a.toTuple(),d.toTuple(),101,11)); base=b
    else: base=a
    z=lambda h:(base+up*h)
    parts.append(cylv(base.toTuple(),(0,0,1),60,11))
    x,y,zz=z(60).toTuple()
    parts+=[box(x-22,y-22,zz,44,44,44),box(x+22,y-5,zz+17,55,10,10)]          # кран + рукоятка
    parts+=[box(x-32,y-32,zz+44,63,63,60),box(x-28,y-28,zz+104,56,56,57),     # корпус + катушка
            box(x-10,y-42,zz+124,20,16,22),                                   # разъем
            cyl((x-30,y,zz+74),(x-95,y,zz+74),8),cyl((x-95,y,zz+74),(x-95,y,zz-20),8)]  # слив
    add(tag,'#e01b1b',comp(parts),line.m)
def dial(c,face,r=50):
    """циферблат Ø100 (ГОСТ 2405) с осью face"""
    C=V(*c); f=V(*face)
    return [cylv((C-f*22).toTuple(),face,44,r),cylv((C+f*22).toTuple(),face,3,r-8)]
def press_point(line,tag,ktag,p):
    """Точка опрессовки напорной (решение #23, ред. 6 Г3): единый узел на верхней отметке после ВН4 -
    врезка Ду10 -> ручной шаровой кран PN63 -> (УВ2 - ЭМ клапан воздушник НЗ || ниппель с заглушкой под рукав
    тележки). Позиция врезки присвоена в v12: J12, кран - КР8."""
    _,_,t_=line.at(tag,p); line.stubs.append((tag,t_,7,(0,0,1)))
    x,y,z=p; z0=z+line.r-2; zz=z0+46
    add(tag,STEEL,comp([cylv((x,y,z0),(0,0,1),46,7),                                  # врезка Ду10 PN63
        cylv((x-6,y,zz+36),(-1,0,0),78,8),cylv((x-84,y,zz+36),(-1,0,0),8,12)]),line.m)  # ниппель + заглушка
    add(ktag,'#c4472f',box(x-18,y-18,zz,36,36,36),line.m); stand.tag(ktag,(x,y,zz+18))         # КР8 шаровой ручной
    add('UV2','#e01b1b',comp([box(x-31,y-31,zz+36,62,62,62),box(x-27,y-27,zz+98,54,54,57),     # УВ2 корпус + катушка
        box(x-9,y-41,zz+118,18,14,22),                                                         # разъем
        cyl((x-30,y,zz+88),(x-95,y,zz+88),8),cyl((x-95,y,zz+88),(x-95,y,zz-6),8)]),line.m)     # безнапорный слив
    stand.tag('UV2',(x,y,zz+155))
def gauge(tag,p,dr,r,tag3w=None):
    """местный манометр: патрубок, трехходовой кран обнуления (позиция tag3w - КР12/КР13, по ОЗ), циферблат"""
    d=V(*dr); a=V(*p)+d*(r-2)
    b=a+d*80
    parts=[cylv(a.toTuple(),dr,80,9),box(b.x-18,b.y-18,b.z-18,36,36,36),cylv(b.toTuple(),(0,0,1),90,7)]
    c=b+V(0,0,135); parts+=dial(c.toTuple(),dr)
    add(tag,'#f2f2f2',comp(parts)); stand.tag(tag,c.toTuple())
    if tag3w: stand.tag(tag3w,(b.x,b.y,b.z))
def hose(n,pts,m='all'): add(n,'#1c1c1c',run(pts,6,(False,False),n),m)
def blow_valve(tag,p):
    """Продувной кран верхней точки импульсной линии (ГОСТ 6134 8.4.1): игольчатый с винтом сброса,
    G1/2 (РосМА). Позиции КР9-КР11 присвоены в v12 (#9)."""
    add(tag,'#c4472f',comp([cylv(p,(0,0,1),22,8),box(p[0]-10,p[1]-10,p[2]+22,20,20,20),cylv((p[0],p[1],p[2]+42),(0,0,1),10,4)]),m='all')
    stand.tag(tag,(p[0],p[1],p[2]+52))
def stand_tx(tag,x,y,z=900):
    add(tag+' stoyka',DARK,box(x-20,y-20,0,40,40,z)); add(tag,YEL,box(x-35,y-35,z,70,70,80)); stand.tag(tag,(x,y,z+80))

SS='#b9c2c8'; MOT='#2e4a63'
def motor(x0,x1,y,z,rr):
    s=[cyl((x0,y,z),(x1-50,y,z),rr*.86),cyl((x1-50,y,z),(x1,y,z),rr)]          # корпус и кожух вентилятора
    s+=[cyl((x,y,z),(x+8,y,z),rr) for x in range(int(x0)+25,int(x1)-60,28)]     # рёбра
    s+=[box(x0+60,y-35,z+rr*.8,80,70,55)]                                       # клеммная коробка
    return s
def smallpump(x,y,z,rr,selfprime=False):
    """всас по оси в точке (x,y,z), напор вверх; фланцы Ду50 (MAGNA3 50-120 F, решение #11)"""
    s=[flange((x,y,z),'x',1,30,pn=16),cyl((x+24,y,z),(x+60,y,z),30),cyl((x+60,y,z),(x+120,y,z),rr*1.15),
       cyl((x+70+20,y,z),(x+90,y,z+rr*1.15+50),30),flange((x+90,y,z+rr*1.15+74),'z',-1,30,pn=16),
       cyl((x+120,y,z),(x+170,y,z),rr*.5)]+motor(x+170,x+430,y,z,rr)
    s+=[box(x+40,y-110,0,400,220,18),box(x+75,y-60,18,40,120,z-rr*.9-18),box(x+280,y-60,18,90,120,z-rr*.8-18)]
    if selfprime: s+=[cyl((x+90,y,z),(x+90,y,z+rr*1.15+40),rr*.55),cyl((x+90,y+rr*.4,z+40),(x+90,y+rr*.4,z+90),35)]
    b=s[0]
    for t in s[1:]: b=b.fuse(t)
    return b
def tube(n,pts,c=STEEL,rr=21): pipe(n,pts,rr,c,ends=(False,False))
def build(DNs=100, DNn=None, H=3300):
    """Сборка стенда от параметров: DNs/DNn - DN всаса/напора насоса, H - высота помещения.
    Один interface сборки: возвращает заполненный Stand, без проверок и без I/O."""
    if DNn is None: DNn=DNs
    stand.reset()

    # ---------- Б1: открытый бак с перегородкой ----------
    TX0,TX1,TY0,TY1,TZ0,TZ1=534,2634,2950,3850,160,1500   # дно поднято: КР1 с фланцами между полом и дном
    XP=1534     # перегородка: слева заборный отсек, справа возвратный
    tank=box(TX0,TY0,TZ0,TX1-TX0,TY1-TY0,TZ1-TZ0).cut(box(TX0+5,TY0+5,TZ0+5,TX1-TX0-10,TY1-TY0-10,TZ1))
    partition=box(XP,TY0+5,TZ0+5,5,TY1-TY0-10,1090)
    stand.tag('B1 zabor',(784,3700,TZ1)); stand.tag('B1 vozvrat',(2350,3700,TZ1))

    # ---------- 3.1 всас Н1, DN150 ----------
    XI,XS=200,1100
    XF=TX0-30      # плоскость фланца патрубка бака. v12.5: попытка отодвинуть пару на запад (TX0-60) ОТМЕНЕНА -
                   # зазор всас-бак 30 остаётся (предложение F2 + вопрос (г) в #13): прямая от шва фланца до шва
                   # отвода = (XF-200)-152-52, при XF=TX0-30 ровно 100 (WELD=100, решение заказчика) - любой
                   # сдвиг запада рвёт 6.8.1; плоскость пары зафиксирована ответным фланцем патрубка, восток - баком
    vs=Line('Vsas DN100',[(XF,3700,ZA),(XI,3700,ZA),(XI,Y0,ZA),(XS,Y0,ZA)],R,ends=(True,True))
    add('B1 patrubok vsasa',BLUE,comp([flange((XF,3700,ZA),'x',1,R),cyl((XF+24,3700,ZA),(TX0+5,3700,ZA),R)]))
    j1=vs.tap('J1',(XI,3440,ZA),(-1,0,0),40,8,body=(25,25,25))
    vs.inline('F1',(XI,3105,ZA),300,'f',0,'#59636b')   # Ф1 L=300 по каталогу АДЛ/VALMA (в v11 350 условная)
    j2=vs.tap('J2',(XI,2770,ZA),(-1,0,0),40,8,body=(25,25,25))
    # VN2/VN3 - КШТ Ду100 PN16: L=190 условно (паспорт ручного DN.ru BV3232P), при КП - по CAD АДЛ (#25).
    # Привод - резерв четвертьоборотный класс 200-300 Нм: 530 до верха (кран ~230 + привод ~300), бокс 245x300
    vs.inline('VN2',(XI,2515,ZA),190,'e',530,BLUE,1.6,env=(245,300))
    # RV1 - седельный регулирующий вентиль Ду150 PN16 (ADR-0007, решение #23): L=380 условно (по КП 350-400),
    # фланцы Ду150 (D285), переходы DN150/DN100 - в габаритах ответных фланцев; привод линейный ВВЕРХ (был 'ex' - при
    # поперечнике 280 кубик задевал линию холодоносителя y=2030/z=460, идущую восток): резерв 650 от оси,
    # поперечник 280 условный до КП ОЗ-8 (высота кубика не изменена)
    vs.inline('RV1',(XI,2010,ZA),380,'e',650,'#6b3fa0',1.6,DF=285,H=55,env=(280,132))
    # TI1 перенесен на участок после VN3: при РВ1 350-400+переходы он не встает между РВ1 и отводом (см. отчет)
    vs.tap('TE1',(858,Y0,ZA),(0,0,1),90,9)
    # KR2 - дренаж всаса, приводной (решение #23: автослив в Р7): муфтовый с ISO-площадкой и мини-приводом;
    # ветка Ду20 (r11) - иначе не сходится 6.8.4/6.8.5 с ТИ1 на этом участке (см. отчет)
    _,_,t_=vs.at('KR2',(858,Y0,ZA)); vs.stubs.append(('KR2',t_,11,(0,0,-1)))
    add('KR2','#c4472f',comp([cyl((858,Y0,ZA-R+2),(858,Y0,ZA-R-88),11),box(833,Y0-50,ZA-R-173,50,100,45),
        box(838,Y0-30,ZA-R-181,40,60,8),box(843,Y0-20,ZA-R-231,30,40,50)]))
    stand.tag('KR2',(858,Y0,ZA-R-231))
    vs.inline('VN3',(599,Y0,ZA),190,'e',530,BLUE,1.6,env=(245,300))
    # TI1 - показывающий термометр всаса (гильза G1/2), на подводящей линии после RV1 (ГОСТ 6134 12.1), -Y сторона;
    # перенесен с участка РВ1-ВН3: при РВ1 Ду150 350-400+переходы место на сегменте занято (см. отчет)
    _,_,t_=vs.at('TI1',(939,Y0,ZA)); vs.stubs.append(('TI1',t_,9,(0,-1,0)))
    add('TI1','#f2f2f2',comp([cyl((939,Y0-R+2,ZA),(939,Y0-R-88,ZA),9)]+dial((939,Y0-R-110,ZA),(0,-1,0))))
    vs.done()
    # отборы на кассете всаса: PI1 (показывающий, -Y) и KR3->PT1 (импульсный, 2D от фланца насоса, +Y),
    # между швами не менее 100 мм; KR3 - мини-шаровой с ISO-площадкой и мини-приводом (по ОЗ #25)
    gauge('PI1',(1270,Y0,ZA),(0,-1,0),DIMS[DNs].r,'KR12')
    stand.cassette_taps.append(((500-2*DNs-(0 if DNs>=40 else 10),1270-XS),DNs,DIMS[DNs].r,23))
    rs=DIMS[DNs].r; xk=1600-(2*DNs+(0 if DNs>=40 else 10))   # ось КР3 = штуцер кассеты (2Ду от фланца насоса; Ду32 +10)
    add('KR3','#c4472f',comp([cyl((xk,Y0+rs-2,ZA),(xk,Y0+rs+88,ZA),14),box(xk-30,Y0+rs+88,ZA-30,60,60,60),
        box(xk-25,Y0+rs+148,ZA-25,50,8,50),box(xk-20,Y0+rs+156,ZA-20,40,40,45)])); stand.tag('KR3',(xk,Y0+rs+196,ZA))
    stand_tx('PT1',1000,Y0+335)
    hose('PT1 impuls',[(xk,Y0+rs+196,ZA),(xk,Y0+335,ZA),(xk,Y0+335,1100),(1000,Y0+335,1100),(1000,Y0+335,980)])
    blow_valve('KR9',(xk-40,Y0+335,1100))   # продувной кран верхней точки импульсной линии PT1
    stand_tx('PDT1',40,2900,750)
    hose('PDT1 plus',[j1,(40,j1[1],ZA),(40,j1[1],900),(40,2900,900),(40,2900,830)])
    hose('PDT1 minus',[j2,(25,j2[1],ZA),(25,j2[1],790),(25,2866,790)])

    # ---------- испытываемый насос Н1 (два исполнения) ----------
    add('Kasseta vsasa',STEEL,cassette((XS,Y0,ZA),'x',500,DNs,True,False,100,pn=16,pi=False))  # PI1 - ручной узел выше
    def vpump():
        fi=flange((1600,Y0,ZA),'x',1,DIMS[DNs].r,pn=16); X=1850
        return comp([box(X-150,Y0-160,450,300,320,60),cyl((X,Y0,510),(X,Y0,1900),110),cyl((X,Y0,1900),(X,Y0,2150),35),cyl((X,Y0,2150),(X,Y0,2827),225),
           cyl((1624,Y0,ZA),(2076,Y0,ZA),70),fi,flange((2100,Y0,ZA),'x',-1,DIMS[DNn].r,pn=63)])
    def kpump():
        fi=flange((1600,Y0,ZA),'x',1,DIMS[DNs].r,pn=16)
        return comp([box(1600,Y0-200,450,750,400,40),box(1650,Y0-90,490,90,180,30),cyl((1624,Y0,ZA),(1660,Y0,ZA),65),
           cyl((1660,Y0,ZA),(1780,Y0,ZA),145),cyl((1780,Y0,ZA),(1850,Y0,ZA),25),cyl((1850,Y0,ZA),(2350,Y0,ZA),145),
           box(2000,Y0-90,490,220,180,40),fi,cyl((1720,Y0,ZA+100),(1720,Y0,826),R),flange((1720,Y0,850),'z',-1,DIMS[DNn].r,pn=63)])
    add('N1 BM 45kW (gabarit)',RED,vpump(),'v'); add('N1 KMG (uslovnyy)',RED,kpump(),'k'); stand.tag('N1',(1850,Y0,900))
    stand.tag('M1',(1850,Y0,2500))
    X1=1850
    add('Mufta N1',DARK,cyl((X1,Y0,1970),(X1,Y0,2080),65).cut(cyl((X1,Y0,1970),(X1,Y0,2080),35)),'v')
    add('Ograzhdenie mufty N1','#e8c21a',cyl((X1,Y0,1900),(X1,Y0,2150),170).cut(cyl((X1,Y0,1900),(X1,Y0,2150),164)).cut(box(X1-60,Y0-200,1960,120,80,130)),'v')
    add('ZS1',YEL,box(X1-30,Y0-199,2095,60,30,40),'v')
    add('LS1',YEL,box(X1+80,Y0-20,1900,40,40,30),'v')
    add('SE1',YEL,cyl((X1-165,Y0,2025),(X1-80,Y0,2025),12),'v')
    add('VT1',YEL,box(X1-20,Y0-150,1700,40,40,60),'v'); add('VT2',YEL,box(X1+110,Y0-20,1700,40,40,60),'v')
    add('Mufta N1 (k)',DARK,cyl((1790,Y0,ZA),(1840,Y0,ZA),50).cut(cyl((1790,Y0,ZA),(1840,Y0,ZA),25)),'k')
    add('Ograzhdenie mufty N1 (k)','#e8c21a',cyl((1780,Y0,ZA),(1850,Y0,ZA),90).cut(cyl((1780,Y0,ZA),(1850,Y0,ZA),84)),'k')
    add('ZS1',YEL,box(1795,Y0-20,ZA+88,40,40,30),'k')
    add('LS1',YEL,box(1795,Y0-20,490,40,40,110-88),'k')
    add('SE1',YEL,cyl((1815,Y0-95,ZA),(1815,Y0-50,ZA),10),'k')
    add('VT1',YEL,box(1700,Y0+143,ZA-20,40,50,40),'k'); add('VT2',YEL,box(1700,Y0-193,ZA-20,40,50,40),'k')
    for t_,p_ in (('ZS1',(X1,Y0-185,2115)),('LS1',(X1+100,Y0,1915)),('SE1',(X1-165,Y0,2025)),('VT1',(X1,Y0-150,1730)),('VT2',(X1+150,Y0,1730))): stand.tag(t_,p_)
    add('Kasseta napora v',STEEL,cassette((2100,Y0,ZA),'x',400,DNn,False,False,pn=63),'v')
    add('Kasseta napora k (vertikalnaya)',STEEL,cassette((1720,Y0,850),'z',350,DNn,False,False,pn=63),'k')
    def telescope(x0,x1,z,name,m,pn=63):
        xm=(x0+x1)/2
        add(name,DARK,comp([flange((x0,Y0,z),'x',1,R,pn=pn),cyl((x0+24,Y0,z),(xm,Y0,z),R),cyl((xm,Y0,z),(x1-24,Y0,z),78).cut(cyl((xm,Y0,z),(x1-24,Y0,z),R)),
            cyl((xm,Y0,z),(x1-24,Y0,z),R),flange((x1,Y0,z),'x',-1,R,pn=pn)]),m)
    telescope(2500,3350,ZA,'Teleskop napora (hod 450)','v',pn=63)
    pipe('Vertikalnyy teleskop (KMG)',[(1720,Y0,1200),(1720,Y0,ZK),(2100,Y0,ZK)],m='k',pn=63)
    telescope(2100,3350,ZK,'Gorizontalnyy teleskop (KMG)','k',pn=63)

    # ---------- 3.2 напорная Н1 и общая напорная: УВ1-ВН4-J6-PT2-PT3-TE3-К2-КО1-УВ2-J7-СППК1-PSH1-J8 ----------
    ZM,YM=1300,2720
    ZH=2680     # верхний участок (поднят: VN4 + UV1 + 100 мм между швами)
    XL=350      # левый поворот напорной (было 750): иначе FT1-RV2-VN10-J9 не помещаются
    np_=Line('Obshchaya napornaya',[(3350,Y0,ZA),(XR,Y0,ZA),(XR,Y0,ZH),(XR,YM,ZH),(XR,YM,ZM),(XL,YM,ZM),(XL,YM,1750),(XL,3350,1750),(1950,3350,1750),(1950,3350,300)],R,ends=(True,False),pn=63)
    # после Н1 и до VN4: PT2 (ближе к насосу), PT3, PI2 (порядок изм. 2: Н1-PT2-PT3-PI2-UV1-VN4)
    # KR4 - мини-шаровой с ISO-площадкой и мини-приводом (по ОЗ #25): отсечной кран отбора PT2
    _,_,t_=np_.at('KR4',(XR,Y0,870)); np_.stubs.append(('KR4',t_,11,(0,-1,0)))
    add('KR4','#c4472f',comp([cyl((XR,Y0-R+2,870),(XR,Y0-R-58,870),11),box(XR-25,Y0-R-108,845,50,50,50),
        box(XR-22,Y0-R-103,895,44,40,8),box(XR-18,Y0-R-99,903,36,32,36)]))
    k4=(XR,Y0-R-108,870)
    # KR5 - игольчатый РосМА SS-2V4: вход G1/2 (штуцер отбора), выход М20х1,5 (прибор PT3), ручной
    _,_,t_=np_.at('KR5',(XR,Y0,1000)); np_.stubs.append(('KR5',t_,11,(0,-1,0)))
    add('KR5','#c4472f',comp([cyl((XR,Y0-R+2,1000),(XR,Y0-R-58,1000),11),box(XR-16,Y0-R-96,984,32,38,32)]))
    k5=(XR,Y0-R-96,1000)
    _,_,t_=np_.at('PI2',(XR,Y0,1130)); np_.stubs.append(('PI2',t_,9,(0,-1,0))); gauge('PI2',(XR,Y0,1130),(0,-1,0),R,'KR13')  # КР13 - трёхходовой обнуления (по ОЗ #25)
    np_.comp.append((ZK-105-ZA+(XR-3350),ZK+105-ZA+(XR-3350),'troynik porta KMG'))
    vent(np_,'UV1',(XR,Y0,1720),(0,-1,0))
    np_.inline('VN4',(XR,Y0,2132),432,'e',560,env=(245,300))  # по ОЗ #25: L=432 условно (fallback - задвижка PN63, ADR-0005);
    # привод - резерв четвертьоборотный класс 300-600 Нм: 560 до верха (верх вилки ось->верх 510-560), бокс 245x300
    np_.tap('TE3',(XR,1761,ZH),(0,0,1),90,9)
    np_.inline('KO1',(XR,2037,ZH),175,None,0,'#c4472f',1.6)   # КО1 межфланцевый PN63 (по ОЗ #25): без своих фланцев, зажат соседями - учтено в pack/check_flanges
    press_point(np_,'J12','KR8',(XR,2316,ZH))   # точка опрессовки + УВ2 единым узлом (решение #23): верхняя отметка после КО1
    for tag,z,r in(('SPPK1',1780,30),):
        np_.at(tag,(XR,YM,z)); np_.stubs.append((tag,np_.seg((XR,YM,z))[2],r,(0,-1,0)))
    np_.tap('PSH1',(XR,YM,1580),(0,-1,0),70,10)
    XJ8,XJ9=3330,758
    np_.tee('J8',(XJ8,YM,ZM),105)
    # FT1 - корпус прибора (НЕ привод): габарит ANSI 600 H449/D273 от оси до верха, допущение #24 (Метран-370MP, L=300 + резерв трассы 100-150 мм)
    np_.inline('FT1',(2575,YM,ZM),300,'e',449,GRN,DF=273,H=80,env=(273,449))
    np_.inline('RV2',(1950,YM,ZM),430,'e',890,'#6b3fa0',1.6,env=(280,132))   # РВ2 многоступенчатый Ду100 PN63: L=430 условно, по ОЗ-8;
    # привод линейный: резерв 890 от оси, поперечник 280 условный до КП ОЗ-8 (высота кубика не изменена)
    np_.inline('VN10',(1259,YM,ZM),432,'e',560,BLUE,1.45,env=(245,300))  # по ОЗ #25: L=432 условно; привод - резерв 560, бокс 245x300
    np_.tee('J9',(XJ9,YM,ZM),105)
    # УВ3 на возврате напорной между J9/J10 - внутри границы опрессовки Р10: PN63 (правка решения #23)
    vent(np_,'UV3',(1450,3350,1750),(0,0,1))
    np_.at('J10',(1650,3350,1750)); np_.stubs.append(('J10',np_.seg((1650,3350,1750))[2],30,(0,0,1)))  # врезка Ду50 под возврат охлаждения
    np_.at('Sliv v B1',(1950,3350,300))
    np_.done()
    for k,x,z,tag in((k4,3950,600,'PT2'),(k5,4150,800,'PT3')):
        stand_tx(tag,x,k[1],z)
        hose(tag+' impuls',[k,(x,k[1],k[2]),(x,k[1],z+80)])
    blow_valve('KR10',(3900,k4[1],870))    # продувной кран верхней точки импульсной линии PT2
    blow_valve('KR11',(4100,k5[1],1000))   # продувной кран верхней точки импульсной линии PT3
    # ветка DN32 - правки по осмотру. v12.1: отодвинута от напорной 58 на юг (y 2720->2500): на ветке тоже
    # арматура с электроприводами (РВ3/ВН11, как у РВ2/ВН4/ВН10), а до низа напорной было 322 мм - РВ3
    # пришлось поворачивать 'ey', и его шток шёл сквозь колонку опоры x=2295; приводы вверх, колена у самых J8/J9.
    # v12.4 (второе замечание по поз. 70, 'слишком близко'): ещё на юг (2500->2440) - по ГОСТ 32569 п.10.1.9
    # минимум в свету 50 мм (неизолированные Ду<600), таблица Е.1 для Ду32 с фланцами PN63: 100 мм между
    # осями смежных трубопроводов / 130 мм от оси до стен; в модели конверт привода РВ3 был в 86 мм от
    # напорной, ветка в 54 мм от колонок опор x=913/3160. Стало: колонки 114, РВ3 126, ВН11 158, FT2 164,
    # фланцы РВ2/ВН10 в плане 134, вставки у тройников 220->280 (6.8 только улучшается). Прямой участок
    # FT2 не изменился (сдвиг до начала прямого участка)
    YB=2440
    b32=Line('Vetka DN32',[(XJ8,YM,ZM-R),(XJ8,YM,900),(XJ8,YB,900),(XJ9,YB,900),(XJ9,YM,900),(XJ9,YM,ZM-R)],21,pn=63)
    b32.inline('FT2',(2900,YB,900),200,'e',341,GRN,DF=133,H=62,env=(133,341))  # FT2 - корпус прибора (НЕ привод): ANSI 600 H341/D133, допущение #24 (Метран, L=200 + резерв; оценка D155 - +22 мм к модельному)
    b32.inline('RV3',(2300,YB,900),210,'e',650,'#6b3fa0',H=58,env=(280,132))   # РВ3 многоступенчатый Ду32 PN63: L=210 условно, по ОЗ-8; привод вверх (был 'ey' - шток сквозь опору);
    # привод линейный: резерв 650 от оси, поперечник 280 условный до КП ОЗ-8 (высота кубика не изменена)
    b32.inline('VN11',(1750,YB,900),120,'e',350,env=(141,200))   # по ОЗ #25: L=120 условно, фланцевое/муфтовое - при КП;
    # привод - резерв 350 (ГЗ-ОФ.45/11К: бокс 141x200), открытый вопрос 9
    b32.done()

    # ---------- СППК1 и сброс в бак ----------
    # СППК1 по ОЗ-7: уставка 55-58 бар (решение #23, ров защиты линии - p_max шут-офф базы ~33 бар); в Р10
    # клапан под заглушкой (Р10.1), заглушка хранится/показана на сбросной трубе; выход ~Ду80 (ревизия по паспорту ОЗ-7)
    pipe('Otvod SPPK1',[(XR,YM-R+3,1780),(XR,2420,1780),(XR,2420,2040)],30,ends=(False,True),pn=63)
    add('SPPK1 klapan',RED,comp([flange((XR,2420,2040),'z',1,30,pn=63),cyl((XR,2420,2064),(XR,2420,2400),75),cyl((XR,2420,2400),(XR,2420,2560),45),cyl((XR,2420,2270),(XR-106,2420,2270),55)])); stand.tag('SPPK1',(XR,2420,2480))
    add('Otvetnyy flanec SPPK1',FL,flange((XR-130,2420,2270),'x',1,44,pn=16).cut(cyl((XR-130,2420,2270),(XR-106,2420,2270),44)))
    pipe('Sbros SPPK1 v bak',[(XR-130,2420,2270),(3250,2420,2270),(3250,3150,2270),(1080,3150,2270),(1080,3150,1350)],44,ends=(True,False),pn=16)
    add('Zaglushka SPPK1 (R10)',FL,cyl((3440,2420,2314),(3440,2420,2338),87.5)); stand.tag('Zaglushka SPPK1 (R10)',(3440,2420,2338))  # глухой Ду150 PN63 - на сбросной трубе

    # ---------- 3.4 линия Н4 вырезана (ADR-0002, изм. 2): КО2, ВН9, КР7, врезка J7, задел PT4 - в модели не живут; режим Р8 - задел документа ----------

    # ---------- 3.5 охлаждение: Б1-ВН6-Н2-ТО1-ВН7-КР6-J10 ----------
    # Контур охлаждения Ду50 (решение #11, было Ду32 условно): 10 м3/ч, Рсч 0,3 МПа, опрессовка 0,45 МПа;
    # ВН6/ВН7 - шаровые муфтовые Ду50 PN16 с приводом (VALMA BAV-2P-T 50 + ELA-DT, по ОЗ нет - при КП);
    # Н2 - MAGNA3 50-120 F, фланцы Ду50 (PN6/10 - опрессовка контура 0,45 МПа сверить по паспорту)
    # v12.5 (аудит ГОСТ 32569): Н2 сдвинут на запад 50 (950->900) - зазор к возврату охлаждения был 10
    # (10.1.9 в свету >=50); коридор Н2-ТО1 120 мм не пускает трассу возврата восточнее x=1420 (дуга
    # задевает плиту ТО1), поэтому двигается насос. c1 уведён на запад 750->700: прямая от шва отвода
    # до шва фланца Н2 держит 100 мм (решение заказчика; при Н2=900 и c1=750 было бы 50); западная
    # опора бака сдвинута к кромке и заужена - зазор c1-опора 34->70.
    c1=Line('Ohl vsas',[(700,TY0,200),(700,2350,200),(900,2350,200)],30)
    c1.inline('VN6',(700,2680,200),104,'e',340,BLUE,1.45,DF=-1,env=(141,200)); c1.done()   # L=104 условно (v11), муфтовое В/В - без фланцев; привод - резерв 340, бокс 141x200
    add('Otvetnye flancy N2',FL,comp([flange((900,2350,200),'x',-1,30).cut(cyl((876,2350,200),(900,2350,200),30)),
        flange((990,2350,200+90*1.15+74),'z',1,30).cut(cyl((990,2350,200+90*1.15+74),(990,2350,200+90*1.15+98),30))]))
    add('N2 nasos ohlazhdeniya',RED,smallpump(900,2350,200,90)); stand.tag('N2',(1010,2350,290)); stand.tag('M3',(1250,2350,290))
    NZ=200+90*1.15+74
    tube('N2 napor na TO1',[(990,2350,NZ),(990,2350,460),(1500,2350,460)],rr=30)
    # ТО1 - паяный ПТО ~50 кВт (Ридан/Термекс/Гелиос/CB52 - по КП): присоединение 1 1/4" резьба или фланцы
    # с переходами на Ду50 (в модели - условные плиты); масса ~8-15 кг - учета масс в модели нет
    add('TO1 nazhimnye plity',BLUE,comp([box(1500,2250,40,35,200,500),box(1715,2250,40,35,200,500)]))
    add('TO1 paket plastin',SS,comp([box(x,2265,75,5,170,430) for x in range(1539,1712,9)]))
    add('TO1 styazhki i opory',DARK,comp([cyl((1485,y,z),(1765,y,z),9) for y in(2240,2460) for z in(100,300,500)]+[box(x,y,0,35,40,40) for x in(1500,1715) for y in(2250,2410)])); stand.tag('TO1',(1625,2350,540))
    # хвост к ТО1 не менялся (s1 255 между отводами Ду50, 6.8.2). Правка по осмотру: возврат уведён от РВ2 -
    # из J10 вверх как было (до z=2050), направо на восток над баком (крыша z=1500), спуск в пол на x=2850
    # (справа от бака 534..2634; перелив на x=2754 - зазор 45), по полу на юг (к двери) до y=2605 и на запад
    # к ВН7/КР6 (позиции не тронуты). Старый стояк x=2106 (5 мм от ответного фланца РВ2 2141..2189) и
    # горизонт y=2605/z=2050 у РВ2 (30 мм от привода, верх z=2190) убраны - РВ2 свободен со всех сторон.
    # v12.5: трасса НЕ тронута - план «сдвиг юга >=55» неисполним (вставка между отводами 103 мм,
    # 6.8.1 рвётся; зазор к Н2 коридором Н2-ТО1 не закрывается) - зазоры закрыты сдвигом колонок
    # x=1575/2295 на север (2638->2695, зазор 3->60) и Н2 на запад (950->900, зазор 10->60)
    c2=Line('Ohl vozvrat na J10',[(1500,2350,150),(1420,2350,150),(1420,2605,150),(2850,2605,150),(2850,3350,150),(2850,3350,2050),(1650,3350,2050),(1650,3350,1750+R-2)],30)
    c2.inline('VN7',(1700,2605,150),104,'e',340,BLUE,1.45,DF=-1,env=(141,200))   # муфтовое Ду50, без фланцев; L=104 условно; привод - резерв 340, бокс 141x200
    c2.tap('KR6',(1915,2605,150),(0,-1,0),50,11,'#c4472f',(40,70,40)); c2.done()   # КР6 - слив контура в дренаж, муфтовый Ду50
    cin=Line('Holodonositel podvod',[(0,2030,420),(1850,2030,420),(1850,2350,420),(1750,2350,420)],30,'#2a6fd6')  # линия холодоносителя Ду50 PN16 (Рсч 0,6, опрессовка 0,9 МПа); v12.5: z 460->420 - зазор к телу РВ1 18.8->58.8 (нужно >=50; зависит от КП ОЗ-8 - поперечник привода 280 условный)
    cin.inline('RV4',(1200,2030,420),160,'e',650,'#6b3fa0'); cin.done()   # РВ4 седельный мини-клапан Ду50 PN16 (ревизия Ду32 - #11): L=160 условно, по КП
    tube('Holodonositel otvod',[(1750,2350,150),(1900,2350,150),(1900,2030,150),(0,2030,150)],'#7aa7e8',rr=30)

    # ---------- 3.6 узел опрессовки: автономный, с общей схемой не связан ----------
    # ADR-0008 (#13): bak B2 (D300x410) i ego patrubki ubrany s telezhki - sostav SE10: telezhka +
    # N3 + obvyazka, bez baka; voda dlya opressovki - iz B1 vsasyvayushchim shlangom Du32-50,
    # opuskaemym v gorlovinu B1 (shlang khranitsya na telezhke). SPPK2 na telezhke ubran (#23,
    # primechanie k ADR-0004); PSH2 ostavlen, sudba PSH2 - #21. Tochka opressovki J12/KR8/UV2 na
    # napornoy - reshenie #23, vne ADR-0008: ne menyalas'.
    OX,OY=80,-2800     # тележка между стеллажом и напорным стояком
    def P(x,y,z): return (x+OX,y+OY,z)
    add('Opressovka telezhka',DARK,comp([box(*P(3780,3130,150),550,700,40)]+[cyl(P(x,y,65),P(x+40,y,65),65) for x in(3790,4280) for y in(3180,3780)]+[box(*P(x,y,65),30,30,85) for x in(3830,4250) for y in(3165,3765)]))
    add('N3 nasos opressovki',RED,comp([box(*P(3860,3230,190),200,200,160),cyl(P(3960,3330,350),P(3960,3330,600),90)])); stand.tag('N3',P(3900,3280,600)); stand.tag('M4',P(3960,3330,560))
    j11=Line('Napor N3 J11',[P(4058,3330,300),P(4150,3330,300),P(4150,3330,800)],16)
    j11.tap('PSH2',P(4150,3330,450),(0,-1,0),50,9)
    j11.at('J11',P(4150,3330,580)); j11.stubs.append(('J11',j11.seg(P(4150,3330,580))[2],11,(0,1,0))); j11.done()
    add('Zaglushka vyhoda opressovki',FL,cyl(P(4150,3330,800),P(4150,3330,825),57))
    # Vsasyvayushchiy shlang N3 - uslovnyy rukav (globalnye XY; r6 - idioma rukavov modeli, kak
    # impul-snye rukava PT1/PDT1: bez flantsev, bez ucheta 6.8): vyhod iz N3 (byvshiy patrubok
    # B2-N3), svisayet s telezhki, lozhitsya na pol u sten i opushen v gorlovinu B1 - zabor vody
    # iz zabornogo otdeleniya. DN shlanga Du32-50 i samovsasyvanie N3 - za podborom N3 (#21).
    hose('Shlang vsasa N3 iz B1',[(4040,628,270),(4040,1050,270),(4040,1050,100),(4040,3920,100),
        (400,3920,100),(400,3000,100),(400,3000,1560),(700,3000,1560),(700,3000,500)])
    stand.tag('Shlang vsasa N3 iz B1',(4040,1050,150))

    # ---------- 3.7 бак: вспомогательные трубы и уровень ----------
    tube('Podpitka',[(0,3400,1420),(594,3400,1420)])
    add('VN1 poplavkovyy klapan',BLUE,comp([cyl((594,3400,1420),(664,3400,1420),40),cyl((664,3400,1420),(764,3400,1350),6),cyl((764,3400,1325),(764,3400,1375),45)])); stand.tag('VN1',(664,3400,1460))
    tube('Pereliv',[(TX1,3500,1380),(2754,3500,1380),(2754,3500,20)]); stand.tag('Pereliv',(2754,3500,1380))
    dr=Line('Drenazh B1',[(2000,3500,TZ0),(2000,3500,80),(2000,3820,80)],21)   # v12.5: конец 3870->3820, ось-стена y=D 130 >= А=120 (Ду32 кол.5), было 80
    dr.inline('KR1',(2000,3736,80),80,None,0,'#c4472f'); dr.done()
    for tag,x,zlow,c in(('LT1',934,200,YEL),('LSL1',834,750,YEL),('LSH1',1034,1350,YEL),('TE2',1434,500,YEL)):
        add(tag,c,comp([cyl((x,3800,zlow),(x,3800,TZ1+60),8),box(x-30,3770,TZ1+30,60,60,60)])); stand.tag(tag,(x,3800,TZ1+90))
    add('Traversa datchikov urovnya',DARK,box(TX0,3770,TZ1,1000,80,30).cut(comp([cyl((x,3800,TZ1-1),(x,3800,TZ1+31),8) for x in(934,834,1034,1434)])))
    add('B1 bak otkrytyy',BLUE,tank.cut(comp([p.solid for p in stand.parts if p.name in('B1 patrubok vsasa','Ohl vsas','Pereliv','Drenazh B1','Podpitka')])))
    add('B1 peregorodka',BLUE,partition)
    add('Opory baka B1',DARK,comp([box(534,TY0,0,66,TY1-TY0,TZ0)]+[box(x,TY0,0,100,TY1-TY0,TZ0) for x in(1500,2450)]))   # v12.5: западная опора сдвинута к кромке бака и заужена 100->66 (c1 на x=700, зазор труба-опора 34->70; было 600..700 против трубы 720..780)

    # ---------- стол, рама, опоры ----------
    add('Rama: svyaz ankerov',DARK,comp([box(700,y,0,3000,80,80) for y in(Y0-310,Y0+230)]+[box(x,Y0-230,0,80,460,80) for x in(770,3620)]))
    add('Anker vsasa',DARK,box(1004,Y0-60,80,60,120,ZA-R-80))
    add('Stol: 4 vintovyh domkrata',DARK,comp([box(x,y,80,90,90,290) for x in(1520,2790) for y in(Y0-210,Y0+120)]))
    add('Stol: plita s napravlyayushchimi',DARK,box(1500,Y0-300,370,1400,600,50))
    plita=box(1550,Y0-250,420,850,500,30)
    if DNn>=150: plita=plita.cut(box(2070,Y0-185,416,70,370,38))   # выемка под фланец Ду150 (D340: диск 2076..2124, низ 430)
    add('Smennaya plita nasosa',STEEL,plita)
    add('Karetka teleskopa',YEL,box(2580,Y0-150,420,120,300,ZA-R-420))
    def saddle(x,y,z,r): return [box(x-25,y-25,0,50,50,z-r-8),box(x-50,y-35,z-r-8,100,70,8),box(x-60,y-60,0,120,120,8)]
    def bracket(x,yp,z,y,r): return box(x-25,min(yp,y)-25,z-r-25,50,abs(y-yp)+50,25)
    OP=saddle(XI,2770,ZA,R)+saddle(XI,3490,ZA,R)+saddle(XI,2318,ZA,R)+saddle(XI,1760,ZA,R)
    for x in(3160,2295,1575,913): OP+=[box(x-25,2695 if x in(1575,2295) else 2575,0,50,50,ZM-R-25),bracket(x,2600,ZM,YM,R)]   # колонки 1575/2295: v12.1 подняты к 2638 (трасса возврата y=2605), v12.5 ещё на север (2695) - зазор к возврату 60, было 3
    for x in(3150,1550): OP+=[box(x-25,YB+30,0,50,50,900-46),bracket(x,YB+55,900,YB,21)]   # скользящие опоры ветки Ду32 - возвращены под ветку (после сдвига v12.1 остались на старой оси y=2720: участок 2530 мм без опор, п.10.4.1; до шва отвода 107 мм, до шва фланца FT2 80 мм - как было до v12.1, 10.4.3 чеком не проверяется). v12.5: колонка axis+30, bracket axis+55 (было +55/+80) - зазор к возврату охлаждения y=2605 был 30, стал 55; к ветке колонка прижата (пара ветка-опоры исключается контактом bracket)
    add('Opory skolzyashchie',DARK,comp(OP))
    def col_x(y,h,zz):
        s=[box(XR+140,y-30,0,60,60,h),box(XR+110,y-75,0,150,150,10)]
        for z in zz: s+=[box(XR+R,y-20,z,140-R,40,40),cyl((XR,y,z),(XR,y,z+40),R+8).cut(cyl((XR,y,z),(XR,y,z+40),R))]
        return s
    add('Kolonna stoyaka u stola',DARK,comp(col_x(Y0,2480,(1210,2440))))
    add('Kolonna zadnego stoyaka',DARK,comp(col_x(YM,1540,(1490,))))
    add('Opora verhnego uchastka',DARK,comp([box(XR+90,2540,0,60,50,ZH-R-25),box(XR-50,2540,ZH-R-25,200,50,25)]))
    add('Zaglushka nizhnego porta (rezhim KMG)',FL,flange((3350,Y0,ZA),'x',-1,R,pn=63),'k')
    add('Port KMG na stoyake',STEEL,run([(3350,Y0,ZK),(XR-R+4,Y0,ZK)],R,(True,False),pn=63))
    add('Zaglushka verhnego porta (rezhim VM)',FL,flange((3350,Y0,ZK),'x',-1,R,pn=63),'v')
    add('Opora teleskopa KMG (regul.)',YEL,comp([box(2430,Y0-30,420,60,60,ZK-R-430),box(2400,Y0-60,ZK-R-10,120,120,10)]),'k')
    # ---------- шкаф, пульт, опрессовка ----------
    add('ShU i PCh korpus 500x1200x2000','#c9ced2',comp([box(0,100,80,490,1200,1920),box(30,130,0,430,1140,80)]))
    add('ShU dveri','#dde1e4',comp([box(490,110,100,10,585,1880),box(490,705,100,10,585,1880)]))
    add('ShU ruchki, ventilyatsiya',DARK,comp([box(500,y,1000,25,25,160) for y in(650,725)]+[box(500,y,z,6,250,14) for y in(250,900) for z in range(220,400,35)]))
    add('Vvodnoy vyklyuchatel','#d11a1a',cyl((500,400,1550),(535,400,1550),45))
    add('Pult stoyka',DARK,comp([box(1480,600,0,160,160,15),cyl((1560,680,15),(1560,680,940),30),box(1340,570,940,440,270,60)]))
    add('Pult ekran HMI','#111820',box(1370,770,1000,380,35,260))
    add('Knopka PUSK','#1db954',cyl((1460,650,1000),(1460,650,1035),40))
    add('Avariynyy stop','#d11a1a',comp([cyl((1650,650,1000),(1650,650,1025),22),cyl((1650,650,1025),(1650,650,1050),45)]))
    add('Stellazh kasset DN32-100','#59636b',comp([box(x,y,0,40,40,1800) for x in(3000,4380) for y in(10,290)]+[box(3000,10,z,1420,320,30) for z in(150,480,810,1140,1470)]))
    for i,dn in enumerate([d for d in DIMS if d not in(DNs,150)][:5]):
        top=180+330*i; zs=top+DIMS[100].f16.D/2; zn=top+DIMS[100].f63.D/2     # лежат на большем фланце
        add('Sklad DN%d vsas L500'%dn,STEEL,cassette((3050,170,zs),'x',500,dn,True,True,100,pn=16))   # два отбора: KR+PT и PI (решение #13)
        add('Sklad DN%d napor L400'%dn,STEEL,cassette((3580,170,zn),'x',400,dn,False,False,pn=63))
        add('Sklad DN%d napor KMG L350'%dn,STEEL,cassette((4010,170,zn),'x',350,dn,False,False,pn=63))
    add('Ekran peredniy','#9fd8ee',box(1000,950,100,2700,15,1700),'all')
    add('Ekran zadniy','#9fd8ee',box(1000,1920,100,2350,15,1700),'all')
    add('Ekrany: stoyki',DARK,comp([box(x,y,0,40,15,100) for x,y in((1000,950),(2330,950),(3660,950),(1000,1920),(3310,1920))]))
    # кран-балка 1 т
    add('Kran: kronshteyny na stenah',DARK,comp([box(x,y,H-180,20,200,130) for x in(0,W-20) for y in(100,1900,3650)]))
    add('Kran: putevye balki',YEL,comp([box(x,50,H-180,80,3850,130) for x in(20,4330)]))
    add('Kran-balka 1 t',YEL,box(20,1450,H-300,4390,100,120))
    add('Tal',DARK,comp([box(3000,1430,H-440,200,140,140),cyl((3100,1500,H-800),(3100,1500,H-440),7),cyl((3100,1500,H-840),(3100,1500,H-800),25)]))
    stand.floor=box(0,0,-20,W,D,20)
    walls=[box(0,D,0,W,60,H),box(-60,0,0,60,D,H),box(W,0,0,60,D,H),box(0,-60,0,W,60,H).cut(box(1500,-60,0,1400,60,2300))]

    # ---------- протоколы проверок: данные на stand, интерпретация - в аудите ----------
    stand.order_protocol=[(vs,'J1 F1 J2 VN2 RV1 VN3 TE1 KR2 TI1'),(np_,'KR4 KR5 PI2 UV1 VN4 TE3 KO1 J12 SPPK1 PSH1 J8 FT1 RV2 VN10 J9 UV3 J10'),
           (b32,'FT2 RV3 VN11'),(c1,'VN6'),(c2,'VN7 KR6'),(dr,'KR1')]
    stand.dock_protocol=[('J8 DN32',b32.pts[0],np_),('J9 DN32',b32.pts[-1],np_),('J10 ohl.',c2.pts[-1],np_)]
    stand.ft1=(np_,('FT1','J8','RV2'),(150,105,215))
    S_,KS,TN='Vsas DN100','Kasseta vsasa','Teleskop napora (hod 450)'
    KV,KK,VT,GT='Kasseta napora v','Kasseta napora k (vertikalnaya)','Vertikalnyy teleskop (KMG)','Gorizontalnyy teleskop (KMG)'
    def X(x,z=ZA): return (x,Y0,z),'x'
    def Z(z): return (1720,Y0,z),'z'
    stand.face_protocol=[('v',X(1100),S_,KS),('v',X(1600),KS,'N1 BM 45kW (gabarit)'),('v',X(2100),'N1 BM 45kW (gabarit)',KV),('v',X(2500),KV,TN),('v',X(3350),TN,'Obshchaya napornaya'),
         ('k',X(1100),S_,KS),('k',X(1600),KS,'N1 KMG (uslovnyy)'),('k',Z(850),'N1 KMG (uslovnyy)',KK),('k',Z(1200),KK,VT),('k',X(2100,ZK),VT,GT),('k',X(3350,ZK),GT,'Port KMG na stoyake')]


    return stand



# ---------- проверки ----------
def face_d(s,p,axis):
    """наружный диаметр плоской грани в плоскости стыка p (0 - грани нет)"""
    i='xyz'.index(axis); best=0
    for f in s.Faces():
        c=f.Center().toTuple()
        if f.geomType()=='PLANE' and all(abs(c[k]-p[k])<.5 for k in range(3)) and abs(abs(f.normalAt().toTuple()[i])-1)<1e-3:
            b=f.BoundingBox(); best=max(best,(b.xlen,b.ylen,b.zlen)[(i+1)%3])
    return round(best)

# ---------- аудит стенда: один interface, единый формат findings ----------
def _near(p,ln,tol):
    """конец ветки касается родительской линии в пределах tol"""
    P0=V(*p)
    for a,b in zip(ln.pts,ln.pts[1:]):
        a,b=V(*map(float,a)),V(*map(float,b)); d=b-a; t=max(0,min(1,(P0-a).dot(d)/d.Length**2))
        if (a+d*t-P0).Length<=tol: return True
    return False
def check_order(s):
    out=[]
    for ln,seq in s.order_protocol:
        tt={t:ln.seg(p)[2] for t,p in ln.tags}; v=[tt[t] for t in seq.split()]
        good=v==sorted(v)
        out.append(('info' if good else 'fail','порядок %s : %s -> %s'%(ln.name,seq,'OK' if good else 'FAIL')))
    return out
def check_docking(s):
    out=[]
    for n,p,ln in s.dock_protocol:
        good=_near(p,ln,R+1)
        out.append(('info' if good else 'fail','врезка %s %s'%(n,'OK' if good else 'FAIL')))
    return out
def check_ft1(s):
    ln,(tft,tj8,trv),(pre,tee,post)=s.ft1; f=ln.seg(s.tags[tft])[2]
    return [('info','FT1: прямой до %d мм, после %d мм'%(round(f-pre-ln.seg(s.tags[tj8])[2]-tee),round(ln.seg(s.tags[trv])[2]-post-f-pre)))]
def check_gost(s):
    out=[]; ng=0
    for ln in s.lines:
        for m in ln.check(): ng+=1; out.append(('fail','ГОСТ 6.8 %s : %s'%(ln.name,m)))
    out.append(('info' if not ng else 'fail','нарушений п.6.8: %d'%ng))
    return out
def check_faces(s):
    out=[]
    for m,(p,ax),a,b in s.face_protocol:
        da,db=face_d(s.solid(a,m),p,ax),face_d(s.solid(b,m),p,ax)
        if not(da and da==db): out.append(('fail','стык FAIL %s %s %s %s %s %s'%(m,p,a,b,da,db)))
    return out
def check_intersections(s):
    out=[]
    for m in('v','k'):
        L=[(p.name,p.solid,p.solid.BoundingBox()) for p in s.parts_in(m)]
        for (a,sa,A),(b,sb,B) in itertools.combinations(L,2):
            if A.xmax<B.xmin or B.xmax<A.xmin or A.ymax<B.ymin or B.ymax<A.ymin or A.zmax<B.zmin or B.zmax<A.zmin: continue
            v=sa.intersect(sb).Volume()
            if v>2e4: out.append(('fail','peresechenie %s %s | %s %d cm3'%(m,a,b,round(v/1000))))
    out.append(('info' if not s.pipe_violations else 'fail','отводов ГОСТ 17375: %d | нарушения по прямым участкам: %s'%(s.bends,s.pipe_violations or 'нет')))
    return out
def check_support(s):
    """каждая деталь через касания связана с полом/стеной и не выходит за пределы помещения"""
    out=[]
    for m in('v','k'):
        L=[(p.name,p.solid,p.solid.BoundingBox()) for p in s.parts_in(m)]
        seen={i for i,(_,_,B) in enumerate(L) if B.zmin<1 or B.xmin<1 or B.ymin<1 or B.xmax>W-1 or B.ymax>D-1}
        for n,_,B in L:
            if B.zmin<-.5 or B.xmin<-.5 or B.ymin<-.5 or B.xmax>W+.5 or B.ymax>D+.5: out.append(('fail','вне помещения %s %s'%(m,n)))
        front=list(seen); rest=set(range(len(L)))-seen
        while front:
            _,a,A=L[front.pop()]
            for j in list(rest):
                _,b,B=L[j]
                if A.xmax+3<B.xmin or B.xmax+3<A.xmin or A.ymax+3<B.ymin or B.ymax+3<A.ymin or A.zmax+3<B.zmin or B.zmax+3<A.zmin: continue
                if a.distance(b)<3: rest.remove(j); front.append(j)
        out+=[('fail','без опоры %s %s'%(m,L[j][0])) for j in sorted(rest)]
    out.append(('info','опоры и габариты помещения: замечаний %d'%len(out)))
    return out
def check_flanges(s):
    """у каждой плоскости фланца есть ответный фланец того же D (склад кассет не в счёт)"""
    out=[]
    for m in('v','k'):
        S=[(so,so.BoundingBox()) for p in s.parts_in(m) if not p.name.startswith('Sklad') for so in p.solid.Solids()]
        def has(q): return any(B.xmin<=q[0]<=B.xmax and B.ymin<=q[1]<=B.ymax and B.zmin<=q[2]<=B.zmax and so.isInside(V(*q)) for so,B in S)
        for p,ax,sg,Df in s.flanges:
            i='xyz'.index(ax)
            def full(side):     # кольцо фланца: четыре точки по обеим поперечным осям
                for k in [k for k in range(3) if k!=i]:
                    for r_ in(Df/2-3,3-Df/2):
                        q=list(map(float,p)); q[i]+=side*12; q[k]+=r_
                        if not has(q): return False
                return True
            if full(sg) and not full(-sg):
                msg=('fail','нет ответного фланца: %s D%d в %s'%(m,Df,tuple(round(x) for x in p)))
                if msg not in out: out.append(msg)
    out.append(('info','фланцевые пары: без ответного фланца %d'%len(out)))
    return out
def check_headroom(s):
    gap=s.solid('Tal','v').BoundingBox().zmin-s.solid('N1 BM 45kW (gabarit)','v').BoundingBox().zmax
    return [('info','кран над Н1 (VM): крюк %s верха насоса на %d мм'%('выше' if gap>0 else 'НИЖЕ',abs(round(gap))))]
def check_cassette_taps(s):
    """Кассеты Line.check не охватывает - ручная проверка отборов: между штуцерами по поверхности трубы >=100 мм
    (6.8.4/6.8.5, отборы на противоположных сторонах - дуга pi*r), импульсный на 2Ду от фланца насоса
    (ГОСТ 6134 8.2.1.1; для Ду32 сдвиг +10 мм к зазору шва фланца)"""
    out=[]
    for taps,dn,r,rad in s.cassette_taps:
        g=math.hypot(abs(taps[0]-taps[1]),r*math.pi)-rad
        if g<99.5:
            out.append(('fail','кассета DN%d: между отборами %.0f мм по поверхности (нужно >=100)'%(dn,round(g))))
    out.append(('info','отборы кассет (%d узлов): нарушений %d'%(len(s.cassette_taps),sum(1 for m in out if m[0]=='fail'))))
    return out
def audit(s,with_intersections=True):
    """Единый прогон проверок стенда s: печатает findings, возвращает список нарушений.
    Стенд передаётся аргументом (build возвращает Stand); Line.check остаётся внутренним seam аудита."""
    bad=[]
    for fn in(check_order,check_docking,check_ft1,check_gost,check_faces,check_flanges,check_headroom,check_cassette_taps):
        for sev,msg in fn(s):
            print(msg)
            if sev=='fail': bad.append(msg)
    print('built',flush=True)
    if with_intersections:
        for sev,msg in check_intersections(s)+check_support(s):
            print(msg)
            if sev=='fail': bad.append(msg)
    return bad


# ---------- экспорт: адаптер STEP ----------
def export_step(stand,DNs,DNn,outdir):
    os.makedirs(outdir,exist_ok=True)
    def col(h,a=1.0): return cq.Color(*[int(h[j:j+2],16)/255 for j in(1,3,5)],a)
    for m,f in ((('v','stend_DN%d-%d_vertikalny_v12'%(DNs,DNn)),('k','stend_DN%d-%d_konsolny_v12'%(DNs,DNn)))):
        A=cq.Assembly(name=f)
        for p in stand.parts_in(m):
            A.add(cq.Workplane().add(p.solid),name='%02d %s'%(p.idx,p.name),color=col(p.color,.25 if p.name.startswith('Ekran') else 1))
        A.add(cq.Workplane().add(stand.floor),name='Pol',color=col('#bbbbbb'))
        A.export(outdir+'/%s.step'%f)

# ---------- картинки: адаптер PNG ----------
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt, numpy as np
from matplotlib.collections import PolyCollection
def render(stand,m,view,fn,outdir):
    if view=='top': ex,ey,ed=np.array((1,0,0)),np.array((0,1,0)),np.array((0,0,1))
    elif view=='front': ex,ey,ed=np.array((1,0,0)),np.array((0,0,1)),np.array((0,-1,0))
    else:
        ed=np.array((-.45,-.7,.55)); ed=ed/np.linalg.norm(ed); ex=np.cross((0,0,1),ed); ex/=np.linalg.norm(ex); ey=np.cross(ed,ex)
    T=[];C=[];Z=[]
    FRONT=('Obshchaya napornaya','Vetka DN32','Opory skolzyashchie','FT1','RV2','VN10','UV3','FT2','RV3','VN11','PSH1','J8','J9')
    items=[(p.name,p.color,p.solid) for p in stand.parts_in(m) if not p.name.startswith('Ekran') and not (view=='top' and p.name.startswith('Kran'))and (view!='front' or p.name in FRONT)]+([] if view=='front' else [('pol','#e6e8ea',stand.floor)])
    for n,c,s in items:
        v,f=s.tessellate(3,.3); v=np.array([(p.x,p.y,p.z) for p in v]); rgb=np.array([int(c[j:j+2],16)/255 for j in(1,3,5)])
        for t in f:
            p=v[list(t)]
            # делим крупные грани, чтобы правильно сортировались по глубине
            st=[p]
            while st:
                q=st.pop(); e=[np.linalg.norm(q[(i+1)%3]-q[i]) for i in range(3)]; i=int(np.argmax(e))
                if e[i]>180:
                    a,b,d=q[i],q[(i+1)%3],q[(i+2)%3]; mid=(a+b)/2; st+=[np.array((a,mid,d)),np.array((mid,b,d))]; continue
                nr=np.cross(q[1]-q[0],q[2]-q[0]); l=np.linalg.norm(nr) or 1
                T.append(np.c_[q@ex,q@ey]); C.append(rgb*(.6+.4*abs(nr@ed)/l)); Z.append(-1e9 if n=='pol' else (q@ed).mean())
    o=np.argsort(Z)
    fig,ax=plt.subplots(figsize=(16,14))
    ax.add_collection(PolyCollection([T[i] for i in o],facecolors=[C[i] for i in o],edgecolors=[C[i] for i in o],linewidths=.3))
    ax.autoscale(); ax.set_aspect('equal'); ax.axis('off')
    if view!='top' or True:
        import matplotlib.patheffects as pe
        pts=[(t,np.array(p,float)) for t,p in stand.tags.items() if view!='front' or t in 'J7 J8 J9 FT1 FT2 RV2 RV3 VN10 VN11 UV3 PSH1'.split()]
        xy=np.array([(p@ex,p@ey) for t,p in pts]); lab=xy+np.array((60,60.))
        for it in range(300):
            for i in range(len(lab)):
                for j in range(i):
                    d=lab[i]-lab[j]
                    if abs(d[0])<230 and abs(d[1])<100:
                        push=np.array((np.sign(d[0] or 1)*8,np.sign(d[1] or 1)*6)); lab[i]+=push; lab[j]-=push
        if view!='iso':
            for (t,p),a,b in zip(pts,xy,lab):
                ax.annotate(t,a,b,fontsize=7,ha='center',va='center',zorder=5,arrowprops=dict(arrowstyle='-',lw=.5,color='black'),bbox=dict(fc='white',ec='#888888',lw=.4,pad=1))
    fig.savefig(outdir+'/'+fn,dpi=130,bbox_inches='tight'); plt.close(fig)

def main(argv=None):
    """Точка входа: argv - [H, DNs, DNn]; STAGE - all/check/step/png; STAND_OUT - каталог вывода."""
    argv=sys.argv[1:] if argv is None else argv
    H=int(argv[0]) if len(argv)>0 else 3300
    DNs=int(argv[1]) if len(argv)>1 else 100
    DNn=int(argv[2]) if len(argv)>2 else DNs
    STAGE=os.environ.get('STAGE','all')
    stand=build(DNs,DNn,H)
    assert all(x.isascii() for x in [p.name for p in stand.parts]+list(stand.tags)), 'кириллица в именах/тегах'
    VIOL=audit(stand,with_intersections=STAGE in('all','check'))
    outdir=os.environ.get('STAND_OUT','/mnt/user-data/outputs')
    if STAGE in('all','step'): export_step(stand,DNs,DNn,outdir)
    if STAGE in('all','png'):
        os.makedirs(outdir,exist_ok=True)
        render(stand,'v','top','plan_v12.png',outdir); render(stand,'v','front','izmeritelnaya_v12.png',outdir); render(stand,'v','iso','vid_v12.png',outdir); render(stand,'k','iso','vid_v12_konsolny.png',outdir)
    return 1 if VIOL else 0
if __name__=='__main__': sys.exit(main())

