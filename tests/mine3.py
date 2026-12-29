"""Third source: a local function N is deleted from file P and P now imports N from a place that already had it at the base commit."""
import subprocess, sys, re, json, pickle
from collections import defaultdict
repo=sys.argv[1]; S=pickle.load(open(f"scan_{repo}.pkl","rb")); base=S["base"]
defs=defaultdict(list)
for f in S["files"]:
    for s in f["syms"]:
        if s["exported"] and s["kind"]!="method": defs[s["name"]].append((f["path"],s["line"],s["end"],s["kind"]))
DEF=re.compile(r"^(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function\*?\s+([\w$]+)|(?:const|let)\s+([\w$]+)\s*(?::[^=]+)?=\s*(?:async\s*)?(?:<[^>]*>\s*)?(?:\(|function|\w+\s*=>)|def\s+(\w+)|func\s+(\w+)|class\s+(\w+))")
p=subprocess.Popen(["git","-C","/home/claude/repos/"+repo,"log","-p","-U0","--no-merges","--no-color","-M","--format=\x01%H\t%cs\t%s","--diff-filter=MRAD",f"{base}..HEAD","--","*.ts","*.tsx","*.js","*.jsx","*.py","*.go",":!*vendor/*"],stdout=subprocess.PIPE,bufsize=1<<20)
out=[]; cur=None
def flush(c):
    if not c or c["n"]>10000: return
    for path,(rm,ad,impl) in c["f"].items():
        for n in rm:
            if n in ad or len(n)<4 or n not in defs: continue
            il=[l for l in impl if re.search(r"\b"+re.escape(n)+r"\b",l)]
            if not il: continue
            others=[d for d in defs[n] if d[0]!=path]
            if not others: continue
            if any(n in a2 for p2,(r2,a2,i2) in c["f"].items() if p2!=path): continue   # defined anew elsewhere in the same commit: a move
            if rm[n]<4: continue
            out.append(dict(repo=repo,sha=c["sha"],date=c["date"],subject=c["subj"],F=n,F_file=path,F_len=rm[n],G=n,G_locs=others[:8],nG=len(others),imp=il[0].strip()[:200]))
f=None; lastdef=None
for raw in p.stdout:
    l=raw.decode("utf8","replace").rstrip("\n")
    if l[:1]=="\x01": flush(cur); a=l[1:].split("\t",2); cur=dict(sha=a[0],date=a[1],subj=a[2] if len(a)>2 else "",f={},n=0); f=None
    elif l.startswith("--- "): f=l[6:] if l.startswith("--- a/") else None; lastdef=None
    elif l.startswith("+++ b/"): f=l[6:]; cur["f"].setdefault(f,({},set(),[]))
    elif l.startswith("@@"): lastdef=None; inimp=[]
    elif f and l[:1] in"-+" and l[:3] not in("---","+++") and f in cur["f"]:
        cur["n"]+=1; t=l[1:]; m=DEF.match(t); n=next((g for g in m.groups() if g),None) if m else None; rm,ad,impl=cur["f"][f]
        if l[0]=="-":
            if n: rm[n]=1; lastdef=n
            elif lastdef: rm[lastdef]+=1
        else:
            if n: ad.add(n)
            if re.search(r"\bimport\b|\bfrom\b|^\s+[\w$]+( as [\w$]+)?,$",t): impl.append(t)
flush(cur); json.dump(out,open(f"same_{repo}.json","w")); print(repo,len(out))
for c in out: print("  ",c["sha"][:7],"|",c["subject"][:70],"|",c["F"],c["F_len"],"x%d"%c["nG"],"|",c["F_file"][-60:],"=>",c["G_locs"][0][0][-60:],"|",c["imp"][:90])
