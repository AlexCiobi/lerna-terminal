import os,time
exec(open(os.path.expanduser("~/lerna/prod.py")).read())
A=dict(a.split("=") for a in argv if "=" in a); sc_=float(A.get("s","1")); SP=int(A.get("spp","256")); sel=A.get("only"); sel=sel.split(",") if sel else None
OUT=HOMEL+"/out/studio/"; os.makedirs(OUT,exist_ok=True)
CREAMBG=(.86,.73,.54); DARK=(.012,.012,.014); ORANGE=(.85,.21,.04)
fp=lambda x,u,z=0: K*(FACE@Vector((x,u,z)))
ST=[ # name, bg, light, (az,el,dist,tgt,lens), dof(fstop,pt), parts, explode, size
 ("01_erou_crem",CREAMBG,"soft",(-28,16,58,None,85),None,ALL,0,(2400,1500)),
 ("02_fata",CREAMBG,"soft",(0,9,58,None,85),None,ALL,0,(2400,1500)),
 ("03_erou_dreapta",CREAMBG,"soft",(30,20,58,None,85),None,ALL,0,(2400,1500)),
 ("04_jos_eroic",CREAMBG,"soft",(-22,3,58,None,85),None,ALL,0,(2400,1500)),
 ("05_de_sus",CREAMBG,"soft",(-14,58,66,None,85),None,ALL,0,(2400,1500)),
 ("06_spate",CREAMBG,"soft",(152,18,58,None,85),None,ALL,0,(2400,1500)),
 ("07_profil",CREAMBG,"soft",(-84,8,58,None,85),None,ALL,0,(2400,1500)),
 ("08_negru_erou",DARK,"dark",(-30,12,58,None,85),None,ALL,0,(2400,1500)),
 ("09_negru_fata",DARK,"dark",(0,7,58,None,85),None,ALL,0,(2400,1500)),
 ("10_portocaliu",ORANGE,"soft",(26,14,58,None,85),None,ALL,0,(2400,1500)),
 ("11_detaliu_butoane",CREAMBG,"soft",(-24,26,30,tuple(fp(2,-22,1)),85),(2.2,tuple(fp(2,-22,2))),ALL,0,(2400,1500)),
 ("12_detaliu_boxa",CREAMBG,"soft",(-36,14,27,tuple(fp(-60,0,0)),85),(1.8,tuple(fp(-64,0,0))),ALL,0,(2400,1500)),
 ("13_detaliu_logo",CREAMBG,"soft",(-22,36,27,(0,4.2,7.6),85),(2.0,(0,4.0,7.6)),ALL,0,(2400,1500)),
 ("14_detaliu_ecran",CREAMBG,"soft",(24,16,28,tuple(fp(2,12,0)),85),(2.0,tuple(fp(2,12,1))),ALL,0,(2400,1500)),
 ("15_detaliu_rosu",DARK,"dark",(-34,18,17,tuple(fp(18,-21,2)),85),(1.6,tuple(fp(22,-19,5))),ALL,0,(2400,1500)),
 ("16_detaliu_spate",CREAMBG,"soft",(160,14,30,(-.8,7.6,3.8),85),(2.2,(-1,7.6,3.8)),ALL,0,(2400,1500)),
 ("17_explodat",CREAMBG,"soft",(-60,22,158,(0,12.2,4.4),100),None,ALL,1,(2400,1500)),
 ("18_explodat_negru",DARK,"dark",(-60,22,158,(0,12.2,4.4),100),None,ALL,1,(2400,1500)),
 ("19_interior",CREAMBG,"soft",(170,30,62,(0,4,3.9),85),None,[p for p in ALL if p not in CAPB],0,(2400,1500)),
]
for n,bg,li,cm,df,parts,e,(rx,ry) in ST:
    if sel and not any(n.startswith(x) for x in sel): continue
    t0=time.time(); show(parts); explode(e); studio(li); c=cyc(bg,.55 if li=="soft" else .32); look(*cm[:3],tgt=cm[3],lens=cm[4])
    rig_a=rig.rotation_euler[2]; c.rotation_euler=(0,0,rig_a); explode(0); c.location=(0,0,floorz()-.005 if e==0 else floorz()-.005-2.6*1.0); explode(e)
    c.location.x=0
    dof(*df) if df else dof(None)
    render(OUT+n+".png",int(rx*sc_),int(ry*sc_),SP); print("DONE",n,round(time.time()-t0,1),flush=True)
