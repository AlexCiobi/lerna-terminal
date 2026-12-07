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
P=[]
B=[("haos",1920,1088,"Student desk late at night under a single warm desk lamp, tall stacks of thick closed textbooks with plain unmarked spines, one open blank notebook with a pen, a few crumpled paper balls, one white mug of coffee, dark room behind, tired lonely mood, empty chair, cinematic, photorealistic, 35mm, no people, no phone, no electronics, no text")]
if __name__=="__main__":
    only=set(sys.argv[2:]); s0=int(sys.argv[1]) if len(sys.argv)>1 else 1
    for n,w,h,p in P+B:
        if only and n not in only: continue
        for k in range(3):
            run(f"{n}_{s0+k}",p+(S if (n,w,h,p) in P else ""),w,h,s0*100+k*7)
