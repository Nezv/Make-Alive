"""Assemble the Wave 2 review sheets from the Blender captures and read-only references."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[4]
GATE = ROOT/'library/gated/characters/body_wave2'
REF = ROOT/'library/reference'
NAMES = ('Female','Male','Zombie')
COLORS = ('#6ad1c2','#ff9961','#c3cf88')
FONT = Path('C:/Windows/Fonts')


def font(name,size):
    return ImageFont.truetype(str(FONT/(name+'.ttf')),size)


def sheet(name,title,subtitle,rows,width=490):
    n = len(rows[0])
    margin,gap = 34,12
    w = n*width+(n-1)*gap+2*margin
    heights = (630,490) if name=='lineup' else (600,600) if name=='unreal' else (565,565)
    h = sum(heights)+238
    page = Image.new('RGB',(w,h),'#15191d')
    draw = ImageDraw.Draw(page)
    draw.text((margin,22),'MAKE ALIVE     /     '+title,font=font('segoeuib',32),fill='#f1eee7')
    draw.text((margin,72),subtitle,font=font('segoeui',21),fill='#c1c7ce')
    for j,row in enumerate(rows):
        y = 120+(heights[0]+48)*j
        for i,(file,label,color) in enumerate(row):
            x = margin+i*(width+gap)
            box = (width,heights[j])
            im = Image.open(file).convert('RGB')
            draw.rectangle((x,y,x+width-1,y+box[1]-1),fill=im.getpixel((0,0)))
            im = ImageOps.contain(im,box,method=Image.Resampling.LANCZOS)
            page.paste(im,(x+(width-im.width)//2,y+(box[1]-im.height)//2))
            draw.text((x+3,y+box[1]+6),label,fill=color,font=font('segoeuib',18))
    page.save(GATE/(name+'_'+str(n)+'x2.png'))


def row(shot):
    return [(GATE/(t+'_'+shot+'.png'),t+'   /   '+shot,col) for t,col in zip(NAMES,COLORS)]


sheet('lineup','BODY STUDIES    02','Blender masters     /     Posed silhouettes and facial detail     /     Painted base layers',[row('pose'),row('face')])
sheet('turns','NEUTRAL POSE','Blender masters     /     Front and rear three-quarter views     /     Common camera scale',[row('front'),row('back')])
refs = ['female_1.jpg','female_2.jpg','body_male_proportions_3.jpeg','body_zombie.jpg']
sheet('reference','ART DIRECTION','Supplied references above     /     Wave 2 Blender studies below',[
    [(REF/('ref_'+r),'Reference   /   '+label,'#d6d5d0') for r,label in zip(refs,['Female 01','Female 02','Male','Zombie'])],
    [row('face')[0],row('pose')[0],row('front')[1],row('pose')[2]]],415)
if (GATE/'unreal_joints.json').exists():
    sheet('unreal','UNREAL ENGINE    /    WAVE 2','Imported skeletal meshes     /     LOD0     /     Neutral pose',[
        [(GATE/('UE_'+t+'_'+shot+'.png'),t+'   /   '+shot,color) for t,color in zip(NAMES,COLORS)]
        for shot in ('front','face')],480)

