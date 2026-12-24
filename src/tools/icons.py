import sys
from PIL import Image, ImageDraw, ImageFont
out=sys.argv[1]
for s in (180,192,512):
    im=Image.new("RGB",(s,s),"#003c71"); d=ImageDraw.Draw(im)
    for i in range(s):
        c=tuple(int(a+(b-a)*i/s) for a,b in zip((0,104,181),(0,60,113))); d.line([(0,i),(s,i)],fill=c)
    try: f=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",int(s*.3))
    except: f=ImageFont.load_default()
    t="INTC"; w=d.textlength(t,font=f); d.text(((s-w)/2,s*.22),t,font=f,fill="white")
    pts=[(s*.18,s*.78),(s*.36,s*.66),(s*.52,s*.72),(s*.68,s*.58),(s*.82,s*.62)]
    d.line(pts,fill="#3ddc84",width=max(3,s//28),joint="curve")
    im.save(f"{out}/icon-{s}.png")
