import os,time,json
exec(open(os.path.expanduser("~/lerna/prod.py")).read())
A=dict(a.split("=") for a in argv if "=" in a); sc_=float(A.get("s","1")); SP=int(A.get("spp","64")); step=int(A.get("step","1"))
OUT=HOMEL+"/out/"+A.get("dir","seq")+"/"; os.makedirs(OUT,exist_ok=True)
fp=lambda x,u,z=0: K*(FACE@Vector((x,u,z)))
C0=Vector((0,3.4,3.9))
# frame, az, el, dist, target, explode, chapter starting here
KF=[
 (0,-30,14,64,C0,0,"erou"),
 (45,0,8,58,C0,0,"fata"),
 (85,16,14,30,fp(0,13),0,"ecran"),
 (100,12,13,29,fp(0,13),0,None),
 (135,-22,26,27,fp(2,-21),0,"butoane"),
 (150,-18,25,26,fp(2,-21),0,None),
 (185,-36,14,27,fp(-58,0),0,"boxe"),
 (200,-33,13,26,fp(-58,0),0,None),
 (235,-20,40,29,Vector((0,4.2,7.4)),0,"microfon"),
 (248,-16,42,29,Vector((0,4.2,7.4)),0,None),
 (285,-58,21,104,Vector((0,8,3.9)),0.0,"interior"),
 (330,-60,22,132,Vector((0,12.2,4.2)),1.0,None),
 (350,-64,21,132,Vector((0,12.2,4.2)),1.0,None),
 (395,-78,18,110,C0,0.0,None),
 (430,-154,16,60,C0,0,"spate"),
 (445,-158,16,60,C0,0,None),
 (500,-330,12,60,C0,0,"final"),
 (520,-334,12,60,C0,0,None),
]
NF=KF[-1][0]+1
def s(x): return x*x*(3-2*x)
def at(f):
    for a,b in zip(KF,KF[1:]):
        if a[0]<=f<=b[0]:
            u=(f-a[0])/(b[0]-a[0]); w=s(u) if b[0]-a[0]>25 else u
            # distance in log space: zoom feels constant
            d=math.exp(math.log(a[3])*(1-w)+math.log(b[3])*w)
            return a[1]+(b[1]-a[1])*w,a[2]+(b[2]-a[2])*w,d,a[4].lerp(b[4],w),a[5]+(b[5]-a[5])*u
if A.get("json"):
    json.dump(dict(cadre=NF,capitole=[dict(nume=k[6],cadru=k[0]) for k in KF if k[6]]),open(OUT+"capitole.json","w"),indent=1)
sc.cycles.denoiser="OPTIX" if A.get("ox") else "OPENIMAGEDENOISE"
show(ALL); studio("soft"); dof(None)
t0=time.time(); r0,r1=[int(x) for x in A.get("r",f"0,{NF}").split(",")]
for f in range(r0,min(r1,NF),step):
    p=OUT+f"{f:04d}.png"
    if os.path.exists(p): continue
    az,el,d,tg,e=at(f); explode(e); look(az,el,d,tg,85)
    render(p,int(1600*sc_),int(900*sc_),SP,True); 
    if f%10==0: print("F",f,round(time.time()-t0,1),flush=True)
print("GATA",flush=True)
