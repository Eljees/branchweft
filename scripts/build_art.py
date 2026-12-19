"""Generate sharp README visuals from the demo's actual Flask data."""
from pathlib import Path
from html import escape
import json
import re

ROOT = Path(__file__).resolve().parents[1]
html = (ROOT / "docs/index.html").read_text(encoding="utf-8")
data = json.loads(re.search(r'<script type="application/json" id="branchweft-data">(.*?)</script>', html, re.S)[1])
flask = data["reports"][0]
summary = flask["summary"]
paths = [f for f in flask["files"] if not f["net"]]
if not paths:
    raise SystemExit("Flask preview requires a real history-only path")
name = paths[0]["path"]
commits = {c["sha"]: c for c in flask["commits"]}
metrics = [
    ("FINAL DIFF",summary["net_files"],"paths changed at head","#82e7df"),
    ("HISTORY ONLY",summary["history_only"],"absent from final diff","#bbadff"),
    ("TOUCHED PATHS",summary["touched_files"],"seen in scanned commits","#f2f1fb"),
    ("COMMIT RANGE",summary["commits"],"first-parent commits","#f2f1fb"),
]


def rect(x,y,w,h,fill,r=0,stroke=None):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"'+(f' stroke="{stroke}"' if stroke else '')+'/>'


def text(x,y,value,sz=16,color="#f2f1fb",weight=500,mono=False,space=0):
    family="ui-monospace,SFMono-Regular,Consolas,monospace" if mono else "Inter,system-ui,Arial,sans-serif"
    return f'<text x="{x}" y="{y}" font-family="{family}" font-size="{sz}" font-weight="{weight}" fill="{color}" letter-spacing="{space}">{escape(str(value))}</text>'


def dot(x,y,color,r=4):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>'


def chrome(width,title):
    out=rect(0,0,width,34,"#191b26",12)+rect(0,25,width,9,"#191b26")
    out+=dot(17,17,"#ef8f9f")+dot(31,17,"#eec28a")+dot(45,17,"#8dd8bd")
    return out+text(63,21,title,11,"#adb1ca",600,True)


def mark(x,y,size):
    return f'<g transform="translate({x} {y}) scale({size/64})"><rect x="1" y="1" width="62" height="62" rx="17" fill="#151724" stroke="#383953" stroke-width="2"/><path d="M14 20h11c5.5 0 8.5 2 12.5 8l5 8c3 4.5 5 6 8 6" fill="none" stroke="#aa99ff" stroke-width="6" stroke-linecap="round"/><path d="M14 44h11c5.5 0 8.5-2 12.5-8l5-8c3-4.5 5-6 8-6" fill="none" stroke="#151724" stroke-width="11" stroke-linecap="round"/><path d="M14 44h11c5.5 0 8.5-2 12.5-8l5-8c3-4.5 5-6 8-6" fill="none" stroke="#75e8e3" stroke-width="6" stroke-linecap="round"/></g>'


def report():
    out=rect(0,0,900,560,"#11121a",13,"#37364c")+chrome(900,"branchweft.html")
    out+=mark(22,45,31)+text(62,66,"Branchweft",16,weight=750)
    out+=rect(736,49,73,25,"#191b26",6,"#303345")+text(747,66,"Flask  ⌄",12)
    out+=rect(816,49,62,25,"#191b26",6,"#303345")+text(826,66,"Light mode",9,"#adb1ca")
    out+=rect(0,86,900,1,"#303345")
    out+=text(22,112,"GIT CHANGE EXPLORER",10,"#9298b6",650,True,1.3)
    out+=text(22,145,"Flask",37,weight=780,space=-1.5)+text(22,165,"What landed, and what moved along the way.",13,"#adb1ca")
    out+=text(690,148,"3.1.1  →  3.1.3",15,"#adb1ca",550,True)
    for i,(label,num,cap,c) in enumerate(metrics):
        x=22+i*216
        out+=rect(x,186,204,69,"#191b26",10,"#303345")
        out+=text(x+12,202,label,9,"#adb1ca",660,True,1.05)+text(x+12,230,num,28,c,750,space=-.8)+text(x+12,245,cap,10,"#adb1ca")
    out+=rect(22,265,852,112,"#191b26",10,"#303345")
    out+=text(35,288,"Commit lane",16,weight=730)+text(35,304,"Select a commit to filter the file explorer.",10,"#adb1ca")
    out+=dot(651,283,"#368982")+text(662,287,"In final diff",10,"#adb1ca")+dot(744,283,"#7664bc")+text(755,287,"History only",10,"#adb1ca")
    valid={r["path"]:bool(r["net"]) for r in flask["files"]}
    peak=max(len(c["files"]) for c in flask["commits"])
    for i,commit in enumerate(flask["commits"]):
        x=35+i*22.9
        final=sum(valid.get(path,True) for path in commit["files"])
        historic=len(commit["files"])-final
        height=max(4,round(len(commit["files"])*39/peak))
        h=max(3,round(height*historic/max(1,final+historic))) if historic else 0
        out+=rect(x,352-height,15,height-h,"#368982",2)
        if h:
            out+=rect(x,352-h,15,h,"#8873df",2)
        if (i+1)%5==0: out+=text(x,366,i+1,8,"#9298b6",500,True)
    out+=rect(22,387,500,148,"#191b26",10,"#303345")
    out+=rect(532,387,342,148,"#191b26",10,"#303345")
    out+=text(35,412,"File explorer",16,weight=720)+text(35,430,f"{len(paths)} history-only paths",11,"#adb1ca")
    out+=rect(35,442,474,34,"#26233d",6)+rect(35,442,2,34,"#bbadff",1)
    out+=text(43,464,name,11,"#f2f1fb",610,True)
    if len(paths)>1:
        out+=text(43,505,paths[1]["path"],11,"#adb1ca",500,True)
    out+=text(545,412,"Path evidence",16,weight=720)+text(545,432,name,11,"#f2f1fb",610,True)
    out+=rect(545,442,92,19,"#302851",4)+text(551,455,"HISTORY ONLY",8,"#bbadff",710,True,.7)
    out+=text(545,475,"Absent from the base-to-head diff.",10,"#adb1ca")
    for j,sha in enumerate(paths[0]["commits"][:2]):
        out+=text(545,495+j*18,sha[:7],10,"#82e7df",600,True)
        subject=commits[sha]["subject"]
        out+=text(596,495+j*18,subject[:35]+("…" if len(subject)>35 else ""),10,"#adb1ca",500)
    return out


def terminal():
    out=rect(0,0,900,560,"#121422",13,"#37364c")+chrome(900,"Terminal · branchweft")
    out+=text(32,88,"$ branchweft --base 3.1.1 --head 3.1.3",23,"#f7f0ff",620,True)
    out+=text(32,155,"BRANCHWEFT",28,"#82e7df",760,True,1)
    out+=text(32,193,"Flask  ·  3.1.1 → 3.1.3",25,"#f2f1fb",550,True)
    out+=text(32,243,f"{summary['commits']} commits  ·  {summary['net_files']} files in final diff",22,"#f2f1fb",550,True)
    out+=text(32,285,f"{summary['history_only']} HISTORY-ONLY PATHS",22,"#bbadff",700,True)
    for j,path in enumerate(paths[:3]):
        out+=text(32,333+j*36,f"{path['touches']:>3}  {path['path']}",19,"#d6d7e9",500,True)
    out+=rect(32,421,835,1,"#303345")
    out+=text(32,469,"Report: branchweft.html",22,"#82e7df",580,True)
    return out


def svg(path,width,height,content,title):
    (ROOT / "assets" / path).write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}"><title>{escape(title)}</title>{content}</svg>\n',encoding="utf-8")


defs="""<defs>
<linearGradient id="base" x2="1" y2="1"><stop stop-color="#eff2ff"/><stop offset="1" stop-color="#b9acf4"/></linearGradient>
<radialGradient id="mint"><stop stop-color="#c2ffec"/><stop offset="1" stop-color="#c2ffec" stop-opacity="0"/></radialGradient>
<radialGradient id="rose"><stop stop-color="#ecdfff"/><stop offset="1" stop-color="#ecdfff" stop-opacity="0"/></radialGradient>
<filter id="soft" x="-25%" y="-30%" width="150%" height="165%"><feDropShadow dx="0" dy="23" stdDeviation="25" flood-color="#2a225b" flood-opacity=".34"/></filter>
<pattern id="grid" width="28" height="28" patternUnits="userSpaceOnUse"><path d="M28 0H0v28" fill="none" stroke="#fff" stroke-opacity=".23"/></pattern>
</defs>"""
body=defs+rect(0,0,1440,900,"url(#base)",38)
body+='<ellipse cx="273" cy="255" rx="540" ry="470" fill="url(#mint)"/><ellipse cx="1160" cy="183" rx="610" ry="430" fill="url(#rose)"/>'
body+=rect(0,0,1440,900,"url(#grid)",38)
body+=mark(116,53,58)+text(190,88,"BRANCHWEFT",21,"#252345",740,True,2.7)
body+=text(116,173,"The diff is only half the story.",63,"#1b1839",790,space=-2.7)
body+=text(119,221,"An offline change explorer for any Git branch.",26,"#484467",550)
body+='<g transform="translate(145 262) scale(1.28)" filter="url(#soft)">'+report()+'</g>'
# Render the lower part on a taller artboard so the whole report remains visible.
svg("hero.svg",1440,1040,body.replace('height="900"','height="1040"'),"Branchweft: Flask’s first-parent history, 47 final paths and two history-only paths")
svg("report-preview.svg",900,560,report(),"The Branchweft Flask report, regenerated from real demo data")
svg("terminal-preview.svg",900,560,terminal(),"Branchweft terminal summary for Flask 3.1.1 to 3.1.3")
