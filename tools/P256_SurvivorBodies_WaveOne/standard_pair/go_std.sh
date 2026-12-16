B="$LOCALAPPDATA/Programs/blender-5.3.0-windows-x64/blender.exe"
python std.py || exit 1
for s in cut_std.py male_low.py; do "$B" -b --factory-startup --python-exit-code 1 --python $s 2>&1 | grep -E "^iters|^male|Error|Trace|File \""; done
for k in smooth low; do "$B" -b --factory-startup --python-exit-code 1 --python pair_std.py -- $k 2>&1 | grep -E "Error|Trace|File \""; done
python - <<'P'
from PIL import Image, ImageDraw
W,H=1000,1100
c=Image.new("RGB",(W*3+12,H*2+6),(10,10,10)); d=ImageDraw.Draw(c)
for r,(k,label) in enumerate((("smooth","A  smooth finish"),("low","B  faceted low-poly"))):
    for i,n in enumerate(("front","quarter","side")):
        c.paste(Image.open("%s_%s.png"%(k,n)).convert("RGB"),(i*(W+6),r*(H+6)))
    d.text((14,r*(H+6)+10),label,fill=(0,0,0),font_size=40)
c.save("standard.png")
P
