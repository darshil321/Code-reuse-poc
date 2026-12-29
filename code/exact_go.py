"""Compare guessed call links with exact ones, then store the exact ones in the edge table."""
import sqlite3,sys
from collections import Counter,defaultdict
repo,tsv,how=sys.argv[1],sys.argv[2],sys.argv[3]
c=sqlite3.connect(f"dbs/{repo}.db"); 
at={}; name={}; cover=set()
for i,p,l,e,k,n,par,case in c.execute("select id,path,line,end_line,kind,name,parent,is_test_case from symbol"): at[(p,l)]=(i,k); name[i]=(n,k,p,par)
ex=set(); miss=Counter(); files=set(); rows={}
def look(p,l):
    for d in(0,-1,-2,1): 
        if (p,l+d) in at: return at[(p,l+d)][0]
for ln in open(tsv):
    a=ln.rstrip("\n").split("\t"); sf,sl,df,dl,cl=a[0],int(a[1]),a[2],int(a[3]),int(a[4]); files.add(sf)
    s=look(sf,sl) if sl else None; d=look(df,dl)
    if d is None: miss["callee not a stored symbol (interface method, local, generated)"]+=1; continue
    if s==d: continue
    ex.add((sf,s,d)); rows.setdefault((sf,s,d),cl)
g=defaultdict(set)
for sf,s,d,h in c.execute("select src_file,src_symbol,dst_symbol,how from edge where kind='calls' and how not in('scip','gotypes')"):
    if sf in files: g[h].add((sf,s,d))
print(repo,"files with exact links",len(files),"exact links",len(ex),dict(miss)); allg=set().union(*g.values())
for h,x in sorted(g.items()): print(f"  guessed by {h:13s} {len(x):7d}  right {len(x&ex)/len(x):.1%}")
print(f"  all guessed {len(allg)} right {len(allg&ex)/len(allg):.1%}; share of exact links the guess found {len(allg&ex)/len(ex):.1%}")
sure=set().union(*[x for h,x in g.items() if h!="name_only"]); print(f"  without name_only: right {len(sure&ex)/len(sure):.1%}, found {len(sure&ex)/len(ex):.1%}")
m=[e for e in ex-allg]; print("  missed links by callee kind",Counter(name[d][1] for _,_,d in m).most_common(4))
comp=dict(c.execute("select id,component_id from symbol")); fc=dict(c.execute("select path,component_id from symbol"))
sha,lang=c.execute("select sha from repo").fetchone()[0],("go" if how=="gotypes" else "typescript")
c.execute("delete from edge where how=?",(how,))
c.executemany("insert into edge(kind,repo,sha,lang,src_component,src_file,src_symbol,dst_symbol,dst_component,how,confidence,line) values('calls',?,?,?,?,?,?,?,?,?,'exact',?)",[(repo,sha,lang,fc.get(sf),sf,s,d,comp[d],how,cl) for (sf,s,d),cl in rows.items()])
# exact user counts next to the guessed ones
u=defaultdict(set)
for sf,s,d in ex:
    if name[d][2]!=sf: u[d].add(sf)
gu=dict(c.execute("select id,users from symbol")); same=[(gu[d],len(v)) for d,v in u.items()]
print("  symbols with users: exact",len(u),"| guessed users off by more than 1:",sum(abs(a-b)>1 for a,b in same))
c.commit()
