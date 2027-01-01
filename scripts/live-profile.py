#!/usr/bin/env python3
"""Refresh the native Markdown profile with public GitHub data only."""
from __future__ import annotations
import collections
import datetime as dt
import html
import json
import os
from pathlib import Path
import re
import urllib.parse
import urllib.request
import importlib.util

USERNAME = "kshah123919"
README = Path(__file__).resolve().parents[1] / "README.md"
START = "<!-- LIVE-PROFILE:START -->"
END = "<!-- LIVE-PROFILE:END -->"
GRID = "░▒▓█"
MAX_REPOS = 5

def api(url, token, payload=None):
    headers = {"Accept": "application/vnd.github+json", "Authorization": "Bearer " + token,
               "User-Agent": "native-live-profile", "X-GitHub-Api-Version": "2022-11-28"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=json.dumps(payload).encode() if payload is not None else None,
                                     headers=headers)
    with urllib.request.urlopen(request, timeout=40) as response:
        return json.load(response)

def clean(value, limit=100):
    value = " ".join(str(value or "").split())[:limit]
    value = html.escape(value, quote=False)
    value = re.sub(r"([\\|\[\]_*\x60])", r"\\\1", value)
    return value

def repo_link(full_name, suffix=""):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", full_name):
        raise ValueError("Invalid repository identifier")
    return "https://github.com/" + full_name + suffix

def get_profile(token, today):
    start = today - dt.timedelta(days=364)
    query = """query($login:String!, $from:DateTime!, $to:DateTime!) {
      user(login:$login){
        followers{totalCount}
        contributionsCollection(from:$from,to:$to){
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
          totalPullRequestReviewContributions
          contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}
        }
      }
    }"""
    graph = api("https://api.github.com/graphql", token, {"query":query,"variables":{
        "login":USERNAME,"from":start.isoformat()+"T00:00:00Z","to":today.isoformat()+"T23:59:59Z"}})
    if graph.get("errors") or not graph.get("data",{}).get("user"):
        raise RuntimeError("GitHub contribution query failed: " + str(graph.get("errors")))
    user = graph["data"]["user"]
    collection = user["contributionsCollection"]
    days = {dt.date.fromisoformat(d["date"]):d["contributionCount"]
            for week in collection["contributionCalendar"]["weeks"] for d in week["contributionDays"]
            if start.isoformat() <= d["date"] <= today.isoformat()}
    repos = []
    for page in range(1, 21):
        batch = api(f"https://api.github.com/users/{USERNAME}/repos?type=owner&per_page=100&page={page}", token)
        if not isinstance(batch,list):
            raise RuntimeError("Repository list unavailable")
        repos.extend(r for r in batch if not r.get("private") and r.get("owner",{}).get("login","").lower() == USERNAME.lower())
        if len(batch) < 100: break
    originals = [r for r in repos if not r.get("fork") and r.get("name","").lower()!=USERNAME.lower()]
    originals.sort(key=lambda r:r.get("pushed_at") or "", reverse=True)
    sizes = collections.Counter()
    for repo in originals:
        sizes.update(api(f"https://api.github.com/repos/{USERNAME}/{urllib.parse.quote(repo['name'],safe='')}/languages",token))
    # Public events are useful but optional: GitHub may delay their appearance.
    events = None
    try:
        response = api(f"https://api.github.com/users/{USERNAME}/events/public?per_page=50",token)
        if isinstance(response,list): events=response
    except Exception as exc:
        print("Public event feed unavailable:",type(exc).__name__)
    return collection, days, repos, originals, sizes, user["followers"]["totalCount"], events

def last_streak(days, today):
    current = today if days.get(today,0) else today-dt.timedelta(days=1)
    streak=0
    while days.get(current,0)>0:
        streak+=1; current-=dt.timedelta(days=1)
    return streak

def event_rows(events):
    rows=[]; seen=set()
    for event in events or []:
        name=event.get("repo",{}).get("name","")
        if not name or name.lower()==f"{USERNAME}/{USERNAME}".lower(): continue
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",name): continue
        payload=event.get("payload",{})
        kind=event.get("type","")
        detail=""; url=repo_link(name)
        action=payload.get("action","")
        if kind=="PushEvent":
            ref=payload.get("ref","").removeprefix("refs/heads/")
            detail="Pushed code" + (f" to {clean(ref,35)}" if ref else "")
            head=payload.get("head","")
            if re.fullmatch(r"[a-f0-9]{7,40}",head): url=repo_link(name,"/commit/"+head)
            else: url=repo_link(name,"/commits")
        elif kind in {"PullRequestEvent","PullRequestReviewEvent"}:
            pr=payload.get("pull_request") or {}
            number=pr.get("number") or payload.get("number")
            if not isinstance(number,int): continue
            detail=("Reviewed" if kind=="PullRequestReviewEvent" else (clean(action).capitalize() or "Updated"))+f" PR #{number}"
            if pr.get("title"): detail+=" — "+clean(pr["title"],65)
            url=repo_link(name,f"/pull/{number}")
        elif kind=="IssuesEvent":
            issue=payload.get("issue",{})
            number=issue.get("number")
            if not isinstance(number,int): continue
            detail=(clean(action).capitalize() or "Updated")+f" issue #{number}"
            url=repo_link(name,f"/issues/{number}")
        elif kind=="ReleaseEvent":
            detail="Published a release"; url=repo_link(name,"/releases")
        elif kind=="CreateEvent":
            detail="Created "+clean(payload.get("ref_type") or "repository")
        else: continue
        key=(name,detail,url)
        if key in seen: continue
        seen.add(key)
        date=event.get("created_at","")[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",date): continue
        rows.append(f"| {date} | [{detail}]({url}) | [{clean(name)}]({repo_link(name)}) |")
        if len(rows)>=5: break
    return rows

def render(data,today):
    collection,days,repos,originals,sizes,followers,events=data
    total=sum(days.values())
    week=sum(days.get(today-dt.timedelta(days=i),0) for i in range(7))
    active=sum(1 for n in days.values() if n>0)
    streak=last_streak(days,today)
    lines=[
        "**Public GitHub activity · rolling 365 days**",
        "",
        "| Contributions | Active days | PR contributions | Public repositories |",
        "| :---: | :---: | :---: | :---: |",
        f"| **{total:,}** | **{active}** | **{collection.get('totalPullRequestContributions',0):,}** | **{len(repos)}** |",
        "",
        f"{week} contributions in the last 7 days · {streak}-day current streak",
        "",
        "### Recently active projects",
        "",
        "| Repository | Latest push | Primary language |",
        "| :--- | :--- | :--- |",
    ]
    for r in originals[:4]:
        lines.append(f"| [{clean(r['name'])}]({repo_link(r['full_name'])}) | {(r.get('pushed_at') or '—')[:10]} | {clean(r.get('language') or '—')} |")
    if not originals: lines.append("| No public original repositories available | — | — |")
    lines += ["","<details>","<summary>More GitHub activity and language composition</summary>","","### Recent public activity",""]
    rows=event_rows(events)
    if rows:
        lines += ["| Date (UTC) | Activity | Repository |","| :--- | :--- | :--- |",*rows]
    elif events is None:
        lines += ["Public event feed temporarily unavailable. [View GitHub activity](https://github.com/"+USERNAME+"?tab=overview)."]
    else:
        lines += ["No qualifying recent public events. [View GitHub activity](https://github.com/"+USERNAME+"?tab=overview)."]
    size_total=sum(sizes.values())
    lines+=["","### Language composition","","Source bytes in public original repositories.",""]
    if size_total:
        lines += ["| Language | Share |","| :--- | ---: |"]
        for name,count in sizes.most_common(5):
            pct=count/size_total*100
            n=round(pct/5)
            lines.append(f"| {clean(name)} | `{'█'*n}{'░'*(20-n)}` **{pct:.1f}%** |")
        other=size_total-sum(count for _,count in sizes.most_common(5))
        if other: lines.append(f"| Other | **{other/size_total*100:.1f}%** |")
    else: lines.append("No original repository language bytes available.")
    lines+=["","</details>"]
    return "\n".join(lines)+"\n"

def replace_live(current,body,timestamp):
    if current.count(START)!=1 or current.count(END)!=1 or current.index(START)>=current.index(END):
        raise RuntimeError("Expected exactly one ordered LIVE-PROFILE marker pair; refusing to overwrite README.")
    left,tail=current.split(START,1)
    old,right=tail.split(END,1)
    old_content=re.sub(r"\n*<sub>Data changed at .*?</sub>\s*$","",old,flags=re.DOTALL).strip()
    if old_content==body.strip(): return current
    return left+START+"\n"+body+"\n<sub>Data changed at "+timestamp+" UTC · automatically checked every 6 hours.</sub>\n"+END+right

def main():
    token=os.environ.get("GITHUB_TOKEN")
    if not token: raise SystemExit("GITHUB_TOKEN is required")
    now=dt.datetime.now(dt.timezone.utc)
    current=README.read_text(encoding="utf-8")
    data=get_profile(token,now.date())
    content=render(data,now.date())
    mod_path=Path(__file__).with_name("profile-motion.py")
    spec=importlib.util.spec_from_file_location("profile_motion",mod_path)
    motion=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(motion)
    gif_path=README.parent / "assets" / "profile-motion" / "contribution-district.gif"
    motion.gif(data[1],now.date(),gif_path)
    begin="<!-- MOTION:START -->"
    finish="<!-- MOTION:END -->"
    if current.count(begin)!=1 or current.count(finish)!=1:
        raise RuntimeError("Missing motion markers; refusing to rewrite README.")
    before,rest=current.split(begin,1)
    _,after=rest.split(finish,1)
    current_with_motion=before+begin+'\n<img src="./assets/profile-motion/contribution-district.gif" width="100%" alt="Animated isometric district of real GitHub contributions over the last twelve weeks">\n'+finish+after
    next_content=replace_live(current_with_motion,content,now.strftime("%Y-%m-%d %H:%M"))
    if next_content!=current:
        README.write_text(next_content,encoding="utf-8")
        print("Native README updated from public GitHub data.")
    else: print("No data changes; nothing to commit.")

if __name__=="__main__": main()
