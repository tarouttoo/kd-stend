import stend_v12 as S
st=S.build(100,100,3300)
for ln in st.lines:
    for ft,D in (('FT1',100),('FT2',32)):
        c=[x for x in ln.comp if x[2]==ft]
        if not c: continue
        a,b,_=c[0]; mid=(a+b)/2
        acc=0; cum=[0]
        for p,q in zip(ln.pts,ln.pts[1:]):
            acc+=(S.V(*map(float,q))-S.V(*map(float,p))).Length; cum.append(acc)
        L=[(x,y,n) for x,y,n in ln.comp if n!=ft]+[(t-S.RB[ln.r],t+S.RB[ln.r],'otvod %d'%i) for i,t in enumerate(cum[1:-1])]
        up=max((x for x in L if x[1]<=mid),key=lambda x:x[1]); dn=min((x for x in L if x[0]>=mid),key=lambda x:x[0])
        print(ft,ln.name,'center',round(mid),'interval',round(a),round(b))
        print(' up',up[2],round(mid-up[1]),'mm',round((mid-up[1])/D,1),'D')
        print(' dn',dn[2],round(dn[0]-mid),'mm',round((dn[0]-mid)/D,1),'D')
        print(' stubs near',[(s[0],round(s[1]-mid)) for s in ln.stubs if abs(s[1]-mid)<800])
        print(' line start->center',round(mid))
