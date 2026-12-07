from PIL import Image,ImageEnhance,ImageOps,ImageDraw
def T(n,f=lambda m:m,w=None,br=1.25):
    m=Image.open(n+".png").convert("RGBA"); m=m.crop(m.getchannel("A").getbbox()); m=f(m)
    a=m.getchannel("A"); rgb=ImageEnhance.Brightness(m.convert("RGB")).enhance(br); rgb.putalpha(a)
    if w: rgb=rgb.resize((w,int(m.height*w/m.width)),Image.LANCZOS)
    rgb.save("t_"+n+".png"); print(n,rgb.size)
T("sw",w=420,br=1.5);T("jack",w=340,br=1.5);T("spk",lambda m:m.rotate(180),w=420,br=1.4);T("lm",lambda m:ImageOps.flip(m),w=760,br=1.5)
p=Image.open("PAM8610-Pinout.jpg").convert("RGB").resize((1500,1000),Image.LANCZOS).crop((485,60,1234,953)); p.save("t_pam.png"); print(p.size)
ims=[Image.open("t_"+n+".png").convert("RGBA") for n in("sw","jack","spk","lm")]
W=Image.new("RGB",(2000,520),(236,228,214)); x=10
for m in ims: W.paste(m,(x,10),m); print(x); x+=m.width+20
W.save("tr.png")
