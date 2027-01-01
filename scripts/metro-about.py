#!/usr/bin/env python3
"""Refresh the user's exported Commit Metro map, intro and project cards."""
from pathlib import Path
import re
import urllib.request
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
README=ROOT/"README.md"
OUT=ROOT/"assets/commit-metro"
BASE="https://www.gitskins.com/api/section/"
QUERY="?username=kshah123919&mode=dark&v=2026-11-11"
ABOUT_LOCAL='<img src="./assets/commit-metro/about.svg" width="100%" alt="About Krish Shah: Full-Stack Developer" />'
MAP_LOCAL='<img src="./assets/commit-metro/map.svg" width="100%" alt="Krish Shah’s animated repository metro map, one line per language" />'

def block(section):
    url=re.escape(BASE+section+"?username=kshah123919")
    return re.compile(r'<picture>\s*<source\b[^>]*srcset="'+url+r'[^"]*"[^>]*>\s*<img\b[^>]*src="'+url+r'[^"]*"[^>]*>\s*</picture>',re.S)

def fetch(section, extra_query=""):
    req=urllib.request.Request(BASE+section+QUERY+extra_query,headers={"User-Agent":"GitHub-Profile-Card-Refresh","Accept":"image/svg+xml"})
    with urllib.request.urlopen(req,timeout=45) as response:
        raw=response.read(2_000_001)
    if len(raw)>2_000_000:
        raise ValueError("Card unexpectedly large")
    return raw.decode("utf-8")

def validate(raw):
    if "<!DOCTYPE" in raw.upper() or "<!ENTITY" in raw.upper():
        raise ValueError("Unexpected SVG document type")
    root=ET.fromstring(raw)
    if root.tag!="{http://www.w3.org/2000/svg}svg":
        raise ValueError("Response is not an SVG card")
    for el in root.iter():
        name=el.tag.rsplit("}",1)[-1].lower()
        if name in {"script","foreignobject"}:
            raise ValueError("Unexpected active SVG content")
        for key,value in el.attrib.items():
            k=key.rsplit("}",1)[-1].lower()
            if k.startswith("on") or (k=="href" and not value.startswith(("data:image/","#"))):
                raise ValueError("Unexpected active SVG attribute")
    return root

def customize_about(raw):
    root=validate(raw)
    if not any("Krish Shah" in (el.text or "") for el in root.iter()):
        raise ValueError("Unexpected profile")
    updated=re.sub(r"TypeScript developer\.", "Full-Stack Developer.", raw, flags=re.I)
    updated=re.sub(r"\s*Working on krikbuzz-live right now\.", "", updated, flags=re.I)
    if "typescript developer" in updated.lower():
        raise ValueError("Subtitle replacement incomplete")
    validate(updated)
    return updated

def customize_map(raw):
    root=validate(raw)
    if "kshah123919" not in raw.lower():
        raise ValueError("Unexpected map profile")
    # Insert a real SVG rectangle behind the original artwork. Do not reserialize
    # or recreate the SVG: its routes, train animation, station labels and
    # embedded avatar remain exactly as returned by the template.
    viewbox=root.attrib.get("viewBox","").replace(","," ").split()
    if len(viewbox)==4:
        x,y,w,h=map(float,viewbox)
        if w<=0 or h<=0: raise ValueError("Invalid SVG viewBox")
        dimensions=f'x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}"'
    else:
        dimensions='x="0" y="0" width="100%" height="100%"'
    background=f'<rect id="commit-metro-dark-background" {dimensions} rx="16" fill="#11161d"/>'
    start=re.search(r'<svg(?:\s[^>]*?)?>',raw,re.S)
    if not start: raise ValueError("Could not locate SVG root")
    updated=raw[:start.end()]+background+raw[start.end():]
    validate(updated)
    return updated

# These two project statuses were supplied by the profile owner.
PROJECTS = (
    ("Dashboard-Project", 0, "dashboard.svg"),
    ("Knowledge-Vault", 1, "knowledge-vault.svg"),
)

def customize_project(raw, repo):
    root=validate(raw)
    if repo.lower() not in raw.lower():
        raise ValueError("Unexpected project card: "+repo)
    # Replace only the default status, preserving artwork and live statistics.
    updated,n=re.subn(r"A project in progress\.", "Deployed", raw, flags=re.I)
    if n!=1:
        raise ValueError("Expected exactly one default status on "+repo)
    validate(updated)
    return updated

def project_block(repo, index):
    url=re.escape(BASE+"metro-card?username=kshah123919&i="+str(index)+"&r="+repo)
    return re.compile(r'<picture>\s*<source\b[^>]*srcset="'+url+r'[^"]*"[^>]*>\s*<img\b[^>]*src="'+url+r'[^"]*"[^>]*>\s*</picture>',re.S)

def main():
    readme=README.read_text(encoding="utf-8")
    map_block=block("metro-map")
    about_block=block("metro-about")
    if not (MAP_LOCAL in readme or map_block.search(readme)):
        print("Commit Metro is no longer in use; skipping.")
        return
    if not (ABOUT_LOCAL in readme or about_block.search(readme)):
        print("The intro card is no longer in use; skipping.")
        return
    # Prepare the refreshed assets before writing anything, updating only
    # the expected card references in the README.
    about=customize_about(fetch("metro-about"))
    metro=customize_map(fetch("metro-map"))
    if MAP_LOCAL not in readme:
        readme,n=map_block.subn(MAP_LOCAL,readme,count=1)
        if n!=1: raise ValueError("Map block no longer matches")
    if ABOUT_LOCAL not in readme:
        readme,n=about_block.subn(ABOUT_LOCAL,readme,count=1)
        if n!=1: raise ValueError("Intro block no longer matches")
    project_cards={}
    for repo,index,filename in PROJECTS:
        local=f'<img src="./assets/commit-metro/{filename}" width="49%" alt="{repo}: Deployed" />'
        pattern=project_block(repo,index)
        if local not in readme and not pattern.search(readme):
            raise ValueError("Project card no longer matches: "+repo)
        project_cards[filename]=customize_project(fetch("metro-card", f"&i={index}&r={repo}"), repo)
        if local not in readme:
            readme,n=pattern.subn(local,readme,count=1)
            if n!=1: raise ValueError("Project card replacement failed: "+repo)
    OUT.mkdir(parents=True,exist_ok=True)
    for filename,svg in project_cards.items():
        (OUT/filename).write_text(svg,encoding="utf-8")
    (OUT/"about.svg").write_text(about,encoding="utf-8")
    (OUT/"map.svg").write_text(metro,encoding="utf-8")
    README.write_text(readme,encoding="utf-8")
    print("Updated customized Commit Metro map, intro and deployed project cards.")

if __name__=="__main__":
    main()
