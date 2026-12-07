import math
o=[];DEF=""
C=dict(r="#d51f22",k="#1b1b1d",o="#f07a32",b="#2470d8",g="#1f9d55",m="#8e24aa",a="#d98200")
W=2300
def wire(pts,c,r=26):
    d=f"M{pts[0][0]:.0f} {pts[0][1]:.0f}"
    for i in range(1,len(pts)-1):
        (x0,y0),(x1,y1),(x2,y2)=pts[i-1:i+2]
        l1=math.hypot(x1-x0,y1-y0) or 1; l2=math.hypot(x2-x1,y2-y1) or 1; q=min(r,l1/2,l2/2)
        d+=f" L{x1-(x1-x0)/l1*q:.0f} {y1-(y1-y0)/l1*q:.0f} Q{x1:.0f} {y1:.0f} {x1+(x2-x1)/l2*q:.0f} {y1+(y2-y1)/l2*q:.0f}"
    d+=f" L{pts[-1][0]:.0f} {pts[-1][1]:.0f}"
    o.append(f'<g filter="url(#s2)" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="{d}" stroke="#fff" stroke-width="18" opacity=".9"/><path d="{d}" stroke="{C[c]}" stroke-width="12"/><path d="{d}" stroke="#fff" stroke-width="3" opacity=".35" transform="translate(-2,-3)"/></g>')
    for p in (pts[0],pts[-1]): o.append(f'<circle cx="{p[0]:.0f}" cy="{p[1]:.0f}" r="11" fill="#d9d9d9" stroke="#555" stroke-width="3"/><circle cx="{p[0]-3:.0f}" cy="{p[1]-3:.0f}" r="4" fill="#fff"/>')
def tw(t,s): return sum(.72 if ch.isupper() else .57 for ch in t)*s
def tag(x,y,t,c="#1e1b18",s=28,anchor="middle",fg="#fff",st="#f07a32"):
    L=t.split("\n"); w=max(tw(q,s) for q in L)+30; h=len(L)*s*1.2+16
    x0=x-w/2 if anchor=="middle" else x if anchor=="start" else x-w
    o.append(f'<rect x="{x0:.0f}" y="{y-h/2:.0f}" width="{w:.0f}" height="{h:.0f}" rx="11" fill="{c}" stroke="{st}" stroke-width="3"/>')
    for i,q in enumerate(L): o.append(f'<text x="{x0+w/2:.0f}" y="{y-h/2+8+s*1.2*(i+.8):.0f}" font-size="{s}" font-weight="700" fill="{fg}" text-anchor="middle">{q}</text>')
def num(x,y,n): o.append(f'<circle cx="{x}" cy="{y}" r="26" fill="#f07a32" stroke="#fff" stroke-width="4"/><text x="{x}" y="{y+11}" font-size="31" font-weight="800" fill="#fff" text-anchor="middle">{n}</text>')
def ph(f,x,y,w,h,r=22):
    o.append(f'<g filter="url(#s)"><clipPath id="c{x}{y}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/></clipPath><image href="{f}" x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice" clip-path="url(#c{x}{y})"/><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="none" stroke="#fff" stroke-width="5"/></g>')
def img(f,x,y,w,h): o.append(f'<image href="{f}" x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="none" filter="url(#s)"/>')
P=44
def board(X,Y,hi):
    o.append(f'<rect x="{X}" y="{Y}" width="840" height="566" rx="20" fill="#f7f4ee" stroke="#cfc8bb" stroke-width="4" filter="url(#s)"/><rect x="{X+10}" y="{Y+270}" width="820" height="26" fill="#ddd6c9"/>')
    hx=lambda i:X+68+i*P
    hy=lambda j:Y+60+j*P+(6+P if j>4 else 0)
    for (i,half),col in hi.items():
        j=0 if half=="t" else 5
        o.append(f'<rect x="{hx(i)-21}" y="{hy(j)-24}" width="42" height="{4*P+48}" rx="14" fill="{col}" opacity=".30" stroke="{col}" stroke-width="4"/>')
    for i in range(17):
        for j in range(10): o.append(f'<rect x="{hx(i)-8}" y="{hy(j)-8}" width="16" height="16" rx="3" fill="#3a3733" stroke="#b9b2a6" stroke-width="3"/>')
    return lambda i,r:(hx(i),hy("abcdefghij".index(r)))
def save(fn,H):
    s=f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="Arial,Helvetica,sans-serif"><defs><filter id="s" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="6" dy="12" stdDeviation="10" flood-color="#2a1608" flood-opacity=".5"/></filter><filter id="s2" x="0" y="0" width="{W}" height="{H}" filterUnits="userSpaceOnUse"><feDropShadow dx="3" dy="6" stdDeviation="4" flood-color="#2a1608" flood-opacity=".5"/></filter><pattern id="w" width="1800" height="806" patternUnits="userSpaceOnUse"><image href="wood.png" width="1800" height="806" preserveAspectRatio="none"/></pattern></defs><rect width="{W}" height="{H}" fill="url(#w)"/><rect width="{W}" height="{H}" fill="#fff" opacity=".35"/>{"".join(o)}</svg>'''
    open(fn,"w").write(f'<!doctype html><meta charset="utf-8"><body style="margin:0;overflow:hidden">{s}'); o.clear()
RED,BLK="#b3151a","#111"
def jumpers(h):
    wire([h(3,"d"),h(13,"d")],"o"); wire([h(3,"e"),h(3,"f")],"o"); wire([h(3,"g"),h(13,"g")],"o")
MIN={(3,"t"):"#111",(13,"t"):"#111",(3,"b"):"#111",(13,"b"):"#111"}
H=2060; K=1.72; CX=W/2; EY=150
EX=CX-255*K; img("esp.png",EX,EY,510*K,962*K)
tag(CX,66,"ESP32 CU FUNDUL ÎN SUS, USB SPRE TINE",s=44)
uy=EY+962*K
o.append(f'<rect x="{CX-85}" y="{uy-40}" width="170" height="105" rx="20" fill="#c9ccd0" stroke="#7d8288" stroke-width="5" filter="url(#s)"/>')
o.append(f'<rect x="{CX-55}" y="{uy+30}" width="110" height="24" rx="12" fill="#3a3d41"/>')
tag(CX,uy+115,"USB aici. Numeri de la USB: 1, 2, 3...",s=34)
for t,x in(("partea cu 3V3",EX+120),("partea cu VIN",EX+510*K-120)): tag(x,EY+75,t,s=28)
R=["VIN","GND","D13","D12","D14","D27","D26","D25","D33","D32","D35","D34","VN","VP","EN"]
L=["3V3","GND","D15","D2","D4","D16","D17","D5","D18","D19","D21","RX0","TX0","D22","D23"]
ec,mi,su,al,bt,m3="#1d5fb8","#7b1fa2","#17804a",RED,"#b34a06","#b56d00"
use={"RVIN":("coloana 5 V",al),"RGND":("minus breadboard",BLK),"RD13":("STÂNGA",bt),"RD14":("DREAPTA",bt),"RD27":("A roșu",bt),"RD26":("PAM R_IN",su),"RD25":("PAM L_IN",su),"RD33":("SUS",bt),"RD32":("microfon Out",mi),"L3V3":("coloana 3V3",m3),"LD4":("ecran 7 (A0)",ec),"LD16":("B negru",bt),"LD5":("ecran 10 (CS)",ec),"LD18":("ecran 9 (SCL)",ec),"LD19":("JOS",bt),"LD22":("ecran 6 (RESET)",ec),"LD23":("ecran 8 (SDA)",ec)}
for s,N in(("R",R),("L",L)):
    sg=1 if s=="R" else -1
    for i,n in enumerate(N):
        px=EX+((1038.5 if s=="R" else 561)-545)*K; py=EY+(1200*(.77829-.0397557*i)-119)*K
        u=use.get(s+n); c=u[1] if u else "#8b847b"
        x1=px+sg*75; x2=x1+sg*150; x0=min(x1,x2)
        o.append(f'<path d="M{px} {py}H{x1}" stroke="#fff" stroke-width="12"/><path d="M{px} {py}H{x1}" stroke="{c}" stroke-width="7"/>')
        o.append(f'<circle cx="{px}" cy="{py}" r="19" fill="{c}" stroke="#fff" stroke-width="4"/>')
        o.append(f'<circle cx="{px-sg*62}" cy="{py}" r="23" fill="#fff" opacity=".92"/><text x="{px-sg*62}" y="{py+10}" font-size="29" font-weight="800" fill="#1e1b18" text-anchor="middle">{i+1}</text>')
        o.append(f'<rect x="{x0}" y="{py-34}" width="150" height="68" rx="12" fill="{c if u else "#e2dacd"}" stroke="#fff" stroke-width="4"/><text x="{x0+75}" y="{py+15}" font-size="44" font-weight="800" fill="{"#fff" if u else "#5c554d"}" text-anchor="middle">{n}</text>')
        t=u[0] if u else "liber"
        o.append(f'<text x="{x2+sg*18}" y="{py+13}" font-size="38" font-weight="{800 if u else 500}" fill="{c if u else "#6d665f"}" stroke="#fff" stroke-width="7" paint-order="stroke" text-anchor="{"start" if s=="R" else "end"}">{t}</text>')
save("b3.html",H)
