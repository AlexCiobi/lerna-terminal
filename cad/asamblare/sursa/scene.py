import bpy, bmesh, sys, math, json
from mathutils import Matrix, Vector
CAD="/Users/ciobanualexandru/Documents/hsic-terminal/cad"
S="/private/tmp/claude-501/-Users-ciobanualexandru/1f0fc65c-94c5-4f96-ad45-b9be1806620b/scratchpad"
sys.dont_write_bytecode=True
sys.path.insert(0,CAD)
import params as P
argv=sys.argv[sys.argv.index("--")+1:]
only=argv[0].split(",") if argv and argv[0]!="all" else None
RX,RY,SPP=(int(argv[1]),int(argv[2]),int(argv[3])) if len(argv)>3 else (1600,1200,96)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine="CYCLES"
pr=bpy.context.preferences.addons["cycles"].preferences
try:
    pr.compute_device_type="METAL"; pr.get_devices()
    for d in pr.devices: d.use=True
    sc.cycles.device="GPU"
except Exception as e: print("CPU",e)
sc.cycles.samples=SPP; sc.cycles.use_denoising=True
sc.render.resolution_x,sc.render.resolution_y=RX,RY
sc.view_settings.view_transform="AgX"; sc.view_settings.look="AgX - Medium High Contrast"
K=0.1
# ---------- materials
def mat(name,col,rough=.5,metal=0,tex=None,coat=0,bump=None):
    m=bpy.data.materials.new(name); m.use_nodes=True
    n=m.node_tree.nodes; l=m.node_tree.links; b=n["Principled BSDF"]
    b.inputs["Base Color"].default_value=(*col,1); b.inputs["Roughness"].default_value=rough; b.inputs["Metallic"].default_value=metal
    b.inputs["Coat Weight"].default_value=coat
    if tex:
        t=n.new("ShaderNodeTexImage"); t.image=bpy.data.images.load(tex); l.new(t.outputs[0],b.inputs["Base Color"])
    if bump=="layers":
        g=n.new("ShaderNodeTexCoord"); d=n.new("ShaderNodeVectorMath"); d.operation="DOT_PRODUCT"
        d.inputs[1].default_value=(0,-math.cos(P.TILT),math.sin(P.TILT)); l.new(g.outputs["Object"],d.inputs[0])
        mu=n.new("ShaderNodeMath"); mu.operation="MULTIPLY"; mu.inputs[1].default_value=2*math.pi/(0.28); l.new(d.outputs["Value"],mu.inputs[0])
        s=n.new("ShaderNodeMath"); s.operation="SINE"; l.new(mu.outputs[0],s.inputs[0])
        no=n.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value=.15; l.new(g.outputs["Object"],no.inputs["Vector"])
        ad=n.new("ShaderNodeMath"); ad.operation="ADD"; l.new(s.outputs[0],ad.inputs[0]); l.new(no.outputs[0],ad.inputs[1])
        bu=n.new("ShaderNodeBump"); bu.inputs["Strength"].default_value=.10; bu.inputs["Distance"].default_value=.02
        l.new(ad.outputs[0],bu.inputs["Height"]); l.new(bu.outputs[0],b.inputs["Normal"])
    return m
CREAM=mat("cream",(.78,.69,.55),.55,bump="layers")
BLK=mat("blk",(.018,.016,.015),.5,bump="layers")
ORG=mat("org",(.86,.2,.035),.5)
PLASTIC=mat("plastic",(.012,.012,.013),.38)
RED=mat("red",(.55,.01,.012),.25,coat=.5)
STEEL=mat("steel",(.62,.62,.62),.28,1)
GOLD=mat("gold",(.83,.62,.25),.28,1)
PCBB=mat("pcbb",(.01,.045,.22),.35,coat=.4)
PCBK=mat("pcbk",(.012,.014,.016),.35,coat=.4)
PCBP=mat("pcbp",(.14,.02,.2),.35,coat=.4)
KMR=mat("kmr",(1,1,1),.38,tex=S+"/tex/kmr.png")
MAG=mat("mag",(1,1,1),.4,.35,tex=S+"/tex/magnet.png")
SIDE=mat("magside",(.45,.38,.22),.35,1)
MICT=mat("mict",(1,1,1),.4,tex=S+"/tex/micrear.png")
WOOD=mat("wood",(1,1,1),.5,tex=S+"/tex/wood.png")
WHITE=mat("white",(.8,.8,.78),.6)
GLUE=mat("glue",(.85,.85,.82),.3); GLUE.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value=.6
FOAM=mat("foam",(.06,.06,.065),.95)
FELT=mat("felt",(.02,.02,.02),1)
GLASS=mat("glass",(.004,.005,.008),.06,coat=1)
IND=mat("ind",(.02,.02,.022),.6)
BLUE=mat("blue",(.01,.07,.4),.35)
SOLD=mat("solder",(.75,.75,.75),.22,1)
# ---------- frames
root=bpy.data.objects.new("root",None); sc.collection.objects.link(root)
DEV=Matrix.Scale(1,4)
t=P.TILT
FACE=Matrix(((1,0,0,P.FACE_C[0]),(0,math.sin(t),-math.cos(t),P.FACE_C[1]),(0,math.cos(t),math.sin(t),P.FACE_C[2]),(0,0,0,1)))
PARTS={}
grp="x"
def add(o,m):
    o.data.materials.clear(); o.data.materials.append(m); o.parent=root
    PARTS.setdefault(grp,[]).append(o); return o
def newobj(bm,frame,m,smooth=False,bevel=0):
    me=bpy.data.meshes.new("m"); bm.to_mesh(me); bm.free(); me.transform(frame)
    o=bpy.data.objects.new("o",me); sc.collection.objects.link(o)
    if smooth:
        for p in me.polygons: p.use_smooth=True
        md=o.modifiers.new("es","EDGE_SPLIT"); md.split_angle=math.radians(35)
    if bevel:
        md=o.modifiers.new("bv","BEVEL"); md.width=bevel; md.segments=2
    return add(o,m)
def box(f,x0,x1,y0,y1,z0,z1,m,bevel=.15):
    bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1)
    bmesh.ops.scale(bm,vec=(abs(x1-x0),abs(y1-y0),abs(z1-z0)),verts=bm.verts)
    bmesh.ops.translate(bm,vec=((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),verts=bm.verts)
    return newobj(bm,f,m,bevel=bevel)
def cyl(f,x,y,r,z0,z1,m,r2=None,seg=64,bevel=0):
    bm=bmesh.new(); bmesh.ops.create_cone(bm,cap_ends=True,segments=seg,radius1=r,radius2=r if r2 is None else r2,depth=abs(z1-z0))
    bmesh.ops.translate(bm,vec=(x,y,(z0+z1)/2),verts=bm.verts)
    return newobj(bm,f,m,smooth=True,bevel=bevel)
def sph(f,x,y,z,r,sx,sy,sz,m):
    bm=bmesh.new(); bmesh.ops.create_uvsphere(bm,u_segments=24,v_segments=14,radius=r)
    bmesh.ops.scale(bm,vec=(sx,sy,sz),verts=bm.verts); bmesh.ops.translate(bm,vec=(x,y,z),verts=bm.verts)
    return newobj(bm,f,m,smooth=True)
def texquad(f,pts,uvs,m):
    bm=bmesh.new(); uv=bm.loops.layers.uv.new("uv")
    fa=bm.faces.new([bm.verts.new(p) for p in pts])
    for lp,u in zip(fa.loops,uvs): lp[uv].uv=u
    return newobj(bm,f,m)
def rrect(f,cx,cy,w,h,r,z0,z1,m,bevel=.2):
    bm=bmesh.new(); vs=[]
    for k,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for i in range(9):
            a=math.radians(90*k+90*i/8)
            vs.append(bm.verts.new((cx+sx*(w/2-r)+r*math.cos(a),cy+sy*(h/2-r)+r*math.sin(a),z0)))
    fa=bm.faces.new(vs); e=bmesh.ops.extrude_face_region(bm,geom=[fa])
    bmesh.ops.translate(bm,vec=(0,0,z1-z0),verts=[v for v in e["geom"] if isinstance(v,bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
    return newobj(bm,f,m,bevel=bevel)
def screw(f,x,y,z,r,m=STEEL,sgn=1):     # head towards +z*sgn
    cyl(f,x,y,r,z,z+sgn*1.6,m,bevel=.3,seg=40)
    for w,h in ((r*1.1,.45),(.45,r*1.1)): box(f,x-w/2,x+w/2,y-h/2,y+h/2,z+sgn*1.55,z+sgn*1.66,PLASTIC,0)
def wire(f,pts,m,r=.65):
    cu=bpy.data.curves.new("w","CURVE"); cu.dimensions="3D"; cu.bevel_depth=r; cu.bevel_resolution=4
    s=cu.splines.new("BEZIER"); s.bezier_points.add(len(pts)-1)
    for b,p in zip(s.bezier_points,pts):
        b.co=f@Vector(p); b.handle_left_type=b.handle_right_type="AUTO"
    o=bpy.data.objects.new("w",cu); sc.collection.objects.link(o); cu.materials.append(m); o.parent=root
    PARTS.setdefault(grp,[]).append(o)
WR={c:mat("w"+c,v,.45) for c,v in dict(r=(.5,.01,.01),k=(.012,.012,.012),y=(.75,.5,.02),g=(.02,.3,.06),w=(.75,.75,.72),b=(.01,.06,.4),o=(.8,.22,.02)).items()}
# ---------- printed parts
man=json.load(open(CAD+"/out/view/manifest.json"))
for e in man:
    if e["bought"]: continue
    grp=e["name"]
    bpy.ops.wm.stl_import(filepath=CAD+"/out/view/"+e["file"])
    o=bpy.context.selected_objects[0]
    bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-3); bm.to_mesh(o.data); bm.free()
    for p in o.data.polygons: p.use_smooth=True
    md=o.modifiers.new("es","EDGE_SPLIT"); md.split_angle=math.radians(30)
    m=CREAM if e["name"] in("carcasa","capac_spate","suport_butoane") or "inel" in e["name"] else ORG if "logo" in e["name"] else BLK
    add(o,m)
# ---------- screen
grp="ecran"
hx=P.KMR_X[0]; BW,BH=51.5,45.0; cu=P.SCR_U; db=P.D_PCB_BACK
rrect(FACE,hx+BW/2,cu,BW,BH,2.5,-db,-P.D_PCB_FRONT,PCBB)
rrect(FACE,0,cu,P.LCM[0],P.LCM[1],.4,-P.D_PCB_FRONT,-P.GLASS_FRONT_D,WHITE)
box(FACE,-19.5,19.5,cu-15,cu+15,-.6,-.15,GLASS,0)
def ktex(x0,x1,u0,u1,z):   # device x,u -> texture (photo rotated 180 deg when seen from behind)
    def uv(x,u): return ((x-hx)/BW, 1-((u-(cu-BH/2))/BH))
    pts=[(x0,u0,z),(x0,u1,z),(x1,u1,z),(x1,u0,z)]
    texquad(FACE,pts,[uv(p[0],p[1]) for p in pts],KMR)
ktex(hx+.2,hx+BW-.2,cu-BH/2+.2,cu+BH/2-.2,-db-.03)
def tx(px,py): return hx+px/1200*BW, cu-BH/2+py/1060*BH
sx0,su0=tx(185,636); sx1,su1=tx(822,1030)
box(FACE,sx0,sx1,su0,su1,-db-2.6,-db,STEEL,.2); ktex(sx0+.15,sx1-.15,su0+.15,su1-.15,-db-2.63)
px=P.KMR_PIN_X
box(FACE,px-1.25,px+1.25,cu-20.3,cu+20.3,-db-2.5,-db,PLASTIC,.1)
for i in range(16):
    u=cu-19.05+i*2.54
    box(FACE,px-.32,px+.32,u-.32,u+.32,-db-8.5,-db,GOLD,.05)
grp="lipici"
for x in (-20,-4,13): sph(FACE,x,cu+BH/2+.4,-db+.2,2.4,1.3,.8,.7,GLUE)
for x in (-20,0,16): sph(FACE,x,cu-BH/2-.4,-db+.2,2.4,1.3,.8,.7,GLUE)
# ---------- speakers
for side,nm in ((-1,"stanga"),(1,"dreapta")):
    grp="difuzor"; cx=side*P.SPK_X; d0=P.COLLAR_D+1
    rrect(FACE,cx,0,48,48,4,-d0-1.4,-d0,PLASTIC,.3)
    cyl(FACE,cx,0,21.5,-d0-5,-d0-1.4,PLASTIC,r2=22.3); cyl(FACE,cx,0,18.5,-d0-11,-d0-5,PLASTIC,r2=21)
    cyl(FACE,cx,0,16.2,-d0-25.6,-d0-11,SIDE,bevel=0)
    cyl(FACE,cx,0,14.9,-d0-26.8,-d0-25.6,SIDE,r2=16.2)
    n=64; pts=[(cx+14.9*math.cos(2*math.pi*i/n),14.9*math.sin(2*math.pi*i/n),-d0-26.83) for i in range(n)]
    uvs=[(.5-.5*math.cos(2*math.pi*i/n),.5+.5*math.sin(2*math.pi*i/n)) for i in range(n)]
    texquad(FACE,pts[::-1],uvs[::-1],MAG)
    # terminals towards the middle of the box
    tx0=cx-side*21.0
    box(FACE,tx0-.5,tx0+.5,-7,7,-d0-8,-d0-5,WHITE,.1)
    for u in (-5,5): box(FACE,tx0-side*.2,tx0-side*.9,u-1.2,u+1.2,-d0-11,-d0-4,SOLD,.1)
    grp="difuzor_suruburi"
    for a in (45,135,225,315):
        screw(FACE,cx+P.SPK_HOLE_R*math.cos(math.radians(a)),P.SPK_HOLE_R*math.sin(math.radians(a)),-d0-1.4,2.8,sgn=-1)
    grp="fire_boxe"
    xd=side*P.DIVIDER_X[0]
    for k,(u,c) in enumerate(((-5,"k"),(5,"r"))):
        p=FACE@Vector((tx0-side*.6,u,-d0-10))
        wire(DEV,[p,(side*(P.DIVIDER_X[1]+4),p.y+6+k*2,p.z-8),(side*(P.DIVIDER_X[1]+1),50+k*2,19+k*2),(side*(P.DIVIDER_X[0]-4),51+k*2,16+k*2),(17+side*9,50+k*3+(2 if side>0 else 0),15)],WR[c],.6)
# ---------- tact switches + carrier screws
grp="comutatoare"
d=P.DPAD_PITCH
SWS=[(P.DPAD_X+dx,P.BTN_U+du) for dx,du in((0,d),(0,-d),(-d,0),(d,0))]
for x,u in SWS:
    box(FACE,x-3,x+3,u-3,u+3,-P.D_CARRIER,-(P.D_CARRIER-3.4),PLASTIC,.1)
    box(FACE,x-2.9,x+2.9,u-2.9,u+2.9,-(P.D_CARRIER-3.4),-(P.D_CARRIER-3.6),STEEL,.05)
    cyl(FACE,x,u,1.75,-(P.D_CARRIER-3.5),-P.D_PLUNGER,PLASTIC)
    for lx in(-1,1):
        for lu in(-1,1):
            z=-P.D_CARRIER-P.CARRIER_T
            box(FACE,x+lx*3.25-.15,x+lx*3.25+.15,u+lu*2.25-.35,u+lu*2.25+.35,z-1.2,-P.D_CARRIER+2,SOLD,.05)
            sph(FACE,x+lx*3.25,u+lu*2.25,z-.3,.75,1,1,.8,SOLD) if lx*lu>0 else None
grp="fire_cruce"
zt=-P.D_CARRIER-P.CARRIER_T
def leg(k,s_): x,u=SWS[k]; return (x+s_*3.25,u+s_*2.25,zt-.6)
def lift(a,h=1.6): return (a[0],a[1],zt-h)
g=[leg(3,1),leg(0,1),leg(2,1),leg(1,1)]
for a,b in zip(g,g[1:]): wire(FACE,[a,lift(((a[0]+b[0])/2,(a[1]+b[1])/2)),b],WR["k"],.55)
wire(FACE,[g[0],lift((-2,-20.6)),(6,-19.5,zt-1),(17,-18,zt+2)],WR["k"],.55)
wire(FACE,[leg(0,-1),lift((-26,-18.4)),(-36,-17.5,zt-1),(-47,-16,zt+2)],WR["y"],.55)
wire(FACE,[leg(2,-1),lift((-31,-25.6)),(-38,-26,zt-1),(-47,-27,zt+2)],WR["b"],.55)
wire(FACE,[leg(1,-1),lift((-21.5,-36.5)),(-25,-42,zt-1),(-28,-50,zt+2)],WR["g"],.55)
wire(FACE,[leg(3,-1),lift((-11,-30)),(-10.6,-38,zt-1),(-8,-50,zt+2)],WR["o"],.55)
for k in range(4):
    for s_ in(1,-1): q=leg(k,s_); sph(FACE,q[0],q[1],q[2]+.2,1.0,1,1,.8,SOLD)
grp="suruburi_suport"
for x,u in P.CARRIER_BOSSES: screw(FACE,x,u,-P.D_CARRIER-P.CARRIER_T,2.3,sgn=-1)
# ---------- A / B
for nm,x,u,m in(("A",P.A_X,P.A_U,RED),("B",P.B_X,P.B_U,PLASTIC)):
    grp="buton_"+nm; cr,fr,h=P.PB_HEAD
    cyl(FACE,x,u,fr,0,2,PLASTIC,bevel=.3); cyl(FACE,x,u,cr,2,h,m,bevel=.6)
    cyl(FACE,x,u,P.PB_NUT_R,-P.T_FACE-3,-P.T_FACE,PLASTIC,seg=6,bevel=.2)
    cyl(FACE,x,u,5.6,-P.T_FACE-8,-P.T_FACE-3,PLASTIC); cyl(FACE,x,u,6.6,-24,-P.T_FACE-7,PLASTIC,bevel=.4)
    for s in(-1,1): box(FACE,x+s*2.6-.25,x+s*2.6+.25,u-1.1,u+1.1,-30,-24,SOLD,.05)
# ---------- mic
grp="microfon"
mx,my=P.MIC_XY; z1=P.H-P.WALL+P.MIC_POCKET[1]; cd,ch=P.MIC_CAPSULE; mw,ml,mt,mb=P.MIC_PCB; zc=z1-ch
cyl(DEV,mx,my,cd/2,zc,z1,SIDE if False else STEEL,bevel=.4)
box(DEV,mx-mw/2,mx+mw/2,my+mb-ml,my+mb,zc-mt,zc,PCBP,.1)
zb=zc-mt
ya,yb=my+mb-ml,my+mb
texquad(DEV,[(mx-mw/2,ya,zb-.03),(mx+mw/2,ya,zb-.03),(mx+mw/2,yb,zb-.03),(mx-mw/2,yb,zb-.03)][::-1],[(1,0),(0,0),(0,1),(1,1)][::-1],MICT)
for i in(1,3,4): sph(DEV,mx-5.08+i*2.54,my+mb-ml+1.8,zb-.2,.85,1,1,.8,SOLD)
grp='fire_mic'
for i,c in((3,"r"),(4,"k"),(1,"y")):   # wires of the mic
    xx=mx-5.08+i*2.54; wire(DEV,[(xx,my+mb-ml+1.8,zb-.4),(xx*1.2,my-19,zb-6),(xx*1.5-4,my-20,zb-20),(xx*1.5-9,my-16,zb-34)],WR[c],.5)
grp="lipici_mic"
for a in range(0,360,60): sph(DEV,mx+5.9*math.cos(math.radians(a)),my+5.9*math.sin(math.radians(a)),z1-2.2,1.8,1,1,.9,GLUE)
# ---------- ESP32 upside down
grp="esp32"
L,Wd,tt=P.ESP_PCB; y1=P.D-P.T_BACK-.3; y0=y1-L; zc=P.WALL+P.ESP_PLINTH+P.ESP_FOAM; ex=P.ESP_X
rrect(DEV,ex,(y0+y1)/2,Wd,L,1.2,zc,zc+tt,PCBK,.1)
box(DEV,ex-9,ex+9,y0+.5,y0+26,zc-3.2,zc,STEEL,.3)
box(DEV,ex-4.5,ex+4.5,y1-6.5,y1+.7,zc-3.2,zc,STEEL,.9)
for s in(-1,1):
    for yy in(y0+2.2,y1-2.2): cyl(DEV,ex+s*(Wd/2-2.3),yy,1.6,zc+tt,zc+tt+.06,STEEL); cyl(DEV,ex+s*(Wd/2-2.3),yy,1.35,zc+tt,zc+tt+.1,PLASTIC)
    ym=(y0+y1)/2; xx=ex+s*12.7*1.0
    box(DEV,xx-1.25,xx+1.25,ym-19.05,ym+19.05,zc+tt,zc+tt+2.5,PLASTIC,.1)
    for i in range(15): 
        yy=ym-17.78+i*2.54; box(DEV,xx-.32,xx+.32,yy-.32,yy+.32,zc+tt,zc+tt+8.6,GOLD,.05)
import random; random.seed(4)
for i in range(60): cyl(DEV,ex+random.uniform(-9,9),random.uniform(y0+3,y1-4),random.choice((.25,.4)),zc+tt,zc+tt+.04,STEEL,seg=12)
grp="spuma_esp"; box(DEV,ex-13,ex+13,y0+27,y1-9,P.WALL+P.ESP_PLINTH,zc,FOAM,.3)
# ---------- PAM8610
grp="pam"
cx,cy=P.PAM_XY; w,dd=P.PAM; zp=P.WALL+1.2
box(DEV,cx-w/2,cx+w/2,cy-dd/2,cy+dd/2,zp,zp+1.6,PCBK,.1); z=zp+1.6
box(DEV,cx-4,cx+4,cy-4,cy+4,z,z+1.1,PLASTIC,.1)
for i in range(8):
    for s in(-1,1):
        box(DEV,cx-4+i*1.1,cx-3.4+i*1.1,cy+s*9-.9,cy+s*9+.9,z,z+.6,WHITE if i%3==0 else SIDE,.05)
for i in range(5): box(DEV,cx-9.5,cx-7.5,cy-7+i*3,cy-5.6+i*3,z,z+.8,PLASTIC if i%2 else SIDE,.05)
box(DEV,cx+7,cx+11,cy+2,cy+7,z,z+2,PLASTIC,.1); box(DEV,cx+7,cx+11,cy-6,cy-1,z,z+2,PLASTIC,.1)
for i in range(4): cyl(DEV,cx-8+i*2.54,cy-dd/2+1.8,1,z,z+.15,SOLD); cyl(DEV,cx+i*2.54,cy+dd/2-1.8,1,z,z+.15,SOLD)
# ---------- LM2596 on the right wall: local frame a=y (along wall), b=z, c=towards middle (-x)
grp="lm"
ly,lz,pt,ph=P.LM; xb=P.DIVIDER_X[0]-P.LM_FOAM
LMF=Matrix(((0,0,-1,xb),(1,0,0,P.LM_Y0),(0,1,0,P.LM_Z0),(0,0,0,1)))
box(LMF,0,ly,0,lz,0,pt,PCBB,.1)
cyl(LMF,5.5,10.5,4.1,pt,pt+10,STEEL,bevel=.5); cyl(LMF,5.5,10.5,4.12,pt,pt+1.6,PLASTIC)
cyl(LMF,37,12.5,4.1,pt,pt+10,STEEL,bevel=.5); cyl(LMF,37,12.5,4.12,pt,pt+1.6,PLASTIC)
box(LMF,11.5,21,1.5,10.5,pt,pt+4.4,PLASTIC,.2); box(LMF,11.5,21,10.5,14.5,pt,pt+1.4,STEEL,.1)
box(LMF,22,33,2,13.5,pt,pt+6.6,IND,.6); cyl(LMF,27.5,7.7,4.6,pt+6.6,pt+6.8,PLASTIC)
box(LMF,19,29,15.3,20.3,pt,pt+10,BLUE,.2); cyl(LMF,20.8,17.8,1.2,pt+10,pt+11,GOLD)
for a in(1.8,ly-1.8):
    for b in(2,lz-2): cyl(LMF,a,b,1.4,pt,pt+.25,SOLD)
grp="lm_spuma"; box(LMF,3,ly-3,3,lz-3,-P.LM_FOAM,0,FOAM,.3)
# ---------- back cap parts
BACK=Matrix(((1,0,0,0),(0,0,1,0),(0,1,0,0),(0,0,0,1)))  # local x, z -> device x, z ; local z = +y
grp="intrerupator"; pxx,pz=P.PWR_XZ
cyl(BACK,pxx,pz,P.PWR_FLANGE_R,P.D,P.D+2.2,PLASTIC,bevel=.5)
sph(BACK,pxx,pz,P.D+1.2,8.3,1,1,.28,RED)
box(BACK,pxx-.35,pxx+.35,pz+2,pz+5,P.D+3.2,P.D+3.35,WHITE,0)
cyl(BACK,pxx,pz,9.8,P.D-20,P.D,PLASTIC,bevel=.4)
for i in(-1,0,1): box(BACK,pxx+i*5-2.2,pxx+i*5+2.2,pz-.4,pz+.4,P.D-28,P.D-20,SOLD,.05)
grp="mufa"; dx,dz=P.DC_XZ
cyl(BACK,dx,dz,5.6,P.D-12,P.D+3.5,PLASTIC); cyl(BACK,dx,dz,8,P.D,P.D+2.4,PLASTIC,seg=6,bevel=.3); cyl(BACK,dx,dz,6.2,P.D,P.D+.5,STEEL)
cyl(BACK,dx,dz,7.2,P.D-P.T_BACK-2,P.D-P.T_BACK,PLASTIC,bevel=.2)
cyl(BACK,dx,dz,2.8,P.D+3.45,P.D+3.6,FELT); cyl(BACK,dx,dz,1,P.D+2,P.D+3.7,GOLD)
for s in(-1,1): box(BACK,dx+s*3-.3,dx+s*3+.3,dz-1.2,dz+1.2,P.D-18,P.D-12,SOLD,.05)
grp="suruburi_capac"
for x,z in P.CAP_SCREWS: cyl(BACK,x,z,3,P.D-1.5,P.D+.05,STEEL,bevel=.1,seg=40); box(BACK,x-1.7,x+1.7,z-.3,z+.3,P.D,P.D+.1,PLASTIC,0); box(BACK,x-.3,x+.3,z-1.7,z+1.7,P.D,P.D+.1,PLASTIC,0)
# spuma pe muchia peretilor
grp="spuma_pereti"
for s in(-1,1):
    x0,x1=sorted((s*P.DIVIDER_X[0],s*P.DIVIDER_X[1])); box(DEV,x0,x1,P.DIVIDER_END_Y,P.DIVIDER_END_Y+1.6,14,74,FOAM,.3)
# ---------- table, light
bm=bmesh.new(); uv=bm.loops.layers.uv.new("uv"); R=90
fa=bm.faces.new([bm.verts.new(p) for p in((-R,-R,0),(R,-R,0),(R,R,0),(-R,R,0))])
for lp in fa.loops: lp[uv].uv=(lp.vert.co.x/25.3,lp.vert.co.y/11.3+.12)
me=bpy.data.meshes.new("t"); bm.to_mesh(me); bm.free(); table=bpy.data.objects.new("table",me); me.materials.append(WOOD); sc.collection.objects.link(table)
w=bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True; nt=w.node_tree
env=nt.nodes.new("ShaderNodeTexEnvironment"); env.image=bpy.data.images.load(bpy.utils.resource_path("LOCAL")+"/datafiles/studiolights/world/interior.exr")
bg=nt.nodes["Background"]; nt.links.new(env.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=.75
def area(loc,target,power,size):
    ld=bpy.data.lights.new("a","AREA"); ld.energy=power; ld.size=size; o=bpy.data.objects.new("a",ld); sc.collection.objects.link(o)
    o.location=loc; o.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat("-Z","Y").to_euler(); return o
cam=bpy.data.objects.new("cam",bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera=cam
cam.data.dof.use_dof=False; cam.data.clip_end=500
from bpy_extras.object_utils import world_to_camera_view as w2c
KM=Matrix.Scale(K,4)
POSE={"sus":Matrix.Identity(4),"fata_jos":Matrix.Rotation(math.radians(105),4,"X"),"rasturnat":Matrix.Rotation(math.pi,4,"Y")}
PRINT0=["carcasa","rama_ecran","inel_grila_stanga","inel_grila_dreapta","logo_lerna"]
CAPS=["buton_sus","buton_jos","buton_stanga","buton_dreapta"]
CAR=["suport_butoane","comutatoare","suruburi_suport"]
AB=["buton_A","buton_B"]; SCR=["ecran","lipici"]; MIC=["microfon","lipici_mic"]; MICW=["fire_mic"]; SPK=["difuzor","difuzor_suruburi"]
ESP=["esp32","spuma_esp","pam"]; LMG=["lm","lm_spuma"]; CAP=["capac_spate","intrerupator","mufa","suruburi_capac"]; FEET=[f"picior_{i}" for i in range(1,5)]
F=lambda x,u,z=0: FACE@Vector((x,u,z))
V=lambda *a: Vector(a)
d0=P.COLLAR_D+1
SHOTS=dict(
 p03b=dict(pose='fata_jos',parts=['suport_butoane','comutatoare','fire_cruce'],cam=(0,0,0),tgt=tuple(F(-16,-25,-10)),lens=150,norm=1,pts=dict(gnd=F(10,-19,zt),sus=F(-42,-16.7,zt),st=F(-42,-26.4,zt),jos=F(-26.5,-46,zt),dr=F(-9,-46,zt),lan=F(-17.5,-17.4,zt-1.5),liber=F(-9.38+3.25,-25.75,zt),bs=F(*SWS[0],zt),bj=F(*SWS[1],zt),bst=F(*SWS[2],zt),bd=F(*SWS[3],zt))),
 p00=dict(pose='sus',parts=['esp32'],cam=(ex,(y0+y1)/2,240),tgt=(ex,(y0+y1)/2,18),lens=92,upv=(0,-1,0),pts=dict([(f'R{i}',(ex-12.7,(y0+y1)/2+17.78-i*2.54,zc+tt+8.6)) for i in range(15)]+[(f'L{i}',(ex+12.7,(y0+y1)/2+17.78-i*2.54,zc+tt+8.6)) for i in range(15)])),
 p01=dict(pose="sus",parts=PRINT0,cam=(-70,-330,190),tgt=(0,15,42),lens=58,pts=dict(rama=F(0,36,2),inel=F(-60,23,1),logo=(0,P.LOGO_Y,88),gauri=F(-60,0,0))),
 p02=dict(pose="fata_jos",parts=PRINT0+CAPS,cam=(0,310,20+44),a=24,tgt=tuple(F(-4,-6,-4)),lens=88,up="z",offs=(0,60,0),
   pts={"sus":F(*SWS[0],-4),"jos":F(*SWS[1],-4),"stanga":F(*SWS[2],-4),"dreapta":F(*SWS[3],-4),"ecran":F(0,14,-2),"ga":F(P.A_X,P.A_U,-2),"gb":F(P.B_X,P.B_U,-2),"st":F(-27.5,-14.5,-8)}),
 p03=dict(pose="fata_jos",parts=PRINT0+CAPS+CAR,a=24,tgt=tuple(F(-14,-20,-8)),lens=125,offs=(0,60,0),cam=(0,310,64),
   pts={"surub":F(-27.5,-14.5,-11),"surub2":F(-6.5,-32.5,-11),"picior":F(SWS[2][0]-3.25,SWS[2][1]-2.2,-11),"sw":F(*SWS[0],-10.6)}),
 p04=dict(pose="sus",parts=PRINT0+CAPS+CAR+AB,cam=(-40,-300,150),tgt=(0,12,40),lens=66,pts=dict(A=F(P.A_X,P.A_U,6),B=F(P.B_X,P.B_U,6),cruce=F(P.DPAD_X,P.BTN_U,3))),
 p05=dict(pose="fata_jos",parts=PRINT0+CAPS+CAR+AB+SCR,a=2,tgt=tuple(F(0,8,-6)),lens=92,offs=(0,60,0),cam=(0,310,64),
   pts={"pini":F(P.KMR_PIN_X,14,-12),"gnd":F(P.KMR_PIN_X,14-19.05,-12),"led":F(P.KMR_PIN_X,14+19.05,-12),"sd":F(0,27,-7.5),"gl1":F(13,37,-5),"gl2":F(16,-9,-5),"A":F(P.A_X,P.A_U,-24),"B":F(P.B_X,P.B_U,-24)}),
 p06=dict(pose="rasturnat",parts=PRINT0+CAPS+CAR+AB+SCR+MIC+MICW,cam=(-25,300,-95),tgt=(0,56,76),lens=90,
   pts=dict(capsula=(0,60,82),placa=(0,45,79),pini=(0,40.8,78),lip=(5,64,84))),
 p07=dict(pose="fata_jos",parts=PRINT0+CAPS+CAR+AB+SCR+MIC+SPK,a=0,tgt=tuple(F(0,0,-8)),lens=50,offs=(0,60,0),cam=(0,310,64),
   pts={"st":F(-P.SPK_X,0,-d0-26),"dr":F(P.SPK_X,0,-d0-26),"surub":F(-P.SPK_X-19,19,-d0-2),"cornite":F(-P.SPK_X+21,0,-d0-9),"cornite2":F(P.SPK_X-21,0,-d0-9)}),
 p08=dict(pose="sus",parts=PRINT0+CAPS+CAR+AB+SCR+MIC+SPK+ESP,cam=(0,265,175),tgt=(0,46,27),lens=74,
   pts=dict(esp=(ex,45,23),usb=(ex,76,zc-1),vin=(ex-12.7,y1-8.9,24),v33=(ex+12.7,y1-8.9,24),pam=(17,54,7),fanta=(-32.6,50,16),fanta2=(32.6,50,16),tava=(-31,66,14))),
 p09=dict(pose="sus",parts=PRINT0+CAPS+CAR+AB+SCR+MIC+SPK+ESP+LMG,cam=(-150,235,105),tgt=(14,48,46),lens=80,
   pts=dict(lm=(20,48,52),raft=(28,48,42),pot=(18,50,60),spuma=(31.5,48,63.2),sp=(33.8,71.5,60))),
 p10=dict(pose="sus",parts=PRINT0+CAP+FEET,cam=(60,330,160),tgt=(0,60,36),lens=52,
   pts=dict(sw=(P.PWR_XZ[0],80,44),dc=(17,80,34),usb=(ex,77,11),surub=(37.5,76,9.5),vent=(0,76,66),picior=(-74,64,-2))),
 p11=dict(pose="sus",parts=PRINT0+CAPS+CAR+AB+SCR+MIC+SPK+ESP+LMG+["spuma_pereti"],cam=(0,330,150),tgt=(0,45,40),lens=62,
   pts=dict(ecran=F(0,10,-6),spkst=F(-60,0,-38),spkdr=F(60,0,-38),esp=(ex,50,24),pam=(17,56,8),lm=(18,50,52),cruce=F(-17,-23,-11),mic=(0,42,79),A=F(P.A_X,P.A_U,-25),B=F(P.B_X,P.B_U,-25))),
 p12=dict(pose="sus",parts=PRINT0+CAPS+CAR+AB+SCR+MIC+SPK+CAP+FEET,cam=(-120,-330,170),tgt=(0,20,42),lens=58,pts=dict(A=F(P.A_X,P.A_U,6),B=F(P.B_X,P.B_U,6),pic=(-74,13,-2))),
 p13=dict(pose="rasturnat",parts=PRINT0+FEET,cam=(-90,-290,-190),tgt=(0,20,30),lens=54,pts=dict(p1=(-74,13,-3),p2=(74,13,-3),p3=(-74,64,-3),p4=(74,64,-3))),
)
lights=[]
for name,s in SHOTS.items():
    if only and name not in only: continue
    M=KM@POSE[s["pose"]].copy() if False else POSE[s["pose"]]@KM
    root.matrix_world=M
    vis=set(s["parts"])
    for g,os_ in PARTS.items():
        for o in os_: o.hide_render=(g not in vis); o.hide_viewport=o.hide_render
    bpy.context.view_layer.update()
    zmin=min((o.matrix_world@Vector(c)).z for g in vis for o in PARTS[g] if o.type=="MESH" for c in o.bound_box)
    table.location.z=zmin-.01
    T=M@Vector(s["tgt"]); C=M@Vector(s["cam"])
    R3=POSE[s["pose"]].to_3x3(); upv=Vector(s.get("upv",(0,0,1)))
    if s["pose"]=="fata_jos":
        a=math.radians(s.get("a",0)); C=T+R3@Vector((0,math.cos(a),math.sin(a)))*32; upv=R3@Vector((0,0,1))
    cam.location=C; cam.data.lens=s["lens"]
    if s.get("norm"): C=T+Vector((0,0,32)); upv=R3@Vector((0,math.sin(P.TILT),math.cos(P.TILT)))
    cam.location=C; zz=(C-T).normalized(); xx=upv.cross(zz).normalized(); yy=zz.cross(xx); cam.rotation_euler=Matrix((xx,yy,zz)).transposed().to_euler()
    for o in lights: bpy.data.objects.remove(o)
    dirv=(C-T).normalized(); side=dirv.cross(Vector((0,0,1))).normalized()
    lights=[area(T+dirv*26+side*18+Vector((0,0,16)),T,(1500 if s['cam'][1]<0 else 2200),10),area(T+dirv*30-side*20+Vector((0,0,6)),T,900,14),area(T+Vector((0,0,40)),T,(350 if s['cam'][1]<0 else 700),20)]
    sc.render.filepath=f"{S}/out/{name}.png"
    bpy.context.view_layer.update()
    js={}
    for k,v in s["pts"].items():
        c=w2c(sc,cam,M@Vector(v)); js[k]=(c.x,1-c.y)
    json.dump(js,open(f"{S}/out/{name}.json","w"))
    bpy.ops.render.render(write_still=True); print("DONE",name,flush=True)
