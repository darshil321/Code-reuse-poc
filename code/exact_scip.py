"""Compare guessed call links with SCIP references (TypeScript). A guess is right if SCIP says the same definition is used inside the same function."""
import sqlite3,sys,re
from collections import defaultdict,Counter
repo,tsv,root=sys.argv[1:4]; c=sqlite3.connect(f"dbs/{repo}.db"); by=defaultdict(list); at={}; kind={}
for i,p,l,e,k in c.execute("select id,path,line,end_line,kind from symbol"): by[p].append((l,e,i)); at[(p,l)]=i; kind[i]=k
src={}
def lines(p):
    if p not in src:
        try: src[p]=open(f"{root}/{p}",encoding="utf8",errors="replace").read().split("\n")
        except OSError: src[p]=[]
    return src[p]
def enc(p,l):
    b=[x for x in by.get(p,()) if x[0]<=l<=x[1]]; return min(b,key=lambda x:x[1]-x[0])[2] if b else None
refs=set(); calls={}; un=0
for ln in open(tsv):
    sf,l,col,df,dl=ln.rstrip("\n").split("\t"); l,col,dl=int(l),int(col),int(dl); d=at.get((df,dl))
    if d is None: un+=1; continue
    s=enc(sf,l)
    if s==d: continue
    refs.add((sf,s,d)); L=lines(sf); t=L[l-1][col:] if l<=len(L) else ""
    if re.match(r"[\w$]+\s*(<[^()]*>)?\s*\(",t) or (col and L[l-1][col-1:col]=="<"): calls.setdefault((sf,s,d),l)
g=defaultdict(set); fl={r[0] for r in refs}
for sf,s,d,h in c.execute("select src_file,src_symbol,dst_symbol,how from edge where kind='calls' and how not in('scip','gotypes')"):
    if sf in fl: g[h].add((sf,s,d))
print(repo,"references to stored symbols",len(refs),"of which calls",len(calls),"references to things not stored (types, fields, locals)",un)
for h,x in sorted(g.items()): print(f"  guessed by {h:13s}{len(x):7d} right {len(x&refs)/len(x):.1%}")
al=set().union(*g.values()); C=set(calls); sure=set().union(*[x for h,x in g.items() if h!='name_only'])
print(f"  all {len(al)} right {len(al&refs)/len(al):.1%} finds {len(al&C)/len(C):.1%} of exact calls; without name_only right {len(sure&refs)/len(sure):.1%} finds {len(sure&C)/len(C):.1%}")
print("  missed by kind",Counter(kind[d] for _,_,d in C-al).most_common(5))
sha=c.execute("select sha from repo").fetchone()[0]; comp=dict(c.execute("select id,component_id from symbol")); fc=dict(c.execute("select path,component_id from symbol"))
c.execute("delete from edge where how='scip'")
c.executemany("insert into edge(kind,repo,sha,lang,src_component,src_file,src_symbol,dst_symbol,dst_component,how,confidence,line) values('calls',?,?,'typescript',?,?,?,?,?,'scip','exact',?)",[(repo,sha,fc.get(sf),sf,s,d,comp[d],l) for (sf,s,d),l in calls.items()]); c.commit()
