W,H=2400,1800
o=[]
def img(f,x,y,w,h,sh=True): o.append(f'<image href="{f}" x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="none" {"filter=\'url(#s)\'" if sh else ""}/>')
C=dict(r="#d51f22",k="#1b1b1d",y="#f2b81a",b="#2470d8",g="#1f9d55",w="#f4f1ea",o="#f07a32")
def wire(pts,c,r=34,dash=False):
    d=f"M{pts[0][0]} {pts[0][1]}"
    for i in range(1,len(pts)-1):
        (x0,y0),(x1,y1),(x2,y2)=pts[i-1],pts[i],pts[i+1]
        import math
        l1=math.hypot(x1-x0,y1-y0); l2=math.hypot(x2-x1,y2-y1); q=min(r,l1/2,l2/2)
        a=(x1-(x1-x0)/l1*q,y1-(y1-y0)/l1*q); b=(x1+(x2-x1)/l2*q,y1+(y2-y1)/l2*q)
        d+=f" L{a[0]:.0f} {a[1]:.0f} Q{x1} {y1} {b[0]:.0f} {b[1]:.0f}"
    d+=f" L{pts[-1][0]} {pts[-1][1]}"
    o.append(f'<g filter="url(#s2)" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="{d}" stroke="#fff" stroke-width="19" opacity=".9"/><path d="{d}" stroke="{C[c]}" stroke-width="13"/><path d="{d}" stroke="#fff" stroke-width="3" opacity=".35" transform="translate(-2,-3)"/></g>')
    for p in (pts[0],pts[-1]): o.append(f'<circle cx="{p[0]}" cy="{p[1]}" r="12" fill="#d9d9d9" stroke="#555" stroke-width="3"/><circle cx="{p[0]-3}" cy="{p[1]-3}" r="4" fill="#fff"/>')
def tag(x,y,t,c="#1e1b18",s=30,anchor="middle",fg="#fff",st="#f07a32"):
    L=t.split("\n"); w=max(sum(.72 if ch.isupper() else .57 for ch in q) for q in L)*s+34; h=len(L)*s*1.2+18
    x0=x-w/2 if anchor=="middle" else x if anchor=="start" else x-w
    o.append(f'<rect x="{x0:.0f}" y="{y-h/2:.0f}" width="{w:.0f}" height="{h:.0f}" rx="12" fill="{c}" stroke="{st}" stroke-width="3"/>')
    for i,q in enumerate(L): o.append(f'<text x="{x0+w/2:.0f}" y="{y-h/2+9+s*1.2*(i+.8):.0f}" font-size="{s}" font-weight="700" fill="{fg}" text-anchor="middle">{q}</text>')
def num(x,y,n): o.append(f'<circle cx="{x}" cy="{y}" r="27" fill="#f07a32" stroke="#fff" stroke-width="4"/><text x="{x}" y="{y+11}" font-size="32" font-weight="800" fill="#fff" text-anchor="middle">{n}</text>')
RED,BLK="#b3151a","#111"
# parts
LX,LY,LS=900,190,.816; img("t_lm.png",LX,LY,620,303)
PX,PY,PS=960,790,.801; img("t_pam.png",PX,PY,600,715)
lm=lambda x,y:(round(LX+x*LS),round(LY+y*LS)); pm=lambda x,y:(round(PX+x*PS),round(PY+y*PS))
SR=(250,590); SL=(250,1300); img("t_spk.png",*SR,380,380); img("t_spk.png",*SL,380,380)
SW=(1850,250); JK=(1870,1080)
def ph(f,x,y,w,h): o.append(f'<g filter="url(#s)"><clipPath id="c{x}{y}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="24"/></clipPath><image href="{f}" x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="none" clip-path="url(#c{x}{y})"/><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="24" fill="none" stroke="#fff" stroke-width="6"/></g>')
ph("sg.jpg",*SW,480,409); ph("jk.jpg",*JK,460,425)
INp,INm,OUTp,OUTm=lm(726,334),lm(726,35),lm(32,334),lm(32,35)
Rm,Rp,Lm,Lp=pm(319,44),pm(394,44),pm(315,859),pm(390,859)
RIN,GIN,LIN=pm(46,378),pm(46,453),pm(46,531); G12,V12=pm(703,628),pm(702,706)
swr=(SW[0]+63,SW[1]+174); swm=(SW[0]+188,SW[1]+192); swb=(SW[0]+327,SW[1]+200)
jp=(JK[0]+311,JK[1]+205); jA=(JK[0]+170,JK[1]+250); jB=(JK[0]+236,JK[1]+349)
wire([jp,(2375,jp[1]),(2375,205),(swr[0],205),swr],"r")
wire([jB,(jB[0],1640),(1660,1640),(1660,G12[1]),G12],"k")
wire([jA,(1790,jA[1]),(1790,110),(INm[0]+90,110),(INm[0]+90,INm[1]),INm],"k")
wire([jA,jB],"k")
wire([swm,(swm[0],735),(1640,735),(1640,INp[1]),INp],"r")
wire([(swm[0]+16,swm[1]+10),(swm[0]+16,800),(1725,800),(1725,V12[1]),V12],"r")
wire([OUTp,(760,OUTp[1]),(560,OUTp[1])],"r"); wire([OUTm,(760,OUTm[1]),(560,OUTm[1])],"k")
tR=[(SR[0]+362,SR[1]+147),(SR[0]+362,SR[1]+232)]; tL=[(SL[0]+362,SL[1]+147),(SL[0]+362,SL[1]+232)]
wire([Rp,(Rp[0],650),(760,650),(760,tR[0][1]),tR[0]],"y"); wire([Rm,(Rm[0],720),(830,720),(830,tR[1][1]),tR[1]],"w")
wire([Lp,(Lp[0],1640),(760,1640),(760,tL[1][1]),tL[1]],"w") if False else None
wire([Lp,(Lp[0],1600),(850,1600),(850,tL[0][1]),tL[0]],"y"); wire([Lm,(Lm[0],1550),(920,1550),(920,1510),(800,1510),(800,tL[1][1]),tL[1]],"w") if False else wire([Lm,(Lm[0],1545),(tL[1][0]+60,1545),(tL[1][0]+60,tL[1][1]),tL[1]],"w")
wire([RIN,(560,RIN[1])],"b"); wire([GIN,(560,GIN[1])],"k"); wire([LIN,(560,LIN[1])],"g")
# labels
tag(INp[0]-60,INp[1]+44,"IN+",RED,28); tag(INm[0]-60,INm[1]-46,"IN−",BLK,28); tag(OUTp[0]+60,OUTp[1]+44,"OUT+",RED,28); tag(OUTm[0]+60,OUTm[1]-46,"OUT−",BLK,28)
tag(1200,80,"LM2596 (coborâtor): plusurile sunt pe latura\ncu șurubul auriu. Scrie și pe spate.",s=25); tag(2090,66,"Firele care se încrucișează\nNU se ating între ele",s=25)
tag(520,OUTm[1],"GND ESP32\n(bara de GND)",BLK,28,"end"); tag(520,OUTp[1]+4,"VIN ESP32\n(5,0 V)",RED,28,"end")
tag(520,RIN[1]-14,"ESP32 D26",C["b"],28,"end",st="#fff"); tag(520,GIN[1],"ESP32 GND",BLK,28,"end"); tag(520,LIN[1]+14,"ESP32 D25",C["g"],28,"end",st="#fff")
tag(RIN[0]-70,RIN[1]-38,"R_IN",s=22); tag(GIN[0]-155,GIN[1],"GND",s=22); tag(LIN[0]-70,LIN[1]+38,"L_IN",s=22)
tag(Rm[0]-62,Rm[1],"R−",BLK,26); tag(Rp[0]+62,Rp[1],"R+",RED,26); tag(Lm[0]-62,Lm[1],"L−",BLK,26); tag(Lp[0]+62,Lp[1],"L+",RED,26)
tag(G12[0]-78,G12[1]-4,"GND",BLK,26); tag(V12[0]-82,V12[1]+6,"+12V",RED,26)
s1=pm(703,244); tag(s1[0]-10,s1[1]-2,"SW: liber",s=24)
tag(1260,1185,"PAM8610",s=34)
tag(SR[0]+170,SR[1]-30,"BOXA DREAPTĂ",s=28); tag(SL[0]+170,SL[1]+420,"BOXA STÂNGĂ",s=28)
for t in (tR,tL): tag(t[0][0]-42,t[0][1],"+",RED,30); tag(t[1][0]-42,t[1][1],"−",BLK,30)
tag(2090,155,"ÎNTRERUPĂTOR (poza ta, din interior)",s=26)
tag(swb[0]+30,swb[1]+95,"auriu: LIBER",s=26); tag(1900,700,"ieșire: 2 fire",RED,26); tag(swr[0]+20,swr[1]+105,"intrare",RED,26)
tag(2100,1040,"MUFA 12 V (poza ta, din interior)",s=26)
tag(2270,jp[1]-75,"+ : piciorul\ncu nit",RED,26); tag(1905,jA[1]+90,"− : celelalte\ndouă, unite",BLK,26)
num(2375,800,1); num(1640,600,2); num(1725,1010,3); num(1790,950,4); num(1660,1500,5); num(700,OUTp[1],6); num(920,650,7); num(1000,1600,8)
svg=f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="Arial,Helvetica,sans-serif"><defs><filter id="s" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="8" dy="16" stdDeviation="12" flood-color="#2a1608" flood-opacity=".55"/></filter><filter id="s2" x="-10%" y="-10%" width="120%" height="130%" filterUnits="userSpaceOnUse"><feDropShadow dx="4" dy="8" stdDeviation="5" flood-color="#2a1608" flood-opacity=".5"/></filter><pattern id="w" width="1800" height="806" patternUnits="userSpaceOnUse"><image href="wood.png" width="1800" height="806" preserveAspectRatio="none"/></pattern></defs><rect width="{W}" height="{H}" fill="url(#w)"/><rect width="{W}" height="{H}" fill="#fff" opacity=".28"/>{"".join(o)}</svg>'''
svg=svg.replace('filter id="s2" x="-10%" y="-10%" width="120%" height="130%" filterUnits="userSpaceOnUse"',f'filter id="s2" x="0" y="0" width="{W}" height="{H}" filterUnits="userSpaceOnUse"')
open("wi.html","w").write(f'<!doctype html><meta charset="utf-8"><body style="margin:0;overflow:hidden">{svg}')
