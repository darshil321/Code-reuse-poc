"""Does a model-written line per function help? Closed pool of 448 functions; query = the to-do text only."""
import json,sqlite3,re,numpy as np
from collections import Counter
import search
from search import toks,rrf
P=json.load(open("pool.json")); S=json.load(open("/home/user/helper4/out.json")); G={g["id"]:g for g in json.load(open("gold.json"))}; K=[tuple(k) for k in P["keys"]]
db={}; rows=[]
for r,p,n,a,b in K:
    c=db.setdefault(r,sqlite3.connect(f"dbs/{r}.db")); x=c.execute("select signature,doc,parent from symbol where path=? and name=? and line=?",(p,n,a)).fetchone(); rows.append(x)
def build(line,base=True):
    F=[];T=[]
    for i,(k,(sig,doc,par)) in enumerate(zip(K,rows)):
        tf=Counter()
        if base:
            for w in toks(k[2]): tf[w]+=3
            for w in toks(doc[:600]): tf[w]+=1.5
            for w in set(toks(sig)): tf[w]+=.7
            for w in set(toks("/".join(k[1].split("/")[-4:]))): tf[w]+=.7
        if line:
            for w in toks(S[str(i)]): tf[w]+=2
        F.append(tf); T.append((f"{search.words(k[2])}. {doc[:300]} {search.words(sig[:160])} " if base else "")+(S[str(i)] if line else ""))
    return search.BM25(F),search.embed(T)
def ev(line,base=True,ids=None):
    bm,E=build(line,base); o={}
    for i,a in P["ans"].items():
        g=G[i]; t=K.index(tuple(a)); w=bm.score(Counter(toks(g["todo"]))); m=E@search.embed([g["todo"]])[0]
        skip=[j for j,k in enumerate(K) if k[2]==g["F"] and k[1]==g["F_file"]]
        w[skip]=-9; m[skip]=-9
        ow=list(np.argsort(-w)); om=list(np.argsort(-m)); f=rrf([ow,om]); of=sorted(f,key=lambda j:-f[j])
        o[i]=(ow.index(t)+1,om.index(t)+1,of.index(t)+1)
    return o
json.dump(S,open("results_lines.json","w"))
for nm,l,b in(("name, signature, doc comment",0,1),("+ model-written line",1,1),("model line only",1,0)):
    o=ev(l,b); print(f"{nm:32s}",len(o),*(f"{q}: top1 {sum(x[j]<=1 for x in o.values())} top5 {sum(x[j]<=5 for x in o.values())} top10 {sum(x[j]<=10 for x in o.values())} |" for j,q in enumerate(("words","meaning","merged"))))
nd={i for i,a in P["ans"].items() if not rows[K.index(tuple(a))][1]}
a=ev(0);b=ev(1); print("answers with no doc comment",len(nd),"merged top5 without line",sum(a[i][2]<=5 for i in nd),"with",sum(b[i][2]<=5 for i in nd))
for i in list(P["ans"])[:6]: print(i,G[i]["answers"][0]["name"],"->",S[str(K.index(tuple(P["ans"][i])))])
