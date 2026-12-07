import json,sys,time,urllib.request,pathlib
H=pathlib.Path.home(); OUT=H/"lerna/plates"; OUT.mkdir(parents=True,exist_ok=True)
wf0=json.load(open(H/"freefield/apps/z-image/workflow.api.json"))
def post(p,d):
    return json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8188"+p,data=json.dumps(d).encode(),headers={"Content-Type":"application/json"})))
def get(p): return urllib.request.urlopen("http://127.0.0.1:8188"+p).read()
def run(name,prompt,w,h,seed):
    wf=json.loads(json.dumps(wf0))
    for k,n in wf.items():
        i=n["inputs"]
        if k=="57:27": i["text"]=prompt
        if k=="57:13": i["width"],i["height"]=w,h
        if "seed" in i: i["seed"]=seed
    t=time.time(); pid=post("/prompt",{"prompt":wf})["prompt_id"]
    while True:
        hi=json.loads(get("/history/"+pid))
        if pid in hi: break
        time.sleep(1)
    for o in hi[pid]["outputs"].values():
        for im in o.get("images",[]):
            (OUT/f"{name}.png").write_bytes(get(f"/view?filename={im['filename']}&subfolder={im['subfolder']}&type={im['type']}"))
            print("OK",name,round(time.time()-t),flush=True)
S=", out of focus bokeh background photograph, strong lens blur, photorealistic, 85mm f1.8, camera at desk height looking horizontally, no desk surface in foreground, no people, no text, no letters"
P=[
("bg_noapte",1920,1088,"Blurred cozy student bedroom at night, warm desk lamp glow on the left, dark blue window with city lights bokeh on the right, bookshelf"),
("bg_dimineata",1920,1088,"Blurred bright airy white room in the morning, big window on the left with sheer curtains and sunlight, green plant, pale wood furniture"),
("bg_biblioteca",1920,1088,"Blurred old library with tall wooden bookshelves full of books, warm golden lamps, deep brown tones"),
("bg_noptiera",1920,1088,"Blurred calm bedroom at dawn, bed with beige linen and pillows on the right, peach and blue light from a window on the left"),
("bg_clasa",1920,1088,"Blurred modern high school classroom, green chalkboard, rows of wooden desks, big windows on the left with daylight"),
("bg_apus",1920,1088,"Blurred minimalist teenager room at golden hour, orange sunset light rays on a plain warm wall, shelf with books and plant shadows"),
]
B=[
("tex_stejar",1536,1536,"Flat top-down photo of a light oak solid wood desk surface, fine straight horizontal grain, even diffuse lighting, matte finish, very high detail, no objects, no shadows, no edges"),
("tex_nuc",1536,1536,"Flat top-down photo of a dark walnut wood desk surface, fine straight horizontal grain, even diffuse lighting, satin finish, very high detail, no objects, no shadows, no edges"),
("tex_alb",1536,1536,"Flat top-down photo of a white painted wood desk surface, subtle grain, even diffuse lighting, matte finish, very high detail, no objects, no shadows, no edges"),
("poveste_haos",1920,1088,"Dark student desk at 11 pm, messy piles of thick textbooks, crumpled paper, open notebooks with illegible scribbles, half-empty mug, a smartphone face down, single cold lamp, tired mood, nobody present, cinematic, photorealistic, 35mm, no readable text"),
("poveste_ghiozdan",1920,1088,"Open school backpack leaning on a desk chair with thick textbooks and crumpled notes spilling on a wooden floor, evening light, cinematic, photorealistic, no people, no readable text"),
("poveste_birou_gol",1920,1088,"Tidy calm wooden student desk in golden hour sunlight, one closed notebook, a cup of tea, a small plant, large empty space in the middle of the desk, peaceful, cinematic, photorealistic, no people, no electronics, no text"),
]
if __name__=="__main__":
    only=set(sys.argv[2:]); s0=int(sys.argv[1]) if len(sys.argv)>1 else 1
    for n,w,h,p in P+B:
        if only and n not in only: continue
        for k in range(2):
            run(f"{n}_{s0+k}",p+(S if (n,w,h,p) in P else ""),w,h,s0*100+k*7)
