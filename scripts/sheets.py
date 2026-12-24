"""sheets.py OUT_DIR entry ...: each entry's review sheets on one picture (OUT_DIR/all_<entry>.jpg)."""
import glob,sys
from PIL import Image
for n in sys.argv[2:]:
    w=720; ims=[Image.open(f) for f in sorted(glob.glob(f'parts/{n}/output/review/sheet_*.jpg'))]; ims=[i.resize((w,i.height*w//i.width)) for i in ims]
    g=Image.new('RGB',(w*3,ims[0].height*((len(ims)+2)//3)))
    for k,i in enumerate(ims): g.paste(i,(k%3*w,k//3*ims[0].height))
    g.save(f'{sys.argv[1]}/all_{n}.jpg',quality=80)
