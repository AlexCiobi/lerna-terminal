import math
o=[];DEF=""
C=dict(r="#d51f22",k="#1b1b1d",o="#f07a32",b="#2470d8",g="#1f9d55",m="#8e24aa",a="#d98200")
W=2400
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
# ---------- 1: minus
tag(470,60,"1. DOAR MINUSUL (GND) PE BREADBOARD",s=36)
h=board(800,560,MIN)
img("kmrr.png",80,150,540,477); img("micrear.png",170,760,230,374); img("esp.png",1106,75,216,407)
img("t_lm.png",1740,150,560,274); img("t_pam.png",1860,640,440,524); ph("p05l.png",700,1270,1000,470)
jumpers(h)
wire([(615,186),(h(3,"a")[0],186),h(3,"a")],"k"); wire([(615,591),(700,591),(700,h(3,"b")[1]),h(3,"b")],"k")
wire([(206,1123),(206,1190),(620,1190),(620,h(3,"c")[1]),h(3,"c")],"k")
wire([(1315,399),(h(13,"a")[0],399),h(13,"a")],"k")
wire([(1764,176),(1620,176),(1620,h(13,"b")[1]),h(13,"b")],"k")
wire([(1887,906),(1720,906),(1720,h(13,"c")[1]),h(13,"c")],"k")
A,B=(771,1557),(1032,1675); S,D,T,J=(1405,1363),(1288,1472),(1520,1472),(1402,1580)
jx=h(3,"j")[0]; kx=h(13,"j")[0]
wire([h(3,"j"),(jx,1230),(771,1230),A],"k"); wire([h(3,"i"),(1032,h(3,"i")[1]),B],"k")
wire([h(13,"j"),(kx,1200),(D[0],1200),D],"k"); wire([h(13,"i"),(1484,h(13,"i")[1]),(1484,1245),(S[0],1245),S],"k")
wire([h(13,"h"),(T[0],h(13,"h")[1]),T],"k"); wire([h(13,"f"),(1580,h(13,"f")[1]),(1580,1650),(J[0],1650),J],"k")
tag(350,120,"ECRAN (spate)",s=26); tag(470,215,"16 LED−",BLK,26); tag(490,560,"1 GND",BLK,26)
tag(285,725,"MICROFON (spate)",s=26); tag(100,1123,"GND",BLK,26)
tag(1214,30,"ESP32",s=26); tag(1500,540-18,"GND: un singur fir",BLK,22) if False else tag(985,400,"GND: un singur fir\n(oricare din cele 2)",BLK,22,"end") if False else tag(1345,330,"GND: un fir",BLK,22,"start")
tag(2020,120,"LM2596",s=26); tag(1860,230,"OUT−",BLK,26)
tag(2080,600,"PAM8610",s=26); tag(2010,906,"GND din mijloc\n(între R_IN și L_IN)",BLK,24,"start")
tag(A[0]+70,1700,"A: oricare",BLK,24); tag(B[0]+30,1400,"B: oricare",BLK,24,"start")
for p,t,dx in((S,"SUS",-70),(D,"DREAPTA",10),(T,"STÂNGA",80),(J,"JOS",-70)): tag(p[0]+dx,p[1]+(0 if t in("SUS","JOS") else 52),t,s=22)
tag(1200,1762,"La cruce, câte un picior de la fiecare buton (cel pe care l-ai ales GND)",s=24)
for x,y,n in((800,186,1),(700,640,2),(400,1190,3),(1400,399,4),(1620,480,5),(1720,820,6),(771,1330,7),(1032,1480,8),(S[0],1300,9),(D[0],1330,10),(T[0],1180,11),(1580,1400,12)): num(x,y,n)
tag(1220,862,"portocaliu = 3 punți",C["o"],24)
# not list
o.append('<rect x="40" y="1250" width="610" height="520" rx="24" fill="#fff" opacity=".93"/><rect x="40" y="1250" width="610" height="520" rx="24" fill="none" stroke="#b3151a" stroke-width="5"/>')
tag(345,1250,"ASTEA NU SE PUN AICI",RED,28,st="#fff")
def no(f,y,L):
    ph(f,65,y,140,130,14); o.append(f'<path d="M75 {y+10}L195 {y+120}M195 {y+10}L75 {y+120}" stroke="#d51f22" stroke-width="11" stroke-linecap="round"/>')
    for i,q in enumerate(L): o.append(f'<text x="225" y="{y+(34 if len(L)>3 else 46)+i*32}" font-size="25" font-weight="{800 if i==0 else 500}" fill="#1e1b18">{q}</text>')
no("sg.jpg",1300,["Întrerupător: nu are minus","Argintiile duc +12 V.","Auriul rămâne liber."])
no("jk.jpg",1455,["Mufa 12 V: minusul ei gros","merge lipit direct la","LM2596 IN− și PAM GND (12 V)"])
no("t_spk.png",1610,["Boxele: minusul lor","merge doar la PAM R− și L−.","Niciodată la GND."])
o.append('<rect x="1760" y="1250" width="600" height="520" rx="24" fill="#fff" opacity=".93"/><rect x="1760" y="1250" width="600" height="520" rx="24" fill="none" stroke="#f07a32" stroke-width="5"/>')
tag(2060,1250,"CUM MERGE",s=28)
for i,(q,b) in enumerate([("Cele 5 găuri dintr-o coloană",1),("(zona gri) sunt unite între ele.",0),("Șanțul din mijloc le desparte.",0),("",0),("Punțile portocalii unesc cele",1),("4 coloane. Fără ele nu merge.",0),("",0),("Dacă ai deja mai multe minusuri",1),("unite într-un fir, pui doar firul ăla.",0),("",0),("Fir lițat: cositorește vârful.",1)]):
    o.append(f'<text x="1795" y="{1328+i*40}" font-size="29" font-weight="{800 if b else 500}" fill="#1e1b18">{q}</text>')
save("b1.html",1800)
# ---------- 2: ESP
H=2420
tag(1200,50,"2. CE PUI PE ESP32 (pinii în sus, USB spre tine)",s=36)
EX,EY,K=808,130,1.45; img("esp.png",EX+15*K,EY+59*K,510*K,962*K); tag(1200,EY+1040*K+12,"USB (aici jos)",s=28)
R=["VIN","GND","D13","D12","D14","D27","D26","D25","D33","D32","D35","D34","VN","VP","EN"]
Lp=["3V3","GND","D15","D2","D4","D16","D17","D5","D18","D19","D21","RX0","TX0","D22","D23"]
ec,mi,su,al,bt="#1d5fb8","#7b1fa2","#17804a",RED,"#b34a06"
use={"VIN":("coloana 5 V",al),"D13":("STÂNGA",bt),"D14":("DREAPTA",bt),"D27":("A (roșu)",bt),"D26":("PAM R_IN",su),"D25":("PAM L_IN",su),"D33":("SUS",bt),"D32":("microfon Out",mi),"3V3":("coloana 3V3","#b56d00"),"D4":("ecran 7 A0",ec),"D16":("B (negru)",bt),"D5":("ecran 10 CS",ec),"D18":("ecran 9 SCL",ec),"D19":("JOS",bt),"D22":("ecran 6 RESET",ec),"D23":("ecran 8 SDA",ec)}
for side,N in(("R",R),("L",Lp)):
    for i,n in enumerate(N):
        px=EX+((1038.5 if side=="R" else 561)-530)*K; py=EY+(1200*(.77829-.0397557*i)-60)*K
        u=use.get(n)
        if n=="GND": u=("la MINUS",BLK) if side=="R" else ("liber",None)
        x2=px+70 if side=="R" else px-70
        on=u and u[1]; c=u[1] if on else "#8b847b"
        o.append(f'<path d="M{px} {py}H{x2}" stroke="#fff" stroke-width="{10 if on else 4}"/><path d="M{px} {py}H{x2}" stroke="{c}" stroke-width="{6 if on else 2}"/><circle cx="{px}" cy="{py}" r="{13 if on else 8}" fill="{c}" stroke="#fff" stroke-width="3"/>')
        tag(x2,py,f"{n}  {u[0]}" if u else n,c if on else "#e2dacd",25 if on else 22,"start" if side=="R" else "end","#fff" if on else "#5c554d","#fff" if on else "#a79f94")
def card(x,y,w,hh,title,c,f,fw,fh,L):
    o.append(f'<g filter="url(#s)"><rect x="{x}" y="{y}" width="{w}" height="{hh}" rx="22" fill="#fffdf8" stroke="{c}" stroke-width="5"/></g>'); tag(x+w/2,y,title,c,28,st="#fff")
    yy=y+40
    if f: ph(f,int(x+w/2-fw/2),yy,fw,fh,12); yy+=fh+42
    for q,t,cc in L:
        o.append(f'<text x="{x+22}" y="{yy}" font-size="27" font-weight="600" fill="#1e1b18">{q}</text><text x="{x+w-22}" y="{yy}" font-size="27" font-weight="800" fill="{cc}" text-anchor="end">{t}</text>'); yy+=41
CW=425; m3="#b56d00"
card(20,60,CW,640,"ECRAN",ec,"kmrr.png",230,203,[("1 GND","MINUS",BLK),("2 VCC","coloana 5 V",al),("6 RESET","D22",ec),("7 A0","D4",ec),("8 SDA","D23",ec),("9 SCL","D18",ec),("10 CS","D5",ec),("15 LED+","coloana 3V3",m3),("16 LED−","MINUS",BLK)])
card(20,770,CW,480,"MICROFON",mi,"micrear.png",140,228,[("GND","MINUS",BLK),("V+ (Vdd)","coloana 3V3",m3),("Out","D32",mi),("G și AR","libere","#777")])
card(20,1320,CW,390,"LM2596",al,"t_lm.png",300,147,[("OUT+ (5,0 V!)","coloana 5 V",al),("OUT−","MINUS",BLK),("IN+","întrerupător","#777"),("IN−","minus mufă","#777")])
X2=W-CW-20
card(X2,60,CW,520,"PAM8610",su,"t_pam.png",190,226,[("L_IN","D25",su),("GND mijloc","MINUS",BLK),("R_IN","D26",su),("+12V, GND 12V","lipite","#777"),("boxe","lipite","#777")])
card(X2,650,CW,520,"CRUCE, A, B",bt,"p05l.png",330,155,[("SUS","D33",bt),("JOS","D19",bt),("STÂNGA","D13",bt),("DREAPTA","D14",bt),("A roșu","D27",bt),("B negru","D16",bt),("celălalt picior","MINUS",BLK)])
card(X2,1240,CW,470,"ATENȚIE",al,None,0,0,[])
for i,(q,b) in enumerate([("12 V nu ajunge niciodată",1),("pe breadboard sau pe ESP32.",0),("",0),("Microfonul doar la 3V3,",1),("nu la 5 V.",0),("",0),("OUT+ se pune abia după ce",1),("ai măsurat 5,0 V.",0),("",0),("USB conectat = 12 V oprit.",1)]): o.append(f'<text x="{X2+22}" y="{1300+i*41}" font-size="28" font-weight="{800 if b else 500}" fill="#1e1b18">{q}</text>')
BY=1800
tag(1200,BY-34,"ACELAȘI BREADBOARD: 5 V și 3V3 au câte o singură coloană",s=28)
h=board(780,BY,{**MIN,(16,"t"):"#d51f22",(0,"t"):"#f0a000"}); jumpers(h)
for (r,y,t) in(("a",BY+20,"LM2596 OUT+ (5,0 V)"),("b",BY+104,"ecran 2 VCC"),("c",BY+188,"ESP32 VIN")):
    p=h(16,r); wire([p,(1680+(0),p[1]),(1680,y),(1760,y)] if abs(p[1]-y)>6 else [p,(1760,y)],"r",14); tag(1765,y,t,RED,28,"start")
for (r,y,t) in(("a",BY+20,"microfon V+ (Vdd)"),("b",BY+104,"ecran 15 LED+"),("c",BY+188,"ESP32 3V3")):
    p=h(0,r); wire([p,(720,p[1]),(720,y),(640,y)] if abs(p[1]-y)>6 else [p,(640,y)],"a",14); tag(635,y,t,m3,28,"end")
tag(1940,BY+290,"ROȘU = 5 V",RED,30); tag(460,BY+290,"GALBEN = 3V3",m3,30)
tag(1200,BY+590,"zonele GRI = minus, din poza 1. Roșul și galbenul nu se ating de ele.",BLK,26)
save("b2.html",H)
