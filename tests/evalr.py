import json,re,sys,math,numpy as np,search,pickle,os,time,subprocess
from collections import Counter,defaultdict
G=json.load(open("gold.json")); D=json.load(open("named.json")); B=json.load(open("blind.json"))
LG={"go":"go","py":"python","java":"java"}
def ans(ix,g): return {i for i,r in enumerate(ix.rows) for a in g["answers"] if r["name"]==a["name"] and re.search(a["path"],r["path"])}
def chunk_index(repo):
    """plain search: 40-line chunks of raw code, no parsing"""
    S=pickle.load(open(f"scan_{repo}.pkl","rb")); p=subprocess.Popen(["git","-C","/home/claude/repos/"+repo,"cat-file","--batch"],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    docs=[];loc=[]
    for f in S["files"]:
        if f["is_case"]: continue
        p.stdin.write(f["oid"].encode()+b"\n");p.stdin.flush();h=p.stdout.readline().split();t=p.stdout.read(int(h[2])).decode("utf8","replace");p.stdout.read(1)
        ls=t.splitlines()
        for i in range(0,max(1,len(ls)),40): docs.append("\n".join(ls[i:i+40])[:4000]); loc.append((f["path"],i+1,i+40))
    p.stdin.close(); return docs,loc
if __name__=="__main__":
    repo=sys.argv[1]; t=time.time(); ix=search.Index(repo); out={}
    docs,loc=chunk_index(repo); path=np.array([l[0] for l in loc])
    bm=search.BM25([Counter(search.toks(f"{l[0]} {d}")) for d,l in zip(docs,loc)]); E=search.embed([d[:1500] for d in docs])
    byp=defaultdict(list)
    import sqlite3
    con=sqlite3.connect(f"dbs/{repo}.db"); id2=({r["id"]:i for i,r in enumerate(ix.rows)}); callees=defaultdict(set); usedin=defaultdict(set)
    for a,b,f,cp in con.execute("select src_symbol,dst_symbol,src_file,src_component from edge where kind in('calls','imports') and confidence!='guess' and dst_symbol is not null"):
        j=id2.get(b)
        if j is None: continue
        if a in id2: callees[id2[a]].add(j)
        usedin[j].add("/".join(f.split("/")[:-1]))
    for i,r in enumerate(ix.rows): byp[r["path"]].append(i)
    for g in G:
        if g["repo"]!=repo: continue
        A=ans(ix,g); lang=LG.get(g["F_file"].rsplit(".",1)[1],"typescript"); m=ix.mask([(g["F_file"],g["F"])],lang); d=D[g["id"]]
        A={a for a in A if m[a]}
        L=ix.lists(g["todo"],d["names"],d["phrases"],d["draft"],m)
        b=B[g["id"]]
        for k,v in ix.lists(g["todo"],b["names"],b["phrases"],b["draft"],m).items(): L["blind_"+k]=v
        L["real_code"]=ix.lists("",draft=g["F_src"],m=m)["code"]
        # graph vote: what do functions that look like the draft call?
        for tag,src in (("",L["code"]),("blind_",L["blind_code"])):
            v=defaultdict(float)
            for r_,i in enumerate(src[:60]):
                for j in callees[i]:
                    if m[j]: v[j]+=1/(10+r_)/math.sqrt(3+ix.u[j])
            L[tag+"graph_vote"]=[j for j in sorted(v,key=lambda j:-v[j]) ][:200]
        fd="/".join(g["F_file"].split("/")[:-1])
        def near(j):
            b=0
            for q in list(usedin[j])[:400]+["/".join(ix.rows[j]["path"].split("/")[:-1])]:
                k=0
                for x,y in zip(q.split("/"),fd.split("/")):
                    if x!=y: break
                    k+=1
                b=max(b,k/max(1,len(fd.split("/"))))
            return b
        def chunk(sc):   # chunk hit counts for every symbol that starts in the chunk, best symbols first come by chunk order
            o=[]
            for k in np.argsort(-sc)[:400]:
                p,a,b=loc[k]; o+=[i for i in byp[p] if a<=ix.rows[i]["line"]<=b and m[i]]
            return list(dict.fromkeys(o))[:200]
        L["plain_words"]=chunk(bm.score(Counter(search.toks(g["todo"])))); L["plain_meaning"]=chunk(E@search.embed([g["todo"]])[0])
        cand={i for v in L.values() for i in v}; out[g["id"]]=dict(near={int(i):near(i) for i in cand},A=[int(a) for a in A],L={k:[int(i) for i in v] for k,v in L.items()})
    used={i for o in out.values() for v in o["L"].values() for i in v}|{a for o in out.values() for a in o["A"]}
    pickle.dump(dict(out=out,rows={i:ix.rows[i] for i in used},n=len(ix.rows)),open(f"ev_{repo}.pkl","wb")); print(repo,len(ix.rows),"chunks",len(docs),len(out),round(time.time()-t),"s")
