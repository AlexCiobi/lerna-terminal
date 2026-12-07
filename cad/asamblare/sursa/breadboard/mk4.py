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
m3="#b56d00"
tag(420,66,"COLOANELE DE 5 V ȘI 3V3",s=40)
h=board(780,600,{**{k:"#777" for k in MIN},(16,"t"):"#d51f22",(0,"t"):"#f0a000"})
img("esp.png",1070,60,260,490); img("micrear.png",170,640,230,374); img("kmrr.png",130,1240,540,477); img("t_lm.png",1780,700,560,274)
wire([(1078,475),(848,475),h(0,"a")],"a"); wire([(1321,475),(1552,475),h(16,"a")],"r")
wire([(247,1003),(247,1075),(620,1075),(620,h(0,"b")[1]),h(0,"b")],"a")
wire([(665,1303),(735,1303),(735,h(0,"c")[1]),h(0,"c")],"a")
wire([(1804,946),(1735,946),(1735,h(16,"b")[1]),h(16,"b")],"r")
wire([(665,1654),(1680,1654),(1680,h(16,"c")[1]),h(16,"c")],"r")
tag(1200,36,"ESP32 cu fundul în sus",s=24); tag(1200,572,"USB",s=22)
tag(1060,430,"3V3 (stânga, nr. 1)",m3,24,"end"); tag(1340,430,"VIN (dreapta, nr. 1)",RED,24,"start")
tag(285,600,"MICROFON (spate)",s=26); tag(300,1120,"V+ (Vdd)",m3,26)
tag(400,1205,"ECRAN (spate)",s=26); tag(405,1330,"15 LED+ = al doilea\npin de sus",m3,25); tag(405,1640,"2 VCC = al doilea pin\nde jos (ultimul e GND)",RED,25)
tag(2060,660,"LM2596",s=26); tag(1890,900,"OUT+",RED,26); tag(2060,1010,"abia după ce ai măsurat 5,0 V",RED,24)
for x,y,n in((940,475,3),(430,1075,1),(735,1180,2)): num(x,y,n)
for x,y,n in((1470,475,3),(1735,810,1),(1200,1654,2)): num(x,y,n)
tag(1200,1210,"gri = minus, aici nu pui nimic roșu sau galben",c="#555",s=26,st="#fff")
tag(1200,1330,"GALBEN = 3V3: 3 fire",m3,36); tag(1200,1420,"ROȘU = 5 V: 3 fire",RED,36)
o.append('<rect x="1770" y="1110" width="590" height="610" rx="24" fill="#fff" opacity=".94"/><rect x="1770" y="1110" width="590" height="610" rx="24" fill="none" stroke="#f07a32" stroke-width="5"/>')
tag(2065,1110,"PE SCURT",s=28)
y=1190
for q,b,c in [("GALBEN (3V3)",1,m3),("1. microfon V+ (Vdd)",0,0),("2. ecran 15 (LED+)",0,0),("3. ESP32 pin 3V3",0,0),("",0,0),("ROȘU (5 V)",1,RED),("1. LM2596 OUT+",0,0),("2. ecran 2 (VCC)",0,0),("3. ESP32 pin VIN",0,0),("",0,0),("Galbenul și roșul nu se unesc.",1,0),("12 V nu intră aici.",1,0)]:
    o.append(f'<text x="1805" y="{y}" font-size="33" font-weight="{800 if b else 500}" fill="{c or "#1e1b18"}">{q}</text>'); y+=46
save("b4.html",1780)
