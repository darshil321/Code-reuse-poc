"""Inventory + symbols + edges -> SQLite (same schema as schema.sql for Postgres).
component: every package / module dir with owner, README line, dependencies. symbol: every function/class. edge: depends_on, imports, calls, re-exports."""
import sys, json, re, pickle, sqlite3, subprocess, os, time
from collections import defaultdict, Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract as X
import conf as CF
from imports import EXAMPLE, Modules, from_outside, main_package, read_json
repo=sys.argv[1]; dbp=sys.argv[2]; t0=time.time()
S=pickle.load(open(CF.scan(repo),"rb")); base=S["base"]
paths=[p for p,_ in S["allpaths"]]; pset=set(paths); oid=dict(S["allpaths"])
class Cat:
    def __init__(s): s.p=subprocess.Popen(["git","-C",CF.root(repo),"cat-file","--batch"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    def get(s,path):
        if path not in oid: return ""
        s.p.stdin.write(oid[path].encode()+b"\n"); s.p.stdin.flush(); h=s.p.stdout.readline().split()
        if len(h)!=3: return ""   # git: missing
        d=s.p.stdout.read(int(h[2])); s.p.stdout.read(1); return d.decode("utf8","replace")
cat=Cat()
# ---------- 1. inventory
comps={}  # root dir -> dict
foreign=set()  # names that a real package gets from npm
def addc(root,kind,name,manifest,deps=(),owner=None,desc=""):
    c=comps.setdefault(root,dict(root=root,kind=kind,name=name,manifest=manifest,deps=set(),owner=None,desc="",lang=None))
    if kind!="dir" and c["kind"]=="dir": c.update(kind=kind,name=name,manifest=manifest)
    c["deps"]|=set(deps); c["owner"]=c["owner"] or owner; c["desc"]=c["desc"] or (desc or "")
for p in paths:
    if X.SKIP.search(p) or "/template" in p and p.endswith(".hbs"): continue
    b=os.path.basename(p); d=os.path.dirname(p)
    if b=="package.json":
        j=read_json(cat.get(p)); deps=[k for f in("dependencies","devDependencies","peerDependencies") if isinstance(j.get(f),dict) for k in j[f]]
        if not EXAMPLE.search(d): foreign|=from_outside(j)
        if j.get("name") or d=="": addc(d,"npm",j.get("name") or repo,p,deps,None,str(j.get("description") or ""))
    elif b=="kibana.jsonc":
        j=read_json(cat.get(p)); o=j.get("owner"); addc(d,"npm",j.get("id") or d,p,(),",".join(o) if isinstance(o,list) else o,str(j.get("description") or (j.get("plugin") or {}).get("description") or ""))
    elif b=="go.mod":
        t=cat.get(p); m=re.search(r"^module\s+(\S+)",t,re.M); addc(d,"gomod",m.group(1) if m else d,p,re.findall(r"^\s*(?:require\s+)?([\w.-]+\.[\w./-]+)\s+v",t,re.M))
    elif b=="pyproject.toml":
        t=cat.get(p); m=re.search(r'^name\s*=\s*["\']([^"\']+)',t,re.M); ds=re.search(r'^description\s*=\s*["\']([^"\']+)',t,re.M)
        addc(d,"py",m.group(1) if m else (d or repo),p,re.findall(r'^\s*["\']([A-Za-z][\w.-]+)[^"\']*["\'],?\s*$',t,re.M),None,ds.group(1) if ds else "")
    elif b=="build.gradle":
        t=cat.get(p); addc(d,"gradle",":"+d.replace("/",":"),p,re.findall(r'project\([^)]*?["\'](:[\w:.-]+)["\']',t))
if repo=="kibana":   # plugins refer to each other through generated "@kbn/x-plugin" ids; already the kibana.jsonc id
    pass
# Go packages and Python packages are the unit people import, so each directory with code is a component too
dirs=defaultdict(Counter)
for f in S["files"]: dirs[os.path.dirname(f["path"])][f["lang"]]+=1
for d,c in dirs.items():
    l=c.most_common(1)[0][0]
    if l in("go","python","java"): addc(d,"dir",d,None)
roots=set(comps)
def comp_of(path):
    d=os.path.dirname(path)
    while True:
        if d in roots: return d
        if not d: return "" if "" in roots else None
        d=os.path.dirname(d)
if "" not in comps: addc("","root",repo,None)
roots=set(comps)
# README first real line
for r,c in comps.items():
    for n in("README.md","README.mdx","readme.md","README.rst"):
        q=(r+"/"+n).lstrip("/")
        if q in pset:
            t=re.sub(r"<!--.*?-->|<[^>]+>|\[!\[.*?\)\]\(.*?\)|!\[.*?\]\(.*?\)","",cat.get(q),flags=re.S)
            ls=[l.strip() for l in t.splitlines() if l.strip() and not re.match(r"^(#|=|-{3}|:::|\||```|\.\.)",l.strip())]
            c["readme"]=" ".join(ls)[:400]; break
# owners: CODEOWNERS (last match wins) or OWNERS files (nearest)
co=[p for p in paths if os.path.basename(p)=="CODEOWNERS" and "vendor/" not in p and "node_modules" not in p]; rules=[]
if co:
    co=sorted(co,key=len)[0]
    for l in cat.get(co).splitlines():
        l=l.split("#")[0].strip()
        if not l: continue
        a=l.split(); 
        if len(a)>1: rules.append((a[0]," ".join(a[1:])))
def rx(p):
    a=p.startswith("/") or "/" in p.rstrip("/"); q=p.strip("/"); s=re.escape(q).replace(r"\*\*/","(?:.*/)?").replace(r"\*\*",".*").replace(r"\*","[^/]*").replace(r"\?","[^/]")
    return re.compile(("^" if a else "(?:^|.*/)")+s+("(?:/.*)?$" if not p.endswith("/*") else "$"))
rules=[(rx(a),b) for a,b in rules]
own={}
for p in paths:
    if os.path.basename(p)=="OWNERS" and not p.startswith("vendor/"):
        m=re.search(r"approvers:\s*\n((?:\s*-\s*\S+.*\n)+)",cat.get(p)+"\n")
        if m: own[os.path.dirname(p)]=",".join(re.findall(r"-\s*([\w-]+)",m.group(1))[:4])
rules_rev=rules[::-1]
def owner(path,cache={}):
    if path in cache: return cache[path]
    r=None
    for a,b in rules_rev:
        if a.match(path): r=b; break
    if r is None and own:
        d=os.path.dirname(path)
        while r is None:
            r=own.get(d)
            if not d: break
            d=os.path.dirname(d)
    cache[path]=r; return r
# ---------- 2. symbols
sym=[]; by_file=defaultdict(dict); by_name=defaultdict(list)
fidx={}
for f in S["files"]:
    fidx[f["path"]]=f
    own_=(comps[comp_of(f["path"])]["owner"] if repo=="kibana" and comp_of(f["path"]) is not None else owner(f["path"]) if (rules or own) else None); f["owner"]=own_
    for s in f["syms"]:
        i=len(sym)+1; s["id"]=i; sym.append((f,s)); by_name[s["name"]].append(i)
        if not s["parent"]: by_file[f["path"]].setdefault(s["name"],i)
# ---------- 3. edges
roots_of=defaultdict(list)
for r,c in comps.items():
    if c["kind"]!="dir": roots_of[c["name"]].append(r)
name2root={n:r for n,r in ((n,main_package(rs,n in foreign)) for n,rs in roots_of.items()) if r is not None}
edges=[]  # kind,src_comp,src_file,src_sym,dst_sym,dst_comp,how,confidence,line
for r,c in comps.items():
    for d in c["deps"]:
        if d in name2root and name2root[d]!=r: edges.append(("depends_on",r,c["manifest"],None,None,name2root[d],"manifest","exact",None))
modules=Modules(fidx,pset,cat.get,{n:r for n,r in name2root.items() if comps[r]["kind"]=="npm"}); resolve_mod=modules.resolve
default_of={f["path"]:f["default"] for f in S["files"] if f["default"]}
reexp={f["path"]:f["reexports"] for f in S["files"] if f["reexports"]}
imps={f["path"]:{i[2]:(i[0],i[1]) for i in f["imports"]} for f in S["files"]}
memo={}
def find_export(file,name,depth=0,seen=None):
    """follow barrels: export {a as b} from, export * from, and import-then-export"""
    k=(file,name)
    if k in memo: return memo[k]
    if depth>12: return None
    seen=seen or set()
    if k in seen: return None
    seen.add(k)
    if name=="default": name=default_of.get(file,name)
    r=by_file[file].get(name)
    if r is None:
        for mod,names in reexp.get(file,[]):
            if names is not None:
                for a,b in names:
                    if b==name:
                        t=resolve_mod(file,mod); r=t and (find_export(t,a,depth+1,seen))
            if r: break
        if r is None and name in imps.get(file,{}):
            m,a=imps[file][name]; t=resolve_mod(file,m); r=t and find_export(t,a if a!="default" else name,depth+1,seen)
        if r is None:
            for mod,names in reexp.get(file,[]):
                if names is None:
                    t=resolve_mod(file,mod); r=t and find_export(t,name,depth+1,seen)
                if r: break
    memo[k]=r; return r
gomods=sorted([(c["name"],r) for r,c in comps.items() if c["kind"]=="gomod"],key=lambda x:-len(x[0]))
godir=defaultdict(dict)
for f,s in sym:
    if f["lang"]=="go" and not s["parent"] and not f["is_case"]: godir[os.path.dirname(f["path"])].setdefault(s["name"],s["id"])
def go_dir(imp):
    for n,r in gomods:
        if imp==n or imp.startswith(n+"/"): return (r+"/"+imp[len(n):].strip("/")).strip("/")
    if "vendor/"+imp in godir: return "vendor/"+imp   # in-house code kept under vendor/, see scan.own_vendor
pymods={}
for p in fidx:
    if p.endswith(".py"):
        best=""
        for m in re.finditer(r"(^|/)(src|tests|python)/",p): best=p[:m.end()]
        for rel in {p,p[len(best):]}:
            k=re.sub(r"(/__init__)?\.py$","",rel).replace("/","."); pymods.setdefault(k,p)
def py_mod(path,mod):
    if mod.startswith("."):
        n=len(mod)-len(mod.lstrip(".")); d=os.path.dirname(path)
        for _ in range(n-1): d=os.path.dirname(d)
        q=(d+"/"+mod.lstrip(".").replace(".","/")).rstrip("/")
        return q+".py" if q+".py" in fidx else (q+"/__init__.py" if q+"/__init__.py" in fidx else None)
    return pymods.get(mod)
javacls={}
for f,s in sym:
    if f["lang"]=="java" and s["kind"]=="class": javacls.setdefault(s["name"],[]).append(s["id"])
methods=defaultdict(dict)
for f,s in sym:
    if s["parent"]: methods[s["name"]].setdefault((f["path"],s["parent"]),s["id"])
stat=Counter()
for f in S["files"]:
    p=f["path"]; lang=f["lang"]; src=comp_of(p); bind={}   # local name -> symbol id / ("dir",x) / ("file",x)
    for mod,name,loc in f["imports"]:
        dst=None
        if lang=="typescript":
            t=resolve_mod(p,mod)
            if t:
                stat["imp_resolved"]+=1
                if name in("default","="): dst=find_export(t,"default") or (find_export(t,loc) if name=="default" else None)
                else: dst=find_export(t,name) if name!="*" else None
                if name=="*" or name=="=" and not dst: bind[loc]=("file",t)
            elif mod.startswith(".") or modules.is_own(mod): stat["imp_failed"]+=1
            else: stat["imp_external"]+=1
        elif lang=="go":
            d=go_dir(mod); 
            if d is not None and d in godir: bind[loc]=("dir",d); stat["imp_resolved"]+=1
            else: stat["imp_external"]+=1
        elif lang=="python":
            if name=="*": 
                t=py_mod(p,mod); 
                if t: bind[loc]=("file",t)
            else:
                t=py_mod(p,mod)
                if t:
                    dst=by_file[t].get(name)
                    if dst is None and name in imps.get(t,{}):
                        m2,a2=imps[t][name]; t2=py_mod(t,m2); dst=by_file[t2].get(a2) if t2 else None
                    stat["imp_resolved"]+=1
                else:
                    t=py_mod(p,mod+"."+name)
                    if t: bind[loc]=("file",t)
                    stat["imp_resolved" if t else "imp_external"]+=1
        elif lang=="java":
            c=javacls.get(name); 
            if c:
                pk=mod.replace(".","/"); m=[i for i in c if pk in sym[i-1][0]["path"]]
                dst=(m or [None])[0]; stat["imp_resolved" if dst else "imp_external"]+=1
        if dst: bind[loc]=dst; edges.append(("imports",src,p,None,dst,comp_of(sym[dst-1][0]["path"]),"import","resolved",None))
    ranges=[(s["b0"],s["b1"],s["id"],s["kind"]) for s in f["syms"]]
    here=by_file[p]; gd=godir.get(os.path.dirname(p),{}) if lang=="go" else {}
    seen=set()
    for c,line,b in f["calls"]:
        parts=re.split(r"\?\.|\.|::",c); last=parts[-1]; dst=None; how=None
        if len(parts)==1:
            x=bind.get(last); 
            if isinstance(x,int): dst,how=x,"import"
            elif last in here: dst,how=here[last],"same_file"
            elif last in gd: dst,how=gd[last],"same_package"
        else:
            x=bind.get(parts[-2])
            if isinstance(x,tuple):
                dst=(godir[x[1]].get(last) if x[0]=="dir" else find_export(x[1],last) if lang=="typescript" else by_file[x[1]].get(last)); how="import"
            elif isinstance(x,int) and sym[x-1][1]["kind"]=="class":
                dst=methods[last].get((sym[x-1][0]["path"],sym[x-1][1]["name"])); how="import"
            elif parts[-2] in("this","self"):
                dst=next((i for (q,_),i in methods[last].items() if q==p),None) if last in methods else None; how="same_file"
            if dst is None and 1<=len(methods.get(last,()))<=3 and len(last)>5: dst=next(iter(methods[last].values())); how="name_only"
        if dst:
            caller=None
            for a,z,i,k in ranges:
                if a<=b<z and (caller is None or k!="class"): caller=i
            if caller==dst: continue
            k=(caller,dst); 
            if k in seen: continue
            seen.add(k); edges.append(("calls",src,p,caller,dst,comp_of(sym[dst-1][0]["path"]),how,"resolved" if how!="name_only" else "guess",line))
            stat["call_"+how]+=1
        else: stat["call_unresolved"]+=1
# ---------- users, tests, recency
users=defaultdict(set); ucomp=defaultdict(set); tested=set()
for k,sc,sf,ss,ds,dc,how,conf,ln in edges:
    if ds and conf!="guess":
        df=sym[ds-1][0]["path"]
        if sf!=df:
            if fidx[sf]["is_case"]: tested.add(ds)
            else: users[ds].add(sf); ucomp[ds].add(sc)
chg=Counter(); lastc={}
for l in subprocess.run(["git","-C",CF.root(repo),"log","--no-merges","--format=\x01%ct","--name-only",f"--since={int(subprocess.run(['git','-C',CF.root(repo),'log','-1','--format=%ct',base],capture_output=True,text=True).stdout)-30*86400}",base],capture_output=True,text=True).stdout.splitlines():
    if l[:1]=="\x01": ts=int(l[1:])
    elif l: chg[l]+=1; lastc.setdefault(l,ts)
# ---------- write
con=sqlite3.connect(dbp); con.executescript(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"schema_sqlite.sql")).read())
rid=con.execute("select coalesce(max(id),0) from symbol").fetchone()[0]; cid0=con.execute("select coalesce(max(id),0) from component").fetchone()[0]
con.execute("insert into repo values(?,?,?,?)",(repo,base,len(S["files"]),json.dumps(dict(stat,excluded_files=S["excluded"],failed=len(S["failed"])))))
cid={r:cid0+i+1 for i,r in enumerate(comps)}
usedby=Counter()
for (a,b) in {(e[1],e[5]) for e in edges if e[5] is not None and e[1]!=e[5]}: usedby[b]+=1
con.executemany("insert into component values(?,?,?,?,?,?,?,?,?,?,?,?)",[(cid[r],repo,base,c["kind"],c["name"],r,c["manifest"],c["owner"] or (None if repo=="kibana" else owner((r+"/x").lstrip("/"))) ,c["desc"][:400],c.get("readme",""),usedby[r],(dirs[r].most_common(1)[0][0] if dirs[r] else None)) for r,c in comps.items()])
con.executemany("insert into symbol values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",[(rid+s["id"],repo,base,f["lang"],cid.get(comp_of(f["path"])),f["path"],s["line"],s["end"],s["kind"],s["name"],s["parent"],int(s["exported"]),int(f["is_test"]),int(f["is_case"]),s["sig"],s["doc"],s["hash"],s["ids"],len(users[s["id"]]),len(ucomp[s["id"]]),int(s["id"] in tested),chg[f["path"]],f["owner"],f["oid"]) for f,s in sym])
con.executemany("insert into edge(kind,repo,sha,lang,src_component,src_file,src_symbol,dst_symbol,dst_component,how,confidence,line) values(?,?,?,?,?,?,?,?,?,?,?,?)",[(k,repo,base,(fidx[sf]["lang"] if sf in fidx else None),cid.get(sc),sf,ss and rid+ss,ds and rid+ds,cid.get(dc),how,conf,ln) for k,sc,sf,ss,ds,dc,how,conf,ln in edges])
con.commit(); print(repo,"components",len(comps),"symbols",len(sym),"edges",len(edges),dict(stat),round(time.time()-t0),"s")
