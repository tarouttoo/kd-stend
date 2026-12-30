import os
import stend_v12 as S, numpy as np, matplotlib, sys
os.makedirs(os.environ.get('NODES_OUT','nodes_png'),exist_ok=True)
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
st=S.build(100,100,3300)
P=st.parts_in('v')
def pick(names=(),pref=(),box=None):
    out=[]
    for p in P:
        if p.name in names or any(p.name.startswith(x) for x in pref): out.append(p)
    return out
def clip(solid,b): return solid.intersect(S.box(b[0],b[1],b[2],b[3]-b[0],b[4]-b[1],b[5]-b[2]))
import re
J={'J1':'Отбор PDT1 (до фильтра)','J2':'Отбор PDT1 (после фильтра)','J8':'Тройник (развилка)','J9':'Тройник (слияние)',
   'J10':'Врезка охлаждения (Ду50)','J11':'Тройник','J12':'Врезка Ду10 (точка опрессовки)',
   'KR8':'КР8 кран точки опрессовки','UV2':'УВ2 ЭМ-клапан (в узле опрессовки)',
   'RV1':'РВ1 седельный Ду150','RV4':'РВ4 Ду50','VN6':'ВН6 муфтовый Ду50','VN7':'ВН7 муфтовый Ду50',
   'KO1':'КО1 обратный PN63','N2':'Н2 MAGNA3 50-120 F (Ду50)','TO1':'ТО1 (переходы на Ду50)',
   'Shlang vsasa N3 iz B1':'Шланг всаса Н3 из Б1 (условный, Ду32–50)',
   'Zaglushka SPPK1 (R10)':'Заглушка СППК1 (Р10)',
   'v bak B1':'слив в Б1','B1 zabor':'Б1 (забор)','Shkaf ShU/PCh':'Шкаф ШУ/ПЧ','Pult':'Пульт','Stellazh kasset':'Стеллаж кассет','Kran-balka 1 t':'Кран-балка 1 т'}
def ru(t):
    if t in J: return J[t]
    for a,b in (('SPPK','СППК'),('VN','ВН'),('RV','РВ'),('UV','УВ'),('KO','КО'),('KR','КР'),('TO1','ТО1'),('F1','Ф1')): t=t.replace(a,b)
    return re.sub(r'(?<![A-Za-zА-Яа-я])([NBM])(?=\d)',lambda m:{'N':'Н','B':'Б','M':'М'}[m.group(1)],t)
def render(fn,title,parts,tags,flows=(),ed=(-.45,-.7,.55),clips={},ghost=(),dims=()):
    title=ru(title)
    ed=np.array(ed,float); ed/=np.linalg.norm(ed); ex=np.cross((0,0,1),ed); ex/=np.linalg.norm(ex); ey=np.cross(ed,ex)
    T=[];C=[];Z=[]
    for p in parts:
        so=p.solid
        if p.name in clips: so=clip(so,clips[p.name])
        v,f=so.tessellate(2,.25)
        if not f: continue
        v=np.array([(q.x,q.y,q.z) for q in v]); rgb=np.array([int(p.color[j:j+2],16)/255 for j in(1,3,5)])
        a=.3 if p.name in ghost else 1
        for t in f:
            stack=[v[list(t)]]
            while stack:
                q=stack.pop(); e=[np.linalg.norm(q[(i+1)%3]-q[i]) for i in range(3)]; i=int(np.argmax(e))
                if e[i]>90:
                    A,B,D=q[i],q[(i+1)%3],q[(i+2)%3]; m=(A+B)/2; stack+=[np.array((A,m,D)),np.array((m,B,D))]; continue
                n=np.cross(q[1]-q[0],q[2]-q[0]); l=np.linalg.norm(n) or 1
                T.append(np.c_[q@ex,q@ey]); C.append((*(rgb*(.55+.45*abs(n@ed)/l)),a)); Z.append((q@ed).mean())
    o=np.argsort(Z)
    allp=np.concatenate(T); lo,hi=allp.min(0),allp.max(0); w,h=hi-lo
    fw=11; fh=max(6,min(11,fw*(h/w)*.9+1.2))
    fig,ax=plt.subplots(figsize=(fw,fh))
    ax.add_collection(PolyCollection([T[i] for i in o],facecolors=[C[i] for i in o],edgecolors=[C[i] for i in o],linewidths=.25))
    m=.14*max(w,h); ax.set_xlim(lo[0]-m,hi[0]+m); ax.set_ylim(lo[1]-m,hi[1]+m); ax.set_aspect('equal'); ax.axis('off')
    ax.set_title(title,fontsize=15)
    pr=lambda p: np.array((np.dot(p,ex),np.dot(p,ey)))
    for pts in flows:
        for a,b in zip(pts,pts[1:]):
            a,b=np.array(a,float),np.array(b,float)
            ax.annotate('',pr(a+(b-a)*.72),pr(a+(b-a)*.28),arrowprops=dict(arrowstyle='-|>',color='#0050ff',lw=2.6,mutation_scale=18),zorder=4)
    # подписи по двум краям с выносками
    items=[(t,pr(st.tags[t] if isinstance(t,str) else t[1])) for t in tags]
    items=[(ru(t if isinstance(t,str) else t[0]),xy) for t,xy in items]
    cx=(lo[0]+hi[0])/2
    for side in (-1,1):
        g=sorted([i for i in items if (i[1][0]<cx)==(side<0)],key=lambda i:i[1][1])
        if not g: continue
        x=lo[0]-m*.55 if side<0 else hi[0]+m*.55
        step=(hi[1]-lo[1])/max(len(g),1)
        ys=[q[1][1] for q in g]; gap=min(step,.075*max(w,h))
        for k in range(1,len(ys)): ys[k]=max(ys[k],ys[k-1]+gap)
        shift=max(0,ys[-1]-hi[1]); ys=[y-shift for y in ys]
        for (t,xy),y in zip(g,ys):
            ax.annotate(t,xy,(x,y),fontsize=11,ha='center',va='center',zorder=6,arrowprops=dict(arrowstyle='-',lw=.8,color='#222'),bbox=dict(fc='white',ec='#444',lw=.7,pad=2.5))
    for a,b,txt,off in dims:
        A,B=pr(a),pr(b); d=np.array((0,off*max(w,h)))
        ax.annotate('',B+d,A+d,arrowprops=dict(arrowstyle='<|-|>',color='#c00000',lw=1.6),zorder=7)
        for q in (A,B): ax.plot(*zip(q,q+d*1.1),color='#c00000',lw=.8,zorder=7)
        ax.text(*((A+B)/2+d*(1.35)),txt,color='#c00000',fontsize=11,ha='center',va='center',zorder=8,bbox=dict(fc='white',ec='none',pad=1.5))
    fig.savefig(os.path.join(os.environ.get('NODES_OUT','nodes_png'),'ru_'+fn),dpi=110,bbox_inches='tight'); plt.close(fig)
XR,Y0,YM,ZA,ZM,ZH=S.XR,1500,2720,600,1300,2680
XI,XL=200,350
# 0 общий вид
render('uzel_0_obshchiy_vid.png','Общий вид и направление потока',[p for p in P if not p.name.startswith(('Ekran','Kran','Tal'))],
 ['B1 zabor','N1','VN4','FT1','FT2','TO1','Shlang vsasa N3 iz B1'],
 flows=[[(XI,3300,900),(XI,1800,900)],[(400,Y0,850),(1500,Y0,850)],[(2300,Y0,850),(3500,Y0,850)],[(XR,Y0,900),(XR,Y0,2400)],[(XR,1700,2850),(XR,2600,2850)],[(3400,YM,1500),(1000,YM,1500)]])
render('uzel_1_bak_vsas.png','1. Бак B1 и всасывающая линия',
 pick(('Vsas DN100','B1 patrubok vsasa','B1 bak otkrytyy','B1 peregorodka','Opory baka B1','F1','VN2','RV1','VN3','TE1','TI1','KR2','PDT1','PDT1 stoyka','PDT1 plus','PDT1 minus','LT1','LSL1','LSH1','TE2','Traversa datchikov urovnya')),
 ['F1','PDT1','VN2','RV1','VN3','TI1','TE1','KR2','LT1','LSH1','LSL1','B1 zabor'],flows=[[(XI,3600,850),(XI,2900,850)],[(XI,2700,850),(XI,1900,850)],[(300,Y0,850),(1100,Y0,850)]],ed=(.75,-.45,.6))
render('uzel_2_nasos_N1.png','2. Испытываемый насос N1',
 pick(('Kasseta vsasa','Kasseta napora v','KR3','PI1','KR12','PT1','PT1 stoyka','PT1 impuls','KR9','Mufta N1','Ograzhdenie mufty N1','ZS1','LS1','SE1','VT1','VT2','Smennaya plita nasosa','Stol: plita s napravlyayushchimi','Stol: 4 vintovyh domkrata','Teleskop napora (hod 450)','Karetka teleskopa'),('N1 ',)),
 ['M1','N1','ZS1','SE1','LS1','VT1','VT2','PI1','KR12','KR3','PT1','KR9'],flows=[[(1100,Y0,800),(1600,Y0,800)],[(2150,Y0,800),(3300,Y0,800)]],ed=(-.2,-.9,.4))
render('uzel_3_stoyak_napora.png','3. Напорный стояк у насоса',
 pick(('Obshchaya napornaya','KR4','KR5','PI2','KR13','PT2','PT2 stoyka','PT2 impuls','KR10','PT3','PT3 stoyka','PT3 impuls','KR11','UV1','VN4','Kolonna stoyaka u stola','Port KMG na stoyake','Zaglushka verhnego porta (rezhim VM)')),
 ['KR4',('KR5',(XR,1335,1000)),'KR13','PI2','KR10','PT2','KR11','PT3','UV1','VN4'],flows=[[(XR+180,Y0,800),(XR+180,Y0,1350)],[(XR+180,Y0,1600),(XR+180,Y0,2400)]],ed=(-.75,-.6,.3),
 clips={'Obshchaya napornaya':(3300,1250,450,4000,1850,2750)})
render('uzel_4_verh_zashchita.png','4. Верхний участок: точка опрессовки J12/КР8, СППК1',
 pick(('Obshchaya napornaya','VN4','UV1','TE3','KO1','J12','KR8','UV2','PSH1','Otvod SPPK1','SPPK1 klapan','Otvetnyy flanec SPPK1','Sbros SPPK1 v bak','Zaglushka SPPK1 (R10)','Opora verhnego uchastka','Kolonna zadnego stoyaka')),  # VN4/UV1 - иначе стояк разорван вырезом под клапан
 ['TE3','KO1','J12','KR8','UV2','PSH1','SPPK1','Zaglushka SPPK1 (R10)'],flows=[[(XR,1600,2850),(XR,2600,2850)],[(3100,2420,2420),(1900,3150,2420)]],ed=(-.85,-.4,.4),
 clips={'Obshchaya napornaya':(3400,1450,1250,4000,2900,3050),'Sbros SPPK1 v bak':(2400,2300,2000,3700,3300,2500),'Kolonna zadnego stoyaka':(3000,2500,1000,4200,3000,1600)})
render('uzel_5_izmeritelnaya.png','5. Измерительная секция (расходомеры)',
 pick(('Obshchaya napornaya','Vetka DN32','FT1','RV2','VN10','FT2','RV3','VN11','UV3','Opory skolzyashchie')),
 ['FT1','RV2','VN10','FT2','RV3','VN11','J8','J9','J10','UV3',('v bak B1',(1950,3350,1600))],
 flows=[[(3300,YM,1520),(2800,YM,1520)],[(2300,YM,1520),(1700,YM,1520)],[(3200,YM,720),(2300,YM,720)],[(1800,YM,720),(900,YM,720)],[(600,3350,1960),(1800,3350,1960)]],ed=(-.3,-.85,.45),
 dims=[((3225,YM,ZM),(2575,YM,ZM),'6,5 Ду (нужно 5)',.23),((2575,YM,ZM),(2165,YM,ZM),'4,1 Ду (нужно 2)',.16),((3282,YM,900),(2900,YM,900),'11,9 Ду (нужно 5)',-.09),((2900,YM,900),(2405,YM,900),'15,5 Ду (нужно 2)',-.16)],
 clips={'Obshchaya napornaya':(200,2600,300,3600,3500,1900),'Opory skolzyashchie':(400,2450,0,3600,2950,1400)})
render('uzel_6_ohlazhdenie.png','6. Контур охлаждения (Ду50)',
 pick(('Ohl vsas','VN6','Otvetnye flancy N2','N2 nasos ohlazhdeniya','N2 napor na TO1','TO1 nazhimnye plity','TO1 paket plastin','TO1 styazhki i opory','Ohl vozvrat na J10','VN7','KR6','Holodonositel podvod','RV4','Holodonositel otvod')),
 ['N2','M3','TO1','VN6','VN7','KR6','RV4',('J10',(1650,3350,1900)),('Гильза входа холодоносителя (ось y=830, z=420/150)',(25,830,300))],flows=[[(1040,2350,520),(1450,2350,520)],[(1450,2605,260),(2050,2605,260)],[(100,830,470),(1100,830,470)],[(2850,3350,500),(2850,3350,1800)],[(4270,900,470),(4270,2200,470)]],ed=(-.5,.65,.55))  # ed с +y: иначе ВН7/КР6 скрыты за пакетом ТО1; v12.6: потоки/подпись под новую ось входа y=830; стрелка стояка возврата на реальный стояк c2 x=2850 (старая (2106,2605) указывала на снесённый стояк - фикс ревью v12.6)
render('uzel_7_opressovka.png','7. Узел опрессовки (автономный)',
 pick(('Opressovka telezhka','N3 nasos opressovki','Napor N3 J11','PSH2','Zaglushka vyhoda opressovki','Shlang vsasa N3 iz B1')),
 ['Shlang vsasa N3 iz B1','N3','M4','PSH2','J11'],ed=(.5,-.7,.5),
 clips={'Shlang vsasa N3 iz B1':(3700,200,0,4430,1400,900)})  # Б2/СППК2 убраны (ADR-0008, #23); шланг обрезан у тележки - он уходит к горловине Б1 (условная трасса)
render('uzel_8_upravlenie.png','8. Управление и обслуживание',
 [p for p in P if p.name.startswith(('ShU','Vvodnoy','Pult','Knopka','Avariynyy','Stellazh','Sklad','Kran','Tal'))],
 # v12.6: ШУ развёрнут в юго-западный угол (x 0..1200, y 0..490) - тег на центр корпуса
 [('Shkaf ShU/PCh',(600,245,1900)),('Pult',(1560,700,1200)),('Stellazh kasset',(3700,100,1800)),('Kran-balka 1 t',(2000,1500,3000)),('Второй отбор под PI1 (штуцер + кран)',(3366,110,1610))])  # точка - второй (-Y) штуцер складской кассеты Ду32
