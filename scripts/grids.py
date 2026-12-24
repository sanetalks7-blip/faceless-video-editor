"""grids.py out.jpg LABEL:file:start:end ... : 16 time-stamped frames per source (two rows of 8)."""
import io,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image,ImageDraw
out,srcs=sys.argv[1],[a.split(':') for a in sys.argv[2:]]; W,H,C=240,135,8
def fr(j):
    r,i,f,t=j
    b=subprocess.run(['nice','ffmpeg','-nostdin','-v','error','-ss',f'{t:.2f}','-i',f,'-frames:v','1','-vf','scale=480:-2','-f','image2pipe','-c:v','mjpeg','-'],capture_output=True).stdout
    try: im=Image.open(io.BytesIO(b)); im.thumbnail((W,H))
    except Exception: im=None
    return r,i,t,im
jobs=[(r,i,s[1],float(s[2])+i*(float(s[3])-float(s[2]))/(2*C)) for r,s in enumerate(srcs) for i in range(2*C)]
g=Image.new('RGB',(C*W,len(srcs)*2*H)); d=ImageDraw.Draw(g)
with ThreadPoolExecutor(4) as ex:
    for r,i,t,im in ex.map(fr,jobs):
        x,y=(i%C)*W,(r*2+i//C)*H
        if im: g.paste(im,(x+(W-im.width)//2,y))
        d.rectangle((x,y,x+72,y+12),fill=0); d.text((x+2,y),f'{srcs[r][0]} {t:.1f}',fill='yellow')
g.save(out,quality=80)
