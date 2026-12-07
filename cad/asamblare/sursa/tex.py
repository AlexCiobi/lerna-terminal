import sys, numpy as np
from PIL import Image, ImageOps, ImageDraw, ImageFilter
A,S=sys.argv[1:3]
def L(n): return ImageOps.exif_transpose(Image.open(f"{A}/{n}.jpg")).convert("RGB")
def persp(im, quad, size):   # quad TL TR BR BL in source px -> size
    w,h=size; dst=[(0,0),(w,0),(w,h),(0,h)]
    M=[];b=[]
    for (X,Y),(x,y) in zip(dst,quad):
        M.append([X,Y,1,0,0,0,-x*X,-x*Y]); b.append(x)
        M.append([0,0,0,X,Y,1,-y*X,-y*Y]); b.append(y)
    c=np.linalg.solve(np.array(M,float),np.array(b,float))
    return im.transform(size,Image.PERSPECTIVE,tuple(c),Image.BICUBIC)
k=Image.open(f"{S}/foto/kmrback.png").convert("RGB")
t=persp(k,[(82,132),(880,50),(970,795),(136,882)],(1200,1060))
t=Image.eval(t,lambda v:min(255,int(v*1.25)))
t.save(f"{S}/tex/kmr.png")
# magnet disc
m=Image.open(f"{S}/foto/spk.png").convert("RGB")
d=m.crop((250,155,668,560)).resize((512,512)); d.save(f"{S}/tex/magnet.png")
# wood: top part of IMG_8369, mirrored into a tile
w=L("IMG_8369").crop((0,60,1050,530))
w=Image.eval(w,lambda v:min(255,int(v*1.15)))
W,H=w.size; tile=Image.new("RGB",(W*2,H*2))
tile.paste(w,(0,0)); tile.paste(ImageOps.mirror(w),(W,0)); tile.paste(ImageOps.flip(w),(0,H)); tile.paste(ImageOps.flip(ImageOps.mirror(w)),(W,H))
tile.save(f"{S}/tex/wood.png")
# LM2596 rectified from his photo (43 x 21)
lm=L("t_IMG_8350").resize((2000,int(2000*500/375)),Image.LANCZOS)
lm.crop((300,1100,1600,2400)).save(f"{S}/tex/lmraw.png")
