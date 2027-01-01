#!/usr/bin/env python3
"""Refresh the user's free GitSkins intro card with a customized professional subtitle."""
from pathlib import Path
import re
import urllib.request
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
README=ROOT/"README.md"
DEST=ROOT/"assets/commit-metro/about.svg"
URL="https://www.gitskins.com/api/section/metro-about?username=kshah123919&mode=dark&v=2026-11-11"
LOCAL='<img src="./assets/commit-metro/about.svg" width="100%" alt="About Krish Shah: Full-Stack Developer" />'
BLOCK=re.compile(r'<picture>\s*<source\b[^>]*srcset="https://www\.gitskins\.com/api/section/metro-about\?username=kshah123919[^"]*"[^>]*>\s*<img\b[^>]*src="https://www\.gitskins\.com/api/section/metro-about\?username=kshah123919[^"]*"[^>]*>\s*</picture>',re.S)

def customize(raw):
    if "<!DOCTYPE" in raw.upper() or "<!ENTITY" in raw.upper():
        raise ValueError("Unexpected SVG document type")
    root=ET.fromstring(raw)
    if root.tag!="{http://www.w3.org/2000/svg}svg":
        raise ValueError("Response is not an SVG card")
    if not any("Krish Shah" in (el.text or "") for el in root.iter()):
        raise ValueError("Unexpected profile")
    for el in root.iter():
        name=el.tag.rsplit("}",1)[-1].lower()
        if name in {"script","foreignobject"}:
            raise ValueError("Unexpected active SVG content")
        for key,value in el.attrib.items():
            k=key.rsplit("}",1)[-1].lower()
            if k.startswith("on") or (k=="href" and not value.startswith(("data:image/","#"))):
                raise ValueError("Unexpected active SVG attribute")
    updated=re.sub(r"TypeScript developer\.", "Full-Stack Developer.", raw, flags=re.I)
    if "typescript developer" in updated.lower():
        raise ValueError("Subtitle replacement incomplete")
    ET.fromstring(updated)
    return updated

def main():
    readme=README.read_text(encoding="utf-8")
    if "api/section/metro-map?username=kshah123919" not in readme or not (LOCAL in readme or BLOCK.search(readme)):
        print("Commit Metro is no longer in use; skipping.")
        return
    req=urllib.request.Request(URL,headers={"User-Agent":"GitHub-Profile-Card-Refresh","Accept":"image/svg+xml"})
    with urllib.request.urlopen(req,timeout=45) as response:
        raw=response.read(1_000_001)
    if len(raw)>1_000_000:
        raise ValueError("Card unexpectedly large")
    updated=customize(raw.decode("utf-8"))
    DEST.parent.mkdir(parents=True,exist_ok=True)
    DEST.write_text(updated,encoding="utf-8")
    if LOCAL not in readme:
        readme,n=BLOCK.subn(LOCAL,readme,count=1)
        if n!=1: raise ValueError("Introduction card no longer matches expected structure")
        README.write_text(readme,encoding="utf-8")
    print("Updated the dark Commit Metro introduction card.")

if __name__=="__main__":
    main()
