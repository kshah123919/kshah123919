#!/usr/bin/env python3
"""Generate original, GitHub-compatible SVG tiles using GitHub's public APIs.
No dependencies beyond Python 3.11+. Never commits credentials or private repo data.
"""
from __future__ import annotations
import argparse
import base64
import collections
import datetime as dt
import html
import json
import math
import os
from pathlib import Path
import random
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets" / "neon-skyline"
USERNAME = "kshah123919"
NAME = "Krish Shah"
WIDTH = 1160
PALETTE = ["#62e5f3", "#b594ff", "#ff8cce", "#79f3b1", "#f1c473", "#94a8ff"]
PROJECTS = [
    ("Knowledge Vault", "Personal resource library", "React · TypeScript · MERN", "Knowledge-Vault", "#66e9f2"),
    ("Krikbuzz Live", "Live cricket scores & AI commentary", "React · Node.js · WebSocket", "krikbuzz-live", "#bf9bff"),
    ("Dev Dashboard", "Developer activity & productivity", "React · TypeScript", "Dashboard-Project", "#ff9ccd"),
]

def esc(value): return html.escape(str(value), quote=True)
def rect(x,y,w,h,fill,rx=0,stroke=None,sw=1):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"' + (f' stroke="{stroke}" stroke-width="{sw}"' if stroke else '') + '/>'
def text(x,y,value,size=16,color="#dddafa",weight=400,anchor="start",spacing=0):
    return f'<text x="{x}" y="{y}" font-family="Verdana, Geneva, sans-serif" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}" letter-spacing="{spacing}">{esc(value)}</text>'
def line(x1,y1,x2,y2,stroke="#493e74",sw=1,opacity=1):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{sw}" opacity="{opacity}"/>'
def poly(points,fill,stroke=None,opacity=1):
    return '<polygon points="'+' '.join(f'{x:.2f},{y:.2f}' for x,y in points)+f'" fill="{fill}" opacity="{opacity}"'+(f' stroke="{stroke}" stroke-width="0.7"' if stroke else '')+'/>'
def svg(height, body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" role="img">
<defs>
  <linearGradient id="base" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#100c24"/><stop offset="1" stop-color="#21123b"/></linearGradient>
  <linearGradient id="horizon" x1="0" y1="0" x2="1" y2="0"><stop stop-color="#7b66e9"/><stop offset="1" stop-color="#60e9f2"/></linearGradient>
  <radialGradient id="halo"><stop stop-color="#a67fff" stop-opacity=".28"/><stop offset="1" stop-color="#22143c" stop-opacity="0"/></radialGradient>
  <linearGradient id="tower" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#5f438e"/><stop offset="1" stop-color="#231942"/></linearGradient>
  <clipPath id="avatar"><circle cx="111" cy="107" r="63"/></clipPath>
</defs>
{rect(1,1,WIDTH-2,height-2,"url(#base)",22,"#413362")}
{body}
</svg>'''
def write(name,height,body):
    ASSETS.mkdir(parents=True, exist_ok=True)
    (ASSETS / name).write_text(svg(height,body),encoding="utf-8")
def starfield(height, seed=9, xstart=500):
    rng=random.Random(seed)
    return "".join(f'<circle cx="{rng.randrange(xstart,WIDTH-30)}" cy="{rng.randrange(18,height)}" r="{rng.choice([0.5,0.8,1.2,1.7])}" fill="{rng.choice(["#e2dcff","#98e4ff","#c3acff"])}" opacity="{rng.uniform(.25,.76):.2f}"/>' for _ in range(70))
def building(x,y,w,h,depth=8,roof="#69e8f0",wall="#403065",windows=True):
    # An original axonometric extrusion. Front and side are independently lit.
    a=[(x,y),(x+w,y+depth),(x+w,y+depth-h),(x,y-h)]
    b=[(x+w,y+depth),(x+w+depth,y),(x+w+depth,y-h),(x+w,y+depth-h)]
    c=[(x,y-h),(x+w,y+depth-h),(x+w+depth,y-h),(x+depth,y-depth-h)]
    result=poly(a,wall,"#65518e")+poly(b,"#24203f","#4c406d")+poly(c,roof,"#9afaff")
    if windows and h>18 and w>=7:
        for row in range(6,int(h)-4,10):
            for col in range(3,int(w)-2,6):
                wx=x+col; wy=y-h+row+depth*col/w
                result+=rect(round(wx,2),round(wy,2),2.3,3.4,roof,0.5)
    return result
def hero(avatar=None):
    b=starfield(205)+f'<circle cx="950" cy="90" r="150" fill="url(#halo)"/>'
    b+='<circle cx="986" cy="64" r="40" fill="#cdc2ff" opacity=".85"/><circle cx="1001" cy="51" r="38" fill="#23193e"/>'
    rng=random.Random(71)
    for i in range(15):
        h=rng.randint(30,113)
        x=682+i*29
        b+=building(x,203,24,h,8,rng.choice(["#71e7ee","#af93ff","#d58cdd"]), "#35244f")
    b+=rect(27,26,645,154,"#110d24",17,"#3d305e")
    b+='<circle cx="111" cy="107" r="69" fill="#362958" stroke="#91eff3" stroke-width="2"/>'
    if avatar:
        b+=f'<image x="48" y="44" width="126" height="126" xmlns:xlink="http://www.w3.org/1999/xlink" xlink:href="{esc(avatar)}" clip-path="url(#avatar)"/>'
    else:
        b+='<circle cx="111" cy="107" r="63" fill="#231a43"/>'+text(111,120,"KS",37,"#82e9f2",700,"middle")
    b+=text(204,57,"@"+USERNAME,14,"#77e5ef",600,spacing=1)
    b+=text(201,95,NAME,36,"#f8f5ff",700)
    b+=text(203,125,"Full-Stack Developer  ·  Agentic AI Developer",17,"#c7baff",500)
    b+=text(203,151,"Computer Engineering • 2028   /   Open-source contributor",13,"#a49cc3")
    b+=line(35,204,WIDTH-35,204,"#7967b2",1)
    write("hero.svg",230,b)

def date_range(): 
    today=dt.date.today(); return today-dt.timedelta(days=364),today

def city(days=None, demo=False):
    b=starfield(155,42,23)+text(37,38,"AFTER DARK / CONTRIBUTION DISTRICT",13,"#88edf4",700,spacing=1.9)
    b+=text(37,64,"365 days of building",24,"#f6f2ff",700)
    b+=text(1120,41,"DEMO DATA" if demo else ("LIVE ACTIVITY" if days is not None else "WAITING FOR GITHUB"),12,"#b8a6f6",600,"end",1)
    if days is not None:
        counts={dt.date.fromisoformat(d["date"]):d["contributionCount"] for d in days}
        start,end=date_range()
        first_week=start-dt.timedelta(days=(start.weekday()+1)%7)
        n_weeks=(end-first_week).days//7+1
        grid=[]
        # Left-to-right weeks with row depth sloping down/right.
        for week in range(n_weeks):
            for dow in range(7):
                date=first_week+dt.timedelta(days=7*week+dow)
                if date<start or date>end: continue
                grid.append((week,dow,date,counts.get(date,0)))
    else:
        start,end=date_range(); n_weeks=53
        grid=[(w,d,None,0) for w in range(53) for d in range(7)]
    total=sum(d[3] for d in grid)
    max_count=max([d[3] for d in grid]+[1])
    # Draw the street grid from far to near. A square's roof area encodes day; height encodes count.
    X,Y=43,233
    step=18.6; dx=6.2; dy=10
    for w,d,date,n in sorted(grid,key=lambda q:(q[1],q[0])):
        x=X+w*step+d*dx; y=Y+d*dy
        if not n:
            b+=poly([(x,y),(x+12,y+3.5),(x+16,y),(x+4,y-3.5)],"#2e294e","#49416f")
        else:
            h=8+math.log1p(n)/math.log1p(max_count)*117
            ratio=math.log1p(n)/math.log1p(max_count)
            roof="#68e7ec" if ratio>=0.74 else ("#aa9bff" if ratio>=0.43 else "#61518f")
            b+=building(x,y,12,h,4,roof,"#413063")
    # Calendar month labels; positioned independently of decorative artwork
    if days is not None:
        prev=None; last_x=-100
        for i in range(n_weeks):
            monday=first_week+dt.timedelta(days=i*7)
            if monday.month!=prev and i*step<990:
                label_x=X+i*step
                # A partial boundary month can be less than one week long.
                # Skip the first label if the following month would collide.
                if i==0 and (monday+dt.timedelta(days=14)).month!=monday.month:
                    prev=monday.month
                    continue
                if label_x-last_x>=45:
                    b+=text(label_x,321,monday.strftime("%b"),10,"#aaa1c5")
                    last_x=label_x
                prev=monday.month
    b+=line(37,340,1123,340,"#483963")
    b+=text(38,362,"LOW",10,"#b3a9d2",600)
    for i,col in enumerate(["#2e294e","#61518f","#a99aff","#68e7ec"]):
        b+=rect(82+i*20,351,15,12,col,3)
    b+=text(170,362,"HIGH",10,"#b3a9d2",600)
    right="Run the daily update to load your actual calendar" if days is None else f"{total:,} contributions in the last 365 days"
    b+=text(1122,362,right,13,"#d4c7f9",500,"end")
    write("city.svg",385,b)

def stats(info=None,demo=False):
    b=text(37,38,"SIGNALS / GITHUB ACTIVITY",13,"#88edf4",700,spacing=1.9)
    values = [
        ("CONTRIBUTIONS", info.get("contributions","—") if info else "—"),
        ("PUBLIC REPOS", info.get("repos","—") if info else "—"),
        ("STARS EARNED",info.get("stars","—") if info else "—"),
        ("FOLLOWERS",info.get("followers","—") if info else "—"),
    ]
    for i,(label,value) in enumerate(values):
        x=37+i*273
        c=PALETTE[i]
        b+=rect(x,59,260,111,"#17112d",13,"#493967")
        b+=rect(x+15,72,35,3,c,1.5)
        b+=text(x+17,118,f"{value:,}" if isinstance(value,int) else value,31,"#f7f3ff",700)
        b+=text(x+17,145,label,12,c,600,spacing=0.8)
    if demo: b+=text(1122,38,"DEMO DATA",11,"#c5a9ff",600,"end")
    write("stats.svg",190,b)

def languages(items=None,demo=False):
    b=text(37,38,"STACK / LANGUAGE SKYLINE",13,"#88edf4",700,spacing=1.9)
    b+=text(37,63,"Public, original repositories · language bytes",15,"#b5abcf")
    if not items:
        b+=rect(37,86,1086,138,"#16112c",13,"#493967")
        b+=text(580,148,"Language distribution will appear after the first workflow run.",18,"#cfc0ee",500,"middle")
        b+=text(580,180,"No percentages are estimated or fabricated.",13,"#9188af",400,"middle")
    else:
        shown=items[:6]
        total=sum(v for _,v in items)
        remaining=sum(v for _,v in items[6:])
        if remaining: shown=shown[:5]+[("Other",sum(v for _,v in items[5:]))]
        gap=1086/len(shown)
        for i,(name,value) in enumerate(shown):
            x=37+i*gap; pct=100*value/total if total else 0
            c=PALETTE[i]
            h=10+min(1,pct/50)*111
            mid=x+gap/2
            b+=building(mid-22,207,44,h,14,c,"#493669",True)
            label=name if len(name)<=16 else name[:15]+"…"
            b+=text(mid,237,label,14,"#e5ddfb",600,"middle")
            b+=text(mid,257,f"{pct:.1f}%",13,c,600,"middle")
        if demo: b+=text(1122,38,"DEMO DATA",11,"#c5a9ff",600,"end")
    write("languages.svg",279,b)

def projects():
    b=text(37,38,"LANDMARKS / FEATURED WORK",13,"#88edf4",700,spacing=1.9)
    for i,(title,desc,stack,slug,c) in enumerate(PROJECTS):
        x=37+i*367
        b+=rect(x,59,350,130,"#17122c",13,"#544071")
        b+=rect(x+15,75,4,98,c,2)
        b+=text(x+30,98,title,21,"#f6f2ff",700)
        b+=text(x+30,127,desc,13,"#c9bddf")
        b+=text(x+30,157,stack,12,c,600)
    write("projects.svg",210,b)

def request_json(url, token, payload=None):
    headers={"Accept":"application/vnd.github+json","User-Agent":"neon-skyline-profile","Authorization":"Bearer "+token}
    if payload is not None:
        headers["Content-Type"]="application/json"
    req=urllib.request.Request(url,data=json.dumps(payload).encode() if payload is not None else None,headers=headers)
    with urllib.request.urlopen(req,timeout=35) as response:
        return json.load(response)
def get_live(token):
    start,end=date_range()
    query="""query($login:String!, $from:DateTime!, $to:DateTime!){
      user(login:$login){
        followers{totalCount}
        contributionsCollection(from:$from,to:$to){
          contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}
        }
      }
    }"""
    graph=request_json("https://api.github.com/graphql",token,{"query":query,"variables":{"login":USERNAME,"from":start.isoformat()+"T00:00:00Z","to":end.isoformat()+"T23:59:59Z"}})
    if graph.get("errors") or not graph.get("data",{}).get("user"): raise RuntimeError("Could not read public contribution calendar: "+str(graph.get("errors")))
    user=graph["data"]["user"]
    cal=user["contributionsCollection"]["contributionCalendar"]
    days=[day for w in cal["weeks"] for day in w["contributionDays"]]
    repos=[]; page=1
    while True:
        batch=request_json(f"https://api.github.com/users/{USERNAME}/repos?type=owner&per_page=100&page={page}",token)
        if not isinstance(batch,list): raise RuntimeError("Repository response is not a list")
        repos.extend(batch)
        if len(batch)<100: break
        page+=1
    public=[r for r in repos if not r.get("private") and r.get("owner",{}).get("login","").lower()==USERNAME.lower()]
    originals=[r for r in public if not r.get("fork") and r["name"].lower()!=USERNAME.lower()]
    sizes=collections.Counter()
    for r in originals:
        sizes.update(request_json(f"https://api.github.com/repos/{USERNAME}/{r['name']}/languages",token))
    info={"contributions":sum(d["contributionCount"] for d in days if start.isoformat()<=d["date"]<=end.isoformat()),"repos":len(public),"stars":sum(r["stargazers_count"] for r in public),"followers":user["followers"]["totalCount"]}
    # A public avatar is a convenience, not a prerequisite.
    avatar=None
    try:
        profile=request_json(f"https://api.github.com/users/{USERNAME}",token)
        with urllib.request.urlopen(profile["avatar_url"]+("&" if "?" in profile["avatar_url"] else "?")+"s=160",timeout=20) as res:
            media=res.headers.get_content_type()
            raw=res.read(600_000)
        if media in {"image/png","image/jpeg","image/webp","image/gif"}:
            avatar="data:"+media+";base64,"+base64.b64encode(raw).decode()
    except Exception as exc:
        print("Avatar unavailable; using initials:", exc)
    return days,info,sizes.most_common(),avatar
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--placeholder",action="store_true",help="Generate honest initial tiles, with no invented activity.")
    p.add_argument("--demo",action="store_true",help="Generate clearly marked sample tiles for visual testing only.")
    args=p.parse_args()
    if args.placeholder:
        hero(); city(); stats(); languages(); projects()
    elif args.demo:
        rng=random.Random(221)
        start,end=date_range()
        days=[{"date":(start+dt.timedelta(days=i)).isoformat(),"contributionCount": rng.choice([0,0,0,1,2,3,4,5,8,13]) if (i//32)%3!=0 else rng.choice([0,0,0,1,2])} for i in range(365)]
        hero(); city(days,True); stats({"contributions":sum(d["contributionCount"] for d in days),"repos":42,"stars":26,"followers":74},True); languages([("JavaScript",42),("TypeScript",28),("Java",16),("Python",8),("CSS",4),("HTML",2)],True); projects()
    else:
        token=os.environ.get("GITHUB_TOKEN")
        if not token: raise SystemExit("GITHUB_TOKEN is required. Use --placeholder for a local initial build.")
        days,info,items,avatar=get_live(token)
        hero(avatar); city(days); stats(info); languages(items); projects()
    print("Generated:", ", ".join(p.name for p in sorted(ASSETS.glob("*.svg"))))
if __name__=="__main__": main()
