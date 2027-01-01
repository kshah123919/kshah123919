"""Original animated contribution district. Every plot maps to a real GitHub day."""
import datetime as dt
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W,H=1024,270
BG=(11,16,31)
FG=(238,244,255)
MUTED=(154,168,195)
CYAN=(93,233,231)
VIOLET=(166,145,255)
NAVY=(26,36,61)
FONTS={}

def font(size,bold=False):
    key=(size,bold)
    if key not in FONTS:
        name="DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        try: FONTS[key]=ImageFont.truetype(name,size)
        except OSError: FONTS[key]=ImageFont.load_default(size=size)
    return FONTS[key]
def mix(a,b,t):
    t=max(0,min(1,t))
    return tuple(round(x+(y-x)*t) for x,y in zip(a,b))
def txt(d,xy,s,n=16,color=FG,b=False,anchor=None):
    d.text(xy,str(s),font=font(n,b),fill=color,anchor=anchor)
def iso(d,x,y,w,depth,height,roof,front,side,light,count):
    a=(x,y); b=(x+w,y+depth); c=(x+w+depth,y)
    roof_poly=[(x,y-height),(x+w,y+depth-height),(x+w+depth,y-height),(x+depth,y-depth-height)]
    if count:
        d.polygon([a,b,roof_poly[1],roof_poly[0]],fill=front)
        d.polygon([b,c,roof_poly[2],roof_poly[1]],fill=side)
        # Rows of warm windows, projected onto the front face.
        if height>=17:
            for sy in range(7,round(height)-4,10):
                for sx in range(4,w-2,6):
                    qy=y-height+sy+depth*sx/w
                    brightness=0.48+0.40*light
                    color=mix(front,roof,brightness)
                    d.rounded_rectangle((x+sx,qy,x+sx+2.3,qy+3),radius=0.7,fill=color)
    d.polygon(roof_poly,fill=roof,outline=mix(roof,(205,248,250),0.25 if count else .0))
def gif(days,today,path):
    start=today-dt.timedelta(days=83)
    values=[days.get(start+dt.timedelta(days=i),0) for i in range(84)]
    peak=max(values+[1])
    total=sum(values)
    active=sum(x>0 for x in values)
    frames=[]
    # Animate an illumination sweep and a low-amplitude line of moving light.
    # Building heights are constant, so motion never misrepresents activity.
    for f in range(44):
        im=Image.new("RGB",(W,H),BG)
        d=ImageDraw.Draw(im)
        d.rounded_rectangle((1,1,W-2,H-2),radius=19,fill=BG,outline=(50,64,92),width=2)
        # Subtle horizontal architectural grid.
        for i in range(7):
            y=42+i*30
            d.line((342,y,994,y),fill=(18,25,44),width=1)
        # Identity / data panel.
        d.rounded_rectangle((18,18,321,H-18),radius=14,fill=(16,24,43),outline=(46,60,90))
        d.rounded_rectangle((34,35,40,50),radius=3,fill=CYAN)
        txt(d,(49,34),"CONTRIBUTION DISTRICT",12,CYAN,True)
        txt(d,(34,64),f"{total:,}",43,FG,True)
        txt(d,(36,115),"contributions in 12 weeks",15,MUTED)
        d.line((35,146,304,146),fill=(43,55,79))
        txt(d,(35,160),str(active),26,VIOLET,True)
        txt(d,(91,167),"active days",14,MUTED)
        txt(d,(35,220),"One building = one day",13,MUTED)
        txt(d,(35,239),"Height = contribution count",12,(128,144,176))
        # Calendar plot isometric grid. Chronology goes left to right by week.
        wave=-1.8+f/43*15.4
        scan=round(385+46*wave)
        # A visible illuminated sweep moves across the district behind the buildings.
        if 342<=scan<=994:
            for off in range(-20,21):
                xx=scan+off
                if 342<=xx<=994:
                    strength=0.65*(1-abs(off)/21)**2
                    d.line((xx,26,xx,224),fill=mix(BG,CYAN,strength),width=1)
            d.ellipse((scan-3,20,scan+3,26),fill=CYAN)
        for dow in range(7):
            for week in range(12):
                n=values[week*7+dow]
                x=348+week*46+dow*12
                y=153+dow*10
                if n:
                    height=round(8+113*math.log1p(n)/math.log1p(peak))
                    level=math.log1p(n)/math.log1p(peak)
                    pulse=math.exp(-((week-wave)/1.2)**2)
                    roof=mix(VIOLET,CYAN,level)
                    roof=mix(roof,(215,255,250),.48*pulse)
                    front=mix((37,42,76),(29,81,90),level)
                    front=mix(front,(47,92,111),.45*pulse)
                    side=mix((23,27,54),(22,48,64),level)
                    iso(d,x,y,22,8,height,roof,front,side,pulse,n)
                else:
                    iso(d,x,y,22,8,0,(32,42,65),(32,42,65),(32,42,65),0,0)
        # Animated traveling light is restrained and not a fabricated metric.
        d.line((348,229,979,229),fill=(44,54,83))
        travel=349+int(f/43*629)
        for k in range(30):
            x=travel-k
            if 348<=x<=979:
                d.point((x,229),fill=mix((44,54,83),CYAN,1-k/30))
        if travel<=979:
            d.ellipse((travel-2,227,travel+2,231),fill=CYAN)
        txt(d,(349,240),start.strftime("%d %b"),12,MUTED)
        txt(d,(978,240),today.strftime("%d %b"),12,MUTED,anchor="ra")
        txt(d,(663,240),"OLDER  →  RECENT",11,(110,128,163),anchor="ma")
        frames.append(im)
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    # Use a common palette so GIF deltas compress well and static pixels stay stable.
    sample=Image.new("RGB",(W,H*8))
    for i,index in enumerate(range(0,44,6)):
        sample.paste(frames[index],(0,i*H))
    palette=sample.quantize(colors=128,method=Image.Quantize.MEDIANCUT)
    frames=[im.quantize(palette=palette,dither=Image.Dither.NONE) for im in frames]
    frames[0].save(path,save_all=True,append_images=frames[1:],duration=90,loop=0,optimize=True,disposal=1)
