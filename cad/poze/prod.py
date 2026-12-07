import os
exec(open(os.path.expanduser("~/lerna/base.py")).read())
from mathutils import Quaternion
KM=Matrix.Scale(K,4); root.matrix_world=KM
F=lambda x,u,z=0: FACE@Vector((x,u,z))
sc.view_settings.view_transform="AgX"; sc.view_settings.look="AgX - High Contrast"; sc.view_settings.exposure=.35
PRINT0=["carcasa","rama_ecran","inel_grila_stanga","inel_grila_dreapta","logo_lerna"]
CAPS=["buton_sus","buton_jos","buton_stanga","buton_dreapta"]
CAR=["suport_butoane","comutatoare","suruburi_suport"]
AB=["buton_A","buton_B"]; SCR=["ecran","lipici"]; MIC=["microfon"]; SPK=["difuzor","difuzor_suruburi"]
ESP=["esp32","pam"]; LMG=["lm"]; CAPB=["capac_spate","intrerupator","mufa","suruburi_capac"]; FEET=[f"picior_{i}" for i in range(1,5)]
INSIDE=CAR+CAPS+SCR+MIC+SPK+ESP+LMG
ALL=PRINT0+INSIDE+AB+CAPB+FEET
def show(gs):
    v=set(gs)
    for g,os_ in PARTS.items():
        for o in os_: o.hide_render=g not in v; o.hide_viewport=o.hide_render
# ---- smaller, softer FDM feel on the face (textured plate)
def grain(m):
    n=m.node_tree.nodes; l=m.node_tree.links; b=n["Principled BSDF"]
    old=b.inputs["Normal"].links[0].from_node if b.inputs["Normal"].links else None
    g=n.new("ShaderNodeTexCoord"); no=n.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value=3.4; no.inputs["Detail"].default_value=3
    l.new(g.outputs["Object"],no.inputs["Vector"])
    bu=n.new("ShaderNodeBump"); bu.inputs["Strength"].default_value=.11; bu.inputs["Distance"].default_value=.03
    l.new(no.outputs[0],bu.inputs["Height"])
    if old: l.new(old.outputs[0],bu.inputs["Normal"])
    l.new(bu.outputs[0],b.inputs["Normal"])
    b.inputs["Subsurface Weight"].default_value=.08; b.inputs["Subsurface Radius"].default_value=(.12,.09,.06)
grain(CREAM); grain(BLK)
CREAM.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=(.78,.62,.42,1)
CREAM.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value=.6
CREAM.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value=.3
for k_,v_ in (("Roughness",.7),("Specular IOR Level",.12)): ORG.node_tree.nodes["Principled BSDF"].inputs[k_].default_value=v_
ORG.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=(.82,.15,.015,1)
# ---- explode
N=Vector((0,-math.cos(t),math.sin(t)))     # outward face normal
B=Vector((0,1,0)); Z=Vector((0,0,1))
EX={}
def ex_(gs,v,o=0.0):
    for g in gs: EX[g]=(Vector(v),o)
ex_(["rama_ecran"],N*70,.05); ex_(["inel_grila_stanga","inel_grila_dreapta"],N*40,.1); ex_(AB,N*110,0)
ex_(["logo_lerna"],Z*30,.1); ex_(["microfon"],Z*46+B*120,.25); ex_(CAPS,B*98,.3); ex_(CAR,B*116,.25); ex_(SCR,B*150+Z*16,.2)
ex_(SPK,B*112,.2); ex_(["esp32"],B*178+Z*-12,.15); ex_(["pam"],B*178+Z*-12,.15); ex_(LMG,B*186+Z*10,.15); ex_(CAPB,B*292,0); ex_(FEET,Z*-30,.1)
def smooth(x): x=max(0,min(1,x)); return x*x*x*(x*(6*x-15)+10)
def explode(e):
    for g,os_ in PARTS.items():
        v,o=EX.get(g,(Vector((0,0,0)),0))
        k=smooth((e-o)/(1-.3)) if e>0 else 0
        for ob in os_: ob.location=v*k
# ---- camera, lights
cam=bpy.data.objects.new("cam",bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera=cam; cam.data.clip_end=800
rig=bpy.data.objects.new("rig",None); sc.collection.objects.link(rig)
def area(name,loc,target,power,sx,sy=None,col=(1,1,1),parent=rig):
    ld=bpy.data.lights.new(name,"AREA"); ld.energy=power; ld.shape="RECTANGLE"; ld.size=sx; ld.size_y=sy or sx; ld.color=col
    o=bpy.data.objects.new(name,ld); sc.collection.objects.link(o); o.parent=parent
    o.location=loc; o.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat("-Z","Y").to_euler()
    if name in("f","k","fill","strip"): o.visible_glossy=False
    return o
world=bpy.data.worlds.new("w"); sc.world=world; world.use_nodes=True
WB=world.node_tree.nodes["Background"]
def setworld(col,st): WB.inputs[0].default_value=(*col,1); WB.inputs[1].default_value=st
CT=Vector((0,3.4,3.9))
def look(az,el,dist,tgt=None,lens=85,roll=0):
    """az 0 = straight in front (from -y), positive = camera to the device's right; el above the horizon; cm units"""
    T=Vector(tgt) if tgt is not None else CT
    a,e=math.radians(az),math.radians(el)
    C=T+Vector((math.sin(a)*math.cos(e),-math.cos(a)*math.cos(e),math.sin(e)))*dist
    cam.location=C; q=(T-C).to_track_quat("-Z","Y"); cam.rotation_euler=(q@Quaternion((0,0,1),math.radians(roll))).to_euler(); cam.data.lens=lens
    rig.location=CT; rig.rotation_euler=(0,0,a)
    return C,T
def studio(kind="soft"):
    for o in list(sc.objects):
        if o.type=="LIGHT": bpy.data.objects.remove(o)
    if kind=="soft":
        setworld((1,.985,.96),.22)
        area("key",(-34,-14,30),(0,0,1),19000,14,14,(1,.965,.92)); area("fill",(34,-22,6),(0,0,0),2600,24,20,(.94,.97,1))
        area("top",(0,16,42),(0,0,0),1500,30,18); area("rimL",(-24,28,14),(0,0,2),4200,8,22); area("rimR",(28,24,16),(0,0,2),6000,8,22)
        area("strip",(14,-40,22),(0,0,2),2200,3,26)
    if kind=="dark":
        setworld((.5,.6,.8),.02)
        area("key",(-24,-26,28),(0,0,1),15000,9,14,(1,.93,.85)); area("top",(0,8,34),(0,0,0),9000,34,6,(1,.97,.94))
        area("rimL",(-32,16,9),(0,0,2),16000,4,26,(1,.45,.14)); area("rimR",(32,18,12),(0,0,2),16000,4,26,(.75,.85,1))
        area("strip",(16,-36,18),(0,0,2),3500,3,26)
def cyc(col,rough=.6):
    for o in [o for o in sc.objects if o.name.startswith("cyc")]: bpy.data.objects.remove(o)
    bm=bmesh.new(); pts=[]
    R=16; y0,y1=-120,46
    prof=[(y0,0),(y1-R,0)]+[(y1-R+R*math.sin(a),R-R*math.cos(a)) for a in [math.radians(x) for x in range(6,91,6)]]+[(y1,110)]
    ring=[[bm.verts.new((x,y,z)) for y,z in prof] for x in (-160,160)]
    for i in range(len(prof)-1): bm.faces.new((ring[0][i],ring[0][i+1],ring[1][i+1],ring[1][i]))
    me=bpy.data.meshes.new("cyc"); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth=True
    o=bpy.data.objects.new("cyc",me); sc.collection.objects.link(o); m=mat("cycm",col,rough); me.materials.append(m); return o
def floorz():
    bpy.context.view_layer.update()
    return min((o.matrix_world@Vector(c)).z for g in FEET for o in PARTS[g] for c in o.bound_box)
def dof(fstop,pt=None):
    cam.data.dof.use_dof=fstop is not None
    if fstop:
        cam.data.dof.aperture_fstop=fstop
        bpy.context.view_layer.update()
        p=Vector(pt); d=(p-cam.location); f=cam.matrix_world.to_3x3()@Vector((0,0,-1)); cam.data.dof.focus_distance=d.dot(f)
def render(path,rx,ry,spp,transparent=False,fmt="PNG"):
    sc.render.resolution_x,sc.render.resolution_y=rx,ry; sc.cycles.samples=spp; sc.render.film_transparent=transparent
    sc.render.image_settings.file_format=fmt; sc.render.image_settings.color_mode="RGBA" if transparent else "RGB"
    sc.render.filepath=path; bpy.ops.render.render(write_still=True)
sc.render.use_persistent_data=True
