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
    stars=sum(r.get("stargazers_count",0) for r in repos)
    streak=last_streak(days,today)
    lines=[
        "Live public GitHub data · rolling 365 days unless noted.",
        "",
        "| Contributions | Active days | Last 7 days | Current streak |",
        "| :---: | :---: | :---: | :---: |",
        f"| **{total:,}** | **{active}** | **{week}** | **{streak} days** |",
        "",
        f"**{len(repos)}** public repos · **{stars}** stars earned · **{followers}** followers",
        "",
        f"Contribution breakdown: **{collection.get('totalCommitContributions',0):,}** commits · **{collection.get('totalPullRequestContributions',0):,}** pull requests · **{collection.get('totalIssueContributions',0):,}** issues · **{collection.get('totalPullRequestReviewContributions',0):,}** reviews.",
        "",
        "### Activity signal · last 28 days",
        "",
        "One cell per day, oldest to newest. Weekly groups show contribution totals.",
        "",
        "```text",
    ]
    for i in range(3,-1,-1):
        end=today-dt.timedelta(days=7*i)
        start=end-dt.timedelta(days=6)
        counts=[days.get(start+dt.timedelta(days=j),0) for j in range(7)]
        def char(n): return "·" if n==0 else "░" if n<=2 else "▒" if n<=5 else "▓" if n<=10 else "█"
        lines.append(f"{start:%d %b} – {end:%d %b}    {' '.join(map(char,counts))}    {sum(counts):>3} contributions")
    lines += ["```","","• no activity · ░ 1–2 · ▒ 3–5 · ▓ 6–10 · █ 11+","",
              "### Recent public activity",""]
    rows=event_rows(events)
    if rows:
        lines += ["| Date (UTC) | Activity | Repository |","| :--- | :--- | :--- |",*rows]
    elif events is None:
        lines += ["Public event feed temporarily unavailable. [View GitHub activity](https://github.com/"+USERNAME+"?tab=overview)."]
    else:
        lines += ["No qualifying public events available in the current feed. [View GitHub activity](https://github.com/"+USERNAME+"?tab=overview)."]
    lines += ["","### Recently updated original repositories","","| Repository | Last push | Primary language |","| :--- | :--- | :--- |"]
    for r in originals[:MAX_REPOS]:
        name=r["full_name"]
        lines.append(f"| [{clean(r['name'])}]({repo_link(name)}) | {(r.get('pushed_at') or '—')[:10]} | {clean(r.get('language') or '—')} |")
    if not originals:
        lines.append("| No public original repositories available | — | — |")
    lines += ["","### Language composition","","Across public, original repositories, measured by source bytes.",""]
    size_total=sum(sizes.values())
    if size_total:
        lines+=["| Language | Share |","| :--- | ---: |"]
        for name,count in sizes.most_common(6):
            pct=count/size_total*100
            n=round(pct/5)
            lines.append(f"| {clean(name)} | `{'█'*n}{'░'*(20-n)}` **{pct:.1f}%** |")
        other=sum(sizes.values())-sum(n for _,n in sizes.most_common(6))
        if other: lines.append(f"| Other | **{other/size_total*100:.1f}%** |")
    else: lines.append("No language bytes available.")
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
    content=render(get_profile(token,now.date()),now.date())
    next_content=replace_live(current,content,now.strftime("%Y-%m-%d %H:%M"))
    if next_content!=current:
        README.write_text(next_content,encoding="utf-8")
        print("Native README updated from public GitHub data.")
    else: print("No data changes; nothing to commit.")

if __name__=="__main__": main()
