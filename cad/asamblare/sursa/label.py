import json,sys
from PIL import Image,ImageDraw,ImageFont
S,O=sys.argv[1:3]
F="/System/Library/Fonts/Supplemental/Arial Bold.ttf"
def lab(im,items,size=34,pts=None):
    d=ImageDraw.Draw(im); W,H=im.size; f=ImageFont.truetype(F,size)
    boxes=[]
    for key,txt,(bx,by) in items:
        c="#f07a32"
        if key is not None:
            px,py=pts[key]; px*=W;py*=H; X,Y=bx*W,by*H
            d.line((X,Y,px,py),fill="white",width=9); d.line((X,Y,px,py),fill=c,width=5)
            d.ellipse((px-13,py-13,px+13,py+13),fill=c,outline="white",width=4)
    for key,txt,(bx,by) in items:
        X,Y=bx*W,by*H
        l,t,r,b=d.multiline_textbbox((0,0),txt,font=f,spacing=6); w,h=r-l,b-t
        X=min(max(X,w/2+26),W-w/2-26)
        if not (h/2+20<Y<H-h/2-20): Y=min(max(Y,h/2+20),H-h/2-20)
        R=(X-w/2-18,Y-h/2-13,X+w/2+18,Y+h/2+13)
        for q,_ in boxes:
            if R[0]<q[2] and q[0]<R[2] and R[1]<q[3] and q[1]<R[3]: print("overlap",txt)
        boxes.append((R,txt))
        d.rounded_rectangle(R,14,fill="#1e1b18",outline="#f07a32",width=4)
        d.multiline_text((X-w/2-l,Y-h/2-t),txt,font=f,fill="white",spacing=6,align="center")
    return im
L={
"p01":[("rama","rama neagră\n(4 știfturi)",(.80,.10)),("inel","inelele boxelor",(.12,.18)),("logo","literele „lerna”",(.45,.07))],
"p02":[("sus","SUS",(.60,.30)),("jos","JOS",(.60,.90)),("stanga","STÂNGA",(.88,.50)),("dreapta","DREAPTA",(.40,.78)),("ga","gaura lui A",(.12,.42)),("gb","gaura lui B",(.14,.85)),("ecran","fereastra ecranului",(.18,.10))],
"p03":[("surub","4 șuruburi M2,5 × 6\n(unul în fiecare colț)",(.86,.14)),("picior","picioarele lipite: un fir la GND,\nunul la pin, în diagonală",(.22,.90)),("sw","butonul mic e sub placă,\ncu apăsătorul spre capac",(.30,.14))],
"p03b":[("gnd","un singur fir → GND ESP32",(.16,.22)),("sus","D33 (SUS)",(.88,.22)),("st","D13 (STÂNGA)",(.88,.64)),("jos","D19 (JOS)",(.74,.95)),("dr","D14 (DREAPTA)",(.28,.95)),("lan","firul negru leagă câte un picior\nde la toate 4: GND comun",(.50,.09)),("liber","celelalte 2 picioare: LIBERE",(.16,.60)),(None,"SUS",(.513,.29)),(None,"JOS",(.513,.655)),(None,"ST.",(.612,.52)),(None,"DR.",(.414,.45))],
"p04":[("A","A = roșu",(.86,.55)),("B","B = negru",(.72,.93)),("cruce","crucea: 4 capace negre",(.22,.93))],
"p05":[("pini","pinii în DREAPTA\n(stânga, privit din față)",(.86,.34)),("led","LED− sus",(.86,.13)),("gnd","GND jos",(.88,.60)),("sd","slotul SD sus",(.18,.12)),("gl1","lipici cald sus și jos",(.16,.30)),("A","spatele lui A",(.10,.66)),("B","spatele lui B",(.12,.92))],
"p06":[("capsula","capsula rotundă intră în locaș,\npeste cele 7 găuri",(.82,.86)),("placa","plăcuța spre FAȚĂ,\npiesele mici la vedere",(.82,.54)),("pini","negru GND, roșu Vdd, galben Out",(.20,.50)),("lip","lipici cald de jur împrejur,\nnu în găuri",(.18,.86))],
"p07":[("st","boxa STÂNGA",(.88,.93)),("dr","boxa DREAPTA",(.14,.93)),("surub","4 × M3 × 8 la fiecare",(.82,.07)),("cornite","cornițele spre mijloc",(.60,.96)),("cornite2","cornițele spre mijloc",(.35,.05))],
"p08":[("esp","ESP32 întors,\ncu PINII ÎN SUS",(.86,.34)),("usb","USB-ul spre spate",(.80,.94)),("vin","capătul cu VIN",(.89,.60)),("v33","capătul\ncu 3V3",(.45,.46)),("pam","PAM8610\nîn tăvița lui",(.16,.90)),("fanta2","fanta pentru\nfirele boxei",(.11,.60))],
"p09":[("lm","LM2596: piesele spre mijloc",(.75,.10)),("raft","marginea de jos stă pe raft,\nîntre cele 2 opritoare",(.22,.88)),("pot","șurubul de reglaj sus",(.70,.24)),("spuma","spumă de 2-3 mm\nîntre placă și perete",(.16,.10))],
"p10":[("sw","întrerupătorul:\napăsat din afară",(.87,.80)),("dc","mufa de 12 V:\npiulița din afară",(.18,.82)),("usb","fereastra USB",(.58,.93)),("surub","8 × M3 × 12",(.30,.93)),("vent","aerisire",(.40,.16))],
"p11":[("ecran","ecran",(.55,.14)),("spkst","boxa stângă",(.88,.82)),("spkdr","boxa dreaptă",(.12,.82)),("esp","ESP32",(.66,.95)),("pam","PAM8610",(.42,.95)),("lm","LM2596",(.28,.30)),("cruce","crucea",(.80,.42)),("mic","microfon",(.42,.08)),("A","A",(.36,.60)),("B","B",(.52,.75))],
"p12":[],
"p13":[("p4","4 picioare negre,\nștiftul în gaură + adeziv",(.16,.07)),("p1","câte unul în fiecare colț",(.80,.10))],
}
for n,it in L.items():
    im=Image.open(f"{S}/out/{n}.png").convert("RGB"); pts=json.load(open(f"{S}/out/{n}.json"))
    print(n); lab(im,it,pts=pts).save(f"{O}/{n}.jpg",quality=90)
# ESP pin map
im=Image.open(f"{S}/out/p00.png").convert("RGB"); pts=json.load(open(f"{S}/out/p00.json")); d=ImageDraw.Draw(im); W,H=im.size
f=ImageFont.truetype(F,27); f2=ImageFont.truetype(F,34)
R=["VIN","GND","D13","D12","D14","D27","D26","D25","D33","D32","D35","D34","VN","VP","EN"]
Lp=["3V3","GND","D15","D2","D4","RX2/D16","TX2/D17","D5","D18","D19","D21","RX0","TX0","D22","D23"]
Lp[5]="D16"; Lp[6]="D17"
use={"VIN":"5 V de la LM2596 + ecran VCC","GND":"GND comun","D13":"STÂNGA","D14":"DREAPTA","D27":"A (roșu)","D26":"sunet R (PAM8610)","D25":"sunet L (PAM8610)","D33":"SUS","D32":"microfon Out","3V3":"microfon Vdd + ecran LED+","D4":"ecran A0","D16":"B (negru)","D5":"ecran CS","D18":"ecran SCL","D19":"JOS","D22":"ecran RESET","D23":"ecran SDA"}
for side,names in(("R",R),("L",Lp)):
    for i,n in enumerate(names):
        x,y=pts[f"{side}{i}"]; x*=W;y*=H; u=use.get(n); txt=f"{n}  {u}" if u else n
        w=d.textlength(txt,font=f); c="#f07a32" if u else "#6d665f"
        x0=x+45 if side=="R" else x-45-w-20
        d.line((x,y,x0 if side=="R" else x0+w+20,y),fill=c,width=4 if u else 2)
        d.rounded_rectangle((x0,y-18,x0+w+20,y+18),8,fill="#1e1b18" if u else "#d9cfc2",outline=c,width=3 if u else 1)
        d.text((x0+10,y),txt,font=f,fill="white" if u else "#4a443e",anchor="lm")
        d.ellipse((x-8,y-8,x+8,y+8),fill=c,outline="white",width=2)
def pill(x,y,t):
    w=d.textlength(t,font=f2); d.rounded_rectangle((x-w/2-18,y-28,x+w/2+18,y+28),14,fill="#f07a32"); d.text((x,y),t,font=f2,fill="white",anchor="mm")
pill(W/2,H-40,"USB (spre tine, spre spatele cutiei)"); pill(W/2,38,"pinii în SUS, plăcuța văzută de sus")
im.save(f"{O}/harta_esp32.jpg",quality=92)
# KMR map
k=Image.open(f"{S}/tex/kmr.png").rotate(180); bg=Image.new("RGB",(1900,1160),"#efe8dd"); bg.paste(k,(60,50)); d=ImageDraw.Draw(bg)
pins=[("GND","GND"),("VCC","VIN (5 V)"),("NC",None),("NC",None),("NC",None),("RESET","D22"),("A0","D4"),("SDA","D23"),("SCL","D18"),("CS","D5"),("SCK",None),("MISO",None),("MOSI",None),("SD_CS",None),("LED+","3V3"),("LED−","GND")]
f=ImageFont.truetype(F,30)
for i,(a,b) in enumerate(pins):
    y=50+1060-(80+60*i); x=60+1200-12; c="#f07a32" if b else "#8d857c"
    t=f"{i+1}  {a}  →  {b}" if b else f"{i+1}  {a}  liber"
    d.line((x,y,1330,y),fill=c,width=5 if b else 2); d.ellipse((x-10,y-10,x+10,y+10),fill=c,outline="white",width=3)
    w=d.textlength(t,font=f); d.rounded_rectangle((1330,y-24,1330+w+30,y+24),10,fill="#1e1b18" if b else "#d9cfc2",outline=c,width=3)
    d.text((1345,y),t,font=f,fill="white" if b else "#5a534c",anchor="lm")
bg.save(f"{O}/harta_ecran.jpg",quality=92)

# microphone map
bg=Image.new("RGB",(2160,940),"white"); d=ImageDraw.Draw(bg); f=ImageFont.truetype(F,31); f2=ImageFont.truetype(F,34); k=1.15
def mic(fn,ox,oy,pts,right,names):
    im=Image.open(S+"/mic/"+fn).convert("RGB"); w,h=im.size; bg.paste(im.resize((int(w*k),int(h*k))),(ox,oy))
    for i,((x,y),(n,u)) in enumerate(zip(pts,names)):
        X,Y=ox+x*k,oy+y*k; c="#f07a32" if u else "#8d857c"; t=f"{n}  →  {u}" if u else f"{n}  liber"
        w=d.textlength(t,font=f); ty=oy+right[1]+i*66; x0=right[0]
        e=x0 if x0<X+200 and X<x0 else x0+w+30; d.line((X,Y,e,ty),fill="white",width=8); d.line((X,Y,e,ty),fill=c,width=4); d.ellipse((X-10,Y-10,X+10,Y+10),fill=c,outline="white",width=3)
        d.rounded_rectangle((x0,ty-25,x0+w+30,ty+25),10,fill="#1e1b18" if u else "#d9cfc2",outline=c,width=3); d.text((x0+15,ty),t,font=f,fill="white" if u else "#5a534c",anchor="lm")
mic("res_5ed04dc2.jpg" if False else "res_af25a259170e03927ca61f835ed04dc2.jpg",10,110,[(602,318),(576,352),(548,385),(520,420),(490,455)],(740,270),[("GND","GND"),("Vdd","3V3"),("Gain",None),("Out","D32"),("AR",None)])
mic("res_7099f8a3e25969c97797221d45982712.jpg",1390,110,[(88,387),(122,417),(157,448),(193,478),(229,511)],(1130,390),[("GND","GND"),("V+","3V3"),("G",None),("Out","D32"),("AR",None)])
d.rectangle((0,0,2160,90),fill="#efe8dd"); d.text((30,45),"fața cu capsula",font=f2,fill="#1e1b18",anchor="lm"); d.text((1500,45),"spatele, cu piesele mici",font=f2,fill="#1e1b18",anchor="lm")
bg.save(f"{O}/harta_microfon.jpg",quality=92)
