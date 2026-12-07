import os,time,random
exec(open(os.path.expanduser("~/lerna/prod.py")).read())
sc.view_settings.exposure=.72
A=dict(a.split("=") for a in argv if "=" in a); sc_=float(A.get("s","1")); SP=int(A.get("spp","256")); sel=A.get("only"); sel=sel.split(",") if sel else None
OUT=HOMEL+"/out/life/"; os.makedirs(OUT,exist_ok=True); PL=HOMEL+"/plates/"
EXTRA=[]
def wipe():
    global EXTRA
    for o in EXTRA: bpy.data.objects.remove(o,do_unlink=True)
    EXTRA=[]
def bx(c,s_,m,rz=0,bev=.05):
    bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1); bmesh.ops.scale(bm,vec=s_,verts=bm.verts)
    me=bpy.data.meshes.new("b"); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new("b",me); sc.collection.objects.link(o)
    o.location=c; o.rotation_euler=(0,0,math.radians(rz)); me.materials.append(m)
    md=o.modifiers.new("bv","BEVEL"); md.width=bev; md.segments=3; EXTRA.append(o); return o
def desk(tex,rough,z,yback=26,x=150,yf=-150,tile=70,tint=None):
    bm=bmesh.new(); uv=bm.loops.layers.uv.new("uv"); bmesh.ops.create_cube(bm,size=1)
    bmesh.ops.scale(bm,vec=(x*2,yback-yf,3),verts=bm.verts); bmesh.ops.translate(bm,vec=(0,(yback+yf)/2,z-1.5),verts=bm.verts)
    for f in bm.faces:
        for lp in f.loops: c=lp.vert.co; lp[uv].uv=(c.x/tile+.37,(c.y+(c.z-z)*.9)/tile+.21)
    me=bpy.data.meshes.new("d"); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new("desk",me); sc.collection.objects.link(o)
    md=o.modifiers.new("bv","BEVEL"); md.width=.35; md.segments=4
    m=mat("deskm",(1,1,1),rough,tex=PL+tex); n=m.node_tree.nodes; l=m.node_tree.links; b=n["Principled BSDF"]
    ti=[q for q in n if q.type=="TEX_IMAGE"][0]
    bw=n.new("ShaderNodeRGBToBW"); l.new(ti.outputs[0],bw.inputs[0]); bu=n.new("ShaderNodeBump"); bu.inputs["Strength"].default_value=.18; bu.inputs["Distance"].default_value=.03
    l.new(bw.outputs[0],bu.inputs["Height"]); l.new(bu.outputs[0],b.inputs["Normal"])
    if tint:
        mx=n.new("ShaderNodeMix"); mx.data_type="RGBA"; mx.blend_type="MULTIPLY"; mx.inputs[0].default_value=1; l.new(ti.outputs[0],mx.inputs[6]); mx.inputs[7].default_value=(*tint,1); l.new(mx.outputs[2],b.inputs["Base Color"])
    me.materials.append(m); EXTRA.append(o); return o
def card(img,dist,strength,up=0,scale=1.08,gamma=1.0):
    """plate behind everything, square to the camera"""
    im=bpy.data.images.load(PL+img); asp=im.size[0]/im.size[1]
    w=dist*cam.data.sensor_width/cam.data.lens*scale; h=w/asp
    bm=bmesh.new(); uv=bm.loops.layers.uv.new("uv")
    f=bm.faces.new([bm.verts.new(p) for p in ((-w/2,-h/2,0),(w/2,-h/2,0),(w/2,h/2,0),(-w/2,h/2,0))])
    for lp,u in zip(f.loops,((0,0),(1,0),(1,1),(0,1))): lp[uv].uv=u
    me=bpy.data.meshes.new("c"); bm.to_mesh(me); bm.free(); o=bpy.data.objects.new("card",me); sc.collection.objects.link(o)
    m=bpy.data.materials.new("cardm"); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links
    n.remove(n["Principled BSDF"]); t_=n.new("ShaderNodeTexImage"); t_.image=im; e=n.new("ShaderNodeEmission"); e.inputs[1].default_value=strength
    g=n.new("ShaderNodeGamma"); g.inputs[1].default_value=gamma; l.new(t_.outputs[0],g.inputs[0]); l.new(g.outputs[0],e.inputs[0]); l.new(e.outputs[0],n["Material Output"].inputs[0]); me.materials.append(m)
    bpy.context.view_layer.update(); mw=cam.matrix_world
    o.matrix_world=mw@Matrix.Translation((0,up,-dist)); o.visible_shadow=False; EXTRA.append(o)
COV=[(.05,.11,.2),(.35,.06,.05),(.1,.2,.14),(.55,.3,.06),(.32,.28,.22)]
PAGE=mat("page",(.82,.78,.68),.8); 
def book(x,y,z,w,d,h,rz,ci):
    m=mat("cov",COV[ci],.45); a=math.radians(rz); R=Matrix.Rotation(a,3,"Z")
    P0=Vector((x,y,z)); bx(P0+Vector((0,0,h-.09)),(w,d,.18),m,rz); bx(P0+Vector((0,0,.09)),(w,d,.18),m,rz)
    bx(P0+Vector((0,0,h/2))+R@Vector((.2,0,0)),(w-.7,d-.6,h-.34),PAGE,rz,.02); bx(P0+Vector((0,0,h/2))+R@Vector((-w/2+.09,0,0)),(.18,d,h),m,rz)
    return z+h
def notebook(x,y,z,rz):
    m=mat("nb",(.86,.84,.78),.75); bx(Vector((x,y,z+.17)),(15,21,.34),m,rz,.06)
    k=mat("nbk",(.03,.03,.035),.4); bx(Vector((x,y,z+.02)),(15.3,21.3,.06),k,rz,.02)
def clr():
    for o in list(sc.objects):
        if o.type=="LIGHT": bpy.data.objects.remove(o)
def L_noapte():
    setworld((.16,.24,.5),.10); area("lamp",(-34,16,34),(0,-2,2),30000,7,7,(1,.66,.34)); area("lamp2",(-30,-26,26),(0,0,3),9000,14,14,(1,.78,.55))
    area("win",(36,30,24),(0,0,3),5000,20,24,(.35,.55,1)); area("f",(20,-40,14),(0,0,3),1700,26,16,(.75,.82,1))
def L_zi():
    setworld((.93,.97,1),.28); area("win",(-44,6,30),(0,0,2),26000,22,26,(1,.97,.92)); area("f",(28,-34,18),(0,0,3),2200,30,24,(1,1,1)); area("b",(20,34,24),(0,0,2),2500,20,14,(.95,.98,1))
def L_bib():
    setworld((.6,.4,.22),.16); area("lamp",(14,24,30),(0,0,3),16000,8,8,(1,.68,.34)); area("k",(-30,-26,30),(0,0,2),17000,14,14,(1,.83,.62)); area("f",(34,-26,10),(0,0,2),2600,24,16,(1,.85,.68))
def L_zori():
    setworld((.62,.7,.9),.4); area("win",(-44,14,26),(0,0,2),22000,20,24,(1,.80,.66)); area("f",(26,-36,20),(0,0,3),5200,28,22,(.78,.86,1)); area("b",(26,30,22),(0,0,2),3000,16,12,(.7,.8,1))
def L_apus():
    setworld((1,.72,.45),.2); area("sun",(-60,-16,30),(0,0,2),60000,5,5,(1,.60,.27)); area("f",(30,-32,14),(0,0,3),4200,28,22,(1,.86,.72)); area("b",(24,34,24),(0,0,2),4000,18,10,(1,.7,.42))
bdz=None
LF=[
 ("01_birou_noaptea","bg_noapte_2.png",.75,14,"tex_stejar_1.png",.42,L_noapte,(-24,13,66,(1.5,3,5.6),70),3.2,"nb"),
 ("02_dimineata","bg_dimineata_2.png",.85,8,"tex_stejar_1.png",.45,L_zi,(24,13,66,(-1,3,5.6),70),3.2,""),
 ("03_biblioteca","biblioteca_2.png",.95,4,"tex_nuc_1.png",.3,L_bib,(-16,12,66,(0,3,5.6),70),2.8,""),
 ("04_noptiera","bg_noptiera_2.png",1.0,12,"tex_stejar_1.png",.45,L_zori,(22,14,62,(0,3,5.2),70),2.8,""),
 ("05_clasa","bg_clasa_1.png",.9,6,"tex_stejar_1.png",.4,L_zi,(-28,13,66,(1,3,5.6),70),2.8,"nb"),
 ("06_apus","bg_apus_2.png",1.0,2,"tex_stejar_1.png",.42,L_apus,(-20,12,66,(1,3,5.6),70),3.2,"nb"),
 ("07_noapte_aproape","bg_noapte_2.png",.75,10,"tex_stejar_1.png",.42,L_noapte,(-38,15,40,(-1,2,4.2),70),2.0,""),
 ("08_birou_alb","bg_dimineata_1.png",.85,8,"tex_alb_1.png",.35,L_zi,(-26,14,60,(0,3,5),70),3.2,""),
]
for n,bg,st,up,tex,ro,LI,cm,fs,prop in LF:
    if sel and not any(n.startswith(x) for x in sel): continue
    if not os.path.exists(PL+tex): print("LIPSA",tex); continue
    t0=time.time(); wipe(); clr(); show(ALL); explode(0); LI(); z=floorz()-.004
    look(*cm[:3],tgt=cm[3],lens=cm[4]); az=rig.rotation_euler[2]
    d=desk(tex,ro,z); d.rotation_euler=(0,0,az*.75)
    R=Matrix.Rotation(az*.75,3,"Z")
    if prop=="books":
        sx=1 if az<0 else -1; p=R@Vector((sx*14,17,0)); zz=book(p.x,p.y,z,13,18,2.2,math.degrees(az)+84,0); zz=book(p.x+.5,p.y,zz,12.5,17.5,1.6,math.degrees(az)+95,4); book(p.x,p.y+.3,zz,12,17,1.8,math.degrees(az)+80,1)
    if prop=="nb":
        p=R@Vector((19,-6,0)); notebook(p.x,p.y,z,math.degrees(az)+18)
    card(bg,190,st,up)
    fp_=K*(FACE@Vector((0,0,0))); dof(fs,fp_)
    render(OUT+n+".png",int(2400*sc_),int(1350*sc_),SP); print("DONE",n,round(time.time()-t0,1),flush=True)
