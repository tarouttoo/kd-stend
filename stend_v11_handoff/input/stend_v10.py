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

def cassette(p,axis,L,dn,pump_at_end,tap=True,sdn=100,pn=16):
    """Кассета от p по оси axis. Конец к стенду всегда DN100, конец к насосу DN насоса.
    Отбор давления - на трубе DN насоса, 2D от его фланца, сбоку (+Y)."""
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
        x,y,z=pt(L-2*dn)
        s+=[cyl((x,y+r-3,z),(x,y+r+30,z),14),cyl((x,y+r+30,z),(x,y+r+60,z),9),box(x-6,y+r+32,z+10,12,40,8)]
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
        tot=sum(i[1] for i in items); P0=V(*p); e=24
        a,b=P0-d*(tot/2+e),P0+d*(tot/2+e)
        s.solid=s.solid.cut(cylv(a.toTuple(),d.toTuple(),tot+2*e,max(r*2.3,r+60)))
        ax='xyz'[max(range(3),key=lambda i:abs(d.toTuple()[i]))]; sg=1 if sum(d.toTuple())>0 else -1
        side0=(0,0,1) if ax!='z' else (-1,0,0)
        w=H; s.comp.append((t-tot/2-w,t+tot/2+w,'+'.join(i[0] for i in items if i[0]!='proslavka')))
        u=-tot/2
        for n,(tag,F,drive,hd,c,br,DF) in enumerate(items):
            c0=P0+d*(u+F/2); x,y,z=c0.toTuple(); u+=F; q0=(c0-d*(F/2)).toTuple()
            parts=[cylv(q0,d.toTuple(),F,r*br)]
            q1=(c0+d*(F/2)).toTuple()
            def fl(p,side_): return disc(p,ax,side_,DF,DF-60,8 if DF>180 else 4,18) if DF else flange(p,ax,side_,r,pn=s.pn)
            if not tag.startswith('КО'): parts+=[fl(q0,sg),fl(q1,-sg)]     # свои фланцы; КО - межфланцевый
            nf=len(stand.flanges)
            if n==0: parts.append(fl(q0,-sg))                              # ответные на трубе
            if n==len(items)-1: parts.append(fl(q1,sg))
            if tag.startswith('КО'): del stand.flanges[nf:]                # межфланцевый корпус зажат между ними
            side={'ex':(1,0,0),'ey':(0,-1,0)}.get(drive,side0)
            def off(h): return tuple((x,y,z)[i]+side[i]*h for i in range(3))
            if drive in('e','ex','ey'):
                bw=max(r*1.8,110); bh=min(bw*1.2,hd-r*br)
                q=off(hd-bh/2)
                parts+=[cylv(off(0),side,hd-bh,max(r*.3,9)),box(q[0]-bw/2,q[1]-bw/2,q[2]-bh/2,bw,bw,bh)]
            if drive=='f':
                parts+=[cylv((x,y,z),U((0,-.6,-1) if ax=='y' else (.6,0,-1)).toTuple(),r*3.0,r*.85)]
            if tag!='proslavka': s.at(tag,(x,y,z))
            add(tag if tag!='proslavka' else 'Prostavka DN150',c,comp(parts),s.m)
    def inline(s,tag,p,F,drive=None,hd=0,c=BLUE,br=1.45,DF=None,H=None):
        s.pack([(tag,F,drive,hd,c,br,DF)],p,H)
    def check(s):
        """п.6.8.1-6.8.4 ГОСТ 32569: расстояния между швами соседних элементов"""
        Rb=RB[s.r]; acc=0; cum=[0]
        for a,b in zip(s.pts,s.pts[1:]):
            acc+=(V(*map(float,b))-V(*map(float,a))).Length; cum.append(acc)
        L=list(s.comp)+[(c-Rb,c+Rb,'отвод') for c in cum[1:-1]]
        H=fl_dims(DNR[s.r],s.pn).h
        if s.ends[0]: L.append((0,H,'фланец начала'))
        if s.ends[1]: L.append((acc-H,acc,'фланец конца'))
        L.sort(); bad=[]; od=2*s.r
        for p_,q in zip(L,L[1:]):
            g=q[0]-p_[1]
            if p_[2]==q[2]=='отвод': need=200 if s.r>=79 else 100      # 6.8.3
            else: need=100 if od>=100 else od                          # 6.8.1
            if g<-.5 or (.5<g<need-.5): bad.append('%s | %s: %d мм (нужно 0 или >=%d)'%(p_[2],q[2],round(g),need))
        for tag,t,r in s.stubs:                                        # 6.8.4
            need=max(2*r,50) if r<50 else 100
            for a,b,n in L:
                g=max(a-(t+r),(t-r)-b)
                if g<need-.5: bad.append('штуцер %s | %s: %d мм (нужно >=%d)'%(tag,n,round(g),need))
        return bad
    def tap(s,tag,p,dr,L=60,rr=12,c=YEL,body=(55,55,70)):
        """боковой отвод: поток через него не проходит"""
        _,_,t_=s.at(tag,p); s.stubs.append((tag,t_,rr)); d=U(dr).toTuple(); a=tuple(p[i]+d[i]*(s.r-2) for i in range(3)); e=tuple(a[i]+d[i]*L for i in range(3))
        bx,by,bz=body
        add(tag,c,comp([cylv(a,d,L,rr),box(e[0]+d[0]*bx/2-bx/2,e[1]+d[1]*by/2-by/2,e[2]+d[2]*bz/2-bz/2,bx,by,bz)]),s.m)
        return tuple(e[i]+d[i]*(bx,by,bz)[i] for i in range(3))
    def done(s): add(s.name,s.c,s.solid,s.m)
def hose(n,pts,m='all'): add(n,'#1c1c1c',run(pts,6,(False,False),n),m)
def stand_tx(tag,x,y,z=900):
    add(tag+' stoyka',DARK,box(x-20,y-20,0,40,40,z)); add(tag,YEL,box(x-35,y-35,z,70,70,80)); stand.tag(tag,(x,y,z+80))

SS='#b9c2c8'; MOT='#2e4a63'
def motor(x0,x1,y,z,rr):
    s=[cyl((x0,y,z),(x1-50,y,z),rr*.86),cyl((x1-50,y,z),(x1,y,z),rr)]          # корпус и кожух вентилятора
    s+=[cyl((x,y,z),(x+8,y,z),rr) for x in range(int(x0)+25,int(x1)-60,28)]     # рёбра
    s+=[box(x0+60,y-35,z+rr*.8,80,70,55)]                                       # клеммная коробка
    return s
def smallpump(x,y,z,rr,selfprime=False):
    """всас по оси в точке (x,y,z), напор вверх"""
    s=[flange((x,y,z),'x',1,22,pn=16),cyl((x+24,y,z),(x+60,y,z),22),cyl((x+60,y,z),(x+120,y,z),rr*1.15),
       cyl((x+70+20,y,z),(x+90,y,z+rr*1.15+50),22),flange((x+90,y,z+rr*1.15+74),'z',-1,22,pn=16),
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
    stand.tag('Б1 заборный',(784,3700,TZ1)); stand.tag('Б1 возвратный',(2350,3700,TZ1))

    # ---------- 3.1 всас Н1, DN150 ----------
    XI,XS=300,1100
    XF=TX0-30      # плоскость фланца патрубка бака
    vs=Line('Vsas DN100',[(XF,3700,ZA),(XI,3700,ZA),(XI,Y0,ZA),(XS,Y0,ZA)],R,ends=(True,True))
    add('B1 patrubok vsasa',BLUE,comp([flange((XF,3700,ZA),'x',1,R),cyl((XF+24,3700,ZA),(TX0+5,3700,ZA),R)]))
    j1=vs.tap('J1',(XI,3400,ZA),(-1,0,0),40,8,body=(25,25,25))
    vs.inline('Ф1',(XI,3049,ZA),350,'f',0,'#59636b')
    j2=vs.tap('J2',(XI,2764,ZA),(-1,0,0),40,8,body=(25,25,25))
    # ВН2+РВ1+К1 фланец к фланцу; строит. длины DN100 PN16 приняты по каталогам - уточнить по паспортам
    vs.pack([('ВН2',350,'e',450,BLUE,1.6,None),('РВ1',350,'ex',450,'#6b3fa0',1.6,None),('К1',250,None,0,'#222222',1.7,None)],(XI,2179,ZA))
    vs.inline('ВН3',(679,Y0,ZA),350,'e',450,BLUE,1.6)
    vs.tap('TE1',(975,Y0,ZA),(0,0,1),90,9)
    vs.tap('КР2',(975,Y0,ZA),(0,0,-1),90,14,'#c4472f',(50,100,45))
    k3=vs.tap('КР3',(975,Y0,ZA),(0,1,0),60,14,'#c4472f',(60,60,60))
    vs.done()
    stand_tx('PT1',1000,Y0+335)
    hose('PT1 impuls',[k3,(k3[0],Y0+335,ZA),(k3[0],Y0+335,1100),(1000,Y0+335,1100),(1000,Y0+335,980)])
    stand_tx('PDT1',130,2900,750)
    hose('PDT1 +',[j1,(100,j1[1],ZA),(100,j1[1],880),(100,2900,880),(130,2900,880),(130,2900,830)])
    hose('PDT1 -',[j2,(70,j2[1],ZA),(70,j2[1],790),(70,2900,790),(95,2900,790)])

    # ---------- испытываемый насос Н1 (два исполнения) ----------
    add('Kasseta vsasa',STEEL,cassette((XS,Y0,ZA),'x',500,DNs,True,False,100,pn=16))
    def vpump():
        fi=flange((1600,Y0,ZA),'x',1,DIMS[DNs].r,pn=16); X=1850
        return comp([box(X-150,Y0-160,450,300,320,60),cyl((X,Y0,510),(X,Y0,1900),110),cyl((X,Y0,1900),(X,Y0,2150),170),cyl((X,Y0,2150),(X,Y0,2827),225),
           cyl((1624,Y0,ZA),(2076,Y0,ZA),70),fi,flange((2100,Y0,ZA),'x',-1,DIMS[DNn].r,pn=63)])
    def kpump():
        fi=flange((1600,Y0,ZA),'x',1,DIMS[DNs].r,pn=16)
        return comp([box(1600,Y0-200,450,750,400,40),box(1650,Y0-90,490,90,180,30),cyl((1624,Y0,ZA),(1660,Y0,ZA),65),
           cyl((1660,Y0,ZA),(1780,Y0,ZA),145),cyl((1780,Y0,ZA),(1850,Y0,ZA),60),cyl((1850,Y0,ZA),(2350,Y0,ZA),145),
           box(2000,Y0-90,490,220,180,40),fi,cyl((1720,Y0,ZA+100),(1720,Y0,826),R),flange((1720,Y0,850),'z',-1,DIMS[DNn].r,pn=63)])
    add('N1 BM 45kW (gabarit)',RED,vpump(),'v'); add('N1 KMG (uslovnyy)',RED,kpump(),'k'); stand.tag('Н1',(1850,Y0,900))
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
    ZH=2580     # верхний участок (было 2150: ВН4 PN63 L=432 не помещался)
    np_=Line('Obshchaya napornaya',[(3350,Y0,ZA),(XR,Y0,ZA),(XR,Y0,ZH),(XR,YM,ZH),(XR,YM,ZM),(750,YM,ZM),(750,YM,1750),(750,3350,1750),(1950,3350,1750),(1950,3350,300)],R,ends=(True,False),pn=63)
    np_.inline('К2',(XR,Y0,1075),250,None,0,'#222222',1.7)
    np_.comp.append((ZK-105-ZA+(XR-3350),ZK+105-ZA+(XR-3350),'тройник порта KMG'))
    np_.tap('УВ1',(XR,Y0,1670),(0,-1,0),50,11,'#d11a1a',(50,60,60))
    np_.inline('ВН4',(XR,Y0,2031),432,'e',523)
    np_.at('J6',(XR,1720,ZH)); np_.stubs.append(('J6',np_.seg((XR,1720,ZH))[2],16))
    k4=np_.tap('КР4',(XR,1830,ZH),(1,0,0),60,11,'#c4472f',(50,50,60))
    k5=np_.tap('КР5',(XR,1920,ZH),(1,0,0),60,11,'#c4472f',(50,40,40))
    np_.tap('TE3',(XR,2000,ZH),(0,0,1),90,9)
    np_.inline('КО1',(XR,2228,ZH),175,None,0,'#c4472f',1.6)
    np_.tap('УВ2',(XR,2470,ZH),(0,0,1),50,11,'#d11a1a',(50,60,60))
    for tag,z,r in(('J7',1940,30),('СППК1',1780,30)):
        np_.at(tag,(XR,YM,z)); np_.stubs.append((tag,np_.seg((XR,YM,z))[2],r))
    np_.tap('PSH1',(XR,YM,1580),(0,-1,0),70,10)
    XJ8,XJ9=3330,1007
    np_.tee('J8',(XJ8,YM,ZM),105)
    # ветка DN100: FT1 (Метран-370MP, 5D до / 2D после) - РВ2+ВН10 пакетом - J9; ВН5 перенесён на участок y=3350
    np_.inline('FT1',(2575,YM,ZM),300,'e',449,GRN,DF=273,H=80)
    np_.pack([('РВ2',430,'e',890,'#6b3fa0',1.6,None),('ВН10',432,'e',523,BLUE,1.45,None)],(1734,YM,ZM))
    np_.tee('J9',(XJ9,YM,ZM),105)
    np_.inline('ВН5',(1198,3350,1750),432,'e',523)
    np_.tap('УВ3',(1570,3350,1750),(0,0,1),50,11,'#d11a1a',(50,60,60))
    np_.at('J10',(1700,3350,1750)); np_.stubs.append(('J10',np_.seg((1700,3350,1750))[2],21))
    np_.at('Слив в Б1',(1950,3350,300))
    np_.done()
    for k,x,y,tag in((k4,3985,2000,'PT2'),(k5,3920,2180,'PT3')):
        stand_tx(tag,x,y)
        hose(tag+' impuls',[k,(x,k[1],ZH),(x,y,ZH),(x,y,980)])
    # ветка DN32
    b32=Line('Vetka DN32',[(XJ8,YM,ZM-R),(XJ8,YM,900),(XJ9,YM,900),(XJ9,YM,ZM-R)],21,pn=63)
    b32.inline('FT2',(2900,YM,900),200,'e',341,GRN,DF=133,H=62); b32.inline('РВ3',(2300,YM,900),210,'ey',650,'#6b3fa0',H=58); b32.inline('ВН11',(1750,YM,900),120,'e',167); b32.done()

    # ---------- СППК1 и сброс в бак ----------
    pipe('Otvod SPPK1',[(XR,YM-R+3,1780),(XR,2420,1780),(XR,2420,1960)],30,ends=(False,True),pn=63)
    add('СППК1 klapan',RED,comp([flange((XR,2420,1960),'z',1,30,pn=63),cyl((XR,2420,1984),(XR,2420,2320),75),cyl((XR,2420,2320),(XR,2420,2480),45),cyl((XR,2420,2190),(XR-106,2420,2190),55)])); stand.tag('СППК1',(XR,2420,2400))
    add('Otvetnyy flanec SPPK1',FL,flange((XR-130,2420,2190),'x',1,44,pn=16).cut(cyl((XR-130,2420,2190),(XR-106,2420,2190),44)))
    pipe('Sbros SPPK1 v bak',[(XR-130,2420,2190),(3300,2420,2190),(3300,3150,2190),(1080,3150,2190),(1080,3150,1350)],44,ends=(True,False),pn=16)

    # ---------- 3.4 напорная линия Н4 (скважинный, в заборном отсеке) ----------
    add('N4 skvazhinnyy nasos (M2)',RED,comp([cyl((950,3600,170),(950,3600,700),65),cyl((950,3600,700),(950,3600,1200),55)])); stand.tag('Н4',(950,3600,1000))
    n4=Line('Napor N4',[(950,3600,1200),(950,3600,1940),(950,3000,1940),(3250,3000,1940),(3250,YM,1940),(XR-R+2,YM,1940)],30,pn=63)
    n4.inline('КО2',(950,3600,1600),117,None,0,'#c4472f',1.6)
    k7=n4.tap('КР7',(1450,3000,1940),(0,-1,0),50,11,'#c4472f',(40,40,40))
    n4.inline('ВН9',(1900,3000,1940),140,'e',238); n4.done()
    stand_tx('PT4',1450,2850)
    hose('PT4 impuls',[k7,(1450,2850,1940),(1450,2850,980)])

    # ---------- 3.5 охлаждение: Б1-ВН6-Н2-ТО1-ВН7-КР6-J10 ----------
    c1=Line('Ohl vsas',[(800,TY0,200),(800,2350,200),(950,2350,200)],21)
    c1.inline('ВН6',(800,2600,200),104,'e',160); c1.done()
    add('Otvetnye flancy N2',FL,comp([flange((950,2350,200),'x',-1,22).cut(cyl((926,2350,200),(950,2350,200),21)),
        flange((1040,2350,200+90*1.15+74),'z',1,22).cut(cyl((1040,2350,200+90*1.15+74),(1040,2350,200+90*1.15+98),21))]))
    add('N2 nasos ohlazhdeniya',RED,smallpump(950,2350,200,90)); stand.tag('Н2',(1200,2350,290))
    NZ=200+90*1.15+74
    tube('N2 napor na TO1',[(1040,2350,NZ),(1040,2350,450),(1500,2350,450)])
    add('TO1 nazhimnye plity',BLUE,comp([box(1500,2250,40,35,200,500),box(1715,2250,40,35,200,500)]))
    add('TO1 paket plastin',SS,comp([box(x,2265,75,5,170,430) for x in range(1539,1712,9)]))
    add('TO1 styazhki i opory',DARK,comp([cyl((1485,y,z),(1765,y,z),9) for y in(2240,2460) for z in(100,300,500)]+[box(x,y,0,35,40,40) for x in(1500,1715) for y in(2250,2410)])); stand.tag('ТО1',(1625,2350,540))
    c2=Line('Ohl vozvrat na J10',[(1500,2350,150),(1420,2350,150),(1420,2550,150),(2100,2550,150),(2100,2550,2050),(1700,2550,2050),(1700,3350,2050),(1700,3350,1750+R-2)],21)
    c2.inline('ВН7',(1780,2550,150),104,'e',160); c2.tap('КР6',(1980,2550,150),(0,-1,0),50,11,'#c4472f',(40,70,40)); c2.done()
    cin=Line('Holodonositel podvod',[(0,2030,450),(1850,2030,450),(1850,2350,450),(1750,2350,450)],21,'#2a6fd6')
    cin.inline('РВ4',(1200,2030,450),160,'e',650,'#6b3fa0'); cin.done()
    tube('Holodonositel otvod',[(1750,2350,150),(1900,2350,150),(1900,2030,150),(0,2030,150)],'#7aa7e8')

    # ---------- 3.6 узел опрессовки: Б2-Н3-J11-ВН8-J6 ----------
    j6=Line('Otvod J6 k opressovke',[(XR+R-2,1720,ZH),(3900,1720,ZH),(3900,1720,950)],16,pn=63)
    j6.inline('ВН8',(3900,1720,1400),112,'e',160); j6.done()
    OX,OY=80,-2435     # смещение узла от базовых координат: тележка стоит у J6, выкатывается вдоль фронта
    def P(x,y,z): return (x+OX,y+OY,z)
    add('Опрессовка: тележка',DARK,comp([box(*P(3780,3130,150),550,700,40)]+[cyl(P(x,y,65),P(x+40,y,65),65) for x in(3790,4280) for y in(3180,3780)]+[box(*P(x,y,65),30,30,85) for x in(3830,4250) for y in(3165,3765)]))
    add('Б2 bachok',SS,cyl(P(3960,3660,190),P(3960,3660,600),150)); stand.tag('Б2',P(3960,3660,600))
    add('Н3 nasos opressovki',RED,comp([box(*P(3860,3230,190),200,200,160),cyl(P(3960,3330,350),P(3960,3330,600),90)])); stand.tag('Н3',P(3900,3280,600))
    tube('Б2-Н3',[P(3960,3512,270),P(3960,3428,270)],rr=16)
    j11=Line('Napor N3 J11',[P(4058,3330,300),P(4150,3330,300),P(4150,3330,800)],16)
    j11.tap('PSH2',P(4150,3330,450),(0,-1,0),50,9)
    j11.at('J11',P(4150,3330,560)); j11.done()
    sp2=run([P(4150,3344,560),P(4150,3450,560),P(4150,3450,720),P(3960,3450,720),P(3960,3660,720),P(3960,3660,598)],11,(False,False))
    add('J11-СППК2-Б2',STEEL,sp2.cut(cyl(P(4150,3450,590),P(4150,3450,690),30))); add('СППК2 klapan',RED,cyl(P(4150,3450,590),P(4150,3450,690),30)); stand.tag('СППК2',P(4150,3450,690))
    hose('Rukav opressovki (podklyuchaetsya na vremya opressovki)',[P(4150,3330,800),P(4150,3330,880),(3990,3330+OY,880),(3990,1720,880),(3900,1720,880),(3900,1720,950)])

    # ---------- 3.7 бак: вспомогательные трубы и уровень ----------
    tube('Podpitka',[(0,3400,1420),(594,3400,1420)])
    add('ВН1 poplavkovyy klapan',BLUE,comp([cyl((594,3400,1420),(664,3400,1420),40),cyl((664,3400,1420),(764,3400,1350),6),cyl((764,3400,1325),(764,3400,1375),45)])); stand.tag('ВН1',(664,3400,1460))
    tube('Pereliv',[(TX1,3500,1380),(2754,3500,1380),(2754,3500,20)]); stand.tag('Перелив',(2754,3500,1380))
    dr=Line('Drenazh B1',[(2000,3500,TZ0),(2000,3500,80),(2000,3870,80)],21)
    dr.inline('КР1',(2000,3700,80),80,None,0,'#c4472f'); dr.done()
    for tag,x,zlow,c in(('LT1',934,200,YEL),('LSL1',834,750,YEL),('LSH1',1034,1350,YEL),('TE2',1434,500,YEL)):
        add(tag,c,comp([cyl((x,3800,zlow),(x,3800,TZ1+60),8),box(x-30,3770,TZ1+30,60,60,60)])); stand.tag(tag,(x,3800,TZ1+90))
    add('Traversa datchikov urovnya',DARK,box(TX0,3770,TZ1,1000,80,30).cut(comp([cyl((x,3800,TZ1-1),(x,3800,TZ1+31),8) for x in(934,834,1034,1434)])))
    add('B1 bak otkrytyy',BLUE,tank.cut(comp([p.solid for p in stand.parts if p.name in('B1 patrubok vsasa','Ohl vsas','Pereliv','Drenazh B1','Podpitka')])))
    add('B1 peregorodka',BLUE,partition)
    add('Opory baka B1',DARK,comp([box(x,TY0,0,100,TY1-TY0,TZ0) for x in(600,1500,2450)]))

    # ---------- стол, рама, опоры ----------
    add('Rama: svyaz ankerov',DARK,comp([box(700,y,0,3000,80,80) for y in(Y0-310,Y0+230)]+[box(x,Y0-230,0,80,460,80) for x in(770,3620)]))
    add('Anker vsasa',DARK,box(1004,Y0-60,80,60,120,ZA-R-80))
    add('Stol: 4 vintovyh domkrata',DARK,comp([box(x,y,80,90,90,290) for x in(1520,2790) for y in(Y0-210,Y0+120)]))
    add('Stol: plita s napravlyayushchimi',DARK,box(1500,Y0-300,370,1400,600,50))
    add('Smennaya plita nasosa',STEEL,box(1550,Y0-250,420,850,500,30))
    add('Karetka teleskopa',YEL,box(2580,Y0-150,420,120,300,ZA-R-420))
    def saddle(x,y,z,r): return [box(x-25,y-25,0,50,50,z-r-8),box(x-50,y-35,z-r-8,100,70,8),box(x-60,y-60,0,120,120,8)]
    def bracket(x,yp,z,y,r): return box(x-25,min(yp,y)-25,z-r-25,50,abs(y-yp)+50,25)
    OP=saddle(XI,2764,ZA,R)+saddle(XI,3460,ZA,R)+saddle(XI,2130,ZA,92)
    for x in(3050,2260,1200): OP+=[box(x-25,2575,0,50,50,ZM-R-25),bracket(x,2600,ZM,YM,R)]
    for x in(3150,1550): OP+=[box(x-25,2775,0,50,50,900-46),bracket(x,2800,900,YM,21)]
    add('Opory skolzyashchie',DARK,comp(OP))
    def col_x(y,h,zz):
        s=[box(XR+140,y-30,0,60,60,h),box(XR+110,y-75,0,150,150,10)]
        for z in zz: s+=[box(XR+R,y-20,z,140-R,40,40),cyl((XR,y,z),(XR,y,z+40),R+8).cut(cyl((XR,y,z),(XR,y,z+40),R))]
        return s
    add('Kolonna stoyaka u stola',DARK,comp(col_x(Y0,1400,(820,1300))))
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
        add('Sklad DN%d vsas L500'%dn,STEEL,cassette((3050,170,zs),'x',500,dn,True,False,100,pn=16))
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
    stand.order_protocol=[(vs,'J1 Ф1 J2 ВН2 РВ1 К1 ВН3 TE1 КР2 КР3'),(np_,'К2 УВ1 ВН4 J6 КР4 КР5 TE3 КО1 УВ2 J7 СППК1 PSH1 J8 FT1 РВ2 ВН10 J9 ВН5 УВ3 J10'),
           (b32,'FT2 РВ3 ВН11'),(n4,'КО2 КР7 ВН9'),(c1,'ВН6'),(c2,'ВН7 КР6'),(j6,'ВН8'),(dr,'КР1')]
    stand.dock_protocol=[('J8 DN32',b32.pts[0],np_),('J9 DN32',b32.pts[-1],np_),('J7 Н4',n4.pts[-1],np_),('J10 охл.',c2.pts[-1],np_),('J6 опресс.',j6.pts[0],np_)]
    stand.ft1=(np_,('FT1','J8','РВ2'),(150,105,215))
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
def audit(s,with_intersections=True):
    """Единый прогон проверок стенда s: печатает findings, возвращает список нарушений.
    Стенд передаётся аргументом (build возвращает Stand); Line.check остаётся внутренним seam аудита."""
    bad=[]
    for fn in(check_order,check_docking,check_ft1,check_gost,check_faces,check_flanges,check_headroom):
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
    for m,f in ((('v','stend_DN%d-%d_vertikalny_v10'%(DNs,DNn)),('k','stend_DN%d-%d_konsolny_v10'%(DNs,DNn)))):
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
    FRONT=('Obshchaya napornaya','Vetka DN32','Opory skolzyashchie','FT1','РВ2','ВН10','ВН5','УВ3','FT2','РВ3','ВН11','PSH1','J8','J9')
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
        pts=[(t,np.array(p,float)) for t,p in stand.tags.items() if view!='front' or t in 'J7 J8 J9 FT1 FT2 РВ2 РВ3 ВН10 ВН11 ВН5 УВ3 PSH1'.split()]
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
    VIOL=audit(stand,with_intersections=STAGE in('all','check'))
    outdir=os.environ.get('STAND_OUT','/mnt/user-data/outputs')
    if STAGE in('all','step'): export_step(stand,DNs,DNn,outdir)
    if STAGE in('all','png'):
        os.makedirs(outdir,exist_ok=True)
        render(stand,'v','top','plan_v10.png',outdir); render(stand,'v','front','izmeritelnaya_v10.png',outdir); render(stand,'v','iso','vid_v10.png',outdir); render(stand,'k','iso','vid_v10_konsolny.png',outdir)
    return 1 if VIOL else 0
if __name__=='__main__': sys.exit(main())

