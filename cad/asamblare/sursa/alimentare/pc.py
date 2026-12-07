import os
exec(open(os.path.expanduser("~/lerna/prod.py")).read())
OUT=HOMEL+"/out/parts/"; os.makedirs(OUT,exist_ok=True)
studio("soft"); explode(0); dof(None); sc.view_settings.exposure=.6
def setl():
    pass
# switch: brass pin = lamp
for o in PARTS["intrerupator"][-6:]: pass
pins=[o for o in PARTS["intrerupator"] if o.data.materials and o.data.materials[0].name=="solder"]
print("PINS",len(pins)); pins.sort(key=lambda o: sum(v.co.x for v in o.data.vertices)/len(o.data.vertices))
G=mat("brass",(.85,.5,.12),.3,1); pins[0].data.materials[0]=G
show(["intrerupator"]); x,z=P.PWR_XZ
look(16,26,16,tgt=(x*K,(P.D-14)*K,z*K),lens=85); render(OUT+"sw.png",900,900,160,True)
show(["mufa"]); x,z=P.DC_XZ
look(20,28,13,tgt=(x*K,(P.D-8)*K,z*K),lens=85); render(OUT+"jack.png",900,900,160,True)
look(180-20,14,13,tgt=(x*K,(P.D-4)*K,z*K),lens=85); render(OUT+"jackf.png",900,900,160,True)
show(["difuzor"]); p=K*(FACE@Vector((-P.SPK_X,0,-20)))
look(180,0,26,tgt=tuple(p),lens=85)
C=p+(-N)*26; cam.location=C; q=(p-C).to_track_quat("-Z","Y"); cam.rotation_euler=q.to_euler()
rig.rotation_euler=(0,0,math.pi); render(OUT+"spk.png",900,900,160,True)
show(["lm"]); p=K*(LMF@Vector((P.LM[0]/2,P.LM[1]/2,4)))
cam.data.type="ORTHO"; cam.data.ortho_scale=4.6
look(-90,0,30,tgt=tuple(p)); render(OUT+"lm.png",1300,700,160,True)
print("GATA")
