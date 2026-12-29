import subprocess, sys, re, json, pickle, difflib
from collections import defaultdict
repo=sys.argv[1]; S=pickle.load(open(f"scan_{repo}.pkl","rb")); base=S["base"]
defs=defaultdict(list)
for f in S["files"]:
    for s in f["syms"]:
        if s["kind"] in("function","method","class","value_fn"): defs[s["name"]].append((f["path"],s["line"],s["end"],s["kind"],s["parent"],s["exported"],f["is_test"]))
DEF=re.compile(r"^\s*(?:export\s+)?(?:default\s+)?(?:(?:public|private|protected|static|final|async|abstract|readonly|override)\s+)*(?:function\*?\s+([\w$]+)|(?:const|let)\s+([\w$]+)\s*(?::[^=]+)?=\s*(?:async\s*)?(?:<[^>]*>\s*)?(?:\(|function|\w+\s*=>)|def\s+(\w+)|func\s+(?:\([^)]*\)\s*)?(\w+)|class\s+(\w+))")
JDEF=re.compile(r"^\s*(?:(?:public|private|protected|static|final|abstract|synchronized)\s+)+(?:<[^>]*>\s*)?[\w<>\[\], .?]+\s(\w+)\s*\([^;]*$")
METH=re.compile(r"^\s+(?:(?:public|private|protected|static|async|override|readonly)\s+)*#?([\w$]+)\s*(?:<[^>]*>)?\([^;]*\)\s*(?::[^;={]+)?\{\s*$")
KW={"if","for","while","switch","catch","return","function","with"}
def defname(t,f):
    m=JDEF.match(t) if f.endswith(".java") else DEF.match(t)
    if m: return next((g for g in m.groups() if g),None)
    if f and f[-3:] not in(".go",".py"):
        m=METH.match(t)
        if m and m.group(1) not in KW: return m.group(1)
BUILTIN={"append","sort","filter","find","push","join","parse","stringify","keys","values","entries","from","test","expect","render","describe","String","Number","Boolean","Error","assert","print","format","split","replace","close","Fatal","Fatalf","Errorf","Error","copy","equals","isEqual","assertEqual","open","call","then","clear","concat","slice","includes","some","every","reduce","apply","bind","create","update","delete","read","write","string","byte","list","dict","sorted","index","match","search","compile","strip","lower","upper","encode","decode","items","assertEquals","toList","collect","stream","fetch","send","setState","useMemo","useCallback","useState","useEffect","useRef","mock","spyOn","fn","waitFor","Sprintf","Name","Sprint","Join","Contains","Equal","NoError","Require","Len","True","False","exit","exists","count","first","last","save","load","init","start","stop","reset","select","insert","execute","query","build","wait","done","pick","omit","isEmpty","trim","clone","merge","flatten","validate","process","refresh"}
CALL=re.compile(r"([\w$]+)\s*(?:<[^<>()]*>)?\(|<([A-Z]\w+)")
p=subprocess.Popen(["git","-C","/home/claude/repos/"+repo,"log","-p","-U0","--no-merges","--no-color","-M","--format=\x01%H\t%cs\t%s","--diff-filter=MRD",f"{base}..HEAD","--","*.ts","*.tsx","*.js","*.jsx","*.go","*.py","*.java",":!*vendor/*"],stdout=subprocess.PIPE,bufsize=1<<20)
out=[]; ncom=0; cur=None
def flush(c):
    if not c or c["big"]>8000 or len(c["files"])>60: return
    dn=[n for n in c["rd"]-c["ad"] if len(n)>2]
    if not dn or len(dn)>25: return
    dn=set(dn)
    for path,hs in c["files"].items():
        rmall=" ".join(l for h in hs for l in h[0]); 
        adall=[l for h in hs for l in h[1]]
        for rl,al in hs:
            if len(al)>25: continue
            rc=[(l,{a or b for a,b in CALL.findall(l)}) for l in rl if not defname(l,path)]
            hit={f for _,k in rc for f in k if f in dn}
            if not hit: continue
            for l in al:
                if defname(l,path) and "=" not in l: continue
                for a,b in CALL.findall(l):
                    G=a or b
                    if G in dn or len(G)<4 or G in BUILTIN or G in c["ad"] or G not in defs: continue
                    if re.search(r"\b"+re.escape(G)+r"\b",rmall): continue
                    for F in hit:
                        Fd=[d for d in defs[F] if d[2]-d[1]>=3 and d[0] in c["files"]]
                        if Fd and any(d[0]==Fd[0][0] for d in defs[G]): continue
                        if not Fd: Fd=[None]
                        r0=max((x for x,k in rc if F in k),key=lambda x:difflib.SequenceMatcher(None,x.replace(F,""),l.replace(G,"")).ratio())
                        sim=difflib.SequenceMatcher(None,r0.replace(F,"").strip(),l.replace(G,"").strip()).ratio()
                        if sim<0.4: continue
                        imp=[x.strip() for x in adall if re.search(r"\b"+re.escape(G)+r"\b",x) and ("import" in x or "from" in x or re.match(r"\s*"+re.escape(G)+r",?$",x))]
                        out.append(dict(repo=repo,sha=c["sha"],date=c["date"],subject=c["subj"],F=F,F_loc=Fd[0],G=G,G_locs=defs[G][:8],nG=len(defs[G]),call_file=path,removed=r0.strip()[:200],added=l.strip()[:200],sim=round(sim,2),imp=imp[:1]))
for raw in p.stdout:
    l=raw.decode("utf8","replace").rstrip("\n")
    if l[:1]=="\x01":
        flush(cur); ncom+=1; a=l[1:].split("\t",2); cur=dict(sha=a[0],date=a[1],subj=a[2] if len(a)>2 else "",rd=set(),ad=set(),files={},big=0); f=None
    elif l.startswith("--- a/"): f=l[6:]; cur["files"].setdefault(f,[])
    elif l.startswith("@@") and f: cur["files"][f].append(([],[]))
    elif l[:1] in"-+" and l[:3] not in("---","+++") and f and cur["files"][f]:
        cur["big"]+=1
        if cur["big"]>8000: continue
        t=l[1:]; n=defname(t,f)
        if l[0]=="-": cur["files"][f][-1][0].append(t); n and cur["rd"].add(n)
        else: cur["files"][f][-1][1].append(t); n and cur["ad"].add(n)
flush(cur)
seen={}; 
for c in out: seen.setdefault((c["sha"],c["F"],c["G"]),c)
json.dump(dict(base=base,commits=ncom,cands=list(seen.values())),open(f"cand_{repo}.json","w"))
print(repo,"commits",ncom,"candidates",len(seen),"distinct commits",len({k[0] for k in seen}))
